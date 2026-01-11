"""
Session state management utilities.
"""

import streamlit as st
from typing import Any, Optional
from streamlit_app.config import SESSION_TOKEN, SESSION_USER


def init_session_state():
    """Initialize session state variables."""
    if SESSION_TOKEN not in st.session_state:
        st.session_state[SESSION_TOKEN] = None
    
    if SESSION_USER not in st.session_state:
        st.session_state[SESSION_USER] = None
    
    if "analyses" not in st.session_state:
        st.session_state["analyses"] = []
    
    if "selected_analysis" not in st.session_state:
        st.session_state["selected_analysis"] = None
    
    if "page" not in st.session_state:
        st.session_state["page"] = "login"
    
    if "refresh_analyses" not in st.session_state:
        st.session_state["refresh_analyses"] = True
    
    if "processing_analyses" not in st.session_state:
        st.session_state["processing_analyses"] = []


def is_authenticated() -> bool:
    """Check if user is authenticated."""
    return st.session_state.get(SESSION_TOKEN) is not None


def get_auth_token() -> Optional[str]:
    """Get authentication token from session."""
    return st.session_state.get(SESSION_TOKEN)


def get_current_user() -> Optional[dict]:
    """Get current user from session."""
    return st.session_state.get(SESSION_USER)


def set_auth_token(token: str):
    """Set authentication token in session."""
    st.session_state[SESSION_TOKEN] = token


def set_current_user(user: dict):
    """Set current user in session."""
    st.session_state[SESSION_USER] = user


def clear_session():
    """Clear all session data."""
    st.session_state[SESSION_TOKEN] = None
    st.session_state[SESSION_USER] = None
    st.session_state["analyses"] = []
    st.session_state["selected_analysis"] = None


def logout():
    """Logout user and clear session."""
    clear_session()
    st.session_state["page"] = "login"
    st.rerun()


def add_processing_analysis(analysis_id: str):
    """Add analysis to processing list."""
    if "processing_analyses" not in st.session_state:
        st.session_state["processing_analyses"] = []
    
    if analysis_id not in st.session_state["processing_analyses"]:
        st.session_state["processing_analyses"].append(analysis_id)


def remove_processing_analysis(analysis_id: str):
    """Remove analysis from processing list."""
    if "processing_analyses" in st.session_state:
        if analysis_id in st.session_state["processing_analyses"]:
            st.session_state["processing_analyses"].remove(analysis_id)


def get_processing_analyses():
    """Get list of currently processing analyses."""
    return st.session_state.get("processing_analyses", [])


def get_cached_analyses():
    """Get cached analyses data."""
    return st.session_state.get("analyses", [])


def get_cached_user_stats():
    """Get cached user statistics."""
    return st.session_state.get("user_stats", {})


def set_cached_analyses(analyses: list):
    """Set cached analyses data."""
    st.session_state["analyses"] = analyses


def set_cached_user_stats(stats: dict):
    """Set cached user statistics."""
    st.session_state["user_stats"] = stats


def is_data_cached():
    """Check if data is cached and not expired."""
    import time
    current_time = time.time()
    last_refresh = st.session_state.get("last_data_refresh", 0)
    
    # Cache expires after 5 minutes
    cache_duration = 300  # 5 minutes
    return (current_time - last_refresh) < cache_duration


def mark_data_refreshed():
    """Mark data as refreshed."""
    import time
    st.session_state["last_data_refresh"] = time.time()
