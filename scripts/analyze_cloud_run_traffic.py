#!/usr/bin/env python3
"""
Comprehensive Cloud Run Traffic Analysis
Checks all Cloud Run services and determines which has maximum traffic.
"""

import subprocess
import json
import sys
from datetime import datetime, timedelta
import pytz
from collections import defaultdict

def run_gcloud_command(cmd, timeout=30):
    """Run a gcloud command and return JSON output."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        if result.returncode == 0 and result.stdout.strip():
            return json.loads(result.stdout)
        return None
    except Exception as e:
        return None

def get_all_cloud_run_services(project_id, region="us-central1"):
    """Get all Cloud Run services."""
    cmd = [
        "gcloud", "run", "services", "list",
        f"--project={project_id}",
        f"--region={region}",
        "--format=json"
    ]
    return run_gcloud_command(cmd)

def get_service_metrics_from_monitoring(project_id, service_name, days=7):
    """Get request count from Cloud Monitoring."""
    try:
        end_time = datetime.now(pytz.UTC)
        start_time = end_time - timedelta(days=days)
        
        start_str = start_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        end_str = end_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        
        cmd = [
            "gcloud", "monitoring", "time-series", "list",
            f"--project={project_id}",
            f"--filter=metric.type=\"run.googleapis.com/request_count\" AND resource.labels.service_name=\"{service_name}\"",
            f"--interval=start={start_str},end={end_str}",
            "--format=json"
        ]
        
        time_series = run_gcloud_command(cmd)
        if not time_series:
            return None
        
        total_requests = 0
        for series in time_series:
            for point in series.get("points", []):
                value = point.get("value", {})
                if "int64Value" in value:
                    total_requests += int(value["int64Value"])
                elif "doubleValue" in value:
                    total_requests += int(value["doubleValue"])
        
        return total_requests if total_requests > 0 else None
    except Exception:
        return None

def get_request_count_from_logs(project_id, service_name, days=7):
    """Get approximate request count from Cloud Logging."""
    try:
        end_time = datetime.now(pytz.UTC)
        start_time = end_time - timedelta(days=days)
        
        start_str = start_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        
        cmd = [
            "gcloud", "logging", "read",
            f"resource.type=cloud_run_revision AND resource.labels.service_name=\"{service_name}\" AND httpRequest.requestMethod!=\"\"",
            f"--project={project_id}",
            f"--since={start_str}",
            "--limit=10000",
            "--format=value(httpRequest.requestMethod)"
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            lines = [l.strip() for l in result.stdout.strip().split('\n') if l.strip()]
            return len(lines)
        return None
    except Exception:
        return None

def get_service_details(project_id, region, service_name):
    """Get detailed service information."""
    cmd = [
        "gcloud", "run", "services", "describe", service_name,
        f"--project={project_id}",
        f"--region={region}",
        "--format=json"
    ]
    return run_gcloud_command(cmd)

def analyze_cloud_run_traffic():
    """Main function to analyze Cloud Run traffic."""
    
    project_id = "chatwithdocs-410522"
    region = "us-central1"
    
    print("\n" + "="*120)
    print("CLOUD RUN SERVICES - TRAFFIC ANALYSIS")
    print("="*120)
    print(f"\n📊 Project: {project_id}")
    print(f"📍 Region: {region}")
    print(f"⏰ Analysis Period: Last 7 days")
    print("\n" + "="*120 + "\n")
    
    # Get all services
    print("🔍 Discovering Cloud Run services...")
    services = get_all_cloud_run_services(project_id, region)
    
    if not services:
        print("❌ Could not retrieve Cloud Run services")
        return
    
    print(f"✓ Found {len(services)} services\n")
    
    service_traffic_data = []
    
    # Analyze each service
    for service in services:
        service_name = service.get("metadata", {}).get("name", "Unknown")
        service_url = service.get("status", {}).get("url", "N/A")
        is_ready = service.get("status", {}).get("conditions", [{}])[0].get("status") == "True"
        
        if not is_ready:
            print(f"⏭️  Skipping {service_name} (not ready)")
            continue
        
        print(f"📈 Analyzing {service_name}...", end=" ", flush=True)
        
        # Try multiple methods to get traffic data
        request_count = None
        
        # Method 1: Cloud Monitoring metrics
        request_count = get_service_metrics_from_monitoring(project_id, service_name, days=7)
        
        # Method 2: Cloud Logging (fallback)
        if request_count is None or request_count == 0:
            print("(checking logs)...", end=" ", flush=True)
            request_count = get_request_count_from_logs(project_id, service_name, days=7)
        
        # Get service details
        service_details = get_service_details(project_id, region, service_name)
        observed_gen = 0
        if service_details:
            observed_gen = service_details.get("status", {}).get("observedGeneration", 0)
        
        service_traffic_data.append({
            "name": service_name,
            "url": service_url,
            "requests": request_count if request_count is not None else 0,
            "generations": observed_gen,
            "has_data": request_count is not None
        })
        
        if request_count is not None:
            print(f"✓ {request_count:,} requests")
        else:
            print("✓ (no recent traffic or metrics unavailable)")
    
    # Sort by request count
    service_traffic_data.sort(key=lambda x: x["requests"], reverse=True)
    
    # Print results
    print("\n" + "="*120)
    print("📊 TRAFFIC RANKINGS")
    print("="*120)
    
    print(f"\n{'Rank':<6} {'Service Name':<35} {'Requests (7d)':<18} {'Status':<15} {'URL':<50}")
    print("-"*120)
    
    for i, service in enumerate(service_traffic_data, 1):
        rank_icon = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
        name = service["name"][:34] if len(service["name"]) > 34 else service["name"]
        requests = f"{service['requests']:,}" if service['has_data'] else "N/A"
        status = "Active" if service['requests'] > 0 else "No Traffic"
        url = service["url"][:49] if len(service["url"]) > 49 else service["url"]
        
        print(f"{rank_icon:<6} {name:<35} {requests:<18} {status:<15} {url:<50}")
    
    # Find top service
    top_services = [s for s in service_traffic_data if s['has_data'] and s['requests'] > 0]
    
    if top_services:
        top_service = top_services[0]
        total_requests = sum(s['requests'] for s in top_services)
        
        print(f"\n🏆 HIGHEST TRAFFIC SERVICE:")
        print(f"  Name: {top_service['name']}")
        print(f"  URL: {top_service['url']}")
        print(f"  Requests (Last 7 days): {top_service['requests']:,}")
        print(f"  Deployments: {top_service['generations']}")
        
        if total_requests > 0:
            percentage = (top_service['requests'] / total_requests) * 100
            print(f"  Share of Total Traffic: {percentage:.1f}%")
        
        # Show top 3
        if len(top_services) > 1:
            print(f"\n📈 TOP 3 SERVICES:")
            for i, service in enumerate(top_services[:3], 1):
                percentage = (service['requests'] / total_requests) * 100 if total_requests > 0 else 0
                bar_length = int(percentage / 2)
                bar = "█" * bar_length
                print(f"  {i}. {service['name']:<30} {bar} {service['requests']:,} ({percentage:.1f}%)")
    else:
        print(f"\n⚠️  No traffic data found for any services")
        print(f"\n💡 Possible reasons:")
        print(f"  - No recent traffic (all services idle)")
        print(f"  - Cloud Monitoring API not enabled")
        print(f"  - Insufficient IAM permissions")
        print(f"  - Services are new and haven't received requests yet")
        print(f"\n📋 Alternative: Check Cloud Console > Cloud Run > Metrics")
        print(f"   Or use: gcloud run services describe <service-name> --region={region}")
    
    # Summary statistics
    active_services = len([s for s in service_traffic_data if s['requests'] > 0])
    total_requests_all = sum(s['requests'] for s in service_traffic_data if s['has_data'])
    
    print(f"\n📊 SUMMARY:")
    print(f"  Total Services: {len(service_traffic_data)}")
    print(f"  Services with Traffic: {active_services}")
    print(f"  Total Requests (7d): {total_requests_all:,}" if total_requests_all > 0 else f"  Total Requests (7d): N/A")
    
    print("\n" + "="*120 + "\n")

if __name__ == "__main__":
    try:
        analyze_cloud_run_traffic()
    except KeyboardInterrupt:
        print("\n\n⚠️  Analysis interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


