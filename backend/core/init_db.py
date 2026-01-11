"""
Database initialization script.
"""

from sqlalchemy.orm import Session
from backend.core.database import SessionLocal, engine
from backend.core.security import get_password_hash
from backend.models.user import User, Base
from backend.models.analysis import Analysis


def init_database():
    """Initialize the database with tables and default data."""
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    # Create default admin user if it doesn't exist
    db = SessionLocal()
    try:
        # Check if admin user exists
        admin_user = db.query(User).filter(User.username == "admin").first()
        
        if not admin_user:
            # Create admin user
            admin_user = User(
                username="admin",
                email="admin@example.com",
                full_name="Administrator",
                hashed_password=get_password_hash("Intuit@123"),
                is_active=True,
                is_superuser=True
            )
            db.add(admin_user)
            db.commit()
            print("Created default admin user (username: admin, password: Intuit@123)")
        else:
            print("Admin user already exists")
            
    except Exception as e:
        print(f"Error creating admin user: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    init_database()

