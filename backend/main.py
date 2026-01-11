"""
Main FastAPI application for Customer Engagement Analyzer.
"""

import os
import sys
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    # Load .env file from parent directory
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    load_dotenv(env_path)
except ImportError:
    pass  # dotenv not available, use system environment variables

# Add the parent directory to the path to import from backend
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.core.config import settings
from backend.core.firestore_db import init_firestore
from backend.core.database import create_tables, init_db
from backend.models.schemas import HealthResponse, ErrorResponse

# Conditionally select endpoints based on environment
if settings.local_development:
    from backend.api.endpoints import audio_analysis as selected_audio_analysis
    from backend.api.endpoints import auth as selected_auth
else:
    from backend.api.endpoints import firestore_audio_analysis as selected_audio_analysis
    from backend.api.endpoints import firestore_auth as selected_auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager with enhanced error handling for Cloud Run."""
    try:
        # Startup
        print(f"Starting {settings.app_name} v{settings.app_version}")
        print(f"Debug mode: {settings.debug}")
        print(f"Local development: {settings.local_development}")
        print(f"Environment: {'Cloud Run' if os.getenv('K_SERVICE') else 'Local'}")
        
        # Check important environment variables (non-fatal in local dev)
        important_vars = ["OPENAI_API_KEY", "SECRET_KEY"]
        for var in important_vars:
            value = getattr(settings, var.lower(), None)
            if value:
                print(f"✓ {var} is configured")
            else:
                print(f"⚠️  {var} is not set")
        
        # Ensure required directories exist with proper error handling
        dirs_to_create = [
            settings.upload_dir,
            settings.output_dir, 
            settings.local_storage_dir
        ]
        
        for directory in dirs_to_create:
            try:
                os.makedirs(directory, exist_ok=True)
                # Test write permissions
                test_file = os.path.join(directory, ".test_write")
                with open(test_file, 'w') as f:
                    f.write("test")
                os.remove(test_file)
                print(f"✓ Directory {directory} is ready and writable")
            except Exception as e:
                print(f"✗ Error with directory {directory}: {e}")
                raise
        
        # Set Google Cloud credentials if provided
        if settings.google_application_credentials:
            if os.path.exists(settings.google_application_credentials):
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.google_application_credentials
                print(f"✓ Google Cloud credentials set: {settings.google_application_credentials}")
            else:
                print(f"⚠️  Google Cloud credentials file not found: {settings.google_application_credentials}")
        
        # Set Google Cloud Project if provided
        if settings.google_cloud_project:
            os.environ["GOOGLE_CLOUD_PROJECT"] = settings.google_cloud_project
            print(f"✓ Google Cloud project set: {settings.google_cloud_project}")
        
        # Initialize SQL database tables and defaults
        try:
            create_tables()
            init_db()
            print("✓ SQL database initialized successfully")
        except Exception as e:
            print(f"✗ SQL database initialization failed: {e}")
        
        # Initialize Firestore database with error handling (non-fatal)
        try:
            await init_firestore()
            print("✓ Firestore initialized successfully")
        except Exception as e:
            print(f"✗ Firestore initialization failed: {e}")
            print("⚠️  Application will continue but Firestore features may not work")
            # Don't raise here - let the app start but log the issue
        
        print("🚀 Application startup completed successfully")
        yield
        
    except Exception as e:
        print(f"💥 Application startup failed: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        raise
    
    # Shutdown
    print("Shutting down application")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered sales conversation analysis from audio files with user authentication using Firestore",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins if not settings.debug else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for frontend
frontend_dist_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
if os.path.exists(frontend_dist_path):
    # Mount assets directory for frontend assets
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist_path, "assets")), name="assets")
    # Mount static files at root for other static content
    app.mount("/static", StaticFiles(directory=frontend_dist_path), name="static")

# Include routers
app.include_router(
    selected_auth.router,
    prefix="/api/auth",
    tags=["authentication"]
)

app.include_router(
    selected_audio_analysis.router,
    prefix="/api",
    tags=["audio-analysis"]
)

# Include debug router for troubleshooting
from backend.api.endpoints import debug
app.include_router(
    debug.router,
    prefix="/api/debug",
    tags=["debug"]
)


@app.get("/")
async def root():
    """Serve the frontend application."""
    frontend_dist_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
    index_file = os.path.join(frontend_dist_path, "index.html")
    
    if os.path.exists(index_file):
        return FileResponse(index_file)
    else:
        # Fallback to API info if frontend not built
        return {
            "message": "Customer Engagement Analyzer API",
            "version": settings.app_version,
            "status": "running",
            "endpoints": {
                "health": "/health",
                "docs": "/docs",
                "auth": {
                    "register": "/api/auth/register",
                    "login": "/api/auth/login",
                    "me": "/api/auth/me"
                },
                "analysis": {
                    "upload_audio": "/api/upload-audio",
                    "upload_from_url": "/api/upload-from-url",
                    "analyses": "/api/analyses"
                }
            },
            "documentation": "/docs"
        }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow(),
        version=settings.app_version
    )

@app.get("/debug")
async def debug_info():
    """Debug information endpoint for Cloud Run troubleshooting."""
    import platform
    
    debug_info = {
        "status": "running",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.app_version,
        "environment": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "is_cloud_run": bool(os.getenv('K_SERVICE')),
            "cloud_run_service": os.getenv('K_SERVICE'),
            "cloud_run_revision": os.getenv('K_REVISION'),
            "port": os.getenv('PORT', '8080')
        },
        "configuration": {
            "debug": settings.debug,
            "local_development": settings.local_development,
            "upload_dir": settings.upload_dir,
            "max_file_size": settings.max_file_size,
            "allowed_extensions": settings.allowed_audio_extensions_list
        },
        "services": {
            "openai_configured": bool(settings.openai_api_key),
            "deepgram_configured": bool(getattr(settings, 'deepgram_api_key', None)),
            "anthropic_configured": bool(getattr(settings, 'anthropic_api_key', None)),
            "gcs_configured": bool(settings.google_application_credentials),
            "firestore_configured": bool(settings.google_cloud_project)
        },
        "directories": {}
    }
    
    # Check directory status
    for dir_name in [settings.upload_dir, settings.output_dir, settings.local_storage_dir]:
        try:
            exists = os.path.exists(dir_name)
            writable = os.access(dir_name, os.W_OK) if exists else False
            debug_info["directories"][dir_name] = {
                "exists": exists,
                "writable": writable,
                "absolute_path": os.path.abspath(dir_name)
            }
        except Exception as e:
            debug_info["directories"][dir_name] = {"error": str(e)}
    
    return debug_info


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.debug else None,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# Catch-all route for frontend routing (React Router)
@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    """Serve frontend for any route that doesn't match API endpoints."""
    # Skip API routes
    if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("health"):
        raise HTTPException(status_code=404, detail="Not found")
    
    frontend_dist_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
    index_file = os.path.join(frontend_dist_path, "index.html")
    
    if os.path.exists(index_file):
        return FileResponse(index_file)
    else:
        raise HTTPException(status_code=404, detail="Frontend not found")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )

