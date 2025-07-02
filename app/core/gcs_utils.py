from google.cloud import storage
from google.oauth2 import service_account
from datetime import timedelta, datetime # Add datetime here
from typing import List, Optional
import logging
import os # Keep os for path operations if any, but settings will provide vars

from app.config import settings # Import the centralized settings
from .models import StorageItem, Breadcrumb, StorageListing

# Configure logging
logger = logging.getLogger(__name__)

# Configuration is now handled by app.config.settings
# GCS_BUCKET_NAME = settings.GCS_BUCKET_NAME
# GOOGLE_APPLICATION_CREDENTIALS = settings.GOOGLE_APPLICATION_CREDENTIALS
# SIGNED_URL_EXPIRATION_MINUTES = settings.SIGNED_URL_EXPIRATION_MINUTES


def get_gcs_client():
    """Initializes and returns a GCS client using settings."""
    try:
        if settings.GOOGLE_APPLICATION_CREDENTIALS:
            # Explicitly use credentials if provided
            credentials = service_account.Credentials.from_service_account_file(
                settings.GOOGLE_APPLICATION_CREDENTIALS
            )
            client = storage.Client(credentials=credentials, project=settings.GOOGLE_CLOUD_PROJECT if hasattr(settings, 'GOOGLE_CLOUD_PROJECT') and settings.GOOGLE_CLOUD_PROJECT else None)
            logger.info(f"Using GCS credentials from: {settings.GOOGLE_APPLICATION_CREDENTIALS}")
        else:
            # Use Application Default Credentials (ADC)
            client = storage.Client(project=settings.GOOGLE_CLOUD_PROJECT if hasattr(settings, 'GOOGLE_CLOUD_PROJECT') and settings.GOOGLE_CLOUD_PROJECT else None)
            logger.info("Using Application Default Credentials (ADC) for GCS.")
        return client
    except Exception as e:
        logger.error(f"Failed to initialize GCS client: {e}", exc_info=True)
        raise

def generate_signed_url(blob_name: str, bucket_name: Optional[str] = None) -> Optional[str]:
    """
    Generates a v4 signed URL for a GCS blob.
    Uses expiration from settings.
    """
    effective_bucket_name = bucket_name or settings.GCS_BUCKET_NAME
    if not effective_bucket_name:
        logger.error("GCS_BUCKET_NAME is not configured in settings.")
        return None

    try:
        client = get_gcs_client()
        bucket = client.bucket(effective_bucket_name)
        blob = bucket.blob(blob_name)

        if not blob.exists():
            logger.warning(f"Blob {blob_name} does not exist in bucket {effective_bucket_name}.")
            return None

        url = blob.generate_signed_url(
            version="v4",
            expiration=timedelta(minutes=settings.SIGNED_URL_EXPIRATION_MINUTES),
            method="GET",
        )
        return url
    except Exception as e:
        logger.error(f"Error generating signed URL for {blob_name} in {effective_bucket_name}: {e}", exc_info=True)
        return None

def list_files_and_folders(
    prefix: str = "",
    bucket_name: Optional[str] = None, # Allow override for flexibility
    search_query: Optional[str] = None
) -> StorageListing:
    """
    Lists files and folders in a GCS bucket under a given prefix,
    simulating a directory structure. Can also filter by a search query.
    Uses GCS_BUCKET_NAME from settings if not overridden.
    """
    effective_bucket_name = bucket_name or settings.GCS_BUCKET_NAME
    if not effective_bucket_name:
        logger.error("GCS_BUCKET_NAME is not configured in settings and no override provided.")
        return StorageListing(current_path=prefix, breadcrumbs=[], items=[], gcs_bucket_name="CONFIG_ERROR", search_query=search_query)


    client = get_gcs_client()
    bucket = client.bucket(effective_bucket_name)

    # Ensure prefix ends with a slash if it's not empty, to correctly list "subdirectories"
    if prefix and not prefix.endswith('/'):
        prefix += '/'

    # For search, list all blobs and then filter. For browsing, use delimiter.
    if search_query:
        blobs = client.list_blobs(effective_bucket_name, prefix=prefix)
    else:
        blobs = client.list_blobs(effective_bucket_name, prefix=prefix, delimiter='/')

    items: List[StorageItem] = []
    processed_folders = set()

    # Handle "folders" (prefixes) when not searching
    if not search_query and hasattr(blobs, 'prefixes') and blobs.prefixes:
        for sub_prefix in blobs.prefixes:
            if sub_prefix == prefix: # Avoid listing the current folder itself as a subfolder
                continue
            folder_name = sub_prefix.replace(prefix, "").strip('/')
            if folder_name and folder_name not in processed_folders:
                items.append(
                    StorageItem(
                        name=folder_name,
                        path=sub_prefix.strip('/'),
                        item_type="folder",
                    )
                )
                processed_folders.add(folder_name)

    # Handle files
    for blob in blobs:
        # If searching, filter by search query in blob name
        if search_query and search_query.lower() not in blob.name.lower():
            continue

        # If not searching, and we used a delimiter, blob.name is the full path.
        # We only want items directly in the current prefix, not in sub-prefixes.
        # However, if we are searching, we want all matching files regardless of depth *within the starting prefix*.
        if not search_query and '/' in blob.name.replace(prefix, ""): # item is in a sub-folder
             # This check might be too simplistic if not using delimiter and expecting flat list for search
            if prefix and not blob.name.startswith(prefix): # Ensure search stays within the initial prefix path
                continue

        # Avoid listing the placeholder object for the folder itself if it exists
        if blob.name == prefix and blob.size == 0:
            continue

        file_name = os.path.basename(blob.name.strip('/'))
        if not file_name: # Skip if the blob name is just the prefix (a folder marker)
            continue

        # For search results, we might want to show the full path or relative path from search root
        display_name = blob.name if search_query else file_name

        # Generate signed URL for files
        # For public buckets, blob.public_url could be used.
        # For private buckets, signed URLs are necessary.
        file_url = generate_signed_url(blob.name, effective_bucket_name)

        items.append(
            StorageItem(
                name=display_name,
                path=blob.name,
                item_type="file",
                url=file_url,
                content_type=blob.content_type,
                size=blob.size,
                updated_at=blob.updated.isoformat() if blob.updated else None,
            )
        )

    # Create breadcrumbs
    breadcrumbs: List[Breadcrumb] = []
    if prefix:
        path_parts = prefix.strip('/').split('/')
        current_b_path = ""
        breadcrumbs.append(Breadcrumb(name="Root", path=""))
        for part in path_parts:
            if not part: continue
            current_b_path += f"{part}/"
            breadcrumbs.append(Breadcrumb(name=part, path=current_b_path.strip('/')))
    else:
        breadcrumbs.append(Breadcrumb(name="Root", path=""))

    # Sort items: folders first, then by name
    items.sort(key=lambda x: (x.item_type != 'folder', x.name.lower()))

    return StorageListing(
        current_path=prefix.strip('/'),
        breadcrumbs=breadcrumbs,
        items=items,
        gcs_bucket_name=effective_bucket_name,
        search_query=search_query
    )

