import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

# Import the FastAPI app instance from your main application module
# Ensure settings are loaded; TestClient might handle this or we ensure it.
from app.api.main import app, settings
from app.core.models import StorageListing, StorageItem, Breadcrumb # For constructing mock return values

# Override settings for testing if necessary
# TEST_BUCKET_NAME = "api-test-bucket" # No longer needed, use settings.GCS_BUCKET_NAME from .env.test
# settings.GCS_BUCKET_NAME = TEST_BUCKET_NAME # DO NOT DO THIS GLOBALLY
settings.DEBUG = False # Ensure debug mode is off for predictable template responses in tests

@pytest.fixture(scope="module")
def client():
    """Create a TestClient instance for the FastAPI app."""
    with TestClient(app) as c:
        yield c

@pytest.fixture
def mock_list_files_and_folders():
    """Mocks the core GCS listing function."""
    with patch('app.api.main.list_files_and_folders') as mock_func:
        yield mock_func

@pytest.fixture
def mock_get_item_details():
    """Mocks the core GCS item details function."""
    with patch('app.api.main.get_item_details') as mock_func:
        yield mock_func

# --- Test Cases ---

def test_health_check(client):
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["status"] == "healthy"
    assert json_response["app_name"] == settings.APP_NAME


def test_list_gcs_path_view_root_success(client, mock_list_files_and_folders):
    """Test the root path '/' successfully lists items."""
    mock_listing_data = StorageListing(
        current_path="",
        breadcrumbs=[Breadcrumb(name="Root", path="")],
        items=[
            StorageItem(name="folder1", path="folder1", item_type="folder"),
            StorageItem(name="file1.txt", path="file1.txt", item_type="file", url="http://example.com/file1.txt", content_type="text/plain", size=100)
        ],
            gcs_bucket_name=settings.GCS_BUCKET_NAME,
        search_query=None
    )
    mock_list_files_and_folders.return_value = mock_listing_data

    response = client.get("/?p=") # Test with p query parameter
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    # Check for some expected content in the HTML
    content = response.text
    print("DEBUG: Response content for test_list_gcs_path_view_root_success:")
    print(content)
    assert f"GCS Media Browser: {settings.GCS_BUCKET_NAME}" in content # Use settings.GCS_BUCKET_NAME
    assert "folder1" in content
    assert "file1.txt" in content
    mock_list_files_and_folders.assert_called_once_with(prefix="", search_query=None)


def test_list_gcs_path_view_with_path_and_search(client, mock_list_files_and_folders):
    """Test listing with a specific path and a search query."""
    mock_listing_data = StorageListing(
        current_path="some/folder",
        breadcrumbs=[
            Breadcrumb(name="Root", path=""),
            Breadcrumb(name="some", path="some"),
            Breadcrumb(name="folder", path="some/folder")
        ],
        items=[
            StorageItem(name="found_video.mp4", path="some/folder/found_video.mp4", item_type="file", url="http://example.com/found.mp4", content_type="video/mp4", size=1000)
        ],
            gcs_bucket_name=settings.GCS_BUCKET_NAME,
        search_query="video"
    )
    mock_list_files_and_folders.return_value = mock_listing_data

    response = client.get("/?p=some/folder&search=video") # Changed path to p
    assert response.status_code == 200
    content = response.text
    assert 'Search: "video"' in content # Breadcrumb for search
    assert "found_video.mp4" in content
    mock_list_files_and_folders.assert_called_once_with(prefix="some/folder", search_query="video")

def test_list_gcs_path_view_gcs_error(client, mock_list_files_and_folders):
    """Test error handling when list_files_and_folders raises an exception."""
    mock_list_files_and_folders.side_effect = Exception("GCS simulate error")

    response = client.get("/")
    assert response.status_code == 500 # Internal Server Error
    content = response.text
    assert "An Error Occurred" in content
    assert "Could not list contents for path" in content
    assert "GCS simulate error" in content # The error message itself

def test_view_gcs_item_image_success(client, mock_get_item_details):
    """Test viewing an image item successfully."""
    mock_item_data = StorageItem(
        name="image.jpg",
        path="folder/image.jpg",
        item_type="file",
        url="http://signed.url/image.jpg",
        content_type="image/jpeg",
        size=5000
    )
    mock_get_item_details.return_value = mock_item_data

    response = client.get("/view/folder/image.jpg")
    assert response.status_code == 200
    content = response.text
    assert "View: image.jpg" in content # From title block
    assert 'alt="image.jpg"' in content
    assert 'src="http://signed.url/image.jpg"' in content
    mock_get_item_details.assert_called_once_with(item_path="folder/image.jpg")

