"""
API client for communicating with FastAPI backend.
"""

import requests
from typing import Dict, Any, Optional, List
import streamlit as st
from streamlit_app.config import API_BASE_URL, SESSION_TOKEN


class APIClient:
    """Client for interacting with the FastAPI backend."""
    
    def __init__(self, base_url: str = API_BASE_URL):
        self.base_url = base_url.rstrip("/")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers with authentication token if available."""
        headers = {"Content-Type": "application/json"}
        
        if SESSION_TOKEN in st.session_state:
            token = st.session_state[SESSION_TOKEN]
            headers["Authorization"] = f"Bearer {token}"
        
        return headers
    
    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """Handle API response and raise appropriate errors."""
        try:
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code == 401:
                # Clear session on authentication error
                if SESSION_TOKEN in st.session_state:
                    del st.session_state[SESSION_TOKEN]
                # Try to surface backend error detail if present
                try:
                    detail = response.json().get("detail")
                except Exception:
                    detail = None
                raise Exception(f"Authentication failed. {detail or ''}".strip())
            
            try:
                error_data = response.json()
                error_message = error_data.get("detail") or error_data.get("error") or str(e)
            except Exception:
                error_message = str(e)
            
            raise Exception(f"API Error: {error_message}")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network Error: {str(e)}")
    
    # Authentication endpoints
    
    def register(self, username: str, email: str, password: str, full_name: str = "") -> Dict[str, Any]:
        """Register a new user."""
        url = f"{self.base_url}/api/auth/register"
        data = {
            "username": username,
            "email": email,
            "password": password,
            "full_name": full_name
        }
        response = requests.post(url, json=data)
        return self._handle_response(response)
    
    def login(self, username: str, password: str) -> Dict[str, Any]:
        """Login and get access token."""
        url = f"{self.base_url}/api/auth/login"
        data = {
            "username": username,
            "password": password
        }
        response = requests.post(url, json=data)
        return self._handle_response(response)
    
    def get_current_user(self) -> Dict[str, Any]:
        """Get current user information."""
        url = f"{self.base_url}/api/auth/me"
        response = requests.get(url, headers=self._get_headers())
        return self._handle_response(response)
    
    # Analysis endpoints
    
    def get_upload_url(self, filename: str, file_size: int, content_type: str, custom_filename: Optional[str] = None) -> Dict[str, Any]:
        """Get signed URL for direct GCS upload."""
        url = f"{self.base_url}/api/get-upload-url"
        data = {
            "filename": filename,
            "file_size": file_size,
            "content_type": content_type,
            "custom_filename": custom_filename
        }
        response = requests.post(url, json=data, headers=self._get_headers())
        return self._handle_response(response)
    
    def confirm_upload(self, analysis_id: str) -> Dict[str, Any]:
        """Confirm upload and start background processing."""
        url = f"{self.base_url}/api/confirm-upload/{analysis_id}"
        response = requests.post(url, headers=self._get_headers())
        return self._handle_response(response)
    
    def upload_from_url(self, audio_url: str, custom_filename: Optional[str] = None,
                       context_text: Optional[str] = None) -> Dict[str, Any]:
        """Upload audio from URL."""
        url = f"{self.base_url}/api/upload-from-url"
        data = {
            "url": audio_url,
            "custom_filename": custom_filename,
            "context_text": context_text
        }
        response = requests.post(url, json=data, headers=self._get_headers())
        return self._handle_response(response)
    
    def upload_from_text(self, transcript_text: str, custom_filename: Optional[str] = None,
                        context_text: Optional[str] = None) -> Dict[str, Any]:
        """Upload text transcription directly."""
        url = f"{self.base_url}/api/upload-from-text"
        data = {
            "transcript": transcript_text,
            "custom_filename": custom_filename,
            "context_text": context_text
        }
        response = requests.post(url, json=data, headers=self._get_headers())
        return self._handle_response(response)
    
    def get_analyses(self, skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """Get list of user's analyses with optimized caching."""
        url = f"{self.base_url}/api/analyses"
        params = {"skip": skip, "limit": limit}
        
        try:
            response = requests.get(url, params=params, headers=self._get_headers(), timeout=30)
            data = self._handle_response(response)
            # Backend returns an object with 'analyses', 'total', 'page', 'per_page'
            return data.get("analyses", [])
        except requests.exceptions.Timeout:
            raise Exception("Request timed out. Please try again.")
        except requests.exceptions.ConnectionError:
            raise Exception("Connection error. Please check your internet connection.")
        except Exception as e:
            raise Exception(f"Failed to load analyses: {str(e)}")
    
    def get_analysis(self, analysis_id: str) -> Dict[str, Any]:
        """Get specific analysis by ID."""
        url = f"{self.base_url}/api/analysis/{analysis_id}"
        response = requests.get(url, headers=self._get_headers())
        return self._handle_response(response)
    
    def delete_analysis(self, analysis_id: str) -> Dict[str, Any]:
        """Delete an analysis."""
        url = f"{self.base_url}/api/analysis/{analysis_id}"
        response = requests.delete(url, headers=self._get_headers())
        return self._handle_response(response)
    
    def get_user_stats(self) -> Dict[str, Any]:
        """Get user statistics with optimized caching."""
        url = f"{self.base_url}/api/user-stats"
        
        try:
            response = requests.get(url, headers=self._get_headers(), timeout=15)
            return self._handle_response(response)
        except requests.exceptions.Timeout:
            raise Exception("Request timed out. Please try again.")
        except requests.exceptions.ConnectionError:
            raise Exception("Connection error. Please check your internet connection.")
        except Exception as e:
            raise Exception(f"Failed to load user statistics: {str(e)}")
    
    def health_check(self) -> Dict[str, Any]:
        """Check API health."""
        url = f"{self.base_url}/health"
        response = requests.get(url)
        return self._handle_response(response)


# Global API client instance
api_client = APIClient()
