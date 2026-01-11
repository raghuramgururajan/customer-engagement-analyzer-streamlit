"""
File upload components.
"""

import streamlit as st
import requests
from typing import Optional
from loguru import logger
from streamlit_app.utils import (
    api_client,
    validate_audio_file,
    validate_text_file,
    validate_url,
    format_file_size
)


def render_audio_upload():
    """Render audio file upload interface."""
    st.markdown("### 🎙️ Upload Audio File")
    
    # Add informational note about supported formats and size
    st.info("📌 **Supported formats:** MP3, WAV, M4A, FLAC, OGG, AAC | **Max file size:** 20 MB")
    
    uploaded_file = st.file_uploader(
        "Choose an audio file",
        type=["mp3", "wav", "m4a", "flac", "ogg", "aac"],
        help="Upload an audio file of a sales conversation for analysis"
    )
    
    custom_filename = st.text_input(
        "Custom Filename (Optional)",
        placeholder="Enter a custom name for this analysis",
        help="Give this analysis a memorable name"
    )
    
    # Context upload section
    st.markdown("### 📋 Upload Context for Audio")
    context_file = st.file_uploader(
        "Context File (Optional)",
        type=["txt", "md", "csv", "pdf"],
        help="Upload additional context information"
    )
    
    if uploaded_file:
        # Display file info
        file_size = len(uploaded_file.getvalue())
        st.info(f"📄 **{uploaded_file.name}** ({format_file_size(file_size)})")
        
        # Validate file
        is_valid, error = validate_audio_file(uploaded_file.name, file_size)
        if not is_valid:
            st.error(error)
            return None
        
        # Process context file if provided
        context_text = None
        if context_file:
            context_size = len(context_file.getvalue())
            is_valid, error = validate_text_file(context_file.name, context_size)
            if not is_valid:
                st.warning(f"Context file error: {error}")
            else:
                try:
                    context_text = context_file.getvalue().decode("utf-8")
                    st.success(f"✅ Context file loaded: {context_file.name}")
                except Exception as e:
                    st.warning(f"Could not read context file: {str(e)}")
        
        if st.button("🚀 Upload and Analyze", type="primary", use_container_width=True):
            return upload_audio_file(uploaded_file, custom_filename, context_text)
    
    return None


def render_url_upload():
    """Render URL upload interface."""
    st.markdown("### 🔗 Upload from URL")
    
    # Add informational note about supported formats and size
    st.info("📌 **Supported formats:** MP3, WAV, M4A, FLAC, OGG, AAC | **Max file size:** 20 MB")
    
    audio_url = st.text_input(
        "Audio File URL",
        placeholder="https://example.com/audio.mp3",
        help="Enter the URL of an audio file to analyze"
    )
    
    custom_filename = st.text_input(
        "Custom Filename (Optional)",
        placeholder="Enter a custom name for this analysis",
        help="Give this analysis a memorable name",
        key="url_custom_filename"
    )
    
    context_text = st.text_area(
        "Context Information (Optional)",
        placeholder="Enter any additional context about this conversation...",
        help="Provide background information to improve analysis",
        height=100
    )
    
    if audio_url:
        is_valid, error = validate_url(audio_url)
        if not is_valid:
            st.error(error)
            return None
        
        if st.button("🚀 Upload and Analyze", type="primary", use_container_width=True, key="url_upload_btn"):
            return upload_from_url(audio_url, custom_filename, context_text or None)
    
    return None


def render_text_upload():
    """Render text transcription upload interface."""
    st.markdown("### 📝 Upload Text Transcription")
    
    transcript_text = st.text_area(
        "Paste your conversation transcript",
        placeholder="Enter the full transcript of your sales conversation here...",
        help="Paste the complete transcript of your sales conversation for analysis",
        height=200
    )
    
    custom_filename = st.text_input(
        "Custom Filename (Optional)",
        placeholder="Enter a custom name for this analysis",
        help="Give this analysis a memorable name",
        key="text_custom_filename"
    )
    
    context_text = st.text_area(
        "Context Information (Optional)",
        placeholder="Enter any additional context about this conversation...",
        help="Provide background information to improve analysis",
        height=100,
        key="text_context"
    )
    
    if transcript_text and len(transcript_text.strip()) > 50:
        if st.button("🚀 Analyze Transcription", type="primary", use_container_width=True, key="text_upload_btn"):
            return upload_from_text(transcript_text.strip(), custom_filename, context_text or None)
    elif transcript_text:
        st.warning("Please enter a longer transcript (at least 50 characters)")
    
    return None


