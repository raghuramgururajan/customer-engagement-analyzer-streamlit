"""
Chart and visualization components.
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from typing import Dict, Any, List
from datetime import datetime


def render_user_stats_dashboard(stats: Dict[str, Any]):
    """Render user statistics dashboard with card-style metrics."""
    st.markdown("### 📊 Your Statistics")
    
    # Custom CSS for card styling
    st.markdown("""
    <style>
    .metric-card {
        background: white;
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        border: 1px solid #e5e7eb;
        text-align: center;
        transition: transform 0.2s, box-shadow 0.2s;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0,0,0,0.15);
    }
    .metric-value {
        font-size: 2.5rem;
        font-weight: 700;
        margin: 0.5rem 0;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #6b7280;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .metric-icon {
        font-size: 1.5rem;
        margin-bottom: 0.5rem;
    }
    .metric-total { color: #2563eb; }
    .metric-completed { color: #10b981; }
    .metric-processing { color: #f59e0b; }
    .metric-failed { color: #ef4444; }
    </style>
    """, unsafe_allow_html=True)
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total = stats.get("total_analyses", 0)
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon">📊</div>
            <div class="metric-label">Total Analyses</div>
            <div class="metric-value metric-total">{total}</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        completed = stats.get("completed_analyses", 0)
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon">✅</div>
            <div class="metric-label">Completed</div>
            <div class="metric-value metric-completed">{completed}</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        processing = stats.get("processing_analyses", 0)
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon">⏳</div>
            <div class="metric-label">Processing</div>
            <div class="metric-value metric-processing">{processing}</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        failed = stats.get("failed_analyses", 0)
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon">❌</div>
            <div class="metric-label">Failed</div>
            <div class="metric-value metric-failed">{failed}</div>
        </div>
        """, unsafe_allow_html=True)


def render_analyses_timeline(analyses: List[Dict[str, Any]]):
    """Render timeline chart of analyses."""
    if not analyses:
        return
    
    # Prepare data
    dates = []
    statuses = []
    filenames = []
    
    for analysis in analyses:
        created_at = analysis.get("created_at", "")
        if created_at:
            try:
                dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                dates.append(dt)
                statuses.append(analysis.get("status", "unknown"))
                filename = analysis.get("custom_filename") or analysis.get("filename", "Unknown")
                filenames.append(filename[:30] + "..." if len(filename) > 30 else filename)
            except:
                continue
    
    if not dates:
        return
    
    # Create timeline chart
    fig = go.Figure()
    
    # Group by status
    status_colors = {
        "completed": "green",
        "processing": "orange",
        "failed": "red",
        "pending": "blue"
    }
    
    for status, color in status_colors.items():
        status_dates = [d for d, s in zip(dates, statuses) if s == status]
        status_files = [f for f, s in zip(filenames, statuses) if s == status]
        
        if status_dates:
            fig.add_trace(go.Scatter(
                x=status_dates,
                y=[1] * len(status_dates),
                mode='markers',
                name=status.capitalize(),
                marker=dict(size=12, color=color),
                text=status_files,
                hovertemplate='<b>%{text}</b><br>%{x}<extra></extra>'
            ))
    
    fig.update_layout(
        title="Analyses Timeline",
        xaxis_title="Date",
        yaxis=dict(showticklabels=False, showgrid=False),
        height=300,
        hovermode='closest'
    )
    
    st.plotly_chart(fig, use_container_width=True)


def render_status_distribution(analyses: List[Dict[str, Any]]):
    """Render pie chart of analysis status distribution."""
    if not analyses:
        return
    
    # Count statuses
    status_counts = {}
    for analysis in analyses:
        status = analysis.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
    
    # Use the same color mapping as timeline
    status_colors = {
        "completed": "green",
        "processing": "orange", 
        "failed": "red",
        "pending": "blue"
    }
    
    # Map colors to labels
    colors = [status_colors.get(status, "gray") for status in status_counts.keys()]
    
    # Create pie chart
    fig = go.Figure(data=[go.Pie(
        labels=list(status_counts.keys()),
        values=list(status_counts.values()),
        hole=0.4,
        marker=dict(colors=colors)
    )])
    
    fig.update_layout(
        title="Analysis Status Distribution",
        height=300
    )
    
    st.plotly_chart(fig, use_container_width=True)
