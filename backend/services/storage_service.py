"""
Storage service for Google Cloud Storage with multi-tenant support.
"""

import os
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger

try:
    from google.cloud import storage
    from google.auth import default
    from google.oauth2 import service_account
    import json
    GCS_AVAILABLE = True
except ImportError:
    logger.warning("Google Cloud Storage library not available")
    GCS_AVAILABLE = False

from backend.core.config import settings


class StorageService:
    """Service for managing file storage with multi-tenant support."""
    
    def __init__(self):
        self.client = None
        self.bucket = None
        
        if GCS_AVAILABLE and settings.gcs_bucket_name:
            try:
                # Set up Google Cloud credentials
                if settings.google_application_credentials and os.path.exists(settings.google_application_credentials):
                    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.google_application_credentials
                
                # Set project ID if available
                project_id = settings.google_cloud_project or os.getenv("GOOGLE_CLOUD_PROJECT")
                if project_id:
                    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
                
                # Initialize Storage client
                if project_id:
                    self.client = storage.Client(project=project_id)
                else:
                    self.client = storage.Client()
                    
                self.bucket = self.client.bucket(settings.gcs_bucket_name)
                logger.info(f"Google Cloud Storage client initialized for bucket: {settings.gcs_bucket_name}")
                
            except Exception as e:
                logger.error(f"Failed to initialize Storage client: {str(e)}")
                logger.error(f"Service account key path: {settings.google_application_credentials}")
                logger.error(f"Service account key exists: {os.path.exists(settings.google_application_credentials) if settings.google_application_credentials else False}")
                logger.error(f"GCS bucket name: {settings.gcs_bucket_name}")
                self.client = None
                self.bucket = None
    
    def _get_user_path(self, user_id: int, filename: str) -> str:
        """
        Generate user-specific path for file storage.
        
        Args:
            user_id: User ID
            filename: Original filename
            
        Returns:
            User-specific path in format: user-data/{user_id}/audio/{filename}
        """
        return f"{settings.gcs_user_data_prefix}/{user_id}/audio/{filename}"
    
    def _get_user_analysis_path(self, user_id: int, analysis_id: str, filename: str) -> str:
        """
        Generate user-specific path for analysis results.
        
        Args:
            user_id: User ID
            analysis_id: Analysis ID
            filename: Result filename
            
        Returns:
            User-specific analysis path
        """
        return f"{settings.gcs_user_data_prefix}/{user_id}/analyses/{analysis_id}/{filename}"
    
    async def upload_audio_file(self, user_id: int, file_path: str, original_filename: str) -> Optional[str]:
        """
        Upload an audio file to user-specific GCS location.
        
        Args:
            user_id: User ID for multi-tenant separation
            file_path: Local file path
            original_filename: Original filename
            
        Returns:
            GCS path if successful, None otherwise
        """
        if not self.bucket:
            logger.warning("GCS bucket not available, skipping upload")
            return None
        
        try:
            # Generate user-specific path
            gcs_path = self._get_user_path(user_id, original_filename)
            
            # Upload file
            blob = self.bucket.blob(gcs_path)
            await asyncio.to_thread(blob.upload_from_filename, file_path)
            
            logger.info(f"File uploaded to GCS: {gcs_path}")
            return gcs_path
            
        except Exception as e:
            logger.error(f"Error uploading file to GCS: {str(e)}")
            return None
    
    async def upload_analysis_results(self, user_id: int, analysis_id: str, results_data: str) -> Optional[str]:
        """
        Upload analysis results to user-specific GCS location.
        
        Args:
            user_id: User ID
            analysis_id: Analysis ID
            results_data: JSON string of analysis results
            
        Returns:
            GCS path if successful, None otherwise
        """
        if not self.bucket:
            logger.warning("GCS bucket not available, skipping upload")
            return None
        
        try:
            # Generate user-specific analysis path
            filename = f"analysis_results_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
            gcs_path = self._get_user_analysis_path(user_id, analysis_id, filename)
            
            # Upload results
            blob = self.bucket.blob(gcs_path)
            await asyncio.to_thread(blob.upload_from_string, results_data, content_type='application/json')
            
            logger.info(f"Analysis results uploaded to GCS: {gcs_path}")
            return gcs_path
            
        except Exception as e:
            logger.error(f"Error uploading analysis results to GCS: {str(e)}")
            return None
    
    async def generate_signed_url(self, gcs_path: str, expiry_minutes: Optional[int] = None) -> Optional[str]:
        """
        Generate a signed URL for accessing a file in GCS.
        
        Args:
            gcs_path: GCS path to the file
            expiry_minutes: URL expiry time in minutes
            
        Returns:
            Signed URL if successful, None otherwise
        """
        if not self.bucket:
            logger.warning("GCS bucket not available, cannot generate signed URL")
            return None
        
        try:
            expiry_time = expiry_minutes or settings.gcs_url_expiry_minutes
            expiration = datetime.utcnow() + timedelta(minutes=expiry_time)
            
            blob = self.bucket.blob(gcs_path)
            signed_url = await asyncio.to_thread(
                blob.generate_signed_url,
                expiration=expiration,
                method='GET'
            )
            
            logger.info(f"Generated signed URL for: {gcs_path}")
            return signed_url
            
        except Exception as e:
            logger.error(f"Error generating signed URL: {str(e)}")
            return None
    
    async def generate_upload_signed_url(self, user_id: int, filename: str, content_type: str, expiry_minutes: Optional[int] = None) -> Optional[tuple[str, str]]:
        """
        Generate a signed URL for uploading a file directly to GCS.
        Falls back to local storage if GCS is not available.
        
        Args:
            user_id: User ID for multi-tenant separation
            filename: Original filename
            content_type: MIME type of the file
            expiry_minutes: URL expiry time in minutes
            
        Returns:
            Tuple of (signed_url, gcs_path) if successful, None otherwise
        """
        if not self.bucket:
            logger.error("GCS bucket not available, cannot generate upload signed URL")
            return None
        
        try:
            # Generate user-specific path
            gcs_path = self._get_user_path(user_id, filename)
            
            expiry_time = expiry_minutes or settings.gcs_url_expiry_minutes
            expiration = datetime.utcnow() + timedelta(minutes=expiry_time)
            
            # Use explicit service account credentials for signing
            if settings.google_application_credentials and os.path.exists(settings.google_application_credentials):
                # Load service account credentials
                with open(settings.google_application_credentials, 'r') as f:
                    sa_info = json.load(f)
                
                credentials = service_account.Credentials.from_service_account_info(sa_info)
                
                # Create a new client with explicit credentials for signing
                signing_client = storage.Client(credentials=credentials, project=sa_info.get('project_id'))
                signing_bucket = signing_client.bucket(settings.gcs_bucket_name)
                blob = signing_bucket.blob(gcs_path)
                
                logger.info(f"Using service account for signing: {sa_info.get('client_email')}")
            else:
                # Fallback to default credentials
                blob = self.bucket.blob(gcs_path)
                logger.warning("Using default credentials for signing - may cause 403 errors")
            
            signed_url = await asyncio.to_thread(
                blob.generate_signed_url,
                expiration=expiration,
                method='PUT',
                content_type=content_type
            )
            
            logger.info(f"Generated upload signed URL for: {gcs_path}")
            logger.info(f"URL expires at: {expiration}")
            return signed_url, gcs_path
            
        except Exception as e:
            logger.error(f"Error generating upload signed URL: {str(e)}")
            logger.error(f"Service account path: {settings.google_application_credentials}")
            logger.error(f"Service account exists: {os.path.exists(settings.google_application_credentials) if settings.google_application_credentials else False}")
            return None
    
    async def delete_user_file(self, user_id: int, filename: str) -> bool:
        """
        Delete a user's file from GCS.
        
        Args:
            user_id: User ID
            filename: Filename to delete
            
        Returns:
            True if successful, False otherwise
        """
        if not self.bucket:
            logger.warning("GCS bucket not available, cannot delete file")
            return False
        
        try:
            gcs_path = self._get_user_path(user_id, filename)
            blob = self.bucket.blob(gcs_path)
            await asyncio.to_thread(blob.delete)
            
            logger.info(f"Deleted file from GCS: {gcs_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting file from GCS: {str(e)}")
            return False
    
    async def list_user_files(self, user_id: int) -> list:
        """
        List all files for a specific user.
        
        Args:
            user_id: User ID
            
        Returns:
            List of file paths
        """
        if not self.bucket:
            logger.warning("GCS bucket not available, cannot list files")
            return []
        
        try:
            user_prefix = f"{settings.gcs_user_data_prefix}/{user_id}/"
            blobs = await asyncio.to_thread(self.client.list_blobs, self.bucket, prefix=user_prefix)
            
            file_paths = [blob.name for blob in blobs]
            logger.info(f"Listed {len(file_paths)} files for user {user_id}")
            return file_paths
            
        except Exception as e:
            logger.error(f"Error listing user files: {str(e)}")
            return []
    
    def is_gcs_available(self) -> bool:
        """Check if GCS is available and configured."""
        return self.bucket is not None
    
    def get_local_user_path(self, user_id: int) -> str:
        """
        Get local storage path for user data.
        
        Args:
            user_id: User ID
            
        Returns:
            Local path for user data
        """
        user_path = os.path.join(settings.local_storage_dir, f"user_{user_id}")
        os.makedirs(user_path, exist_ok=True)
        return user_path
    
    # Legacy methods for backward compatibility
    async def upload_to_gcs(self, local_file_path: str, remote_filename: str) -> Optional[str]:
        """Legacy method - use upload_audio_file instead."""
        logger.warning("Using legacy upload_to_gcs method - consider using upload_audio_file with user_id")
        return await self.upload_audio_file(0, local_file_path, remote_filename)
    
    async def delete_from_gcs(self, blob_name: str) -> bool:
        """Legacy method - use delete_user_file instead."""
        logger.warning("Using legacy delete_from_gcs method")
        if not self.bucket:
            return False
        
        try:
            blob = self.bucket.blob(blob_name)
            await asyncio.to_thread(blob.delete)
            return True
        except Exception as e:
            logger.error(f"Error deleting from GCS: {str(e)}")
            return False