def upload_audio_file(file, custom_filename: Optional[str], context_text: Optional[str]):
    """Upload audio file to backend."""
    try:
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Step 1: Get signed upload URL
        status_text.text("Getting upload URL...")
        progress_bar.progress(10)
        
        # Derive a correct MIME type for signing and upload
        import mimetypes
        ext = file.name.split('.')[-1].lower()
        guessed = mimetypes.guess_type(file.name)[0]
        # Fallback map for common audio extensions
        fallback_types = {
            "mp3": "audio/mpeg",
            "wav": "audio/wav",
            "m4a": "audio/mp4",
            "flac": "audio/flac",
            "ogg": "audio/ogg",
            "aac": "audio/aac",
        }
        content_type = guessed or fallback_types.get(ext, "application/octet-stream")
        upload_url_response = api_client.get_upload_url(file.name, len(file_data := file.getvalue()), content_type, custom_filename)
        
        if "upload_url" not in upload_url_response:
            raise Exception("Failed to get upload URL")
        
        upload_url = upload_url_response["upload_url"]
        gcs_file_path = upload_url_response.get("gcs_path") or upload_url_response.get("gcs_file_path")
        analysis_id = upload_url_response.get("analysis_id")
        
        # Step 2: Upload file to storage (GCS or local)
        status_text.text("Uploading file to storage...")
        progress_bar.progress(30)
        
        # file_data already read above
        
        # Upload to GCS
        headers = {"Content-Type": content_type}
        try:
            upload_response = requests.put(upload_url, data=file_data, headers=headers, timeout=120)
            upload_response.raise_for_status()
        except Exception as put_err:
            # Surface detailed error info
            err_text = getattr(put_err, "response", None).text if hasattr(put_err, "response") and put_err.response is not None else ""
            raise Exception(f"Storage upload failed ({getattr(put_err, 'response', None).status_code if hasattr(put_err, 'response') and put_err.response is not None else 'n/a'}): {err_text}")
        
        # Step 3: Confirm upload to trigger backend processing
        status_text.text("Confirming upload and starting analysis...")
        progress_bar.progress(60)
        result = api_client.confirm_upload(analysis_id)
        
        # Track this analysis as processing
        from streamlit_app.utils.session import add_processing_analysis
        add_processing_analysis(analysis_id)
        
        progress_bar.progress(100)
        status_text.text("Analysis started!")
        
        st.success("✅ Audio uploaded and analysis started! Check 'My Analyses' to monitor progress.")
        return result
        
    except Exception as e:
        st.error(f"Upload failed: {str(e)}")
        return None


def upload_from_url(url: str, custom_filename: Optional[str], context_text: Optional[str]):
    """Upload audio from URL."""
    try:
        with st.spinner("Downloading and analyzing audio from URL..."):
            result = api_client.upload_from_url(
                audio_url=url,
                custom_filename=custom_filename,
                context_text=context_text
            )
        
        st.success("✅ Audio downloaded and analyzed successfully!")
        return result
        
    except Exception as e:
        st.error(f"Upload failed: {str(e)}")
        return None


def upload_from_text(transcript: str, custom_filename: Optional[str], context_text: Optional[str]):
    """Upload text transcription."""
    try:
        with st.spinner("Analyzing transcription..."):
            result = api_client.upload_from_text(
                transcript_text=transcript,
                custom_filename=custom_filename,
                context_text=context_text
            )
        
        st.success("✅ Transcription analyzed successfully!")
        return result
        
    except Exception as e:
        st.error(f"Analysis failed: {str(e)}")
        return None


