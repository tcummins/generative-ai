import pytest
import os

def pytest_configure(config):
    """
    Set an environment variable to indicate that pytest is running.
    This allows app.config.py to conditionally load .env.test.
    This hook is called after command line options have been parsed
    and before any test collection or setup occurs.
    """
    os.environ["PYTEST_RUNNING"] = "1"
    print("INFO: PYTEST_RUNNING environment variable set to 1 by conftest.py")

# You can add other session-wide fixtures here if needed.
# For example, setting up a test database, a mock GCS bucket, etc.

# The old load_test_env fixture is removed as app.config.py will now handle
# loading .env.test when PYTEST_RUNNING is set.
