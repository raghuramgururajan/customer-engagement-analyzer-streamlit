#!/usr/bin/env python3
"""
User Activity Analysis Script

This script analyzes user activity from:
1. Firestore - Analysis records, user data
2. GCP Cloud Logging - API requests, login events

Usage:
    python scripts/analyze_user_activity.py --days 7 --top 10 --export user_activity_report.json
"""

import os
import sys
import json
import argparse
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from typing import Dict, List, Any, Optional
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google.cloud import firestore
from google.cloud import logging as cloud_logging
from loguru import logger
import pytz

# Configure logger
logger.remove()
logger.add(sys.stderr, format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>")


class UserActivityAnalyzer:
    """Analyze user activity from Firestore and GCP logs."""
    
    def __init__(self, project_id: str):
        """
        Initialize the analyzer.
        
        Args:
            project_id: GCP project ID
        """
        self.project_id = project_id
        self.db = firestore.Client(project=project_id)
        self.logging_client = cloud_logging.Client(project=project_id)
        
        logger.info(f"Initialized analyzer for project: {project_id}")
    
    def analyze_firestore_activity(self, days: int = 7) -> Dict[str, Any]:
        """
        Analyze user activity from Firestore.
        
        Args:
            days: Number of days to look back
        
        Returns:
            Dictionary with user activity metrics
        """
        logger.info(f"Analyzing Firestore activity for past {days} days...")
        
        # Calculate cutoff date (timezone-aware)
        cutoff_date = datetime.now(pytz.UTC) - timedelta(days=days)
        
        # Get all users
        users_ref = self.db.collection("users")
        users = {}
        
        for doc in users_ref.stream():
            user_data = doc.to_dict()
            users[doc.id] = {
                "user_id": doc.id,
                "username": user_data.get("username", "Unknown"),
                "email": user_data.get("email", "Unknown"),
                "created_at": user_data.get("created_at"),
                "analyses_count": 0,
                "completed_analyses": 0,
                "failed_analyses": 0,
                "processing_analyses": 0,
                "total_audio_size_mb": 0,
                "recent_activity": []
            }
        
        logger.info(f"Found {len(users)} total users")
        
        # Get analyses
        analyses_ref = self.db.collection("analyses")
        
        # Query analyses created after cutoff date
        query = analyses_ref.where("created_at", ">=", cutoff_date)
        
        analysis_count = 0
        for doc in query.stream():
            analysis_data = doc.to_dict()
            user_id = analysis_data.get("user_id")
            
            if user_id and user_id in users:
                analysis_count += 1
                users[user_id]["analyses_count"] += 1
                
                # Count by status
                status = analysis_data.get("status", "unknown")
                if status == "completed":
                    users[user_id]["completed_analyses"] += 1
                elif status == "failed":
                    users[user_id]["failed_analyses"] += 1
                elif status == "processing":
                    users[user_id]["processing_analyses"] += 1
                
                # Calculate file size
                file_size = analysis_data.get("file_size", 0)
                if file_size:
                    users[user_id]["total_audio_size_mb"] += file_size / (1024 * 1024)
                
                # Track recent activity
                users[user_id]["recent_activity"].append({
                    "analysis_id": doc.id,
                    "filename": analysis_data.get("custom_filename") or analysis_data.get("filename", "Unknown"),
                    "status": status,
                    "created_at": analysis_data.get("created_at"),
                    "completed_at": analysis_data.get("completed_at")
                })
        
        logger.info(f"Found {analysis_count} analyses in the past {days} days")
        
        # Filter out users with no activity
        active_users = {
            uid: data for uid, data in users.items() 
            if data["analyses_count"] > 0
        }
        
        logger.info(f"Found {len(active_users)} active users")
        
        return {
            "total_users": len(users),
            "active_users": len(active_users),
            "total_analyses": analysis_count,
            "users": active_users
        }
    
    def analyze_gcp_logs(self, days: int = 7) -> Dict[str, Any]:
        """
        Analyze user activity from GCP Cloud Logging.
        
        Args:
            days: Number of days to look back
        
        Returns:
            Dictionary with log-based activity metrics
        """
        logger.info(f"Analyzing GCP logs for past {days} days...")
        
        # Calculate time range
        end_time = datetime.now(pytz.UTC)
        start_time = end_time - timedelta(days=days)
        
        # Format timestamps for Cloud Logging
        start_timestamp = start_time.isoformat()
        end_timestamp = end_time.isoformat()
        
        # Activity counters
        user_requests = defaultdict(lambda: {
            "total_requests": 0,
            "login_attempts": 0,
            "successful_logins": 0,
            "failed_logins": 0,
            "upload_requests": 0,
            "analysis_requests": 0,
            "download_requests": 0,
            "api_endpoints": Counter(),
            "user_agents": Counter(),
            "ip_addresses": set()
        })
        
        try:
            # Query Cloud Run logs
            filter_str = f'''
                resource.type="cloud_run_revision"
                resource.labels.service_name="customer-engagement-analyzer"
                timestamp>="{start_timestamp}"
                timestamp<="{end_timestamp}"
                (
                    jsonPayload.message=~".*user.*" OR
                    httpRequest.requestUrl=~".*api.*" OR
                    textPayload=~".*user.*"
                )
            '''
            
            logger.info("Querying Cloud Logging...")
            
            entries = self.logging_client.list_entries(
                filter_=filter_str,
                order_by=cloud_logging.DESCENDING,
                page_size=1000  # Adjust based on your needs
            )
            
            log_count = 0
            for entry in entries:
                log_count += 1
                
                # Extract user info from different log formats
                user_id = None
                username = None
                
                # Check HTTP request
                if hasattr(entry, 'http_request') and entry.http_request:
                    http_req = entry.http_request
                    
                    # Extract from request URL or headers
                    if hasattr(http_req, 'request_url'):
                        url = http_req.request_url
                        
                        # Count API endpoint usage
                        if '/api/' in url:
                            endpoint = url.split('/api/')[-1].split('?')[0]
                            
                            # Try to extract user from payload
                            if hasattr(entry, 'payload'):
                                payload = entry.payload
                                if isinstance(payload, dict):
                                    user_id = payload.get('user_id') or payload.get('userId')
                                    username = payload.get('username') or payload.get('user')
                            
                            # Use username or IP as identifier
                            identifier = username or user_id or http_req.remote_ip or "anonymous"
                            
                            user_requests[identifier]["total_requests"] += 1
                            user_requests[identifier]["api_endpoints"][endpoint] += 1
                            
                            # Track IP addresses
                            if hasattr(http_req, 'remote_ip') and http_req.remote_ip:
                                user_requests[identifier]["ip_addresses"].add(http_req.remote_ip)
                            
                            # Track user agent
                            if hasattr(http_req, 'user_agent') and http_req.user_agent:
                                user_requests[identifier]["user_agents"][http_req.user_agent] += 1
                            
                            # Categorize requests
                            if 'login' in endpoint:
                                user_requests[identifier]["login_attempts"] += 1
                                if hasattr(http_req, 'status') and http_req.status == 200:
                                    user_requests[identifier]["successful_logins"] += 1
                                else:
                                    user_requests[identifier]["failed_logins"] += 1
                            elif 'upload' in endpoint or 'confirm-upload' in endpoint:
                                user_requests[identifier]["upload_requests"] += 1
                            elif 'analyze' in endpoint or 'analyses' in endpoint:
                                user_requests[identifier]["analysis_requests"] += 1
                            elif 'download' in endpoint:
                                user_requests[identifier]["download_requests"] += 1
                
                # Check JSON payload
                elif hasattr(entry, 'payload') and isinstance(entry.payload, dict):
                    payload = entry.payload
                    user_id = payload.get('user_id') or payload.get('userId')
                    username = payload.get('username') or payload.get('user')
                    
                    if username or user_id:
                        identifier = username or user_id
                        user_requests[identifier]["total_requests"] += 1
            
            logger.info(f"Processed {log_count} log entries")
            logger.info(f"Found activity for {len(user_requests)} identifiers")
            
        except Exception as e:
            logger.error(f"Error querying Cloud Logging: {str(e)}")
            logger.warning("Continuing with Firestore data only...")
        
        # Convert sets to lists for JSON serialization
        for user_data in user_requests.values():
            user_data["ip_addresses"] = list(user_data["ip_addresses"])
            user_data["api_endpoints"] = dict(user_data["api_endpoints"])
            user_data["user_agents"] = dict(user_data["user_agents"])
        
        return {
            "total_identifiers": len(user_requests),
            "users": dict(user_requests)
        }
    
    def generate_report(
        self, 
        firestore_data: Dict[str, Any], 
        logs_data: Dict[str, Any],
        top_n: int = 10
    ) -> Dict[str, Any]:
        """
        Generate comprehensive activity report.
        
        Args:
            firestore_data: Data from Firestore analysis
            logs_data: Data from GCP logs analysis
            top_n: Number of top users to include
        
        Returns:
            Comprehensive report dictionary
        """
        logger.info("Generating comprehensive report...")
        
        # Sort users by activity
        firestore_users = firestore_data.get("users", {})
        
        # Sort by analyses count
        top_by_analyses = sorted(
            firestore_users.items(),
            key=lambda x: x[1]["analyses_count"],
            reverse=True
        )[:top_n]
        
        # Sort by completed analyses
        top_by_completed = sorted(
            firestore_users.items(),
            key=lambda x: x[1]["completed_analyses"],
            reverse=True
        )[:top_n]
        
        # Sort by total audio size
        top_by_size = sorted(
            firestore_users.items(),
            key=lambda x: x[1]["total_audio_size_mb"],
            reverse=True
        )[:top_n]
        
        # Combine with log data
        logs_users = logs_data.get("users", {})
        
        # Sort by API requests
        top_by_requests = sorted(
            logs_users.items(),
            key=lambda x: x[1]["total_requests"],
            reverse=True
        )[:top_n]
        
        report = {
            "report_metadata": {
                "generated_at": datetime.now(pytz.UTC).isoformat(),
                "analysis_period_days": args.days if 'args' in globals() else 7,
                "project_id": self.project_id
            },
            "summary": {
                "total_users": firestore_data.get("total_users", 0),
                "active_users": firestore_data.get("active_users", 0),
                "total_analyses": firestore_data.get("total_analyses", 0),
                "total_log_identifiers": logs_data.get("total_identifiers", 0)
            },
            "top_users": {
                "by_analyses_count": [
                    {
                        "user_id": uid,
                        "username": data["username"],
                        "email": data["email"],
                        "analyses_count": data["analyses_count"],
                        "completed": data["completed_analyses"],
                        "failed": data["failed_analyses"]
                    }
                    for uid, data in top_by_analyses
                ],
                "by_completed_analyses": [
                    {
                        "user_id": uid,
                        "username": data["username"],
                        "email": data["email"],
                        "completed_analyses": data["completed_analyses"],
                        "total_analyses": data["analyses_count"]
                    }
                    for uid, data in top_by_completed
                ],
                "by_audio_size": [
                    {
                        "user_id": uid,
                        "username": data["username"],
                        "email": data["email"],
                        "total_audio_size_mb": round(data["total_audio_size_mb"], 2),
                        "analyses_count": data["analyses_count"]
                    }
                    for uid, data in top_by_size
                ],
                "by_api_requests": [
                    {
                        "identifier": identifier,
                        "total_requests": data["total_requests"],
                        "login_attempts": data["login_attempts"],
                        "successful_logins": data["successful_logins"],
                        "upload_requests": data["upload_requests"],
                        "analysis_requests": data["analysis_requests"],
                        "top_endpoints": dict(data["api_endpoints"].most_common(5)) if hasattr(data["api_endpoints"], 'most_common') else data["api_endpoints"]
                    }
                    for identifier, data in top_by_requests
                ]
            },
            "detailed_users": {
                uid: {
                    **data,
                    "recent_activity": data["recent_activity"][:5],  # Limit to 5 most recent
                    "created_at": data["created_at"].isoformat() if data.get("created_at") else None
                }
                for uid, data in firestore_users.items()
            }
        }
        
        return report


def print_report_summary(report: Dict[str, Any]):
    """Print a formatted summary of the report."""
    
    print("\n" + "="*80)
    print("USER ACTIVITY REPORT")
    print("="*80)
    
    # Summary
    summary = report.get("summary", {})
    print(f"\n📊 SUMMARY:")
    print(f"  Total Users: {summary.get('total_users', 0)}")
    print(f"  Active Users: {summary.get('active_users', 0)}")
    print(f"  Total Analyses: {summary.get('total_analyses', 0)}")
    print(f"  Log Identifiers: {summary.get('total_log_identifiers', 0)}")
    
    # Top users by analyses
    print(f"\n🏆 TOP USERS BY ANALYSES COUNT:")
    for i, user in enumerate(report["top_users"]["by_analyses_count"][:5], 1):
        print(f"  {i}. {user['username']} ({user['email']})")
        print(f"     Total: {user['analyses_count']} | Completed: {user['completed']} | Failed: {user['failed']}")
    
    # Top users by completed analyses
    print(f"\n✅ TOP USERS BY COMPLETED ANALYSES:")
    for i, user in enumerate(report["top_users"]["by_completed_analyses"][:5], 1):
        print(f"  {i}. {user['username']} ({user['email']})")
        print(f"     Completed: {user['completed_analyses']} / {user['total_analyses']}")
    
    # Top users by audio size
    print(f"\n📁 TOP USERS BY AUDIO SIZE:")
    for i, user in enumerate(report["top_users"]["by_audio_size"][:5], 1):
        print(f"  {i}. {user['username']} ({user['email']})")
        print(f"     Total Size: {user['total_audio_size_mb']:.2f} MB | Analyses: {user['analyses_count']}")
    
    # Top by API requests
    print(f"\n🔥 TOP BY API REQUESTS (from logs):")
    for i, user in enumerate(report["top_users"]["by_api_requests"][:5], 1):
        print(f"  {i}. {user['identifier']}")
        print(f"     Total Requests: {user['total_requests']}")
        print(f"     Logins: {user['successful_logins']}/{user['login_attempts']}")
        print(f"     Uploads: {user['upload_requests']} | Analyses: {user['analysis_requests']}")
    
    print("\n" + "="*80 + "\n")


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description="Analyze user activity from Firestore and GCP logs"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of days to look back (default: 7)"
    )
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Number of top users to include (default: 10)"
    )
    parser.add_argument(
        "--export",
        type=str,
        help="Export report to JSON file"
    )
    parser.add_argument(
        "--project-id",
        type=str,
        help="GCP Project ID (defaults to GOOGLE_CLOUD_PROJECT env var)"
    )
    
    global args
    args = parser.parse_args()
    
    # Get project ID
    project_id = args.project_id or os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        logger.error("Project ID not provided. Set GOOGLE_CLOUD_PROJECT env var or use --project-id")
        sys.exit(1)
    
    try:
        # Initialize analyzer
        analyzer = UserActivityAnalyzer(project_id)
        
        # Analyze Firestore
        logger.info("Step 1/3: Analyzing Firestore data...")
        firestore_data = analyzer.analyze_firestore_activity(days=args.days)
        
        # Analyze GCP logs
        logger.info("Step 2/3: Analyzing GCP logs...")
        logs_data = analyzer.analyze_gcp_logs(days=args.days)
        
        # Generate report
        logger.info("Step 3/3: Generating report...")
        report = analyzer.generate_report(firestore_data, logs_data, top_n=args.top)
        
        # Print summary
        print_report_summary(report)
        
        # Export if requested
        if args.export:
            with open(args.export, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            logger.success(f"Report exported to: {args.export}")
        
        logger.success("Analysis complete!")
        
    except Exception as e:
        logger.error(f"Error during analysis: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()


