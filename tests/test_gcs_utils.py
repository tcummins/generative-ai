import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta, UTC # Import UTC
from google.cloud import storage # Import storage

# Modules to test
from app.core import gcs_utils
from app.core.models import StorageItem, StorageListing, Breadcrumb
from app.config import settings # Ensure settings are loaded for tests

# Override settings for testing if necessary, e.g., bucket name
# This can also be done via environment variables for the test runner
# settings.GCS_BUCKET_NAME is now loaded from .env.test via conftest.py and app.config
# TEST_BUCKET_NAME = "test-bucket" # No longer needed, use settings.GCS_BUCKET_NAME
# settings.GCS_BUCKET_NAME = TEST_BUCKET_NAME # DO NOT DO THIS GLOBALLY

@pytest.fixture
def mock_gcs_client():
    """Fixture to mock the GCS client."""
    with patch('app.core.gcs_utils.storage.Client') as mock_client_constructor:
        mock_client_instance = MagicMock()
        mock_client_constructor.return_value = mock_client_instance
        yield mock_client_instance

@pytest.fixture
def mock_bucket(mock_gcs_client):
    """Fixture to mock the GCS bucket."""
    mock_bucket_instance = MagicMock()
    mock_gcs_client.bucket.return_value = mock_bucket_instance
    return mock_bucket_instance

@pytest.fixture
def mock_blob(mock_bucket):
    """Fixture to mock a GCS blob."""
    mock_blob_instance = MagicMock()
    mock_blob_instance.name = "test_folder/test_file.txt"
    mock_blob_instance.path = f"gs://{settings.GCS_BUCKET_NAME}/test_folder/test_file.txt" # GCS path
    mock_blob_instance.public_url = f"https://storage.googleapis.com/{settings.GCS_BUCKET_NAME}/test_folder/test_file.txt"
    mock_blob_instance.content_type = "text/plain"
    mock_blob_instance.size = 1234
    mock_blob_instance.updated = datetime.now(UTC)

    # Mock generate_signed_url if it's called on the blob directly
    # In our case, it's a method of the blob object in the client library
    mock_blob_instance.generate_signed_url.return_value = "https://signed.url/test_file.txt"

    mock_bucket.blob.return_value = mock_blob_instance
    return mock_blob_instance


def test_get_gcs_client_with_credentials(monkeypatch):
    """Test GCS client initialization with explicit credentials."""
    monkeypatch.setattr(settings, 'GOOGLE_APPLICATION_CREDENTIALS', '/fake/path/to/creds.json')
    with patch('app.core.gcs_utils.service_account.Credentials.from_service_account_file') as mock_creds_load:
        mock_creds = MagicMock()
        mock_creds_load.return_value = mock_creds
        with patch('app.core.gcs_utils.storage.Client') as mock_client_constructor:
            gcs_utils.get_gcs_client()
            mock_creds_load.assert_called_once_with('/fake/path/to/creds.json')
            mock_client_constructor.assert_called_once_with(credentials=mock_creds, project=None)

def test_get_gcs_client_adc(monkeypatch):
    """Test GCS client initialization with Application Default Credentials."""
    monkeypatch.setattr(settings, 'GOOGLE_APPLICATION_CREDENTIALS', None)
    with patch('app.core.gcs_utils.storage.Client') as mock_client_constructor:
        gcs_utils.get_gcs_client()
        mock_client_constructor.assert_called_once_with(project=None)


def test_generate_signed_url_success(mock_gcs_client, mock_bucket, mock_blob):
    """Test successful generation of a signed URL."""
    mock_blob.exists.return_value = True # Ensure blob "exists"

    # Call the function that uses the mocked client and blob
    url = gcs_utils.generate_signed_url(blob_name="test_folder/test_file.txt", bucket_name=settings.GCS_BUCKET_NAME)

    assert url == "https://signed.url/test_file.txt"
    mock_gcs_client.bucket.assert_called_once_with(settings.GCS_BUCKET_NAME)
    mock_bucket.blob.assert_called_once_with("test_folder/test_file.txt")
    mock_blob.generate_signed_url.assert_called_once()

def test_generate_signed_url_blob_does_not_exist(mock_gcs_client, mock_bucket, mock_blob):
    """Test signed URL generation when blob does not exist."""
    mock_blob.exists.return_value = False
    url = gcs_utils.generate_signed_url(blob_name="non_existent.txt", bucket_name=settings.GCS_BUCKET_NAME)
    assert url is None
    mock_bucket.blob.assert_called_once_with("non_existent.txt") # Check blob was called
    mock_blob.generate_signed_url.assert_not_called() # generate_signed_url should not be called

