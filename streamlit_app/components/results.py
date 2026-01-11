"""
Analysis results display components.
"""

import streamlit as st
from typing import Dict, Any, List
import plotly.graph_objects as go
from datetime import datetime
import json


def render_analysis_summary(analysis: Dict[str, Any]):
    """Render analysis summary card."""
    st.markdown("### 📊 Analysis Summary")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Status", analysis.get("status", "N/A").upper())
    
    with col2:
        created_at = analysis.get("created_at", "")
        if created_at:
            try:
                dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                formatted_date = dt.strftime("%Y-%m-%d %H:%M")
            except:
                formatted_date = created_at
        else:
            formatted_date = "N/A"
        st.metric("Created", formatted_date)
    
    with col3:
        filename = str(analysis.get("custom_filename") or analysis.get("filename", "N/A"))
        st.metric("Filename", filename[:20] + "..." if len(filename) > 20 else filename)
    
    with col4:
        analysis_id = str(analysis.get("id", "N/A"))
        st.metric("Analysis ID", analysis_id[:8] + "..." if len(analysis_id) > 8 else analysis_id)


def render_sentiment_analysis(sentiment: str):
    """Render sentiment analysis section."""
    st.markdown("### 😊 Sentiment Analysis")
    
    # Determine sentiment color
    sentiment_lower = sentiment.lower()
    if "positive" in sentiment_lower:
        color = "green"
        icon = "😊"
    elif "negative" in sentiment_lower:
        color = "red"
        icon = "😞"
    elif "neutral" in sentiment_lower:
        color = "gray"
        icon = "😐"
    else:
        color = "blue"
        icon = "💭"
    
    st.markdown(f"<div style='padding: 20px; background-color: rgba(0,0,0,0.05); border-radius: 10px; border-left: 5px solid {color};'>"
                f"<p style='margin: 0; font-size: 16px; font-weight: 500;'>{icon} {sentiment}</p></div>", 
                unsafe_allow_html=True)


def render_key_phrases(phrases: List[str]):
    """Render key phrases section."""
    st.markdown("### 🔑 Key Phrases")
    
    if not phrases or (len(phrases) == 1 and "no relevant" in phrases[0].lower()):
        st.info("No key phrases identified")
        return
    
    # Display as tags
    cols = st.columns(3)
    for idx, phrase in enumerate(phrases):
        with cols[idx % 3]:
            st.markdown(f"<span style='background-color: #2563eb; color: white; padding: 5px 10px; "
                       f"border-radius: 15px; display: inline-block; margin: 5px;'>{phrase}</span>",
                       unsafe_allow_html=True)


def render_pain_points(pain_points: List[str]):
    """Render customer pain points section."""
    st.markdown("### 🎯 Customer Pain Points")
    
    if not pain_points or (len(pain_points) == 1 and "no relevant" in pain_points[0].lower()):
        st.info("No pain points identified")
        return
    
    for idx, point in enumerate(pain_points, 1):
        st.markdown(f"**{idx}.** {point}")


def render_effectiveness_score(score_text: str):
    """Render agent effectiveness score with gauge chart."""
    st.markdown("### 📈 Agent Effectiveness Score")
    
    # Try to extract numeric score
    try:
        # Handle different score formats
        if isinstance(score_text, str):
            # Look for patterns like "8/10", "8 out of 10", "8", or just "0"
            import re
            match = re.search(r'(\d+(?:\.\d+)?)\s*(?:/|out of)?\s*(?:10)?', score_text)
            if match:
                score = float(match.group(1))
                if score > 10:
                    score = score / 10  # Normalize if needed
            else:
                # If no pattern found, try to convert directly
                score = float(score_text) if score_text.isdigit() else 5.0
        else:
            score = float(score_text)
    except:
        score = 5.0
    
    # Ensure score is between 0 and 10
    score = max(0, min(10, score))
    
    # Create gauge chart
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': "Score out of 10"},
        gauge={
            'axis': {'range': [None, 10]},
            'bar': {'color': "darkblue"},
            'steps': [
                {'range': [0, 3], 'color': "lightgray"},
                {'range': [3, 7], 'color': "gray"},
                {'range': [7, 10], 'color': "lightgreen"}
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': 8
            }
        }
    ))
    
    fig.update_layout(height=300)
    st.plotly_chart(fig, use_container_width=True)
    
    st.info(f"**Details:** {score_text}")


def render_sales_opportunities(opportunities: List[str]):
    """Render sales opportunities section."""
    st.markdown("### 💰 Sales Opportunities")
    
    if not opportunities or (len(opportunities) == 1 and "no relevant" in opportunities[0].lower()):
        st.info("No sales opportunities identified")
        return
    
    for idx, opportunity in enumerate(opportunities, 1):
        st.markdown(f"**{idx}.** {opportunity}")


def render_competitor_mentions(mentions: str):
    """Render competitor mentions section."""
    st.markdown("### 🏢 Competitor Mentions")
    
    if "no" in mentions.lower() or "none" in mentions.lower():
        st.info("No competitor mentions detected")
    else:
        st.warning(f"⚠️ {mentions}")


