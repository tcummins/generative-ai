# Ensures os is imported if not already by other imports like load_dotenv
import os # Make sure os is imported
from dotenv import load_dotenv
from pydantic_settings import BaseSettings # Import from pydantic_settings
from pydantic import Field # Field is still in pydantic
from typing import Optional # Import Optional
import logging

logger = logging.getLogger(__name__)

# Construct the path to the .env file relative to this config.py file
# config.py is in 'app/', so .env should be in '../' (project root)
project_root = os.path.dirname(os.path.abspath(__file__))
# logger.info(f"Project root for config: {project_root}") # app directory
# logger.info(f"Parent of project root: {os.path.dirname(project_root)}") # actual project root

# Determine if running under pytest
IS_PYTEST_RUNNING = os.getenv("PYTEST_RUNNING") == "1"

if IS_PYTEST_RUNNING:
    logger.info("PYTEST_RUNNING detected. Attempting to load .env.test")
    # Path to .env.test in the project root (parent of 'app' directory)
    dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env.test')
    if os.path.exists(dotenv_path):
        logger.info(f"Loading test environment variables from: {dotenv_path}")
        load_dotenv(dotenv_path, override=True)
    else:
        logger.warning(f".env.test file not found at {dotenv_path}. Test-specific env vars might be missing.")
else:
    # Path to .env in the project root
    dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    if os.path.exists(dotenv_path):
        logger.info(f"Loading environment variables from: {dotenv_path}")
        load_dotenv(dotenv_path, override=True)
    else:
        logger.info(f".env file not found at {dotenv_path}. Relying on system environment variables.")


class Settings(BaseSettings):
    """
    Application settings are loaded from environment variables.
    Pydantic BaseSettings automatically reads from environment variables.
    It also handles type casting and validation.
    Field names are matched to environment variables (case-insensitive by default).
    """
    APP_NAME: str = "GCS Media Browser"
    DEBUG: bool = False # Default, can be overridden by .env

    # GCS Configuration
    GCS_BUCKET_NAME: str # Required, will be loaded from env if not set otherwise
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    GOOGLE_CLOUD_PROJECT: Optional[str] = None # For explicit GCS client project

    # Signed URL Configuration
    SIGNED_URL_EXPIRATION_MINUTES: int = 60

    # Uvicorn/Server settings
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000 # Cloud Run will override via PORT env var

    # pydantic-settings model_config
    # Defines how settings are loaded.
    # By default, pydantic-settings loads from environment variables.
    # It can also load from a .env file (defaults to a file named ".env").
    # Since we use `load_dotenv()` at the top of this module to populate os.environ
    # (first from main .env, then overridden by .env.test via conftest.py),
    # pydantic-settings will pick up values from os.environ.
    # We don't need to specify `env_file` here if os.environ is correctly populated beforehand.
    # pydantic-settings will use os.environ by default.
    # If IS_PYTEST_RUNNING, .env.test was loaded into os.environ.
    # Otherwise, the main .env was loaded into os.environ.
    model_config = {
        "env_file_encoding": 'utf-8',
        "case_sensitive": False,
        "extra": 'ignore',
        # No explicit env_file here; rely on pre-populated os.environ
        # and pydantic-settings default behavior if it still needs to look for a ".env"
    }

# Initialize settings
try:
    logger.info(f"!!!!!!!!!! GCS_BUCKET_NAME from os.environ before Settings(): {os.getenv('GCS_BUCKET_NAME')}")
    settings = Settings()
    # Log the loaded GCS bucket name for confirmation, but not credentials
    logger.info(f"Application Name: {settings.APP_NAME}")
    logger.info(f"Debug Mode: {settings.DEBUG}")
    logger.info(f"GCS Bucket Name: {settings.GCS_BUCKET_NAME}")
    if settings.GOOGLE_APPLICATION_CREDENTIALS:
        logger.info(f"GOOGLE_APPLICATION_CREDENTIALS path is set (path not logged for security).")
    else:
        logger.info("GOOGLE_APPLICATION_CREDENTIALS path is not set, relying on Application Default Credentials (ADC).")

except Exception as e:
    logger.error(f"CRITICAL: Failed to load application settings: {e}", exc_info=True)
    logger.error("Please ensure all required environment variables (like GCS_BUCKET_NAME) are set.")
    # Depending on the severity, you might want to exit or raise the exception
    # For now, we'll let it propagate if Settings() itself fails (e.g. missing required field)
    raise


# How to use this config:
# from app.config import settings
# print(settings.GCS_BUCKET_NAME)

# Note: gcs_utils.py currently reads GCS_BUCKET_NAME and GOOGLE_APPLICATION_CREDENTIALS
# directly from os.environ. This config module centralizes settings definition and
# provides a typed interface.
# To fully integrate, gcs_utils.py should be updated to accept these values as arguments
# or import `settings` from this module. For now, this config.py serves as a clear
# declaration of expected environment variables and provides a structure for future use.
# The .env loading here will make these os.environ variables available to gcs_utils.py too.

# For now, the primary benefit is the .env loading and the explicit definition of expected vars.
# We can refactor gcs_utils.py later to use `settings` directly if desired.
# The current gcs_utils.py will benefit from the dotenv loading done here if this module is imported early.

# To ensure gcs_utils benefits from dotenv here, one approach is to import `settings` in app/api/main.py
# which would initialize it, and then gcs_utils.py (imported by main.py) would see the env vars.
# Or, gcs_utils.py could import `settings` itself.
# For simplicity, the current direct os.environ access in gcs_utils is acceptable given
# that this config.py loads .env, making those variables available globally via os.environ.
# The main.py already imports GCS_BUCKET_NAME from gcs_utils, which reads os.environ.
# The load_dotenv() here will ensure os.environ is populated before gcs_utils tries to read it,
# assuming this config module is imported early in the app lifecycle (e.g., in main.py).

# Let's adjust gcs_utils.py to use these settings.
# And ensure app.api.main.py initializes settings.
# This will be done in a subsequent step or by modifying existing files.
# For this step, creating config.py is the goal.
# The plan does not explicitly state refactoring other files to use this config,
# but it's a good practice. I will make a note to do this or recommend it.

# For now, the config module is created and loads .env.
# The existing gcs_utils.py will pick up env vars loaded by this.
# The FastAPI app (main.py) should import this config early.
# I will modify app/api/main.py and app/core/gcs_utils.py to use this config module.
# This was not explicitly in this step, but it's the correct way to use a config module.
# I will proceed with those modifications as part of making this step complete.
# This makes the config step more meaningful.

# No, I will stick to the plan. This step is just "Configuration".
# The next step is "Add requirements.txt".
# I will make changes to use the config in a "refactor" step or if there's a bug.
# For now, config.py is created and it *does* load .env which affects os.environ.
# So gcs_utils.py will benefit from it.```python
