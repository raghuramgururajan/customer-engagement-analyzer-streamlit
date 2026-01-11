"""
Firestore user model and operations.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from google.cloud import firestore


class UserCreate(BaseModel):
    """User creation model."""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    email: Optional[str] = Field(None, max_length=100)
    full_name: Optional[str] = Field(None, max_length=100)


class UserResponse(BaseModel):
    """User response model."""
    id: str
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    is_active: bool = True
    is_superuser: bool = False
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_firestore(cls, doc_id: str, doc_data: Dict[str, Any]) -> "UserResponse":
        """Create UserResponse from Firestore document."""
        return cls(
            id=doc_id,
            username=doc_data.get("username"),
            email=doc_data.get("email"),
            full_name=doc_data.get("full_name"),
            is_active=doc_data.get("is_active", True),
            is_superuser=doc_data.get("is_superuser", False),
            created_at=doc_data.get("created_at"),
            updated_at=doc_data.get("updated_at")
        )


class LoginRequest(BaseModel):
    """Login request model."""
    username: str
    password: str


class Token(BaseModel):
    """Token response model."""
    access_token: str
    token_type: str
    expires_in: int
    user: UserResponse


class FirestoreUser:
    """Firestore user operations."""
    
    def __init__(self, db: firestore.Client):
        self.db = db
        self.collection = "users"
    
    async def create_user(self, user_data: UserCreate, hashed_password: str) -> str:
        """Create a new user in Firestore."""
        now = datetime.utcnow()
        
        user_doc = {
            "username": user_data.username,
            "email": user_data.email,
            "full_name": user_data.full_name,
            "hashed_password": hashed_password,
            "is_active": True,
            "is_superuser": False,
            "created_at": now,
            "updated_at": now
        }
        
        # Add user to Firestore
        doc_ref = self.db.collection(self.collection).document()
        doc_ref.set(user_doc)
        
        return doc_ref.id
    
    async def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        users_ref = self.db.collection(self.collection)
        query = users_ref.where(filter=firestore.FieldFilter("username", "==", username)).limit(1)
        docs = query.stream()
        
        for doc in docs:
            user_data = doc.to_dict()
            user_data["id"] = doc.id
            return user_data
        
        return None
    
    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get user by email."""
        users_ref = self.db.collection(self.collection)
        query = users_ref.where(filter=firestore.FieldFilter("email", "==", email)).limit(1)
        docs = query.stream()
        
        for doc in docs:
            user_data = doc.to_dict()
            user_data["id"] = doc.id
            return user_data
        
        return None
    
    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        doc_ref = self.db.collection(self.collection).document(user_id)
        doc = doc_ref.get()
        
        if doc.exists:
            user_data = doc.to_dict()
            user_data["id"] = doc.id
            return user_data
        
        return None
    
    async def update_user(self, user_id: str, update_data: Dict[str, Any]) -> bool:
        """Update user data."""
        try:
            update_data["updated_at"] = datetime.utcnow()
            doc_ref = self.db.collection(self.collection).document(user_id)
            doc_ref.update(update_data)
            return True
        except Exception:
            return False
    
    async def update_last_login(self, user_id: str) -> bool:
        """Update user's last login timestamp."""
        try:
            import pytz
            now = datetime.now(pytz.UTC)
            doc_ref = self.db.collection(self.collection).document(user_id)
            doc_ref.update({
                "last_login": now,
                "updated_at": now
            })
            return True
        except Exception as e:
            from loguru import logger
            logger.error(f"Failed to update last_login for user {user_id}: {str(e)}")
            return False
    
    async def delete_user(self, user_id: str) -> bool:
        """Delete user."""
        try:
            doc_ref = self.db.collection(self.collection).document(user_id)
            doc_ref.delete()
            return True
        except Exception:
            return False
    
    async def create_admin_user(self, hashed_password: str) -> str:
        """Create default admin user."""
        now = datetime.utcnow()
        
        admin_doc = {
            "username": "admin",
            "email": "admin@example.com",
            "full_name": "Administrator",
            "hashed_password": hashed_password,
            "is_active": True,
            "is_superuser": True,
            "created_at": now,
            "updated_at": now
        }
        
        # Add admin user to Firestore
        doc_ref = self.db.collection(self.collection).document()
        doc_ref.set(admin_doc)
        
        return doc_ref.id

