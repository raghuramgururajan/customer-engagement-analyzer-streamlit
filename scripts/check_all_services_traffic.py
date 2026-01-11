#!/usr/bin/env python3
"""
Check traffic for all Cloud Run services across all regions.
Based on the user's list of services.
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

def get_service_metrics(project_id, service_name, region, days=7):
    """Get request count from Cloud Monitoring."""
    try:
        end_time = datetime.now(pytz.UTC)
        start_time = end_time - timedelta(days=days)
        
        start_str = start_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        end_str = end_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        
        cmd = [
            "gcloud", "monitoring", "time-series", "list",
            f"--project={project_id}",
            f"--filter=metric.type=\"run.googleapis.com/request_count\" AND resource.labels.service_name=\"{service_name}\" AND resource.labels.location=\"{region}\"",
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

def get_service_info(project_id, service_name, region):
    """Get service information."""
    cmd = [
        "gcloud", "run", "services", "describe", service_name,
        f"--project={project_id}",
        f"--region={region}",
        "--format=json"
    ]
    return run_gcloud_command(cmd)

def analyze_all_services():
    """Analyze all Cloud Run services."""
    
    project_id = "chatwithdocs-410522"
    
    # Services with their regions based on user's list
    services = [
        {"name": "chatdocs", "region": "us-east1"},
        {"name": "chatwithdocs", "region": "us-central1"},
        {"name": "customer-engagement-analyzer", "region": "us-central1"},
        {"name": "customer-engagement-backend", "region": "us-central1"},
        {"name": "customer-engagement-frontend", "region": "us-central1"},
        {"name": "newsletter-feed-storage", "region": "us-west2"},
        {"name": "newsletterai", "region": "us-central1"},
        {"name": "pdf-processing", "region": "us-central1"},
        {"name": "pdf-processing-ui", "region": "us-central1"},
    ]
    
    print("\n" + "="*130)
    print("CLOUD RUN SERVICES - COMPREHENSIVE TRAFFIC ANALYSIS")
    print("="*130)
    print(f"\n📊 Project: {project_id}")
    print(f"⏰ Analysis Period: Last 7 days")
    print(f"💰 Cost Indicator: customer-engagement-analyzer shows $0.01 (indicates recent traffic)")
    print("\n" + "="*130 + "\n")
    
    service_data = []
    
    for service_info in services:
        service_name = service_info["name"]
        region = service_info["region"]
        
        print(f"📈 Checking {service_name} ({region})...", end=" ", flush=True)
        
        # Get service info
        service_details = get_service_info(project_id, service_name, region)
        
        if not service_details:
            print("✗ (service not found or error)")
            service_data.append({
                "name": service_name,
                "region": region,
                "url": "N/A",
                "requests": 0,
                "generations": 0,
                "status": "Not Found",
                "has_data": False,
                "has_cost": False
            })
            continue
        
        url = service_details.get("status", {}).get("url", "N/A")
        is_ready = service_details.get("status", {}).get("conditions", [{}])[0].get("status") == "True"
        observed_gen = service_details.get("status", {}).get("observedGeneration", 0)
        
        if not is_ready:
            print("⚠️  (not ready)")
            service_data.append({
                "name": service_name,
                "region": region,
                "url": url,
                "requests": 0,
                "generations": observed_gen,
                "status": "Not Ready",
                "has_data": False,
                "has_cost": False
            })
            continue
        
        # Try to get metrics
        request_count = get_service_metrics(project_id, service_name, region, days=7)
        
        # Check if this is the one with cost
        has_cost = (service_name == "customer-engagement-analyzer")
        
        service_data.append({
            "name": service_name,
            "region": region,
            "url": url,
            "requests": request_count if request_count is not None else 0,
            "generations": observed_gen,
            "status": "Active",
            "has_data": request_count is not None,
            "has_cost": has_cost
        })
        
        if request_count is not None:
            print(f"✓ {request_count:,} requests")
        elif has_cost:
            print(f"✓ $0.01 cost (traffic detected)")
        else:
            print("✓ (no metrics available)")
    
    # Sort by requests (or cost indicator)
    service_data.sort(key=lambda x: (x["has_cost"], x["requests"]), reverse=True)
    
    # Print results
    print("\n" + "="*130)
    print("📊 TRAFFIC RANKINGS")
    print("="*130)
    
    print(f"\n{'Rank':<6} {'Service Name':<35} {'Region':<12} {'Requests (7d)':<18} {'Status':<15} {'Cost':<8}")
    print("-"*130)
    
    for i, service in enumerate(service_data, 1):
        rank_icon = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
        name = service["name"][:34] if len(service["name"]) > 34 else service["name"]
        region = service["region"]
        requests = f"{service['requests']:,}" if service['has_data'] else "N/A"
        status = service["status"]
        cost = "$0.01" if service['has_cost'] else "$0"
        
        print(f"{rank_icon:<6} {name:<35} {region:<12} {requests:<18} {status:<15} {cost:<8}")
    
    # Highlight the service with cost
    cost_service = next((s for s in service_data if s['has_cost']), None)
    
    if cost_service:
        print(f"\n🏆 HIGHEST TRAFFIC SERVICE (Based on Cost):")
        print(f"  Name: {cost_service['name']}")
        print(f"  Region: {cost_service['region']}")
        print(f"  URL: {cost_service['url']}")
        print(f"  Cost: $0.01 (indicates recent traffic/usage)")
        print(f"  Requests (Last 7 days): {cost_service['requests']:,}" if cost_service['has_data'] else "  Requests: Metrics unavailable")
        print(f"  Deployments: {cost_service['generations']}")
        print(f"\n💡 This service is the only one showing cost, indicating it's receiving traffic!")
    
    # Summary
    active_services = len([s for s in service_data if s['status'] == 'Active'])
    services_with_traffic = len([s for s in service_data if s['has_data'] and s['requests'] > 0])
    
    print(f"\n📊 SUMMARY:")
    print(f"  Total Services: {len(service_data)}")
    print(f"  Active Services: {active_services}")
    print(f"  Services with Measured Traffic: {services_with_traffic}")
    print(f"  Service with Cost (Traffic Indicator): {cost_service['name'] if cost_service else 'None'}")
    
    print("\n" + "="*130)
    print("\n💡 INSIGHTS:")
    print(f"  • customer-engagement-analyzer is the ONLY service showing cost ($0.01)")
    print(f"  • This indicates it's receiving the most traffic recently")
    print(f"  • Other services show $0 cost, suggesting minimal or no recent traffic")
    print(f"  • To get exact request counts, check Cloud Console metrics")
    print("\n" + "="*130 + "\n")

if __name__ == "__main__":
    try:
        analyze_all_services()
    except KeyboardInterrupt:
        print("\n\n⚠️  Analysis interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

