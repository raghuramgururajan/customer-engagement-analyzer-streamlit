#!/usr/bin/env python3
"""
Update Admin Password in Firestore

This script updates the admin user's password directly in Firestore.

Usage:
    python scripts/update_admin_password.py
    python scripts/update_admin_password.py --password "YourNewPassword"
"""

import os
import sys
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google.cloud import firestore
from passlib.context import CryptContext
from loguru import logger
import asyncio

# Configure logger
logger.remove()
logger.add(sys.stderr, format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>")

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


async def update_admin_password(new_password: str):
    """
    Update the admin user's password in Firestore.
    
    Args:
        new_password: The new password to set
    """
    # Get project ID
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        logger.error("GOOGLE_CLOUD_PROJECT environment variable not set")
        sys.exit(1)
    
    logger.info(f"Connecting to Firestore project: {project_id}")
    
    try:
        # Initialize Firestore
        db = firestore.Client(project=project_id)
        
        # Find admin user
        logger.info("Looking for admin user...")
        users_ref = db.collection("users")
        query = users_ref.where(filter=firestore.FieldFilter("username", "==", "admin")).limit(1)
        docs = list(query.stream())
        
        if not docs:
            logger.error("❌ Admin user not found in Firestore!")
            logger.info("Create an admin user first or check the username.")
            sys.exit(1)
        
        admin_doc = docs[0]
        admin_data = admin_doc.to_dict()
        
        logger.info(f"✓ Found admin user:")
        logger.info(f"  - ID: {admin_doc.id}")
        logger.info(f"  - Username: {admin_data.get('username')}")
        logger.info(f"  - Email: {admin_data.get('email')}")
        logger.info(f"  - Created: {admin_data.get('created_at')}")
        
        # Hash the new password
        logger.info("Hashing new password...")
        hashed_password = get_password_hash(new_password)
        
        # Update the password
        logger.info("Updating password in Firestore...")
        from datetime import datetime
        import pytz
        
        admin_doc.reference.update({
            "hashed_password": hashed_password,
            "updated_at": datetime.now(pytz.UTC)
        })
        
        logger.success("✅ Admin password updated successfully!")
        logger.info(f"New password: {new_password}")
        logger.info("\nYou can now login with:")
        logger.info(f"  Username: admin")
        logger.info(f"  Password: {new_password}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error updating password: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def verify_password_works(password: str):
    """
    Verify the password was updated correctly by attempting to retrieve and verify.
    
    Args:
        password: The password to verify
    """
    try:
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
        db = firestore.Client(project=project_id)
        
        # Find admin user
        users_ref = db.collection("users")
        query = users_ref.where(filter=firestore.FieldFilter("username", "==", "admin")).limit(1)
        docs = list(query.stream())
        
        if docs:
            admin_data = docs[0].to_dict()
            hashed_password = admin_data.get("hashed_password")
            
            # Verify password
            if pwd_context.verify(password, hashed_password):
                logger.success("✓ Password verification successful!")
                return True
            else:
                logger.error("✗ Password verification failed!")
                return False
        
        return False
        
    except Exception as e:
        logger.warning(f"Could not verify password: {str(e)}")
        return False


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description="Update admin user password in Firestore"
    )
    parser.add_argument(
        "--password",
        type=str,
        default="Intuit@123",
        help="New password for admin user (default: Intuit@123)"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify password after updating"
    )
    
    args = parser.parse_args()
    
    # Display warning
    print("\n" + "="*80)
    print("⚠️  ADMIN PASSWORD UPDATE")
    print("="*80)
    print(f"\nThis will update the admin user password to: {args.password}")
    print("\nIMPORTANT:")
    print("  • This change is immediate and irreversible")
    print("  • Make sure to save the new password securely")
    print("  • All existing admin sessions will remain valid until they expire")
    print("\n" + "="*80 + "\n")
    
    # Confirm
    response = input("Do you want to continue? (yes/no): ").strip().lower()
    if response not in ["yes", "y"]:
        logger.info("Operation cancelled by user")
        sys.exit(0)
    
    try:
        # Update password
        success = asyncio.run(update_admin_password(args.password))
        
        if not success:
            sys.exit(1)
        
        # Verify if requested
        if args.verify:
            logger.info("\nVerifying password...")
            asyncio.run(verify_password_works(args.password))
        
        logger.success("\n✅ Operation completed successfully!")
        
    except KeyboardInterrupt:
        logger.warning("\n\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"\n❌ Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()


