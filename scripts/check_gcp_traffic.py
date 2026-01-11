#!/usr/bin/env python3
"""
Check traffic metrics for all Cloud Run services in GCP project.
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pytz

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google.cloud import monitoring_v3
from google.cloud.monitoring_v3 import query
from loguru import logger
import subprocess
import json

# Configure logger
logger.remove()
logger.add(sys.stderr, format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>")

def get_cloud_run_services(project_id):
    """Get list of Cloud Run services."""
    try:
        result = subprocess.run(
            ["gcloud", "run", "services", "list", 
             f"--project={project_id}", 
             "--region=us-central1",
             "--format=json"],
            capture_output=True,
            text=True,
            check=True
        )
        services = json.loads(result.stdout)
        return services
    except Exception as e:
        logger.error(f"Error getting Cloud Run services: {str(e)}")
        return []

def get_service_metrics(project_id, service_name, days=7):
    """Get request count metrics for a Cloud Run service."""
    try:
        client = monitoring_v3.MetricServiceClient()
        project_name = f"projects/{project_id}"
        
        # Calculate time range
        now = datetime.now(pytz.UTC)
        start_time = now - timedelta(days=days)
        
        # Query for request count
        request_count_query = query.Query(
            client=client,
            project=project_name,
            metric_type="run.googleapis.com/request_count",
            end_time=now,
            start_time=start_time,
            filter=f'resource.service_name="{service_name}"'
        )
        
        request_count = 0
        for result in request_count_query:
            for point in result.points:
                request_count += int(point.value.int64_value)
        
        # Query for request latency
        latency_query = query.Query(
            client=client,
            project=project_name,
            metric_type="run.googleapis.com/request_latencies",
            end_time=now,
            start_time=start_time,
            filter=f'resource.service_name="{service_name}"'
        )
        
        avg_latency = None
        latency_values = []
        for result in latency_query:
            for point in result.points:
                latency_values.append(point.value.distribution_value.mean)
        
        if latency_values:
            avg_latency = sum(latency_values) / len(latency_values)
        
        return {
            "request_count": request_count,
            "avg_latency_ms": avg_latency * 1000 if avg_latency else None
        }
        
    except Exception as e:
        logger.warning(f"Could not get metrics for {service_name}: {str(e)}")
        return {"request_count": 0, "avg_latency_ms": None}

def get_service_logs_count(project_id, service_name, days=7):
    """Get approximate request count from logs."""
    try:
        from google.cloud import logging as cloud_logging
        
        client = cloud_logging.Client(project=project_id)
        
        # Calculate time range
        now = datetime.now(pytz.UTC)
        start_time = now - timedelta(days=days)
        
        # Query logs
        filter_str = f'''
            resource.type="cloud_run_revision"
            resource.labels.service_name="{service_name}"
            timestamp>="{start_time.isoformat()}"
            httpRequest.requestMethod=~".*"
        '''
        
        entries = client.list_entries(
            filter_=filter_str,
            page_size=1000
        )
        
        count = sum(1 for _ in entries)
        return count
        
    except Exception as e:
        logger.warning(f"Could not get logs for {service_name}: {str(e)}")
        return 0

def check_traffic_for_all_services():
    """Check traffic for all Cloud Run services."""
    
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "chatwithdocs-410522")
    
    logger.info(f"Checking traffic for project: {project_id}")
    
    # Get all Cloud Run services
    services = get_cloud_run_services(project_id)
    
    if not services:
        logger.error("No Cloud Run services found or error retrieving services")
        return
    
    logger.info(f"Found {len(services)} Cloud Run services")
    
    # Get metrics for each service
    service_traffic = []
    
    for service in services:
        service_name = service.get("metadata", {}).get("name", "Unknown")
        service_url = service.get("status", {}).get("url", "N/A")
        is_ready = service.get("status", {}).get("conditions", [{}])[0].get("status") == "True"
        
        if not is_ready:
            logger.info(f"Skipping {service_name} (not ready)")
            continue
        
        logger.info(f"Checking metrics for {service_name}...")
        
        # Try to get metrics
        metrics = get_service_metrics(project_id, service_name, days=7)
        
        # Fallback to logs if metrics unavailable
        if metrics["request_count"] == 0:
            logger.info(f"Trying logs for {service_name}...")
            log_count = get_service_logs_count(project_id, service_name, days=7)
            metrics["request_count"] = log_count
        
        service_traffic.append({
            "name": service_name,
            "url": service_url,
            "request_count": metrics["request_count"],
            "avg_latency_ms": metrics["avg_latency_ms"]
        })
    
    # Sort by request count
    service_traffic.sort(key=lambda x: x["request_count"], reverse=True)
    
    # Print results
    print("\n" + "="*120)
    print("CLOUD RUN SERVICES - TRAFFIC ANALYSIS (Last 7 Days)")
    print("="*120)
    
    print(f"\n📊 SUMMARY:")
    print(f"  Total Services: {len(services)}")
    print(f"  Active Services: {len([s for s in service_traffic if s['request_count'] > 0])}")
    total_requests = sum(s["request_count"] for s in service_traffic)
    print(f"  Total Requests: {total_requests:,}")
    
    if service_traffic:
        print(f"\n🚀 SERVICES RANKED BY TRAFFIC:")
        print(f"{'Rank':<6} {'Service Name':<35} {'Requests (7d)':<15} {'Avg Latency':<15} {'URL':<50}")
        print("-"*120)
        
        for i, service in enumerate(service_traffic, 1):
            rank_icon = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            name = service["name"][:34] if len(service["name"]) > 34 else service["name"]
            requests = f"{service['request_count']:,}"
            latency = f"{service['avg_latency_ms']:.0f}ms" if service['avg_latency_ms'] else "N/A"
            url = service["url"][:49] if len(service["url"]) > 49 else service["url"]
            
            print(f"{rank_icon:<6} {name:<35} {requests:<15} {latency:<15} {url:<50}")
        
        # Top service details
        if service_traffic[0]["request_count"] > 0:
            top_service = service_traffic[0]
            print(f"\n🏆 HIGHEST TRAFFIC SERVICE:")
            print(f"  Name: {top_service['name']}")
            print(f"  URL: {top_service['url']}")
            print(f"  Requests (Last 7 days): {top_service['request_count']:,}")
            if top_service['avg_latency_ms']:
                print(f"  Average Latency: {top_service['avg_latency_ms']:.2f}ms")
            
            # Calculate percentage of total traffic
            if total_requests > 0:
                percentage = (top_service['request_count'] / total_requests) * 100
                print(f"  Percentage of Total Traffic: {percentage:.1f}%")
        
        # Traffic distribution
        print(f"\n📈 TRAFFIC DISTRIBUTION:")
        for service in service_traffic[:5]:
            if total_requests > 0:
                percentage = (service['request_count'] / total_requests) * 100
                bar_length = int(percentage / 2)  # Scale for display
                bar = "█" * bar_length
                print(f"  {service['name']:<35} {bar} {percentage:.1f}%")
    else:
        print("\n⚠️  No traffic data found for any services")
    
    print("\n" + "="*120 + "\n")
    
    logger.success("Analysis complete!")

if __name__ == "__main__":
    check_traffic_for_all_services()


