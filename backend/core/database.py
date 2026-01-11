"""
Database configuration and session management.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from backend.core.config import settings

# Database URL - use SQLite by default for development
if settings.database_url:
    SQLALCHEMY_DATABASE_URL = settings.database_url
else:
    # Default to SQLite in local storage directory
    db_path = os.path.join(settings.local_storage_dir, "sales_analysis.db")
    SQLALCHEMY_DATABASE_URL = f"sqlite:///{db_path}"

# Create engine
if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL,
        connect_args={"check_same_thread": False}  # Only needed for SQLite
    )
else:
    engine = create_engine(SQLALCHEMY_DATABASE_URL)

# Create SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create Base class
Base = declarative_base()


def get_db() -> Session:
    """
    Dependency to get database session.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    """Create all database tables."""
    # Import models to ensure they are registered with Base
    from backend.models.user import User
    from backend.models.analysis import Analysis
    
    Base.metadata.create_all(bind=engine)
    
    # Run migrations
    run_migrations()


def run_migrations():
    """Run database migrations."""
    import sqlite3
    
    if not SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
        return  # Only run migrations for SQLite
    
    db_path = SQLALCHEMY_DATABASE_URL.replace("sqlite:///", "")
    
    if not os.path.exists(db_path):
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if custom_filename column exists
        cursor.execute("PRAGMA table_info(analyses)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'custom_filename' not in columns:
            print("Adding custom_filename column to analyses table...")
            cursor.execute("ALTER TABLE analyses ADD COLUMN custom_filename VARCHAR(255)")
            conn.commit()
            print("✓ Added custom_filename column")
        
        conn.close()
        
    except Exception as e:
        print(f"Migration error: {e}")


def init_db():
    """Initialize database with default data."""
    from backend.core.security import get_password_hash
    from backend.models.user import User
    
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
        
    except Exception as e:
        print(f"Error initializing database: {e}")
        db.rollback()
    finally:
        db.close()

