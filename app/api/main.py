import logging
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import HTMLResponse # Removed RedirectResponse, not used
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
from typing import Optional
import os # For os.getcwd() in logging

# Import settings first to ensure .env is loaded before other modules that might need os.environ
from app.config import settings
from app.core.gcs_utils import list_files_and_folders, get_item_details
from app.core.models import StorageItem # StorageItem still used for type hint
import datetime # Import datetime

# Configure logging (can be further customized based on settings.DEBUG)
logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO)
logger = logging.getLogger(__name__)

# --- Application Setup ---
app = FastAPI(title=settings.APP_NAME, debug=settings.DEBUG)

# Determine base path for static files and templates
# Should resolve to the 'app' directory if main.py is in app/api/
BASE_DIR = Path(__file__).resolve().parent.parent
logger.info(f"BASE_DIR determined as: {BASE_DIR}")

# Mount static files
static_path = BASE_DIR / "static"
if not static_path.exists():
    # Fallback for different execution contexts (e.g. if CWD is project root)
    alt_static_path = Path.cwd() / "app" / "static"
    if alt_static_path.exists():
        static_path = alt_static_path
    else:
        logger.error(f"Static directory not found at {static_path} or {alt_static_path}. Static files may not be served.")
        # Depending on strictness, could raise an error. For now, log and continue.
if static_path.exists():
    app.mount("/static", StaticFiles(directory=static_path), name="static")
    logger.info(f"Mounted static files from {static_path}")
else:
    logger.warning(f"Could not mount static files. Directory not found: {static_path}")


# Setup Jinja2 templates
templates_path = BASE_DIR / "templates"
if not templates_path.exists():
    alt_templates_path = Path.cwd() / "app" / "templates"
    if alt_templates_path.exists():
        templates_path = alt_templates_path
    else:
        logger.critical(f"Templates directory not found at {templates_path} or {alt_templates_path}. Application cannot render pages.")
        raise RuntimeError(f"Templates directory not found. Searched: {templates_path}, {alt_templates_path}")

templates = Jinja2Templates(directory=templates_path)
# Add datetime to Jinja2 globals
templates.env.globals["now"] = datetime.datetime.now
templates.env.globals["UTC"] = datetime.UTC # If you need to pass UTC timezone object
logger.info(f"Loaded Jinja2 templates from {templates_path} and added 'now', 'UTC' to globals.")


# --- Environment Variable Check (already handled by Pydantic settings) ---
# settings.GCS_BUCKET_NAME will raise an error on Settings() init if not set.
# Log this for confirmation:
logger.info(f"GCS Bucket for the application: {settings.GCS_BUCKET_NAME}")
if settings.GOOGLE_APPLICATION_CREDENTIALS:
    logger.info("GOOGLE_APPLICATION_CREDENTIALS path is set in config.")
elif not settings.DEBUG: # In non-debug (prod-like), ADC is expected if no explicit creds
    logger.info("GOOGLE_APPLICATION_CREDENTIALS path is not set. Relying on Application Default Credentials (ADC).")
else: # Debug mode and no explicit creds
    logger.warning("GOOGLE_APPLICATION_CREDENTIALS path is not set. Ensure ADC is configured for local development if this is not intended.")


# --- Helper Functions (get_base_url not strictly needed with url_for) ---

