from pydantic import BaseModel, HttpUrl
from typing import Optional, List

class StorageItem(BaseModel):
    """
    Represents an item (file or folder) in Google Cloud Storage.
    """
    name: str
    path: str  # Full path within the bucket
    item_type: str  # 'file' or 'folder'
    url: Optional[HttpUrl] = None  # URL for direct access (e.g., signed URL for files)
    content_type: Optional[str] = None # MIME type for files
    size: Optional[int] = None # Size in bytes for files
    updated_at: Optional[str] = None # Last modified timestamp

class Breadcrumb(BaseModel):
    """
    Represents a breadcrumb for navigation.
    """
    name: str
    path: str

class StorageListing(BaseModel):
    """
    Represents the content of a storage path, including items and breadcrumbs.
    """
    current_path: str
    breadcrumbs: List[Breadcrumb]
    items: List[StorageItem]
    gcs_bucket_name: str # To inform templates which bucket is being browsed
    search_query: Optional[str] = None