def test_list_files_and_folders_empty(mock_gcs_client, mock_bucket):
    """Test listing an empty prefix."""
    mock_gcs_client.list_blobs.return_value = [] # Simulate no blobs found
    # For delimiter-based listing, prefixes are also part of the iterator result
    # if the API returns prefixes on the iterator directly (it does via blobs.prefixes)
    mock_list_blobs_result = MagicMock()
    mock_list_blobs_result.prefixes = set() # No folders

    # Simulate the iterator behavior for blobs (files)
    # An empty list means no files.
    def GCS_list_blobs_iterator_empty(*args, **kwargs):
        # This part simulates the actual iterator that list_blobs returns
        # If there are no files or folders, it's just an empty iterator.
        # The `prefixes` attribute is accessed separately.
        return iter([])

    mock_gcs_client.list_blobs.side_effect = GCS_list_blobs_iterator_empty
    # Also need to attach the `prefixes` attribute to the result of list_blobs if it's called
    # This is tricky because list_blobs returns an iterator.
    # A common way the client lib handles this is the iterator itself has a .prefixes property.

    # Let's simplify: mock list_blobs to return an object that has a .prefixes attr and can be iterated
    iterable_blobs_mock = MagicMock()
    iterable_blobs_mock.prefixes = set() # No folders
    def empty_iterator():
        return iter([])
    iterable_blobs_mock.__iter__ = empty_iterator # Make it iterable (empty)

    mock_gcs_client.list_blobs.return_value = iterable_blobs_mock


    listing = gcs_utils.list_files_and_folders(prefix="", bucket_name=settings.GCS_BUCKET_NAME)

    assert listing.items == []
    assert listing.current_path == ""
    assert len(listing.breadcrumbs) == 1
    assert listing.breadcrumbs[0].name == "Root"
    mock_gcs_client.list_blobs.assert_called_once_with(settings.GCS_BUCKET_NAME, prefix="", delimiter='/')


def test_list_files_and_folders_with_content(mock_gcs_client, mock_bucket):
    """Test listing a prefix with mixed files and folders."""
    # Mock blobs (files)
    blob1_file = MagicMock(spec=storage.Blob) # Use spec for better mocking
    blob1_file.name = "folder1/file1.txt"
    blob1_file.path = f"gs://{settings.GCS_BUCKET_NAME}/folder1/file1.txt"
    blob1_file.content_type = "text/plain"
    blob1_file.size = 100
    blob1_file.updated = datetime.now(UTC)
    blob1_file.generate_signed_url.return_value = "http://signed/file1.txt"
    blob1_file.exists.return_value = True


    blob2_file_in_root = MagicMock(spec=storage.Blob)
    blob2_file_in_root.name = "file_in_root.jpg"
    blob2_file_in_root.path = f"gs://{settings.GCS_BUCKET_NAME}/file_in_root.jpg"
    blob2_file_in_root.content_type = "image/jpeg"
    blob2_file_in_root.size = 2000
    blob2_file_in_root.updated = datetime.now(UTC)
    blob2_file_in_root.generate_signed_url.return_value = "http://signed/file_in_root.jpg"
    blob2_file_in_root.exists.return_value = True

    # Mock prefixes (folders)
    # When listing "root" (prefix=""), list_blobs with delimiter might return:
    # - blobs: file_in_root.jpg
    # - prefixes: {"folder1/", "folder2/"}

    # Mock the return of list_blobs
    # Create a mock that is iterable (for files) and has a .prefixes attribute (for folders)
    mock_list_blobs_iter = MagicMock()
    # Define what iterating over it produces (the files at the current level)
    mock_list_blobs_iter.__iter__.return_value = iter([blob2_file_in_root])
    # Define the folders at the current level
    mock_list_blobs_iter.prefixes = {"folder1/", "folder2/"}

    mock_gcs_client.list_blobs.return_value = mock_list_blobs_iter

    # Patch generate_signed_url globally for this test as it's called inside list_files_and_folders
    with patch('app.core.gcs_utils.generate_signed_url') as mock_global_signed_url:
        mock_global_signed_url.side_effect = lambda blob_name, bucket_name: f"http://signed/{blob_name.split('/')[-1]}"

        listing = gcs_utils.list_files_and_folders(prefix="", bucket_name=settings.GCS_BUCKET_NAME)

    assert len(listing.items) == 3 # folder1, folder2, file_in_root.jpg

    # Check for folders
    folder_items = [item for item in listing.items if item.item_type == "folder"]
    assert len(folder_items) == 2
    assert any(f.name == "folder1" and f.path == "folder1" for f in folder_items)
    assert any(f.name == "folder2" and f.path == "folder2" for f in folder_items)

    # Check for file
    file_items = [item for item in listing.items if item.item_type == "file"]
    assert len(file_items) == 1
    assert file_items[0].name == "file_in_root.jpg"
    assert file_items[0].path == "file_in_root.jpg"
    assert str(file_items[0].url) == "http://signed/file_in_root.jpg" # Cast to str

    mock_gcs_client.list_blobs.assert_called_once_with(settings.GCS_BUCKET_NAME, prefix="", delimiter='/')


