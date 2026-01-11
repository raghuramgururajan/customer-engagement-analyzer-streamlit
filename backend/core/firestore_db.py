"""
Firestore database configuration and initialization.
"""

import os
from google.cloud import firestore
from google.auth import default
from backend.core.config import settings
from backend.core.security import get_password_hash
from backend.models.firestore_user import FirestoreUser


class FirestoreDB:
    """Firestore database manager."""
    
    def __init__(self):
        self._client = None
        self._project_id = None
    
    @property
    def client(self) -> firestore.Client:
        """Get Firestore client."""
        if self._client is None:
            self._initialize_client()
        return self._client
    
    def _initialize_client(self):
        """Initialize Firestore client."""
        try:
            # Try to get default credentials and project
            credentials, project_id = default()
            self._project_id = project_id
            
            # Initialize Firestore client
            self._client = firestore.Client(project=project_id, credentials=credentials)
            
        except Exception as e:
            # Fallback to environment variables
            project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCP_PROJECT")
            if not project_id:
                raise ValueError(
                    "Google Cloud Project ID not found. Set GOOGLE_CLOUD_PROJECT environment variable "
                    "or ensure you're running in a Google Cloud environment with default credentials."
                ) from e
            
            self._project_id = project_id
            self._client = firestore.Client(project=project_id)
    
    async def initialize_database(self):
        """Initialize database with default data."""
        try:
            user_ops = FirestoreUser(self.client)
            
            # Check if admin user exists
            admin_user = await user_ops.get_user_by_username("admin")
            
            if not admin_user:
                # Create admin user
                hashed_password = get_password_hash("Intuit@123")
                admin_id = await user_ops.create_admin_user(hashed_password)
                print(f"Created default admin user with ID: {admin_id} (username: admin, password: Intuit@123)")
            else:
                print("Admin user already exists")
                
        except Exception as e:
            print(f"Error initializing database: {e}")
    
    def get_collection(self, collection_name: str):
        """Get a Firestore collection reference."""
        return self.client.collection(collection_name)


# Global Firestore instance
firestore_db = FirestoreDB()


def get_firestore_client() -> firestore.Client:
    """Get Firestore client instance."""
    return firestore_db.client


async def init_firestore():
    """Initialize Firestore database."""
    await firestore_db.initialize_database()

