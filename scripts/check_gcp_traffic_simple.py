#!/usr/bin/env python3
"""
Check traffic metrics for Cloud Run services using gcloud monitoring commands.
"""

import subprocess
import json
import sys
from datetime import datetime, timedelta
import pytz

def get_service_metrics(project_id, service_name, days=7):
    """Get request count for a service using gcloud monitoring."""
    try:
        # Calculate time range
        end_time = datetime.now(pytz.UTC)
        start_time = end_time - timedelta(days=days)
        
        # Format times for gcloud
        start_str = start_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        end_str = end_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        
        # Query metrics
        cmd = [
            "gcloud", "monitoring", "time-series", "list",
            f"--project={project_id}",
            f"--filter='metric.type=\"run.googleapis.com/request_count\" AND resource.labels.service_name=\"{service_name}\"'",
            f"--interval=start={start_str},end={end_str}",
            "--format=json"
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0 and result.stdout.strip():
            time_series = json.loads(result.stdout)
            total_requests = 0
            
            for series in time_series:
                for point in series.get("points", []):
                    value = point.get("value", {})
                    if "int64Value" in value:
                        total_requests += int(value["int64Value"])
                    elif "doubleValue" in value:
                        total_requests += int(value["doubleValue"])
            
            return total_requests
        
        return 0
        
    except Exception as e:
        return None

def check_traffic_simple():
    """Simple traffic check using service descriptions."""
    
    project_id = "chatwithdocs-410522"
    region = "us-central1"
    
    services = [
        "chatwithdocs",
        "customer-engagement-analyzer",
        "customer-engagement-backend",
        "customer-engagement-frontend",
        "newsletterai",
        "pdf-processing-ui"
    ]
    
    print("\n" + "="*100)
    print("CLOUD RUN SERVICES - TRAFFIC ANALYSIS")
    print("="*100)
    
    print(f"\n📊 Checking traffic for {len(services)} services in project: {project_id}\n")
    
    service_data = []
    
    for service_name in services:
        print(f"Checking {service_name}...", end=" ", flush=True)
        
        # Get service URL
        try:
            result = subprocess.run(
                ["gcloud", "run", "services", "describe", service_name,
                 f"--project={project_id}",
                 f"--region={region}",
                 "--format=json"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                service_info = json.loads(result.stdout)
                url = service_info.get("status", {}).get("url", "N/A")
                observed_gen = service_info.get("status", {}).get("observedGeneration", 0)
                
                # Try to get metrics
                request_count = get_service_metrics(project_id, service_name, days=7)
                
                service_data.append({
                    "name": service_name,
                    "url": url,
                    "requests": request_count if request_count is not None else "N/A",
                    "generations": observed_gen
                })
                
                if request_count is not None:
                    print(f"✓ {request_count:,} requests")
                else:
                    print("✓ (metrics unavailable)")
            else:
                print("✗ (service not found or error)")
                
        except Exception as e:
            print(f"✗ Error: {str(e)[:50]}")
    
    # Sort by request count
    def sort_key(x):
        req = x["requests"]
        if isinstance(req, int):
            return req
        return 0
    
    service_data.sort(key=sort_key, reverse=True)
    
    print(f"\n🚀 SERVICES RANKED BY TRAFFIC (Last 7 Days):")
    print(f"{'Rank':<6} {'Service Name':<35} {'Requests':<15} {'Generations':<12} {'URL':<50}")
    print("-"*100)
    
    for i, service in enumerate(service_data, 1):
        rank_icon = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
        name = service["name"][:34] if len(service["name"]) > 34 else service["name"]
        requests = f"{service['requests']:,}" if isinstance(service['requests'], int) else service['requests']
        url = service["url"][:49] if len(service["url"]) > 49 else service["url"]
        
        print(f"{rank_icon:<6} {name:<35} {requests:<15} {service['generations']:<12} {url:<50}")
    
    # Find top service
    top_service = None
    for service in service_data:
        if isinstance(service["requests"], int) and service["requests"] > 0:
            top_service = service
            break
    
    if top_service:
        print(f"\n🏆 HIGHEST TRAFFIC SERVICE:")
        print(f"  Name: {top_service['name']}")
        print(f"  URL: {top_service['url']}")
        print(f"  Requests (Last 7 days): {top_service['requests']:,}")
        
        # Calculate total
        total = sum(s["requests"] for s in service_data if isinstance(s["requests"], int))
        if total > 0:
            percentage = (top_service["requests"] / total) * 100
            print(f"  Percentage of Total Traffic: {percentage:.1f}%")
    else:
        print(f"\n⚠️  Could not determine traffic metrics. This might be due to:")
        print(f"  - Monitoring API not enabled")
        print(f"  - Insufficient permissions")
        print(f"  - No recent traffic")
        print(f"\n💡 Tip: Check Cloud Console > Cloud Run > Metrics for detailed traffic data")
    
    print("\n" + "="*100 + "\n")

if __name__ == "__main__":
    check_traffic_simple()


