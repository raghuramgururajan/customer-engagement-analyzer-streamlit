# User Activity Analysis Scripts

This directory contains scripts to analyze user activity from Firestore and GCP Cloud Logging.

## 📊 Available Scripts

### 1. Quick User Stats (`quick_user_stats.py`)

**Simple and fast** - Shows most active users from Firestore only.

#### Usage:
```bash
# Activate virtual environment
source venv/bin/activate

# Set environment variables
export GOOGLE_CLOUD_PROJECT=chatwithdocs-410522
export GOOGLE_APPLICATION_CREDENTIALS=service-account-key.json

# Run for last 7 days (default)
python scripts/quick_user_stats.py

# Run for last 30 days
python scripts/quick_user_stats.py --days 30
```

#### Output:
```
====================================================================================================
USER ACTIVITY REPORT - Last 30 Days
====================================================================================================

📊 SUMMARY:
  • Total Users: 15
  • Active Users: 8
  • Total Analyses: 45
  • Avg Analyses per Active User: 5.6

🏆 TOP 10 MOST ACTIVE USERS:
#    Username             Email                          Total    ✓      ✗      Size(MB)  
----------------------------------------------------------------------------------------------------
1    john_doe             john@example.com               12       10     2      45.32     
2    jane_smith           jane@example.com               10       9      1      38.21     
3    bob_wilson           bob@example.com                8        7      1      29.45     
...

💡 INSIGHTS:
  • Highest Success Rate: jane_smith (90.0% - 9/10)
  • Largest Uploader: john_doe (45.32 MB total)
  • Most Active User: john_doe (12 analyses)
  • Total Audio Processed: 234.56 MB
```

---

### 2. Comprehensive Activity Analysis (`analyze_user_activity.py`)

**Detailed analysis** - Combines Firestore data with GCP Cloud Logging for comprehensive insights.

#### Usage:
```bash
# Activate virtual environment
source venv/bin/activate

# Set environment variables
export GOOGLE_CLOUD_PROJECT=chatwithdocs-410522
export GOOGLE_APPLICATION_CREDENTIALS=service-account-key.json

# Run analysis for last 7 days
python scripts/analyze_user_activity.py --days 7 --top 10

# Export to JSON
python scripts/analyze_user_activity.py --days 30 --top 20 --export user_activity_report.json

# Specify project ID directly
python scripts/analyze_user_activity.py --project-id chatwithdocs-410522 --days 14
```

#### Parameters:
- `--days`: Number of days to look back (default: 7)
- `--top`: Number of top users to include in report (default: 10)
- `--export`: Export full report to JSON file
- `--project-id`: GCP Project ID (optional, uses GOOGLE_CLOUD_PROJECT env var if not provided)

#### Output:
```
================================================================================
USER ACTIVITY REPORT
================================================================================

📊 SUMMARY:
  Total Users: 25
  Active Users: 12
  Total Analyses: 87
  Log Identifiers: 15

🏆 TOP USERS BY ANALYSES COUNT:
  1. john_doe (john@example.com)
     Total: 15 | Completed: 13 | Failed: 2

  2. jane_smith (jane@example.com)
     Total: 12 | Completed: 11 | Failed: 1

✅ TOP USERS BY COMPLETED ANALYSES:
  1. john_doe (john@example.com)
     Completed: 13 / 15

📁 TOP USERS BY AUDIO SIZE:
  1. john_doe (john@example.com)
     Total Size: 67.45 MB | Analyses: 15

🔥 TOP BY API REQUESTS (from logs):
  1. john_doe
     Total Requests: 234
     Logins: 12/12
     Uploads: 15 | Analyses: 18
```

#### Exported JSON Structure:
```json
{
  "report_metadata": {
    "generated_at": "2025-11-01T12:00:00+00:00",
    "analysis_period_days": 7,
    "project_id": "chatwithdocs-410522"
  },
  "summary": {
    "total_users": 25,
    "active_users": 12,
    "total_analyses": 87,
    "total_log_identifiers": 15
  },
  "top_users": {
    "by_analyses_count": [...],
    "by_completed_analyses": [...],
    "by_audio_size": [...],
    "by_api_requests": [...]
  },
  "detailed_users": {
    "user_id_123": {
      "username": "john_doe",
      "email": "john@example.com",
      "analyses_count": 15,
      "completed_analyses": 13,
      "failed_analyses": 2,
      "total_audio_size_mb": 67.45,
      "recent_activity": [...]
    }
  }
}
```

---

## 🔍 What Each Script Analyzes

### Firestore Data (Both Scripts)
- ✅ Total number of users
- ✅ Active users (users with analyses in the time period)
- ✅ Analysis counts per user
- ✅ Completed vs failed analyses
- ✅ Total audio size uploaded per user
- ✅ Recent activity timeline

### GCP Cloud Logging (Comprehensive Script Only)
- ✅ API request counts per user
- ✅ Login attempts (successful/failed)
- ✅ Upload requests
- ✅ Analysis requests
- ✅ Download requests
- ✅ Most used API endpoints
- ✅ User agents (browsers/clients used)
- ✅ IP addresses

---

## 🚀 Quick Start