# --- API Routes ---
@app.get("/", response_class=HTMLResponse, name="root")
async def list_gcs_path_view(
    request: Request,
    p: str = Query("", description="The GCS path (prefix) to browse. Do not include bucket name."), # Removed alias
    search: Optional[str] = Query(None, description="Search query for files within the current path or globally if path is empty.")
):
    """
    Main page to display folders and files from GCS.
    Uses settings.GCS_BUCKET_NAME.
    """
    # GCS_BUCKET_NAME is now guaranteed by settings object or app would fail at startup
    try:
        normalized_path = p.strip('/') # Use 'p' internally
        logger.info(f"Listing path: '{normalized_path}', search: '{search}' in bucket: {settings.GCS_BUCKET_NAME}")

        listing_data = list_files_and_folders(
            prefix=normalized_path,
            # bucket_name is implicitly settings.GCS_BUCKET_NAME via gcs_utils default
            search_query=search
        )

        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                # "request": request, # Now passed as a direct argument
                "listing_data": listing_data, # Contains gcs_bucket_name
                "current_path_for_form": normalized_path, # This is for the search form's hidden input
                "search_query": search,
                "gcs_bucket_name": settings.GCS_BUCKET_NAME # Explicitly pass for base.html title
            },
        )
    except Exception as e:
        logger.error(f"Error listing GCS path '{p}' with search '{search}': {e}", exc_info=True) # Use 'p' in log
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context={
                # "request": request,
                "error_message": f"Could not list contents for path '{p}'. Error: {str(e)}", # Use 'p' in message
                "gcs_bucket_name": settings.GCS_BUCKET_NAME or "Unknown"
            },
            status_code=500
        )


@app.get("/view/{item_path:path}", response_class=HTMLResponse, name="view_item")
async def view_gcs_item(request: Request, item_path: str):
    """
    Displays a specific image or video from GCS.
    item_path is the full path to the item within the bucket.
    Uses settings.GCS_BUCKET_NAME.
    """
    logger.info(f"Viewing item: {item_path} in bucket {settings.GCS_BUCKET_NAME}")

    try:
        # get_item_details uses settings.GCS_BUCKET_NAME by default from gcs_utils
        storage_item = get_item_details(item_path=item_path)

        if not storage_item or not storage_item.url:
            logger.error(f"Item not found or URL generation failed for {item_path}")
            raise HTTPException(status_code=404, detail=f"Item '{item_path}' not found or access denied.")

        item_type = "unknown"
        if storage_item.content_type:
            if storage_item.content_type.startswith("video/"):
                item_type = "video"
            elif storage_item.content_type.startswith("image/"):
                item_type = "image"

        breadcrumbs = [
            {"name": "Root", "path": request.url_for('root')}, # This will generate '/'
            {"name": storage_item.name, "path": ""}
        ]
        parent_dir_path = "/".join(item_path.split('/')[:-1])

        return templates.TemplateResponse(
            request=request,
            name="view_item.html",
            context={
                # "request": request,
                "item": storage_item,
                "item_type": item_type,
                "gcs_bucket_name": settings.GCS_BUCKET_NAME, # For base.html title
                "breadcrumbs": breadcrumbs,
                "parent_path_url": f"{request.url_for('root')}{'?p=' + parent_dir_path if parent_dir_path else ''}"
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error viewing item '{item_path}': {e}", exc_info=True)
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context={
                # "request": request,
                "error_message": f"Could not display item '{item_path}'. Error: {str(e)}",
                "gcs_bucket_name": settings.GCS_BUCKET_NAME or "Unknown"
            },
            status_code=500
        )

@app.get("/health", name="health_check")
async def health_check():
    """Basic health check endpoint."""
    return {"status": "healthy", "app_name": settings.APP_NAME}


if __name__ == "__main__":
    import uvicorn
    logger.info(f"Starting Uvicorn server for local development: {settings.APP_NAME}")
    logger.info(f"Host: {settings.SERVER_HOST}, Port: {settings.SERVER_PORT}, Debug: {settings.DEBUG}")

    # Pydantic settings should have already validated GCS_BUCKET_NAME existence
    # Additional checks for GOOGLE_APPLICATION_CREDENTIALS if in debug and not set
    if settings.DEBUG and not settings.GOOGLE_APPLICATION_CREDENTIALS:
        logger.warning(
            "Running in DEBUG mode without GOOGLE_APPLICATION_CREDENTIALS explicitly set. "
            "Ensure Application Default Credentials (ADC) are configured via `gcloud auth application-default login` "
            "or that the target GCS bucket is publicly accessible (not recommended for private data)."
        )

    uvicorn.run(
        "app.api.main:app", # Changed to string to support reload properly with uvicorn CLI behavior
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        reload=settings.DEBUG, # Enable reload if in debug mode
        reload_dirs=[str(BASE_DIR.parent)] if settings.DEBUG else None # Watch project root for reloads
    )
