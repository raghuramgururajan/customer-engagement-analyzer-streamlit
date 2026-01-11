#!/usr/bin/env python3
"""
Quick User Statistics Script

Simple script to quickly show most active users from Firestore.

Usage:
    python scripts/quick_user_stats.py
    python scripts/quick_user_stats.py --days 30
"""

import os
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google.cloud import firestore
from loguru import logger
import pytz

# Configure logger
logger.remove()
logger.add(sys.stderr, format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>")


def get_active_users(days: int = 7):
    """Get most active users from Firestore."""
    
    # Initialize Firestore
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        logger.error("GOOGLE_CLOUD_PROJECT environment variable not set")
        sys.exit(1)
    
    db = firestore.Client(project=project_id)
    logger.info(f"Connected to Firestore project: {project_id}")
    
    # Calculate cutoff date
    cutoff_date = datetime.now(pytz.UTC) - timedelta(days=days)
    logger.info(f"Analyzing activity since: {cutoff_date.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Get all users
    users_ref = db.collection("users")
    users = {}
    
    for doc in users_ref.stream():
        user_data = doc.to_dict()
        users[doc.id] = {
            "username": user_data.get("username", "Unknown"),
            "email": user_data.get("email", "Unknown"),
            "created_at": user_data.get("created_at"),
            "last_login": user_data.get("last_login"),
            "total": 0,
            "completed": 0,
            "failed": 0,
            "processing": 0,
            "size_mb": 0.0,
            "last_upload": None,
            "last_upload_filename": None
        }
    
    logger.info(f"Found {len(users)} total users")
    
    # Get analyses and track recent uploads
    analyses_ref = db.collection("analyses")
    query = analyses_ref.where("created_at", ">=", cutoff_date)
    
    # Also get all recent analyses for recent upload tracking
    all_recent_analyses = []
    
    analysis_count = 0
    for doc in query.stream():
        analysis_data = doc.to_dict()
        user_id = analysis_data.get("user_id")
        created_at = analysis_data.get("created_at")
        
        # Track for recent uploads list
        all_recent_analyses.append({
            "user_id": user_id,
            "username": users.get(user_id, {}).get("username", "Unknown") if user_id in users else "Unknown",
            "filename": analysis_data.get("custom_filename") or analysis_data.get("filename", "Unknown"),
            "created_at": created_at,
            "status": analysis_data.get("status", "unknown")
        })
        
        if user_id and user_id in users:
            analysis_count += 1
            users[user_id]["total"] += 1
            
            # Track last upload for this user
            if created_at:
                if users[user_id]["last_upload"] is None or created_at > users[user_id]["last_upload"]:
                    users[user_id]["last_upload"] = created_at
                    users[user_id]["last_upload_filename"] = analysis_data.get("custom_filename") or analysis_data.get("filename", "Unknown")
            
            status = analysis_data.get("status", "unknown")
            if status == "completed":
                users[user_id]["completed"] += 1
            elif status == "failed":
                users[user_id]["failed"] += 1
            elif status == "processing":
                users[user_id]["processing"] += 1
            
            file_size = analysis_data.get("file_size", 0)
            if file_size:
                users[user_id]["size_mb"] += file_size / (1024 * 1024)
    
    logger.info(f"Found {analysis_count} analyses in the past {days} days")
    
    # Sort recent uploads by time
    recent_uploads = sorted(
        [a for a in all_recent_analyses if a["created_at"]],
        key=lambda x: x["created_at"],
        reverse=True
    )[:20]  # Top 20 most recent
    
    # Filter active users
    active_users = {
        uid: data for uid, data in users.items() 
        if data["total"] > 0
    }
    
    # Sort by total analyses
    sorted_users = sorted(
        active_users.items(),
        key=lambda x: x[1]["total"],
        reverse=True
    )
    
    # Get recent logins
    recent_logins = []
    for uid, data in users.items():
        if data.get("last_login"):
            recent_logins.append({
                "user_id": uid,
                "username": data["username"],
                "email": data["email"],
                "last_login": data["last_login"]
            })
    
    # Sort by last login time
    recent_logins = sorted(
        recent_logins,
        key=lambda x: x["last_login"],
        reverse=True
    )[:20]  # Top 20 most recent logins
    
    return sorted_users, len(users), analysis_count, recent_uploads, recent_logins


def print_stats(sorted_users, total_users, total_analyses, days, recent_uploads, recent_logins):
    """Print formatted statistics."""
    
    print("\n" + "="*100)
    print(f"USER ACTIVITY REPORT - Last {days} Days")
    print("="*100)
    
    print(f"\n📊 SUMMARY:")
    print(f"  • Total Users: {total_users}")
    print(f"  • Active Users: {len(sorted_users)}")
    print(f"  • Total Analyses: {total_analyses}")
    print(f"  • Avg Analyses per Active User: {total_analyses / len(sorted_users):.1f}" if sorted_users else "  • No active users")
    
    if not sorted_users:
        print("\n⚠️  No active users found in the specified period.")
        print("="*100 + "\n")
        return
    
    print(f"\n🏆 TOP 10 MOST ACTIVE USERS:")
    print(f"{'#':<4} {'Username':<20} {'Email':<30} {'Total':<8} {'✓':<6} {'✗':<6} {'Size(MB)':<10}")
    print("-"*100)
    
    for i, (uid, data) in enumerate(sorted_users[:10], 1):
        username = data["username"][:19] if len(data["username"]) > 19 else data["username"]
        email = data["email"][:29] if len(data["email"]) > 29 else data["email"]
        
        print(f"{i:<4} {username:<20} {email:<30} {data['total']:<8} {data['completed']:<6} {data['failed']:<6} {data['size_mb']:<10.2f}")
    
    # Recent uploads section
    if recent_uploads:
        print(f"\n📤 RECENT UPLOADS (Last 10):")
        print(f"{'#':<4} {'Username':<20} {'Filename':<35} {'Status':<12} {'Uploaded At':<20}")
        print("-"*100)
        
        for i, upload in enumerate(recent_uploads[:10], 1):
            username = upload["username"][:19] if len(upload["username"]) > 19 else upload["username"]
            filename = upload["filename"][:34] if len(upload["filename"]) > 34 else upload["filename"]
            status = upload["status"]
            
            # Format timestamp
            if upload["created_at"]:
                if hasattr(upload["created_at"], 'strftime'):
                    timestamp = upload["created_at"].strftime('%Y-%m-%d %H:%M:%S')
                else:
                    timestamp = str(upload["created_at"])[:19]
            else:
                timestamp = "Unknown"
            
            # Color code status
            status_display = status[:11] if len(status) > 11 else status
            
            print(f"{i:<4} {username:<20} {filename:<35} {status_display:<12} {timestamp:<20}")
    
    # Recent logins section
    if recent_logins:
        print(f"\n🔐 RECENT LOGINS (Last 10):")
        print(f"{'#':<4} {'Username':<20} {'Email':<35} {'Last Login':<20}")
        print("-"*100)
        
        for i, login in enumerate(recent_logins[:10], 1):
            username = login["username"][:19] if len(login["username"]) > 19 else login["username"]
            email = login["email"][:34] if len(login["email"]) > 34 else login["email"]
            
            # Format timestamp
            if login["last_login"]:
                if hasattr(login["last_login"], 'strftime'):
                    timestamp = login["last_login"].strftime('%Y-%m-%d %H:%M:%S')
                else:
                    timestamp = str(login["last_login"])[:19]
            else:
                timestamp = "Unknown"
            
            print(f"{i:<4} {username:<20} {email:<35} {timestamp:<20}")
    
    # Additional insights
    print(f"\n💡 INSIGHTS:")
    
    # Most successful user (highest completion rate)
    successful = sorted(
        [(uid, data) for uid, data in sorted_users if data["total"] >= 3],
        key=lambda x: x[1]["completed"] / x[1]["total"] if x[1]["total"] > 0 else 0,
        reverse=True
    )
    
    if successful:
        uid, data = successful[0]
        success_rate = (data["completed"] / data["total"] * 100) if data["total"] > 0 else 0
        print(f"  • Highest Success Rate: {data['username']} ({success_rate:.1f}% - {data['completed']}/{data['total']})")
    
    # Largest uploader
    largest = sorted(sorted_users, key=lambda x: x[1]["size_mb"], reverse=True)
    if largest:
        uid, data = largest[0]
        print(f"  • Largest Uploader: {data['username']} ({data['size_mb']:.2f} MB total)")
    
    # Most analyses in a single day (approximate)
    most_active = sorted_users[0]
    print(f"  • Most Active User: {most_active[1]['username']} ({most_active[1]['total']} analyses)")
    
    # Total data processed
    total_size = sum(data["size_mb"] for _, data in sorted_users)
    print(f"  • Total Audio Processed: {total_size:.2f} MB")
    
    # Most recent upload
    if recent_uploads:
        latest = recent_uploads[0]
        if latest["created_at"]:
            if hasattr(latest["created_at"], 'strftime'):
                time_str = latest["created_at"].strftime('%Y-%m-%d %H:%M:%S')
            else:
                time_str = str(latest["created_at"])[:19]
            print(f"  • Most Recent Upload: {latest['username']} uploaded '{latest['filename'][:30]}...' at {time_str}")
    
    # Most recent login
    if recent_logins:
        latest_login = recent_logins[0]
        if latest_login["last_login"]:
            if hasattr(latest_login["last_login"], 'strftime'):
                time_str = latest_login["last_login"].strftime('%Y-%m-%d %H:%M:%S')
            else:
                time_str = str(latest_login["last_login"])[:19]
            print(f"  • Most Recent Login: {latest_login['username']} logged in at {time_str}")
    
    print("\n" + "="*100 + "\n")


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description="Quick user activity statistics from Firestore"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of days to look back (default: 7)"
    )
    
    args = parser.parse_args()
    
    try:
        sorted_users, total_users, total_analyses, recent_uploads, recent_logins = get_active_users(days=args.days)
        print_stats(sorted_users, total_users, total_analyses, args.days, recent_uploads, recent_logins)
        
        logger.success("Analysis complete!")
        
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

