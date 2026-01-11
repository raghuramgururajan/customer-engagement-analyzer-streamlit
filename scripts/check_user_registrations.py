#!/usr/bin/env python3
"""
Check new user registrations for last week and this week.
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pytz

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google.cloud import firestore
from loguru import logger

# Configure logger
logger.remove()
logger.add(sys.stderr, format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>")

def check_user_registrations():
    """Check user registrations for last week and this week."""
    
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        logger.error("GOOGLE_CLOUD_PROJECT environment variable not set")
        sys.exit(1)
    
    try:
        db = firestore.Client(project=project_id)
        logger.info(f"Connected to Firestore project: {project_id}")
        
        # Get current time in UTC
        now = datetime.now(pytz.UTC)
        
        # Define time ranges
        this_week_start = now - timedelta(days=7)  # Last 7 days
        last_week_start = now - timedelta(days=14)  # 7-14 days ago
        last_week_end = now - timedelta(days=7)
        
        logger.info(f"Current time: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        logger.info(f"This week: {this_week_start.strftime('%Y-%m-%d')} to {now.strftime('%Y-%m-%d')}")
        logger.info(f"Last week: {last_week_start.strftime('%Y-%m-%d')} to {last_week_end.strftime('%Y-%m-%d')}")
        
        # Get all users
        users_ref = db.collection("users")
        all_users = list(users_ref.stream())
        
        logger.info(f"\nTotal users in database: {len(all_users)}")
        
        # Filter users by registration date
        this_week_users = []
        last_week_users = []
        older_users = []
        
        for user_doc in all_users:
            user_data = user_doc.to_dict()
            created_at = user_data.get("created_at")
            
            if not created_at:
                older_users.append({
                    "id": user_doc.id,
                    "username": user_data.get("username", "Unknown"),
                    "email": user_data.get("email", "Unknown"),
                    "created_at": None
                })
                continue
            
            # Convert to timezone-aware datetime if needed
            if isinstance(created_at, datetime):
                if created_at.tzinfo is None:
                    created_at = pytz.UTC.localize(created_at)
            else:
                # Try to parse string
                try:
                    created_at = datetime.fromisoformat(str(created_at).replace('Z', '+00:00'))
                except:
                    older_users.append({
                        "id": user_doc.id,
                        "username": user_data.get("username", "Unknown"),
                        "email": user_data.get("email", "Unknown"),
                        "created_at": created_at
                    })
                    continue
            
            user_info = {
                "id": user_doc.id,
                "username": user_data.get("username", "Unknown"),
                "email": user_data.get("email", "Unknown"),
                "created_at": created_at
            }
            
            if created_at >= this_week_start:
                this_week_users.append(user_info)
            elif created_at >= last_week_start and created_at < last_week_end:
                last_week_users.append(user_info)
            else:
                older_users.append(user_info)
        
        # Print results
        print("\n" + "="*80)
        print("USER REGISTRATION REPORT")
        print("="*80)
        
        print(f"\n📊 SUMMARY:")
        print(f"  Total Users: {len(all_users)}")
        print(f"  This Week (Last 7 days): {len(this_week_users)}")
        print(f"  Last Week (7-14 days ago): {len(last_week_users)}")
        print(f"  Older than 2 weeks: {len(older_users)}")
        
        if this_week_users:
            print(f"\n✅ NEW USERS THIS WEEK ({len(this_week_users)}):")
            print(f"{'Username':<20} {'Email':<35} {'Registered At':<20}")
            print("-"*80)
            for user in sorted(this_week_users, key=lambda x: x["created_at"], reverse=True):
                username = user["username"][:19] if len(user["username"]) > 19 else user["username"]
                email = user["email"][:34] if len(user["email"]) > 34 else user["email"]
                created_str = user["created_at"].strftime('%Y-%m-%d %H:%M') if user["created_at"] else "Unknown"
                print(f"{username:<20} {email:<35} {created_str:<20}")
        else:
            print(f"\n⚠️  No new users registered this week")
        
        if last_week_users:
            print(f"\n📅 USERS FROM LAST WEEK ({len(last_week_users)}):")
            print(f"{'Username':<20} {'Email':<35} {'Registered At':<20}")
            print("-"*80)
            for user in sorted(last_week_users, key=lambda x: x["created_at"], reverse=True):
                username = user["username"][:19] if len(user["username"]) > 19 else user["username"]
                email = user["email"][:34] if len(user["email"]) > 34 else user["email"]
                created_str = user["created_at"].strftime('%Y-%m-%d %H:%M') if user["created_at"] else "Unknown"
                print(f"{username:<20} {email:<35} {created_str:<20}")
        else:
            print(f"\n⚠️  No users registered last week")
        
        # Show most recent registrations overall
        if all_users:
            print(f"\n🕐 MOST RECENT REGISTRATIONS (Top 10):")
            print(f"{'Username':<20} {'Email':<35} {'Registered At':<20}")
            print("-"*80)
            
            users_with_dates = []
            for user_doc in all_users:
                user_data = user_doc.to_dict()
                created_at = user_data.get("created_at")
                if created_at:
                    if isinstance(created_at, datetime):
                        if created_at.tzinfo is None:
                            created_at = pytz.UTC.localize(created_at)
                    else:
                        try:
                            created_at = datetime.fromisoformat(str(created_at).replace('Z', '+00:00'))
                        except:
                            continue
                    
                    users_with_dates.append({
                        "username": user_data.get("username", "Unknown"),
                        "email": user_data.get("email", "Unknown"),
                        "created_at": created_at
                    })
            
            for user in sorted(users_with_dates, key=lambda x: x["created_at"], reverse=True)[:10]:
                username = user["username"][:19] if len(user["username"]) > 19 else user["username"]
                email = user["email"][:34] if len(user["email"]) > 34 else user["email"]
                created_str = user["created_at"].strftime('%Y-%m-%d %H:%M') if user["created_at"] else "Unknown"
                print(f"{username:<20} {email:<35} {created_str:<20}")
        
        print("\n" + "="*80 + "\n")
        
        logger.success("Query completed successfully!")
        
    except Exception as e:
        logger.error(f"Error querying users: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    check_user_registrations()