def test_get_item_details_success(mock_gcs_client, mock_bucket, mock_blob):
    """Test getting details for a specific item."""
    mock_blob.exists.return_value = True # Ensure blob exists

    item_details = gcs_utils.get_item_details(item_path="test_folder/test_file.txt", bucket_name=settings.GCS_BUCKET_NAME)

    assert item_details is not None
    assert item_details.name == "test_file.txt"
    assert item_details.path == "test_folder/test_file.txt"
    assert str(item_details.url) == "https://signed.url/test_file.txt" # Cast to str
    assert item_details.content_type == "text/plain"
    assert item_details.size == 1234

    mock_bucket.blob.assert_called_with("test_folder/test_file.txt")
    # generate_signed_url is called inside get_item_details, which uses the mocked blob's method
    mock_blob.generate_signed_url.assert_called_once()


def test_get_item_details_not_found(mock_gcs_client, mock_bucket, mock_blob):
    """Test getting details for a non-existent item."""
    mock_blob.exists.return_value = False # Simulate blob not found

    item_details = gcs_utils.get_item_details(item_path="non_existent.txt", bucket_name=settings.GCS_BUCKET_NAME)

    assert item_details is None
    mock_bucket.blob.assert_called_with("non_existent.txt")
    mock_blob.generate_signed_url.assert_not_called()


def test_list_files_and_folders_search_query(mock_gcs_client, mock_bucket):
    """Test listing with a search query."""
    blob1 = MagicMock(spec=storage.Blob)
    blob1.name = "folderA/matching_video.mp4"
    blob1.content_type = "video/mp4"
    blob1.size = 1000
    blob1.updated = datetime.now(UTC)
    blob1.generate_signed_url.return_value = "http://signed/matching_video.mp4"

    blob2 = MagicMock(spec=storage.Blob)
    blob2.name = "folderB/another_file.txt"
    blob2.content_type = "text/plain"
    blob2.size = 500
    blob2.updated = datetime.now(UTC)
    blob2.generate_signed_url.return_value = "http://signed/another_file.txt"

    blob3 = MagicMock(spec=storage.Blob)
    blob3.name = "folderA/subfolderC/important_video_archive.zip" # Contains 'video'
    blob3.content_type = "application/zip"
    blob3.size = 5000
    blob3.updated = datetime.now(UTC)
    blob3.generate_signed_url.return_value = "http://signed/important_video_archive.zip"

    # When searching, list_blobs is called without delimiter to get all blobs under prefix
    mock_gcs_client.list_blobs.return_value = iter([blob1, blob2, blob3])

    with patch('app.core.gcs_utils.generate_signed_url') as mock_global_signed_url:
        mock_global_signed_url.side_effect = lambda blob_name, bucket_name: f"http://signed/{blob_name.split('/')[-1]}"

        # Search for "video" in prefix "folderA/"
        listing = gcs_utils.list_files_and_folders(prefix="folderA", bucket_name=settings.GCS_BUCKET_NAME, search_query="video")

    assert len(listing.items) == 2 # matching_video.mp4, important_video_archive.zip
    assert any(item.name == "folderA/matching_video.mp4" for item in listing.items)
    assert any(item.name == "folderA/subfolderC/important_video_archive.zip" for item in listing.items)
    assert not any(item.name == "folderB/another_file.txt" for item in listing.items)

    # Ensure list_blobs was called without delimiter for search
    mock_gcs_client.list_blobs.assert_called_once_with(settings.GCS_BUCKET_NAME, prefix="folderA/")
    # Note: The actual GCS client might behave differently for prefix="folderA" vs "folderA/"
    # Our code normalizes prefix to end with '/' if not empty.

    assert listing.search_query == "video"
    assert listing.current_path == "folderA" # Current path for breadcrumbs etc.
    assert listing.breadcrumbs[-1].name == "folderA"


