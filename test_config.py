#!/usr/bin/env python3
"""
Test configuration and imports for the refactored application.
"""

import sys
import os

# Add the app directory to Python path
sys.path.insert(0, '/home/ubuntu/customer-engagement-analyzer-streamlit')

def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")
    
    try:
        # Test backend imports
        print("✓ Testing backend imports...")
        from backend.core import config
        from backend.agents import sales_analysis_agent
        from backend.models import schemas
        print("  ✓ Backend imports successful")
        
        # Test streamlit app imports
        print("✓ Testing streamlit_app imports...")
        from streamlit_app import config as st_config
        from streamlit_app.utils import api_client, session, validators
        from streamlit_app.components import auth, upload, results, charts
        print("  ✓ Streamlit app imports successful")
        
        print("\n✅ All imports successful!")
        return True
        
    except Exception as e:
        print(f"\n❌ Import failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def check_file_structure():
    """Check that all required files exist."""
    print("\nChecking file structure...")
    
    required_files = [
        "app.py",
        "Dockerfile",
        "docker-compose.yml",
        "requirements.txt",
        "supervisord.conf",
        ".env",
        "README.md",
        "backend/main.py",
        "backend/agents/sales_analysis_agent.py",
        "streamlit_app/config.py",
        "streamlit_app/utils/api_client.py",
        "streamlit_app/components/auth.py",
        "streamlit_app/components/upload.py",
        "streamlit_app/components/results.py",
    ]
    
    missing_files = []
    for file_path in required_files:
        full_path = f"/home/ubuntu/customer-engagement-analyzer-streamlit/{file_path}"
        if os.path.exists(full_path):
            print(f"  ✓ {file_path}")
        else:
            print(f"  ✗ {file_path} - MISSING")
            missing_files.append(file_path)
    
    if missing_files:
        print(f"\n❌ Missing {len(missing_files)} files")
        return False
    else:
        print("\n✅ All required files present")
        return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("Customer Engagement Analyzer - Configuration Test")
    print("=" * 60)
    print()
    
    structure_ok = check_file_structure()
    imports_ok = test_imports()
    
    print("\n" + "=" * 60)
    if structure_ok and imports_ok:
        print("✅ ALL TESTS PASSED")
        print("=" * 60)
        return 0
    else:
        print("❌ SOME TESTS FAILED")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
