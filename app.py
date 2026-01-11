"""
Main Streamlit application for Customer Engagement Analyzer.
"""

import streamlit as st
from streamlit_app.config import APP_TITLE, APP_ICON, PAGE_LAYOUT, INITIAL_SIDEBAR_STATE
from streamlit_app.utils import init_session_state, is_authenticated, get_current_user, api_client
from streamlit_app.utils.session import (
    add_processing_analysis, remove_processing_analysis, get_processing_analyses,
    get_cached_analyses, get_cached_user_stats, set_cached_analyses, 
    set_cached_user_stats, is_data_cached, mark_data_refreshed
)
from streamlit_app.components import (
    render_landing_page,
    render_login_form,
    render_register_form,
    render_user_menu,
    render_audio_upload,
    render_url_upload,
    render_full_analysis,
    render_user_stats_dashboard,
    create_download_data
)

# Page configuration
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout=PAGE_LAYOUT,
    initial_sidebar_state=INITIAL_SIDEBAR_STATE
)

# Initialize session state
init_session_state()


def render_auth_page():
    """Render authentication page (login/register)."""
    st.title(f"{APP_ICON} {APP_TITLE}")
    st.markdown("### AI-Powered Sales Conversation Analysis")
    st.markdown("---")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.session_state.get("page", "login") == "login":
            render_login_form()
        else:
            render_register_form()
    
    # Add "Learn More" link at the bottom
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; margin-top: 2rem;">
        <p style="color: #6b7280; font-size: 0.95rem;">
            Want to learn more about our features? 
            <a href="?page=home" style="color: #667eea; text-decoration: none; font-weight: 600;">
                Explore our platform →
            </a>
        </p>
    </div>
    """, unsafe_allow_html=True)


def render_upload_page():
    """Render upload page."""
    st.title(f"{APP_ICON} Upload Audio for Analysis")
    
    # Tabs for different upload methods
    tab1, tab2 = st.tabs(["📁 File Upload", "🔗 URL Upload"])
    
    with tab1:
        result = render_audio_upload()
        if result:
            st.session_state["refresh_analyses"] = True
            st.success("✅ Analysis completed! View it in the 'My Analyses' section.")
    
    with tab2:
        result = render_url_upload()
        if result:
            st.session_state["refresh_analyses"] = True
            st.success("✅ Analysis completed! View it in the 'My Analyses' section.")


def render_analyses_list_page():
    """Render analyses list page with optimized loading."""
    st.title("📋 My Analyses")
    
    # Auto-refresh logic
    if st.session_state.get("auto_refresh", False):
        import time
        time.sleep(30)
        st.session_state["refresh_analyses"] = True
        st.rerun()
    
    # Check if we need to refresh data
    needs_refresh = st.session_state.get("refresh_analyses", True) or not is_data_cached()
    
    if needs_refresh:
        # Show loading indicator with progress
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        try:
            # Step 1: Load user statistics
            status_text.text("Loading statistics...")
            progress_bar.progress(20)
            
            stats = api_client.get_user_stats()
            set_cached_user_stats(stats)
            
            # Step 2: Load analyses
            status_text.text("Loading analyses...")
            progress_bar.progress(50)
            
            analyses = api_client.get_analyses()
            set_cached_analyses(analyses)
            st.session_state["refresh_analyses"] = False
            mark_data_refreshed()
            
            # Step 3: Update processing status
            status_text.text("Updating status...")
            progress_bar.progress(70)
            
            processing_analyses = get_processing_analyses()
            for analysis in analyses:
                if analysis.get("status") in ["completed", "failed"]:
                    if analysis["id"] in processing_analyses:
                        remove_processing_analysis(analysis["id"])
                elif analysis.get("status") == "processing":
                    if analysis["id"] not in processing_analyses:
                        add_processing_analysis(analysis["id"])
            
            # Step 4: Complete
            progress_bar.progress(90)
            
            # Step 5: Complete
            status_text.text("Complete!")
            progress_bar.progress(100)
            
            # Clear loading indicators
            progress_bar.empty()
            status_text.empty()
            
        except Exception as e:
            progress_bar.empty()
            status_text.empty()
            st.error(f"Error loading data: {str(e)}")
            return
    
    # Display cached data
    try:
        # Show statistics
        stats = get_cached_user_stats()
        if stats:
            render_user_stats_dashboard(stats)
        
        st.markdown("---")
        
        # Show analyses
        analyses = get_cached_analyses()
        if analyses:
            st.markdown("### Analysis History")
            
            # Refresh buttons near the analysis history
            col1, col2, col3 = st.columns([6, 1, 1])
            with col2:
                if st.button("🔄 Refresh", use_container_width=True, help="Refresh the analysis list"):
                    st.session_state["refresh_analyses"] = True
                    st.rerun()
            with col3:
                if st.button("🔄 Auto", use_container_width=True, help="Auto-refresh every 30 seconds"):
                    st.session_state["auto_refresh"] = not st.session_state.get("auto_refresh", False)
                    st.rerun()
            
            # Show processing indicator if any analyses are processing
            processing_analyses = get_processing_analyses()
            if processing_analyses:
                st.info(f"🔄 {len(processing_analyses)} analysis(es) currently processing...")
            
            # Display analyses as cards with optimized rendering
            if analyses:
                # Use container for better performance
                with st.container():
                    for analysis in analyses:
                        with st.container():
                            col1, col2, col3, col4, col5 = st.columns([2.7, 1.5, 2, 1.8, 1])
                            
                            with col1:
                                filename = analysis.get("custom_filename") or analysis.get("filename", "Unknown")
                                st.markdown(f"**{filename}**")
                            
                            with col2:
                                # Format file size
                                file_size = analysis.get("file_size", 0)
                                if file_size:
                                    if file_size < 1024:
                                        size_str = f"{file_size} B"
                                    elif file_size < 1024 * 1024:
                                        size_str = f"{file_size / 1024:.1f} KB"
                                    elif file_size < 1024 * 1024 * 1024:
                                        size_str = f"{file_size / (1024 * 1024):.1f} MB"
                                    else:
                                        size_str = f"{file_size / (1024 * 1024 * 1024):.1f} GB"
                                else:
                                    size_str = "N/A"
                                st.text(size_str)
                            
                            with col3:
                                status = analysis.get("status", "unknown")
                                status_color = {
                                    "completed": "green",
                                    "processing": "orange",
                                    "failed": "red",
                                    "pending": "blue"
                                }.get(status, "gray")
                                
                                # Add progress indicator for processing
                                if status == "processing":
                                    st.markdown(f"<span style='color: {status_color};'>●</span> {status.upper()} 🔄", 
                                              unsafe_allow_html=True)
                                else:
                                    st.markdown(f"<span style='color: {status_color};'>●</span> {status.upper()}", 
                                              unsafe_allow_html=True)
                            
                            with col4:
                                created_at = analysis.get("created_at", "")
                                if created_at:
                                    try:
                                        from datetime import datetime
                                        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                                        formatted_date = dt.strftime("%Y-%m-%d %H:%M")
                                    except:
                                        formatted_date = created_at
                                else:
                                    formatted_date = "N/A"
                                st.text(formatted_date)
                            
                            with col5:
                                if status == "completed":
                                    if st.button("View", key=f"view_{analysis['id']}", use_container_width=True):
                                        st.session_state["selected_analysis"] = analysis["analysis_id"]
                                        st.session_state["page"] = "analysis_detail"
                                        st.rerun()
                                elif status == "processing":
                                    st.button("Processing...", key=f"processing_{analysis['id']}", disabled=True, use_container_width=True)
                                else:
                                    st.button("View", key=f"view_{analysis['id']}", disabled=True, use_container_width=True)
                            
                            st.markdown("---")
            else:
                st.info("No analyses found. Upload an audio file to get started!")
        else:
            st.warning("No cached analyses available. Please refresh.")
            
    except Exception as e:
        st.error(f"Error displaying data: {str(e)}")


def render_analysis_detail_page():
    """Render analysis detail page."""
    analysis_id = st.session_state.get("selected_analysis")
    
    if not analysis_id:
        st.error("No analysis selected")
        return
    
    # Header with navigation and refresh
    col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 2])
    
    with col1:
        if st.button("← Back to List", use_container_width=True):
            st.session_state["page"] = "analyses"
            st.session_state["selected_analysis"] = None
            st.rerun()
    
    with col2:
        if st.button("🔄 Refresh", use_container_width=True, help="Refresh this analysis"):
            st.rerun()
    
    with col3:
        if st.button("📋 All Analyses", use_container_width=True):
            st.session_state["page"] = "analyses"
            st.session_state["selected_analysis"] = None
            st.rerun()
    
    with col4:
        # Download button will be added after analysis is loaded
        pass
    
    st.markdown("---")
    
    # Load analysis details
    try:
        with st.spinner("Loading analysis..."):
            analysis = api_client.get_analysis(analysis_id)
        
        # Check if analysis is still processing
        status = analysis.get("status", "unknown")
        if status == "processing":
            st.info("🔄 This analysis is still processing. The page will update automatically when complete.")
            # Auto-refresh for processing analyses
            import time
            time.sleep(5)
            st.rerun()
        
        # Add download button to header after analysis is loaded
        with col4:
            json_data, download_filename = create_download_data(analysis)
            st.download_button(
                label="📥 Export",
                data=json_data,
                file_name=download_filename,
                mime="application/json",
                help="Download complete analysis as JSON",
                use_container_width=True
            )
        
        # Render full analysis
        render_full_analysis(analysis)
        
        st.markdown("---")
        
        # Action buttons
        col1, col2, col3 = st.columns([1, 1, 4])
        
        with col1:
            if st.button("🗑️ Delete", use_container_width=True):
                if st.session_state.get("confirm_delete"):
                    try:
                        api_client.delete_analysis(analysis_id)
                        st.success("Analysis deleted!")
                        st.session_state["page"] = "analyses"
                        st.session_state["selected_analysis"] = None
                        st.session_state["refresh_analyses"] = True
                        st.session_state["confirm_delete"] = False
                        st.rerun()
                    except Exception as e:
                        st.error(f"Delete failed: {str(e)}")
                else:
                    st.session_state["confirm_delete"] = True
                    st.warning("Click delete again to confirm")
        
        with col2:
            if st.button("← Back", use_container_width=True):
                st.session_state["page"] = "analyses"
                st.session_state["selected_analysis"] = None
                st.rerun()
    
    except Exception as e:
        st.error(f"Error loading analysis: {str(e)}")
        # Don't logout on error, just show error and allow navigation
        if st.button("← Back to List"):
            st.session_state["page"] = "analyses"
            st.session_state["selected_analysis"] = None
            st.rerun()


def render_sidebar():
    """Render sidebar navigation."""
    with st.sidebar:
        st.title(f"{APP_ICON} {APP_TITLE}")
        
        if is_authenticated():
            st.markdown("---")
            
            # Navigation
            if st.button("🎙️ Upload Audio", use_container_width=True, 
                        type="primary" if st.session_state.get("page") == "upload" else "secondary"):
                st.session_state["page"] = "upload"
                st.rerun()
            
            if st.button("📋 My Analyses", use_container_width=True,
                        type="primary" if st.session_state.get("page") == "analyses" else "secondary"):
                st.session_state["page"] = "analyses"
                st.session_state["refresh_analyses"] = True
                st.rerun()
            
            # User menu
            render_user_menu()
            
            # Footer
            st.markdown("---")
            st.markdown("### About")
            st.markdown("AI-powered customer conversation analysis using LangGraph and Claude.")
            st.markdown("Version 1.0.0")


def main():
    """Main application logic."""
    # Get current page from session state - default to login
    page = st.session_state.get("page", "login")
    
    # Check if we're forcing login (e.g., after registration)
    force_login = st.session_state.get("force_login", False)
    
    # Check for query parameters
    query_params = st.query_params
    url_page = query_params.get("page", None)
    
    # If URL has ?page=home AND we're not forcing login, show landing page
    if url_page == "home" and not force_login and page in ["login", "register"]:
        render_landing_page()
        return
    
    # Landing page (accessible via ?page=home or session state)
    if page == "landing":
        render_landing_page()
        return
    
    # Auth pages (login/register)
    if page in ["login", "register"]:
        render_auth_page()
        return
    
    # Clear the force_login flag ONLY after successful authentication
    # (i.e., when we're past the auth pages)
    if force_login and is_authenticated():
        st.session_state["force_login"] = False
    
    # Check authentication for all other pages
    if not is_authenticated():
        st.session_state["page"] = "login"
        st.rerun()
        return
    
    # Render sidebar
    render_sidebar()
    
    # Route to appropriate page
    if page == "upload":
        render_upload_page()
    elif page == "analyses":
        render_analyses_list_page()
    elif page == "analysis_detail":
        render_analysis_detail_page()
    else:
        render_upload_page()


if __name__ == "__main__":
    main()
