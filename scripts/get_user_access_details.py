#!/usr/bin/env python3
"""
List all users with their access details and activity information.
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pytz
from collections import defaultdict

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google.cloud import firestore
from loguru import logger

# Configure logger
logger.remove()
logger.add(sys.stderr, format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>")

def get_user_access_details():
    """Get all users with their access details and activity."""
    
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        logger.error("GOOGLE_CLOUD_PROJECT environment variable not set")
        sys.exit(1)
    
    try:
        db = firestore.Client(project=project_id)
        logger.info(f"Connected to Firestore project: {project_id}")
        
        # Get all users
        users_ref = db.collection("users")
        all_users = list(users_ref.stream())
        
        logger.info(f"Found {len(all_users)} total users")
        
        # Get all analyses to calculate activity
        analyses_ref = db.collection("analyses")
        all_analyses = list(analyses_ref.stream())
        
        logger.info(f"Found {len(all_analyses)} total analyses")
        
        # Group analyses by user
        user_analyses = defaultdict(list)
        for analysis_doc in all_analyses:
            analysis_data = analysis_doc.to_dict()
            user_id = analysis_data.get("user_id")
            if user_id:
                user_analyses[user_id].append({
                    "analysis_id": analysis_doc.id,
                    "filename": analysis_data.get("custom_filename") or analysis_data.get("filename", "Unknown"),
                    "status": analysis_data.get("status", "unknown"),
                    "created_at": analysis_data.get("created_at"),
                    "completed_at": analysis_data.get("completed_at")
                })
        
        # Process users
        users_with_activity = []
        
        for user_doc in all_users:
            user_data = user_doc.to_dict()
            user_id = user_doc.id
            
            # Get user info
            username = user_data.get("username", "Unknown")
            email = user_data.get("email", "Unknown")
            created_at = user_data.get("created_at")
            last_login = user_data.get("last_login")
            is_active = user_data.get("is_active", True)
            
            # Get user's analyses
            analyses = user_analyses.get(user_id, [])
            
            # Calculate statistics
            total_analyses = len(analyses)
            completed = sum(1 for a in analyses if a["status"] == "completed")
            failed = sum(1 for a in analyses if a["status"] == "failed")
            processing = sum(1 for a in analyses if a["status"] == "processing")
            
            # Find most recent activity
            most_recent_analysis = None
            if analyses:
                analyses_with_date = [a for a in analyses if a.get("created_at")]
                if analyses_with_date:
                    most_recent_analysis = max(analyses_with_date, key=lambda x: x.get("created_at") or datetime.min)
            
            # Format dates
            created_str = "Unknown"
            if created_at:
                if isinstance(created_at, datetime):
                    if created_at.tzinfo is None:
                        created_at = pytz.UTC.localize(created_at)
                    created_str = created_at.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    created_str = str(created_at)[:19]
            
            last_login_str = "Never"
            if last_login:
                if isinstance(last_login, datetime):
                    if last_login.tzinfo is None:
                        last_login = pytz.UTC.localize(last_login)
                    last_login_str = last_login.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    last_login_str = str(last_login)[:19]
            
            last_activity_str = "Never"
            if most_recent_analysis and most_recent_analysis.get("created_at"):
                last_act = most_recent_analysis["created_at"]
                if isinstance(last_act, datetime):
                    if last_act.tzinfo is None:
                        last_act = pytz.UTC.localize(last_act)
                    last_activity_str = last_act.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    last_activity_str = str(last_act)[:19]
            
            users_with_activity.append({
                "user_id": user_id,
                "username": username,
                "email": email,
                "created_at": created_str,
                "last_login": last_login_str,
                "last_activity": last_activity_str,
                "is_active": is_active,
                "total_analyses": total_analyses,
                "completed": completed,
                "failed": failed,
                "processing": processing,
                "most_recent_analysis": most_recent_analysis
            })
        
        # Sort by activity (total analyses, then last login, then last activity)
        users_with_activity.sort(
            key=lambda x: (
                x["total_analyses"],
                x["last_login"] != "Never",
                x["last_activity"] != "Never",
                x["last_login"] if x["last_login"] != "Never" else "",
                x["last_activity"] if x["last_activity"] != "Never" else ""
            ),
            reverse=True
        )
        
        # Print results
        print("\n" + "="*120)
        print("MOST ACTIVE USERS - COMPLETE ACCESS DETAILS")
        print("="*120)
        
        print(f"\n📊 SUMMARY:")
        print(f"  Total Users: {len(all_users)}")
        print(f"  Users with Activity: {sum(1 for u in users_with_activity if u['total_analyses'] > 0)}")
        print(f"  Users with Logins: {sum(1 for u in users_with_activity if u['last_login'] != 'Never')}")
        print(f"  Total Analyses: {len(all_analyses)}")
        
        # Most active users
        active_users = [u for u in users_with_activity if u["total_analyses"] > 0]
        
        if active_users:
            print(f"\n🏆 MOST ACTIVE USERS (by analyses count):")
            print(f"{'#':<4} {'Username':<20} {'Email':<30} {'Analyses':<10} {'Last Login':<20} {'Last Activity':<20}")
            print("-"*120)
            
            for i, user in enumerate(active_users[:20], 1):
                username = user["username"][:19] if len(user["username"]) > 19 else user["username"]
                email = user["email"][:29] if len(user["email"]) > 29 else user["email"]
                print(f"{i:<4} {username:<20} {email:<30} {user['total_analyses']:<10} {user['last_login']:<20} {user['last_activity']:<20}")
        else:
            print(f"\n⚠️  No users with analysis activity found")
        
        # Users with recent logins
        users_with_logins = [u for u in users_with_activity if u["last_login"] != "Never"]
        users_with_logins.sort(key=lambda x: x["last_login"], reverse=True)
        
        if users_with_logins:
            print(f"\n🔐 USERS WITH LOGIN ACTIVITY ({len(users_with_logins)}):")
            print(f"{'#':<4} {'Username':<20} {'Email':<30} {'Last Login':<20} {'Analyses':<10} {'Status':<10}")
            print("-"*120)
            
            for i, user in enumerate(users_with_logins[:20], 1):
                username = user["username"][:19] if len(user["username"]) > 19 else user["username"]
                email = user["email"][:29] if len(user["email"]) > 29 else user["email"]
                status = "Active" if user["is_active"] else "Inactive"
                print(f"{i:<4} {username:<20} {email:<30} {user['last_login']:<20} {user['total_analyses']:<10} {status:<10}")
        
        # Detailed view for top users
        if active_users:
            print(f"\n📋 DETAILED ACTIVITY FOR TOP 5 USERS:")
            print("="*120)
            
            for i, user in enumerate(active_users[:5], 1):
                print(f"\n{i}. {user['username']} ({user['email']})")
                print(f"   User ID: {user['user_id']}")
                print(f"   Account Created: {user['created_at']}")
                print(f"   Last Login: {user['last_login']}")
                print(f"   Last Activity: {user['last_activity']}")
                print(f"   Account Status: {'Active' if user['is_active'] else 'Inactive'}")
                print(f"   Total Analyses: {user['total_analyses']}")
                print(f"   - Completed: {user['completed']}")
                print(f"   - Failed: {user['failed']}")
                print(f"   - Processing: {user['processing']}")
                
                if user['most_recent_analysis']:
                    recent = user['most_recent_analysis']
                    print(f"   Most Recent Analysis:")
                    print(f"   - Filename: {recent.get('filename', 'Unknown')}")
                    print(f"   - Status: {recent.get('status', 'unknown')}")
                    if recent.get('created_at'):
                        created = recent['created_at']
                        if isinstance(created, datetime):
                            if created.tzinfo is None:
                                created = pytz.UTC.localize(created)
                            print(f"   - Created: {created.strftime('%Y-%m-%d %H:%M:%S')}")
                        else:
                            print(f"   - Created: {str(created)[:19]}")
        
        # All users summary
        print(f"\n👥 ALL USERS SUMMARY:")
        print(f"{'Username':<20} {'Email':<30} {'Created':<20} {'Last Login':<20} {'Analyses':<10}")
        print("-"*120)
        
        for user in users_with_activity[:30]:  # Show top 30
            username = user["username"][:19] if len(user["username"]) > 19 else user["username"]
            email = user["email"][:29] if len(user["email"]) > 29 else user["email"]
            print(f"{username:<20} {email:<30} {user['created_at']:<20} {user['last_login']:<20} {user['total_analyses']:<10}")
        
        print("\n" + "="*120 + "\n")
        
        logger.success("Analysis complete!")
        
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    get_user_access_details()


