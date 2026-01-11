"""
Landing page with feature showcase.
"""

import streamlit as st
from streamlit_app.config import APP_TITLE, APP_ICON


def render_landing_page():
    """Render the landing page with feature carousel."""
    
    # Custom CSS for landing page
    st.markdown("""
    <style>
    .landing-hero {
        text-align: center;
        padding: 3rem 2rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 20px;
        margin-bottom: 3rem;
        color: white;
        box-shadow: 0 10px 40px rgba(0,0,0,0.2);
    }
    .landing-hero h1 {
        font-size: 3.5rem;
        font-weight: 800;
        margin-bottom: 1rem;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
    }
    .landing-hero p {
        font-size: 1.5rem;
        margin-bottom: 2rem;
        opacity: 0.95;
    }
    .feature-card {
        background: white;
        padding: 2rem;
        border-radius: 15px;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        margin-bottom: 2rem;
        border: 2px solid #f0f0f0;
        transition: transform 0.3s, box-shadow 0.3s;
        height: 100%;
    }
    .feature-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 8px 25px rgba(0,0,0,0.15);
        border-color: #667eea;
    }
    .feature-icon {
        font-size: 3.5rem;
        margin-bottom: 1rem;
        display: block;
    }
    .feature-title {
        font-size: 1.5rem;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 1rem;
    }
    .feature-description {
        font-size: 1rem;
        color: #4b5563;
        line-height: 1.6;
    }
    .cta-button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem 3rem;
        border-radius: 50px;
        font-size: 1.2rem;
        font-weight: 700;
        border: none;
        cursor: pointer;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
        transition: transform 0.2s, box-shadow 0.2s;
    }
    .cta-button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.6);
    }
    .stats-section {
        background: #f9fafb;
        padding: 3rem 2rem;
        border-radius: 15px;
        margin: 3rem 0;
        text-align: center;
    }
    .stat-item {
        text-align: center;
    }
    .stat-number {
        font-size: 3rem;
        font-weight: 800;
        color: #667eea;
        margin-bottom: 0.5rem;
    }
    .stat-label {
        font-size: 1.1rem;
        color: #6b7280;
        font-weight: 600;
    }
    .benefit-section {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
        padding: 3rem 2rem;
        border-radius: 15px;
        margin: 3rem 0;
    }
    .benefit-item {
        display: flex;
        align-items: start;
        margin-bottom: 1.5rem;
        background: white;
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }
    .benefit-icon {
        font-size: 2rem;
        margin-right: 1rem;
        min-width: 50px;
    }
    .benefit-text {
        flex: 1;
    }
    .benefit-title {
        font-size: 1.2rem;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 0.5rem;
    }
    .benefit-desc {
        font-size: 1rem;
        color: #4b5563;
        line-height: 1.5;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Hero Section
    st.markdown(f"""
    <div class="landing-hero">
        <h1>🎙️ {APP_TITLE}</h1>
        <p>Transform Your Customer Conversations into Actionable Intelligence</p>
        <p style="font-size: 1.1rem; opacity: 0.9;">
            AI-powered conversation analysis using LangGraph and Claude
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # CTA Buttons
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("🚀 Get Started - Sign Up", type="primary", use_container_width=True, key="cta_signup"):
            # Clear query params and go to register
            st.query_params.clear()
            st.session_state["page"] = "register"
            st.session_state["force_login"] = True  # Prevent redirect back to home
            st.rerun()
        
        st.markdown("<div style='text-align: center; margin-top: 1rem;'>", unsafe_allow_html=True)
        if st.button("Already have an account? Sign In", use_container_width=True, key="cta_login"):
            # Clear query params and go to login
            st.query_params.clear()
            st.session_state["page"] = "login"
            st.session_state["force_login"] = True  # Prevent redirect back to home
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Stats Section
    st.markdown("""
    <div class="stats-section">
        <h2 style="margin-bottom: 2rem; color: #1f2937;">Trusted by Sales Teams Worldwide</h2>
    </div>
    """, unsafe_allow_html=True)
    
    stat_col1, stat_col2, stat_col3, stat_col4 = st.columns(4)
    with stat_col1:
        st.markdown("""
        <div class="stat-item">
            <div class="stat-number">95%</div>
            <div class="stat-label">Accuracy</div>
        </div>
        """, unsafe_allow_html=True)
    
    with stat_col2:
        st.markdown("""
        <div class="stat-item">
            <div class="stat-number">10x</div>
            <div class="stat-label">Faster Analysis</div>
        </div>
        """, unsafe_allow_html=True)
    
    with stat_col3:
        st.markdown("""
        <div class="stat-item">
            <div class="stat-number">24/7</div>
            <div class="stat-label">Always Available</div>
        </div>
        """, unsafe_allow_html=True)
    
    with stat_col4:
        st.markdown("""
        <div class="stat-item">
            <div class="stat-number">∞</div>
            <div class="stat-label">Scalability</div>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Features Section with Carousel
    st.markdown("## ✨ Powerful Features")
    st.markdown("### Discover what makes our platform the #1 choice for conversation analysis")
    
    # Feature showcase tabs
    features = [
        {
            "name": "Sentiment Analysis",
            "icon": "😊",
            "description": "Advanced AI-powered sentiment detection that analyzes the emotional tone of conversations, identifying positive, negative, and neutral sentiments with context-aware accuracy.",
            "benefits": ["Real-time emotion tracking", "Context-aware analysis", "Trend identification"]
        },
        {
            "name": "Agent Effectiveness Score",
            "icon": "⭐",
            "description": "Comprehensive scoring system that evaluates agent performance based on communication skills, problem resolution, customer satisfaction, and adherence to best practices.",
            "benefits": ["Performance benchmarking", "Coaching insights", "Quality assurance"]
        },
        {
            "name": "Key Phrases Extraction",
            "icon": "🔑",
            "description": "Automatically identifies and extracts critical phrases, keywords, and topics from conversations, highlighting what matters most to your customers.",
            "benefits": ["Topic identification", "Trend analysis", "Content summarization"]
        },
        {
            "name": "Sales Opportunities",
            "icon": "💰",
            "description": "Intelligent detection of upsell, cross-sell, and new business opportunities mentioned during conversations, helping you never miss a revenue opportunity.",
            "benefits": ["Revenue optimization", "Opportunity tracking", "Pipeline enhancement"]
        },
        {
            "name": "Customer Pain Points",
            "icon": "🎯",
            "description": "Identifies customer frustrations, concerns, and challenges, enabling proactive problem-solving and improved product development.",
            "benefits": ["Issue resolution", "Product improvement", "Customer satisfaction"]
        },
        {
            "name": "Competitor Mentions",
            "icon": "🏢",
            "description": "Tracks and analyzes competitor references in conversations, providing valuable market intelligence and competitive positioning insights.",
            "benefits": ["Competitive intelligence", "Market positioning", "Strategy refinement"]
        },
        {
            "name": "Call Engagement",
            "icon": "📊",
            "description": "Measures conversation engagement levels, participation rates, and interaction quality to optimize communication strategies.",
            "benefits": ["Engagement metrics", "Quality scoring", "Training opportunities"]
        },
        {
            "name": "Recommendations",
            "icon": "💡",
            "description": "AI-generated actionable recommendations for improving conversation outcomes, customer satisfaction, and sales effectiveness.",
            "benefits": ["Personalized coaching", "Best practices", "Continuous improvement"]
        },
        {
            "name": "Actionable Insights",
            "icon": "✅",
            "description": "Clear, prioritized action items with assignments and timelines, turning analysis into concrete steps for improvement.",
            "benefits": ["Task management", "Accountability", "Results tracking"]
        }
    ]
    
    # Create tabs for feature carousel
    feature_tabs = st.tabs([f"{f['icon']} {f['name']}" for f in features])
    
    for idx, (tab, feature) in enumerate(zip(feature_tabs, features)):
        with tab:
            col1, col2 = st.columns([1, 2])
            
            with col1:
                st.markdown(f"""
                <div class="feature-card">
                    <span class="feature-icon">{feature['icon']}</span>
                    <div class="feature-title">{feature['name']}</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                st.markdown(f"""
                <div class="feature-card">
                    <div class="feature-description">
                        {feature['description']}
                    </div>
                    <div style="margin-top: 1.5rem;">
                        <strong style="color: #667eea;">Key Benefits:</strong>
                        <ul style="margin-top: 0.5rem; color: #4b5563;">
                            {"".join([f"<li>{benefit}</li>" for benefit in feature['benefits']])}
                        </ul>
                    </div>
                </div>
                """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Benefits Section
    st.markdown("""
    <div class="benefit-section">
        <h2 style="text-align: center; margin-bottom: 2rem; color: #1f2937;">Why Choose Our Platform?</h2>
    </div>
    """, unsafe_allow_html=True)
    
    benefits = [
        {
            "icon": "🚀",
            "title": "Instant Insights",
            "desc": "Get comprehensive analysis in minutes, not hours. Upload your audio, and our AI does the rest."
        },
        {
            "icon": "🎯",
            "title": "Actionable Intelligence",
            "desc": "Not just data, but specific recommendations and action items to improve your results."
        },
        {
            "icon": "🔒",
            "title": "Secure & Private",
            "desc": "Enterprise-grade security with Google Cloud infrastructure. Your data stays confidential."
        },
        {
            "icon": "📈",
            "title": "Continuous Learning",
            "desc": "AI models that improve over time, learning from patterns to provide better insights."
        },
        {
            "icon": "🌐",
            "title": "Multi-Format Support",
            "desc": "Upload audio files, URLs, or text transcripts. We handle all major audio formats."
        },
        {
            "icon": "⚡",
            "title": "Lightning Fast",
            "desc": "Powered by Claude AI and advanced transcription services for rapid, accurate analysis."
        }
    ]
    
    for benefit in benefits:
        st.markdown(f"""
        <div class="benefit-item">
            <div class="benefit-icon">{benefit['icon']}</div>
            <div class="benefit-text">
                <div class="benefit-title">{benefit['title']}</div>
                <div class="benefit-desc">{benefit['desc']}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Final CTA
    st.markdown("""
    <div style="text-align: center; padding: 3rem 2rem; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 20px; color: white; margin-top: 3rem; margin-bottom: 3rem;">
        <h2 style="font-size: 2.5rem; margin-bottom: 1rem;">Ready to Transform Your Conversations?</h2>
        <p style="font-size: 1.2rem; margin-bottom: 2rem; opacity: 0.95;">
            Join teams worldwide using AI to unlock insights from every customer interaction
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Add spacing before button
    st.markdown("<br>", unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("🚀 Start Free Today", type="primary", use_container_width=True, key="final_cta"):
            # Clear query params and go to register
            st.query_params.clear()
            st.session_state["page"] = "register"
            st.session_state["force_login"] = True  # Prevent redirect back to home
            st.rerun()
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #6b7280; padding: 2rem;">
        <p>🎙️ Customer Engagement Analyzer | Powered by AI</p>
        <p style="font-size: 0.9rem; margin-top: 0.5rem;">
            © 2025 All rights reserved. | Privacy Policy | Terms of Service
        </p>
    </div>
    """, unsafe_allow_html=True)