def get_item_details(item_path: str, bucket_name: Optional[str] = None) -> Optional[StorageItem]:
    """Gets details for a specific GCS blob, including a signed URL."""
    effective_bucket_name = bucket_name or GCS_BUCKET_NAME
    if not effective_bucket_name:
        logger.error("Bucket name not provided and GCS_BUCKET_NAME env var not set for get_item_details.")
        return None

    client = get_gcs_client()
    bucket = client.bucket(effective_bucket_name)
    blob = bucket.blob(item_path)

    if not blob.exists():
        logger.warning(f"Item {item_path} not found in bucket {effective_bucket_name}.")
        return None

    file_url = generate_signed_url(blob.name, effective_bucket_name)
    if not file_url: # Could happen if blob exists but URL generation fails
        logger.error(f"Could not generate signed URL for {item_path}")
        # Depending on requirements, you might still return the item without a URL
        # or return None. For a viewer, URL is crucial.
        return None


    return StorageItem(
        name=os.path.basename(item_path),
        path=item_path,
        item_type="file", # Assuming get_item_details is for files
        url=file_url,
        content_type=blob.content_type,
        size=blob.size,
        updated_at=blob.updated.isoformat() if blob.updated else None,
    )

# Example usage (optional, for direct testing of this module)
if __name__ == "__main__":
    # Make sure to set GCS_BUCKET_NAME and GOOGLE_APPLICATION_CREDENTIALS
    # environment variables if you want to run this directly.
    if not GCS_BUCKET_NAME:
        print("Please set the GCS_BUCKET_NAME environment variable.")
    else:
        print(f"Listing for bucket: {GCS_BUCKET_NAME}")

        print("\n--- Root Listing ---")
        listing_root = list_files_and_folders(prefix="")
        for item in listing_root.items:
            print(f"- {item.name} ({item.item_type}) Path: {item.path}")

        # Example: List a subfolder if one exists from root listing
        first_folder = next((item for item in listing_root.items if item.item_type == 'folder'), None)
        if first_folder:
            print(f"\n--- Listing for folder: {first_folder.path} ---")
            listing_folder = list_files_and_folders(prefix=first_folder.path)
            for item in listing_folder.items:
                print(f"- {item.name} ({item.item_type}) Path: {item.path}")

            # Example: Get details for the first file in that folder
            first_file_in_folder = next((item for item in listing_folder.items if item.item_type == 'file'), None)
            if first_file_in_folder:
                 print(f"\n--- Details for file: {first_file_in_folder.path} ---")
                 file_details = get_item_details(item_path=first_file_in_folder.path)
                 if file_details:
                     print(f"  Name: {file_details.name}")
                     print(f"  URL: {file_details.url}")
                     print(f"  Content Type: {file_details.content_type}")
                     print(f"  Size: {file_details.size}")
                 else:
                     print(f"  Could not get details for {first_file_in_folder.path}")

        print("\n--- Searching for 'video' in root (example) ---")
        search_results_root = list_files_and_folders(prefix="", search_query="video")
        if search_results_root.items:
            for item in search_results_root.items:
                print(f"- {item.name} ({item.item_type}) Path: {item.path}")
        else:
            print("No items found matching 'video' in root.")

        # Example of getting a specific item, e.g., if you know a path
        # TEST_FILE_PATH = "your/known/file.mp4" # Replace with an actual path in your bucket
        # print(f"\n--- Details for specific item: {TEST_FILE_PATH} ---")
        # specific_item = get_item_details(TEST_FILE_PATH)
        # if specific_item:
        #     print(f"  Name: {specific_item.name}")
        #     print(f"  URL: {specific_item.url}")
        # else:
        #     print(f"  Item {TEST_FILE_PATH} not found or URL generation failed.")

    # Note: To run this, you'd execute `python -m app.core.gcs_utils` from the project root.
    # Ensure your environment is configured with credentials and bucket name.