def test_view_gcs_item_video_success(client, mock_get_item_details):
    """Test viewing a video item successfully."""
    mock_item_data = StorageItem(
        name="video.mp4",
        path="movies/video.mp4",
        item_type="file",
        url="http://signed.url/video.mp4",
        content_type="video/mp4",
        size=100000
    )
    mock_get_item_details.return_value = mock_item_data

    response = client.get("/view/movies/video.mp4")
    assert response.status_code == 200
    content = response.text
    assert "View: video.mp4" in content
    assert '<video id="my-video"' in content
    assert 'source src="http://signed.url/video.mp4" type="video/mp4"' in content
    assert "video.min.js" in content # Video.js script
    mock_get_item_details.assert_called_once_with(item_path="movies/video.mp4")


def test_view_gcs_item_not_found(client, mock_get_item_details):
    """Test viewing an item that is not found by get_item_details."""
    mock_get_item_details.return_value = None # Simulate item not found

    response = client.get("/view/nonexistent/item.txt")
    assert response.status_code == 404 # Not Found from HTTPException
    json_response = response.json() # FastAPI returns JSON for HTTPExceptions by default
    assert json_response["detail"] == "Item 'nonexistent/item.txt' not found or access denied."
    mock_get_item_details.assert_called_once_with(item_path="nonexistent/item.txt")

def test_view_gcs_item_gcs_error(client, mock_get_item_details):
    """Test error handling when get_item_details raises an unexpected exception."""
    mock_get_item_details.side_effect = Exception("GCS simulate error for details")

    response = client.get("/view/some/item.txt")
    assert response.status_code == 500 # Internal Server Error from general exception
    content = response.text
    assert "An Error Occurred" in content
    assert "Could not display item 'some/item.txt'" in content
    assert "GCS simulate error for details" in content


def test_static_files_css(client):
    """Test if static CSS file is served."""
    # This requires that StaticFiles is mounted correctly and files exist.
    # The TestClient doesn't *actually* run a full server that serves files from disk
    # in the same way uvicorn does, but it routes through the Starlette StaticFiles app.
    # If the path is correct in StaticFiles setup, it should work.
    # We need to ensure 'app/static/css/style.css' exists.
    # For this test, we assume it exists.

    # A simple check for a 200 OK response for a known static file.
    # Create a dummy static file for testing if it doesn't exist or is complex to check
    # For now, assume `style.css` is present from previous steps.
    response = client.get("/static/css/style.css")
    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]
    # A more robust test would check content if the file is small and known.

# Test for GCS_BUCKET_NAME not configured:
# This is harder to test at the API level if Pydantic settings make it a required field,
# as the app would fail to start. If it were optional and handled in routes:
# def test_list_gcs_path_view_no_bucket_configured(client, monkeypatch, mock_list_files_and_folders):
#     monkeypatch.setattr(settings, 'GCS_BUCKET_NAME', None)
#     # Re-initialize client or app if settings are cached at import time by FastAPI TestClient
#     # This is tricky; usually, settings are fixed once the app starts.
#     # For this test, it's better to ensure Pydantic raises an error on startup if GCS_BUCKET_NAME is missing.
#     # Our current setup with Pydantic `Field(..., env="GCS_BUCKET_NAME")` ensures this.
#     # If we wanted to test the route's specific error handling for a missing bucket (if it could be None),
#     # we'd need to adjust Pydantic model and the route logic.
#     # For now, this scenario is covered by Pydantic's startup validation.
#     pass


# More tests could include:
# - Testing different path normalizations (e.g. "//path/", "/path", "path/")
# - Testing search with special characters if that's a supported use case
# - Testing template rendering with empty item lists or no breadcrumbs (edge cases)
# - If authentication were added, testing protected routes and auth logic.

# Note on testing static files:
# If `app/static/css/style.css` does not exist when tests run, the static file test will fail.
# Ensure your test environment has access to these files or mock StaticFiles if needed for pure unit tests.
# However, for integration-style API tests like these, having the actual static files is common.
# The `create_file_with_block` calls in previous steps should have created these.
