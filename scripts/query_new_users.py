#!/usr/bin/env python3
"""
Query Firestore to find new users registered in the past N days.
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add parent directory to path to import backend modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from google.cloud import firestore
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_firestore_client():
    """Initialize Firestore client."""
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    
    if not project_id:
        raise ValueError("GOOGLE_CLOUD_PROJECT environment variable not set")
    
    if credentials_path and os.path.exists(credentials_path):
        print(f"✓ Using credentials from: {credentials_path}")
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
    
    return firestore.Client(project=project_id)


def query_new_users(days=1):
    """
    Query Firestore for users registered in the past N days.
    
    Args:
        days: Number of days to look back (default: 1)
    
    Returns:
        List of user documents
    """
    try:
        db = get_firestore_client()
        
        # Calculate the cutoff datetime
        cutoff_time = datetime.utcnow() - timedelta(days=days)
        
        print(f"\n🔍 Searching for users registered after: {cutoff_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print("=" * 80)
        
        # Query users collection
        users_ref = db.collection("users")
        query = users_ref.where(
            filter=firestore.FieldFilter("created_at", ">=", cutoff_time)
        ).order_by("created_at", direction=firestore.Query.DESCENDING)
        
        # Execute query
        users = list(query.stream())
        
        if not users:
            print(f"\n❌ No new users found in the past {days} day(s)")
            return []
        
        print(f"\n✅ Found {len(users)} new user(s) in the past {days} day(s)\n")
        
        # Display results
        results = []
        for idx, user_doc in enumerate(users, 1):
            user_data = user_doc.to_dict()
            results.append({
                "doc_id": user_doc.id,
                **user_data
            })
            
            print(f"{'─' * 80}")
            print(f"User #{idx}")
            print(f"{'─' * 80}")
            print(f"📧 Email:        {user_data.get('email', 'N/A')}")
            print(f"👤 Username:     {user_data.get('username', 'N/A')}")
            print(f"📝 Full Name:    {user_data.get('full_name', 'N/A')}")
            print(f"🆔 User ID:      {user_data.get('user_id', 'N/A')}")
            print(f"📅 Created At:   {user_data.get('created_at', 'N/A')}")
            print(f"✅ Active:       {user_data.get('is_active', 'N/A')}")
            print(f"🔑 Document ID:  {user_doc.id}")
            
            # Calculate time ago
            if user_data.get('created_at'):
                created_at = user_data['created_at']
                # Make datetime timezone-aware if it isn't
                from datetime import timezone
                now = datetime.now(timezone.utc)
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                
                time_diff = now - created_at
                hours_ago = time_diff.total_seconds() / 3600
                
                if hours_ago < 1:
                    time_ago = f"{int(time_diff.total_seconds() / 60)} minutes ago"
                elif hours_ago < 24:
                    time_ago = f"{int(hours_ago)} hours ago"
                else:
                    time_ago = f"{int(hours_ago / 24)} days ago"
                
                print(f"⏰ Time Ago:     {time_ago}")
            
            print()
        
        return results
        
    except Exception as e:
        print(f"\n❌ Error querying Firestore: {str(e)}")
        import traceback
        traceback.print_exc()
        return []


def get_user_stats():
    """Get overall user statistics."""
    try:
        db = get_firestore_client()
        users_ref = db.collection("users")
        
        # Get all users
        all_users = list(users_ref.stream())
        total_users = len(all_users)
        
        # Count active users
        active_users = sum(1 for user in all_users if user.to_dict().get('is_active', False))
        
        print("\n" + "=" * 80)
        print("📊 USER STATISTICS")
        print("=" * 80)
        print(f"👥 Total Users:     {total_users}")
        print(f"✅ Active Users:    {active_users}")
        print(f"❌ Inactive Users:  {total_users - active_users}")
        print("=" * 80 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error getting user stats: {str(e)}")


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Query Firestore for new users",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Find users registered in the past 1 day (default)
  python query_new_users.py
  
  # Find users registered in the past 7 days
  python query_new_users.py --days 7
  
  # Show overall statistics
  python query_new_users.py --stats
  
  # Export to JSON
  python query_new_users.py --export users.json
        """
    )
    
    parser.add_argument(
        "--days",
        type=int,
        default=1,
        help="Number of days to look back (default: 1)"
    )
    
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show overall user statistics"
    )
    
    parser.add_argument(
        "--export",
        type=str,
        help="Export results to JSON file"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 80)
    print("🔥 FIRESTORE USER QUERY TOOL")
    print("=" * 80)
    
    # Show stats if requested
    if args.stats:
        get_user_stats()
    
    # Query new users
    results = query_new_users(days=args.days)
    
    # Export if requested
    if args.export and results:
        import json
        
        # Convert datetime objects to strings for JSON serialization
        export_data = []
        for user in results:
            user_copy = user.copy()
            if 'created_at' in user_copy and isinstance(user_copy['created_at'], datetime):
                user_copy['created_at'] = user_copy['created_at'].isoformat()
            if 'updated_at' in user_copy and isinstance(user_copy['updated_at'], datetime):
                user_copy['updated_at'] = user_copy['updated_at'].isoformat()
            # Remove hashed password from export
            user_copy.pop('hashed_password', None)
            export_data.append(user_copy)
        
        with open(args.export, 'w') as f:
            json.dump(export_data, f, indent=2, default=str)
        
        print(f"✅ Exported {len(results)} user(s) to: {args.export}\n")
    
    print("=" * 80)
    print("✅ Query completed successfully!")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
