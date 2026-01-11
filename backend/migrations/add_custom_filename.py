#!/usr/bin/env python3
"""
Database migration to add custom_filename column to analyses table.
"""

import os
import sys
import sqlite3
from pathlib import Path

# Add the parent directory to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.core.config import settings

def migrate_database():
    """Add custom_filename column to analyses table if it doesn't exist."""
    db_path = os.path.join(settings.local_storage_dir, "sales_analysis.db")
    
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if custom_filename column exists
        cursor.execute("PRAGMA table_info(analyses)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'custom_filename' in columns:
            print("custom_filename column already exists")
            return True
        
        # Add the column
        cursor.execute("ALTER TABLE analyses ADD COLUMN custom_filename VARCHAR(255)")
        conn.commit()
        
        print("Successfully added custom_filename column to analyses table")
        return True
        
    except Exception as e:
        print(f"Error migrating database: {e}")
        return False
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    migrate_database()