### One-Line Command (Quick Stats):
```bash
cd /path/to/project && \
source venv/bin/activate && \
export GOOGLE_CLOUD_PROJECT=chatwithdocs-410522 && \
export GOOGLE_APPLICATION_CREDENTIALS=service-account-key.json && \
python scripts/quick_user_stats.py --days 30
```

### One-Line Command (Comprehensive with Export):
```bash
cd /path/to/project && \
source venv/bin/activate && \
export GOOGLE_CLOUD_PROJECT=chatwithdocs-410522 && \
export GOOGLE_APPLICATION_CREDENTIALS=service-account-key.json && \
python scripts/analyze_user_activity.py --days 30 --top 20 --export reports/user_activity_$(date +%Y%m%d).json
```

---

## 📋 Prerequisites

1. **Python Environment:**
   ```bash
   python 3.11+
   ```

2. **Required Packages:**
   ```bash
   google-cloud-firestore
   google-cloud-logging
   loguru
   pytz
   ```
   (Already included in `requirements.txt`)

3. **GCP Credentials:**
   - Service account key file (`service-account-key.json`)
   - Permissions required:
     - `roles/datastore.viewer` (Firestore read access)
     - `roles/logging.viewer` (Cloud Logging read access)

4. **Environment Variables:**
   ```bash
   GOOGLE_CLOUD_PROJECT=your-project-id
   GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account-key.json
   ```

---

## 🐛 Troubleshooting

### Error: "GOOGLE_CLOUD_PROJECT environment variable not set"
**Solution:**
```bash
export GOOGLE_CLOUD_PROJECT=chatwithdocs-410522
```

### Error: "Could not automatically determine credentials"
**Solution:**
```bash
export GOOGLE_APPLICATION_CREDENTIALS=/full/path/to/service-account-key.json
```

### Error: "Permission denied" or "403 Forbidden"
**Solution:** Ensure your service account has the required IAM roles:
```bash
gcloud projects add-iam-policy-binding chatwithdocs-410522 \
  --member="serviceAccount:your-service-account@chatwithdocs-410522.iam.gserviceaccount.com" \
  --role="roles/datastore.viewer"

gcloud projects add-iam-policy-binding chatwithdocs-410522 \
  --member="serviceAccount:your-service-account@chatwithdocs-410522.iam.gserviceaccount.com" \
  --role="roles/logging.viewer"
```

### Error: "DNS resolution failed" or Network timeout
**Solution:** Check your network connection and firewall settings. The script needs to connect to:
- `firestore.googleapis.com`
- `logging.googleapis.com`

### No active users found
**Possible causes:**
1. No analyses created in the specified time period
2. Timezone mismatch (script uses UTC)
3. Firestore collection names don't match (should be "users" and "analyses")

---

## 📊 Use Cases

### 1. **Identify Power Users**
Find users who are getting the most value from your application:
```bash
python scripts/quick_user_stats.py --days 30
```

### 2. **Monitor User Engagement**
Track how many users are actively using the app:
```bash
python scripts/analyze_user_activity.py --days 7 --export weekly_report.json
```

### 3. **Analyze Usage Patterns**
Understand which features are most used:
```bash
python scripts/analyze_user_activity.py --days 30 --top 50 --export monthly_analysis.json
```

### 4. **Detect Issues**
Find users with high failure rates:
```bash
# Look for users with many failed analyses in the output
python scripts/quick_user_stats.py --days 7
```

### 5. **Capacity Planning**
Understand data processing volumes:
```bash
# Check "Total Audio Processed" in the insights section
python scripts/quick_user_stats.py --days 30
```

---

## 🔐 Security Notes

- **Never commit** service account keys to version control
- **Rotate credentials** regularly
- **Use least privilege** - only grant necessary IAM roles
- **Audit access** - review who has access to these scripts
- **Protect exports** - JSON reports may contain sensitive user data

---

## 📈 Future Enhancements

Potential improvements for these scripts:

- [ ] Add visualization (charts/graphs)
- [ ] Email report delivery
- [ ] Scheduled execution (cron/Cloud Scheduler)
- [ ] Slack/Discord notifications
- [ ] Anomaly detection (unusual activity patterns)
- [ ] Cost analysis (API usage costs)
- [ ] Comparative analysis (week-over-week, month-over-month)
- [ ] User cohort analysis
- [ ] Retention metrics
- [ ] Churn prediction

---

## 📝 Example Cron Job

To run this automatically every Monday at 9 AM:

```bash
# Edit crontab
crontab -e

# Add this line:
0 9 * * 1 cd /path/to/project && source venv/bin/activate && export GOOGLE_CLOUD_PROJECT=chatwithdocs-410522 && export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account-key.json && python scripts/analyze_user_activity.py --days 7 --export /path/to/reports/weekly_$(date +\%Y\%m\%d).json
```

---

## 🤝 Contributing

To add new metrics or improve these scripts:

1. Fork the repository
2. Create a feature branch
3. Add your improvements
4. Test thoroughly
5. Submit a pull request

---

**Last Updated:** November 2025  
**Maintained By:** Development Team  
**Questions?** Open an issue on GitHub


