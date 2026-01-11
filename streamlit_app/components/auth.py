"""
Authentication components for login and registration.
"""

import streamlit as st
from streamlit_app.utils import (
    api_client,
    validate_email,
    validate_username,
    validate_password,
    set_auth_token,
    set_current_user
)


def render_login_form():
    """Render professional login form with modern styling."""
    
    # Show registration success message if flagged
    if st.session_state.get("show_registration_success", False):
        st.success("✅ Registration successful! Please login with your credentials.")
        st.session_state["show_registration_success"] = False
    
    # Add custom CSS for professional styling
    st.markdown("""
    <style>
    .main-header {
        text-align: center;
        margin-bottom: 2rem;
    }
    .main-header h1 {
        color: #1f2937;
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0.5rem;
    }
    .main-header p {
        color: #6b7280;
        font-size: 1.1rem;
        margin-bottom: 0;
    }
    .login-container {
        max-width: 400px;
        margin: 0 auto;
        padding: 2rem;
        background: white;
        border-radius: 12px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
        border: 1px solid #e5e7eb;
    }
    .form-title {
        text-align: center;
        color: #1f2937;
        font-size: 1.5rem;
        font-weight: 600;
        margin-bottom: 1.5rem;
        background: none;
        border: none;
        box-shadow: none;
        padding: 0;
    }
    .input-container {
        margin-bottom: 1.5rem;
    }
    .input-label {
        display: block;
        color: #374151;
        font-weight: 500;
        margin-bottom: 0.5rem;
        font-size: 0.875rem;
    }
    .button-container {
        display: flex;
        gap: 1rem;
        margin-top: 1.5rem;
    }
    .primary-button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        padding: 0.75rem 1.5rem;
        border-radius: 8px;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.2s;
        flex: 1;
    }
    .secondary-button {
        background: #f3f4f6;
        color: #374151;
        border: 1px solid #d1d5db;
        padding: 0.75rem 1.5rem;
        border-radius: 8px;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.2s;
        flex: 1;
    }
    .primary-button:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
    }
    .secondary-button:hover {
        background: #e5e7eb;
        transform: translateY(-1px);
    }
    .welcome-section {
        text-align: center;
        margin-bottom: 3rem;
        padding: 2rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 12px;
    }
    .welcome-section h2 {
        margin: 0 0 0.5rem 0;
        font-size: 2rem;
        font-weight: 700;
    }
    .welcome-section p {
        margin: 0;
        font-size: 1.1rem;
        opacity: 0.9;
    }
    .feature-list {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 1rem;
        margin-top: 2rem;
    }
    .feature-item {
        text-align: center;
        padding: 1rem;
        background: #f8fafc;
        border-radius: 8px;
        border: 1px solid #e2e8f0;
    }
    .feature-icon {
        font-size: 2rem;
        margin-bottom: 0.5rem;
    }
    .feature-title {
        font-weight: 600;
        color: #1f2937;
        margin-bottom: 0.25rem;
    }
    .feature-desc {
        color: #6b7280;
        font-size: 0.875rem;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Welcome section
    st.markdown("""
    <div class="welcome-section">
        <h2>🎯 Customer Engagement Analyzer</h2>
        <p>AI-powered customer conversation analysis using LangGraph and Claude models</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Features section
    st.markdown("""
    <div class="feature-list">
        <div class="feature-item">
            <div class="feature-icon">🎤</div>
            <div class="feature-title">Audio Analysis</div>
            <div class="feature-desc">Upload and analyze sales calls</div>
        </div>
        <div class="feature-item">
            <div class="feature-icon">📊</div>
            <div class="feature-title">Smart Insights</div>
            <div class="feature-desc">AI-powered conversation analysis</div>
        </div>
        <div class="feature-item">
            <div class="feature-icon">📈</div>
            <div class="feature-title">Performance Tracking</div>
            <div class="feature-desc">Monitor sales effectiveness</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Login form title
    st.markdown("""
    <div class="form-title">🔐 Sign In</div>
    """, unsafe_allow_html=True)
    
    # Login form (using Streamlit's native form styling)
    with st.form("login_form", clear_on_submit=False):
        username = st.text_input("Username", key="login_username", placeholder="Enter your username")
        password = st.text_input("Password", type="password", key="login_password", placeholder="Enter your password")
        
        col1, col2 = st.columns([1, 1])
        with col1:
            submit = st.form_submit_button("🚀 Login", use_container_width=True, type="primary")
        with col2:
            register = st.form_submit_button("📝 Register", use_container_width=True)
        
        if submit:
            if not username or not password:
                st.error("Please enter both username and password")
                return None
            
            try:
                with st.spinner("🔐 Authenticating..."):
                    response = api_client.login(username, password)
                    
                    if "access_token" in response:
                        set_auth_token(response["access_token"])
                        
                        # Get user information
                        user_info = api_client.get_current_user()
                        set_current_user(user_info)
                        
                        # Clear query parameters and go to upload page
                        st.query_params.clear()
                        st.session_state["page"] = "upload"
                        
                        st.success("✅ Login successful! Welcome back!")
                        st.rerun()
                    else:
                        st.error("❌ Login failed. Please check your credentials.")
            except Exception as e:
                st.error(f"❌ Login error: {str(e)}")
        
        if register:
            st.query_params.clear()
            st.session_state["page"] = "register"
            st.rerun()


def render_register_form():
    """Render registration form."""
    st.markdown("### 📝 Register")
    st.markdown("---")
    
    with st.form("register_form", clear_on_submit=False):
        username = st.text_input("Username", key="register_username")
        email = st.text_input("Email", key="register_email")
        full_name = st.text_input("Full Name (Optional)", key="register_full_name")
        password = st.text_input("Password", type="password", key="register_password")
        password_confirm = st.text_input("Confirm Password", type="password", key="register_password_confirm")
        
        col1, col2 = st.columns([1, 1])
        with col1:
            submit = st.form_submit_button("Register", use_container_width=True, type="primary")
        with col2:
            login = st.form_submit_button("Login Instead", use_container_width=True)
        
        if submit:
            # Validate inputs
            errors = []
            
            is_valid, error = validate_username(username)
            if not is_valid:
                errors.append(error)
            
            is_valid, error = validate_email(email)
            if not is_valid:
                errors.append(error)
            
            is_valid, error = validate_password(password)
            if not is_valid:
                errors.append(error)
            
            if password != password_confirm:
                errors.append("Passwords do not match")
            
            if errors:
                for error in errors:
                    st.error(error)
                return None
            
            try:
                with st.spinner("Creating account..."):
                    response = api_client.register(
                        username=username,
                        email=email,
                        password=password,
                        full_name=full_name
                    )
                    
                    # Clear query parameters FIRST
                    st.query_params.clear()
                    st.session_state["page"] = "login"
                    st.session_state["force_login"] = True  # Flag to prevent home page redirect
                    st.session_state["show_registration_success"] = True  # Show success message after redirect
                    
                    st.rerun()
            except Exception as e:
                st.error(f"Registration error: {str(e)}")
        
        if login:
            st.query_params.clear()
            st.session_state["page"] = "login"
            st.rerun()


def render_user_menu():
    """Render user menu in sidebar."""
    from streamlit_app.utils import get_current_user, logout
    
    user = get_current_user()
    if user:
        with st.sidebar:
            st.markdown("---")
            st.markdown(f"**👤 {user.get('full_name') or user.get('username')}**")
            st.markdown(f"*{user.get('email')}*")
            
            if st.button("🚪 Logout", use_container_width=True):
                logout()
