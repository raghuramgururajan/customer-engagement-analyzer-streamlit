"""
Firestore analysis model and operations.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from google.cloud import firestore
from loguru import logger
from backend.models.schemas import AnalysisStatus


class AnalysisCreate(BaseModel):
    """Analysis creation model."""
    analysis_id: str
    user_id: str
    filename: str
    file_size: int
    file_path: Optional[str] = None


class AnalysisUpdate(BaseModel):
    """Analysis update model."""
    status: Optional[AnalysisStatus] = None
    transcript: Optional[str] = None
    analysis_results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    completed_at: Optional[datetime] = None
    gcs_path: Optional[str] = None
    gcs_url: Optional[str] = None
    progress: Optional[int] = None  # Progress percentage (0-100)


class AnalysisResponse(BaseModel):
    """Analysis response model."""
    id: str
    analysis_id: str
    user_id: str
    filename: str
    custom_filename: Optional[str] = None
    file_size: int
    status: AnalysisStatus
    transcript: Optional[str] = None
    analysis_results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    file_path: Optional[str] = None
    gcs_path: Optional[str] = None
    gcs_url: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    updated_at: datetime
    progress: Optional[int] = None  # Progress percentage (0-100)

    @classmethod
    def from_firestore(cls, doc_id: str, doc_data: Dict[str, Any]) -> "AnalysisResponse":
        """Create AnalysisResponse from Firestore document."""
        def convert_firestore_datetime(firestore_dt):
            """Convert various Firestore datetime types to Python datetime."""
            if firestore_dt is None:
                return None
            
            # Handle DatetimeWithNanoseconds
            if hasattr(firestore_dt, 'timestamp'):
                try:
                    return firestore_dt.to_pydatetime()
                except AttributeError:
                    # Fallback for DatetimeWithNanoseconds
                    return datetime.fromtimestamp(firestore_dt.timestamp())
            
            # Handle regular datetime objects
            if isinstance(firestore_dt, datetime):
                return firestore_dt
            
            # Handle string timestamps
            if isinstance(firestore_dt, str):
                try:
                    return datetime.fromisoformat(firestore_dt.replace('Z', '+00:00'))
                except ValueError:
                    pass
            
            return firestore_dt
        
        # Convert Firestore timestamps to datetime objects
        created_at = convert_firestore_datetime(doc_data.get("created_at"))
        if created_at is None:
            created_at = datetime.utcnow()
        
        completed_at = convert_firestore_datetime(doc_data.get("completed_at"))
        updated_at = convert_firestore_datetime(doc_data.get("updated_at"))
        if updated_at is None:
            updated_at = datetime.utcnow()
        
        return cls(
            id=doc_id,
            analysis_id=doc_data.get("analysis_id"),
            user_id=doc_data.get("user_id"),
            filename=doc_data.get("filename"),
            custom_filename=doc_data.get("custom_filename"),
            file_size=doc_data.get("file_size"),
            status=doc_data.get("status", AnalysisStatus.PENDING),
            transcript=doc_data.get("transcript"),
            analysis_results=doc_data.get("analysis_results"),
            error_message=doc_data.get("error_message"),
            file_path=doc_data.get("file_path"),
            gcs_path=doc_data.get("gcs_path"),
            gcs_url=doc_data.get("gcs_url"),
            created_at=created_at,
            completed_at=completed_at,
            updated_at=updated_at,
            progress=doc_data.get("progress")
        )


class AnalysisListResponse(BaseModel):
    """Analysis list response model."""
    analyses: List[AnalysisResponse]
    total: int
    page: int = 1
    per_page: int = 50


class FirestoreAnalysis:
    """Firestore analysis operations."""
    
    def __init__(self, db: firestore.Client):
        self.db = db
        self.collection = "analyses"
    
    async def create_analysis(self, analysis_data: AnalysisCreate) -> str:
        """Create a new analysis in Firestore."""
        now = datetime.utcnow()
        
        analysis_doc = {
            "analysis_id": analysis_data.analysis_id,
            "user_id": analysis_data.user_id,
            "filename": analysis_data.filename,
            "file_size": analysis_data.file_size,
            "file_path": analysis_data.file_path,
            "status": AnalysisStatus.PENDING,
            "transcript": None,
            "analysis_results": None,
            "error_message": None,
            "gcs_path": None,
            "gcs_url": None,
            "progress": 0,  # Initialize progress to 0
            "created_at": now,
            "completed_at": None,
            "updated_at": now
        }
        
        # Add analysis to Firestore
        doc_ref = self.db.collection(self.collection).document()
        doc_ref.set(analysis_doc)
        
        return doc_ref.id
    
    async def get_analysis_by_id(self, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Get analysis by analysis_id for a specific user."""
        analyses_ref = self.db.collection(self.collection)
        query = analyses_ref.where(filter=firestore.FieldFilter("analysis_id", "==", analysis_id)).where(filter=firestore.FieldFilter("user_id", "==", user_id)).limit(1)
        docs = query.stream()
        
        for doc in docs:
            analysis_data = doc.to_dict()
            analysis_data["id"] = doc.id
            return analysis_data
        
        return None
    
    async def get_analysis_by_doc_id(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get analysis by document ID."""
        doc_ref = self.db.collection(self.collection).document(doc_id)
        doc = doc_ref.get()
        
        if doc.exists:
            analysis_data = doc.to_dict()
            analysis_data["id"] = doc.id
            return analysis_data
        
        return None
    
    async def get_user_analyses(self, user_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """Get all analyses for a specific user with pagination."""
        analyses_ref = self.db.collection(self.collection)
        # Use a simple where query without order_by to avoid index requirement
        query = analyses_ref.where(filter=firestore.FieldFilter("user_id", "==", user_id))
        
        # Get all documents and sort in memory
        docs = query.stream()
        all_docs = list(docs)
        
        # Sort by created_at in descending order
        def get_sort_key(doc):
            doc_data = doc.to_dict()
            created_at = doc_data.get("created_at")
            if created_at is None:
                return datetime.min
            # Handle different Firestore datetime types
            if hasattr(created_at, 'timestamp'):
                try:
                    return created_at.to_pydatetime()
                except AttributeError:
                    return datetime.fromtimestamp(created_at.timestamp())
            elif isinstance(created_at, datetime):
                return created_at
            else:
                return datetime.min
        
        all_docs.sort(key=get_sort_key, reverse=True)
        
        # Apply pagination
        paginated_docs = all_docs[offset:offset + limit]
        
        analyses = []
        for doc in paginated_docs:
            analysis_data = doc.to_dict()
            analysis_data["id"] = doc.id
            analyses.append(analysis_data)
        
        return analyses
    
    async def count_user_analyses(self, user_id: str) -> int:
        """Count total analyses for a user."""
        analyses_ref = self.db.collection(self.collection)
        query = analyses_ref.where(filter=firestore.FieldFilter("user_id", "==", user_id))
        docs = query.stream()
        
        return len(list(docs))
    
    async def update_analysis(self, analysis_id: str, user_id: str, update_data: AnalysisUpdate) -> bool:
        """Update analysis data."""
        try:
            # Find the document first
            analyses_ref = self.db.collection(self.collection)
            query = analyses_ref.where(filter=firestore.FieldFilter("analysis_id", "==", analysis_id)).where(filter=firestore.FieldFilter("user_id", "==", user_id)).limit(1)
            docs = query.stream()
            
            doc_found = False
            for doc in docs:
                doc_found = True
                # Prepare update data
                update_dict = {}
                if update_data.status is not None:
                    update_dict["status"] = update_data.status
                if update_data.transcript is not None:
                    update_dict["transcript"] = update_data.transcript
                if update_data.analysis_results is not None:
                    update_dict["analysis_results"] = update_data.analysis_results
                if update_data.error_message is not None:
                    update_dict["error_message"] = update_data.error_message
                if update_data.completed_at is not None:
                    update_dict["completed_at"] = update_data.completed_at
                if update_data.gcs_path is not None:
                    update_dict["gcs_path"] = update_data.gcs_path
                if update_data.gcs_url is not None:
                    update_dict["gcs_url"] = update_data.gcs_url
                if update_data.progress is not None:
                    update_dict["progress"] = update_data.progress
                
                update_dict["updated_at"] = datetime.utcnow()
                
                # Update the document
                doc.reference.update(update_dict)
                logger.info(f"Updated document {doc.id} for analysis_id {analysis_id}")
                return True
            
            if not doc_found:
                logger.error(f"No document found for analysis_id: {analysis_id}, user_id: {user_id}")
            return False
        except Exception as e:
            logger.error(f"Exception in update_analysis: {str(e)}")
            return False
    
    async def delete_analysis(self, analysis_id: str, user_id: str) -> bool:
        """Delete analysis."""
        try:
            # Find the document first
            analyses_ref = self.db.collection(self.collection)
            query = analyses_ref.where(filter=firestore.FieldFilter("analysis_id", "==", analysis_id)).where(filter=firestore.FieldFilter("user_id", "==", user_id)).limit(1)
            docs = query.stream()
            
            for doc in docs:
                doc.reference.delete()
                return True
            
            return False
        except Exception:
            return False
    
    async def get_user_stats(self, user_id: str) -> Dict[str, int]:
        """Get statistics for a user."""
        analyses_ref = self.db.collection(self.collection)
        query = analyses_ref.where(filter=firestore.FieldFilter("user_id", "==", user_id))
        docs = query.stream()
        
        total_analyses = 0
        completed_analyses = 0
        processing_analyses = 0
        failed_analyses = 0
        
        for doc in docs:
            total_analyses += 1
            status = doc.to_dict().get("status", AnalysisStatus.PENDING)
            
            if status == AnalysisStatus.COMPLETED:
                completed_analyses += 1
            elif status == AnalysisStatus.PROCESSING:
                processing_analyses += 1
            elif status == AnalysisStatus.FAILED:
                failed_analyses += 1
        
        success_rate = round((completed_analyses / total_analyses * 100) if total_analyses > 0 else 0, 1)
        
        return {
            "total_analyses": total_analyses,
            "completed_analyses": completed_analyses,
            "processing_analyses": processing_analyses,
            "failed_analyses": failed_analyses,
            "success_rate": success_rate
        }