def render_call_engagement(engagement: str):
    """Render call engagement section."""
    st.markdown("### 📞 Call Engagement")
    
    st.markdown(f"<div style='padding: 15px; background-color: rgba(0,0,0,0.05); "
                f"border-radius: 10px;'>{engagement}</div>", 
                unsafe_allow_html=True)


def render_recommendations(recommendations: str):
    """Render recommendations section."""
    st.markdown("### 💡 Recommendations")
    
    st.markdown(f"<div style='padding: 15px; background-color: rgba(37, 99, 235, 0.1); "
                f"border-radius: 10px; border-left: 4px solid #2563eb;'>{recommendations}</div>", 
                unsafe_allow_html=True)


def render_actionable_insights(insights: List[Dict[str, Any]]):
    """Render actionable insights table."""
    st.markdown("### ✅ Actionable Insights")
    
    if not insights:
        st.info("No actionable insights available")
        return
    
    # Create table data
    table_data = []
    for insight in insights:
        table_data.append({
            "Action": insight.get("action", "N/A"),
            "Assigned To": insight.get("assigned_to", "N/A"),
            "Timeline": insight.get("timeline", "N/A")
        })
    
    st.table(table_data)


def render_transcript(transcript: str):
    """Render transcript section."""
    with st.expander("📄 View Full Transcript"):
        st.text_area("Transcript", transcript, height=300, disabled=True)


def create_analysis_json(analysis: Dict[str, Any]) -> str:
    """Create a JSON string of the complete analysis data."""
    # Create a clean copy of the analysis data
    analysis_data = {
        "id": analysis.get("id"),
        "analysis_id": analysis.get("analysis_id"),
        "filename": analysis.get("filename"),
        "custom_filename": analysis.get("custom_filename"),
        "status": analysis.get("status"),
        "created_at": analysis.get("created_at"),
        "updated_at": analysis.get("updated_at"),
        "user_id": analysis.get("user_id"),
        "context": analysis.get("context"),
        "transcript": analysis.get("transcript"),
        "analysis_results": analysis.get("analysis_results", {}),
        "metadata": {
            "exported_at": datetime.now().isoformat(),
            "export_version": "1.0"
        }
    }
    
    return json.dumps(analysis_data, indent=2, ensure_ascii=False)


def create_download_data(analysis: Dict[str, Any]) -> tuple[str, str]:
    """Create download data and filename for analysis JSON."""
    # Create JSON data
    json_data = create_analysis_json(analysis)
    
    # Generate filename
    filename = analysis.get("custom_filename") or analysis.get("filename", "analysis")
    # Clean filename for download
    clean_filename = "".join(c for c in filename if c.isalnum() or c in (' ', '-', '_')).rstrip()
    if not clean_filename:
        clean_filename = "analysis"
    
    # Add timestamp to filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    download_filename = f"{clean_filename}_{timestamp}.json"
    
    return json_data, download_filename


def render_full_analysis(analysis: Dict[str, Any]):
    """Render complete analysis results."""
    # Summary
    render_analysis_summary(analysis)
    
    st.markdown("---")
    
    # Get analysis result (backend uses 'analysis_results')
    result = analysis.get("analysis_results") or {}
    
    # Two column layout for main content
    col1, col2 = st.columns(2)
    
    with col1:
        # Sentiment
        if "sentiment_analysis" in result:
            render_sentiment_analysis(result["sentiment_analysis"])
            st.markdown("<br>", unsafe_allow_html=True)
        
        # Key Phrases
        if "key_phrases" in result:
            render_key_phrases(result["key_phrases"])
            st.markdown("<br>", unsafe_allow_html=True)
        
        # Pain Points
        if "customer_pain_points" in result:
            render_pain_points(result["customer_pain_points"])
    
    with col2:
        # Effectiveness Score
        if "agent_effectiveness_score" in result:
            render_effectiveness_score(result["agent_effectiveness_score"])
            st.markdown("<br>", unsafe_allow_html=True)
        
        # Sales Opportunities
        if "sales_opportunities" in result:
            render_sales_opportunities(result["sales_opportunities"])
    
    st.markdown("---")
    
    # Full width sections
    if "competitor_mentions" in result:
        render_competitor_mentions(result["competitor_mentions"])
        st.markdown("<br>", unsafe_allow_html=True)
    
    if "call_engagement" in result:
        render_call_engagement(result["call_engagement"])
        st.markdown("<br>", unsafe_allow_html=True)
    
    if "recommendations" in result:
        render_recommendations(result["recommendations"])
        st.markdown("<br>", unsafe_allow_html=True)
    
    if "actionable_insights" in result:
        render_actionable_insights(result["actionable_insights"])
        st.markdown("<br>", unsafe_allow_html=True)
    
    # Transcript
    if "transcript" in analysis:
        render_transcript(analysis["transcript"])