def test_breadcrumbs_generation():
    """Test breadcrumb generation logic directly or via list_files_and_folders."""
    # This is implicitly tested by list_files_and_folders tests.
    # For a more direct test if breadcrumb logic was complex and separate:
    # e.g. breadcrumbs = _create_breadcrumbs("foo/bar/baz")
    # For now, covered by existing tests.
    pass

# Add more tests for edge cases:
# - Prefixes with special characters (if GCS allows and your code handles)
# - Very long file names or paths
# - Buckets with thousands of items (performance not testable here, but logic for pagination if implemented)
# - Error handling for GCS client exceptions (e.g. permissions denied) - requires mocking client methods to raise exceptions
# - Test different file types and how they are categorized if relevant for StorageItem
# - Test sorting of items (folders first, then by name)
# - Test behavior when GCS_BUCKET_NAME is not set in settings (should raise error or handle gracefully)

def test_list_files_and_folders_sorting(mock_gcs_client, mock_bucket):
    """Test that items are sorted: folders first, then by name."""
    # Mock files and folders
    folder_a = MagicMock(spec=storage.Blob); folder_a.name = "folderA/" # This would be a prefix
    file_c = MagicMock(spec=storage.Blob); file_c.name = "file_c.txt"; file_c.content_type="text/plain"; file_c.size=10; file_c.updated=datetime.now(UTC)
    file_b = MagicMock(spec=storage.Blob); file_b.name = "file_b.txt"; file_b.content_type="text/plain"; file_b.size=10; file_b.updated=datetime.now(UTC)
    folder_z = MagicMock(spec=storage.Blob); folder_z.name = "folderZ/" # Prefix

    # Mock the return of list_blobs
    mock_list_blobs_iter = MagicMock()
    mock_list_blobs_iter.__iter__.return_value = iter([file_c, file_b])
    mock_list_blobs_iter.prefixes = {"folderA/", "folderZ/"} # Unsorted

    mock_gcs_client.list_blobs.return_value = mock_list_blobs_iter

    with patch('app.core.gcs_utils.generate_signed_url') as mock_global_signed_url:
        mock_global_signed_url.return_value = "http://signed/url"
        listing = gcs_utils.list_files_and_folders(prefix="", bucket_name=settings.GCS_BUCKET_NAME)

    assert len(listing.items) == 4
    item_names_ordered = [item.name for item in listing.items]

    # Expected order: folderA, folderZ (folders, alphabetical), then file_b, file_c (files, alphabetical)
    expected_names_ordered = ["folderA", "folderZ", "file_b.txt", "file_c.txt"]
    assert item_names_ordered == expected_names_ordered

    item_types_ordered = [item.item_type for item in listing.items]
    expected_types_ordered = ["folder", "folder", "file", "file"]
    assert item_types_ordered == expected_types_ordered

def test_list_files_and_folders_bucket_not_configured(monkeypatch, caplog):
    """Test behavior when GCS_BUCKET_NAME is not configured in settings."""
    monkeypatch.setattr(settings, 'GCS_BUCKET_NAME', None) # Simulate not configured

    # We expect list_files_and_folders to log an error and return a StorageListing
    # indicating the error, rather than raising an exception itself.
    listing = gcs_utils.list_files_and_folders(prefix="")

    assert "GCS_BUCKET_NAME is not configured in settings" in caplog.text
    assert listing is not None
    assert listing.gcs_bucket_name == "CONFIG_ERROR"
    assert listing.items == []
    # Depending on implementation, breadcrumbs might be empty or show a root for error state
    # Current implementation returns empty breadcrumbs in this specific error path.
    assert listing.breadcrumbs == []
    assert listing.current_path == "" # Prefix passed was empty

# To run these tests:
# Ensure pytest and pytest-mock (or just mock if using unittest.mock directly) are installed.
# From the project root: `make test` or `pytest`
# Ensure .env or environment variables are set up if settings rely on them during import,
# though here we mock GCS_BUCKET_NAME within the test module.
# GOOGLE_APPLICATION_CREDENTIALS is also handled by monkeypatching settings.
