# GCS Media Browser

GCS Media Browser is a web application built with FastAPI that allows you to browse and view images and videos stored in a Google Cloud Storage (GCS) bucket.

It follows a lightweight Domain-Driven Design (DDD) inspired approach, emphasizing a clean separation between the functional core, API layer, and UI/templates. This project was developed with the assistance of an AI coding agent.

## Features

*   Browse GCS buckets by "folders" (object prefixes).
*   Search for files within the current path or globally within the bucket.
*   View images directly in the browser.
*   Play videos using an HTML5 video player (Video.js) with:
    *   Playback controls.
    *   Timestamp display.
    *   Scrubbing capabilities.
*   Generate signed URLs for accessing private GCS objects.
*   Responsive design using TailwindCSS.
*   Configurable via environment variables.
*   Containerized with Docker for easy deployment (e.g., to Google Cloud Run).

## Architecture

The application is structured as follows:

*   **Functional Core (`app/core`):**
    *   Pydantic models (`app/core/models.py`) for data representation (e.g., storage items).
    *   GCS interaction logic (`app/core/gcs_utils.py`) for listing objects, generating signed URLs, etc. This layer is independent of FastAPI and UI concerns.
*   **API Layer (`app/api`):**
    *   FastAPI application (`app/api/main.py`) handling HTTP requests, routing, and request/response validation.
    *   Interacts with the functional core to perform operations.
*   **Templates (`app/templates`):**
    *   Jinja2 HTML templates for the user interface.
*   **Static Files (`app/static`):**
    *   CSS, JavaScript, and frontend assets.
*   **Configuration (`app/config.py`):**
    *   Pydantic-based settings management, loading from environment variables and `.env` files.
*   **Tests (`tests/`):**
    *   Unit tests for the functional core (`test_gcs_utils.py`).
    *   Integration tests for the API layer (`test_api_main.py`).

For more details on the architectural principles, refer to the `AGENTS.md` file in this repository, which guided the AI agent during development.

## Setup and Running Locally

Follow these steps to get the application running on your local machine.

### Prerequisites

1.  **Python:** Ensure you have Python 3.8 or newer installed. You can check with `python --version`.
2.  **Google Cloud SDK (`gcloud`):**
    *   Install the [Google Cloud SDK](https://cloud.google.com/sdk/docs/install).
    *   Initialize the SDK: `gcloud init`.
    *   Authenticate for Application Default Credentials (ADC): `gcloud auth application-default login`. This is the recommended way for local development to access Google Cloud services.
3.  **Access to a GCS Bucket:** You'll need a Google Cloud Storage bucket that you want to browse. Ensure the account authenticated via `gcloud` (or your service account, see below) has permissions to access this bucket.
4.  **`make` (Optional):** If you want to use the Makefile for convenience commands. Otherwise, you can run the equivalent commands manually.
5.  **Git:** For cloning the repository.

### Step-by-Step Instructions

1.  **Clone the Repository:**
    Open your terminal and run:
    ```bash
    git clone <repository-url>
    cd gcs-media-browser  # Or your chosen directory name
    ```
    (Replace `<repository-url>` with the actual URL of this repository).

2.  **Create and Configure Environment Variables:**
    The application uses a `.env` file for local configuration.
    *   Copy the example file:
        ```bash
        cp .env.example .env
        ```
    *   Edit the new `.env` file with a text editor.
    *   **Required:** Set `GCS_BUCKET_NAME` to the name of your GCS bucket:
        ```dotenv
        GCS_BUCKET_NAME="your-actual-bucket-name"
        ```
    *   **Optional (Service Account):** If you are *not* using Application Default Credentials (ADC) from `gcloud auth application-default login`, you'll need to use a service account JSON key file.
        1.  Download your service account key JSON file from the Google Cloud Console.
        2.  Place it somewhere accessible (e.g., in the project root, but ensure it's in your `.gitignore` and not committed to the repository).
        3.  In your `.env` file, uncomment and set `GOOGLE_APPLICATION_CREDENTIALS` to the path of this key file *on your local machine*:
            ```dotenv
            # Example if key is in project root and named 'my-sa-key.json':
            # GOOGLE_APPLICATION_CREDENTIALS="./my-sa-key.json"
            ```
    *   You can also set `DEBUG=True` in `.env` for more verbose logging during development.

3.  **Set Up Python Virtual Environment and Install Dependencies:**
    It's highly recommended to use a virtual environment.
    *   **Using Makefile (recommended):**
        ```bash
        make setup  # Creates the virtual environment (usually in 'venv/')
        make install # Installs dependencies from requirements.txt and requirements-dev.txt
        ```
    *   **Manually:**
        1.  Create the virtual environment:
            ```bash
            python3 -m venv venv
            ```
        2.  Activate it:
            *   On macOS/Linux: `source venv/bin/activate`
            *   On Windows (Git Bash/WSL): `source venv/bin/activate`
            *   On Windows (Command Prompt/PowerShell): `venv\Scripts\activate`
        3.  Upgrade pip and install dependencies:
            ```bash
            pip install --upgrade pip
            pip install -r requirements.txt
            pip install -r requirements-dev.txt # For running tests and linters
            ```

4.  **Run the Application:**
    *   **Using Makefile:**
        ```bash
        make run
        ```
    *   **Manually (with Uvicorn):**
        Ensure your virtual environment is activated.
        ```bash
        uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000
        ```
    The application will start, and you should see output indicating it's running (e.g., `Uvicorn running on http://0.0.0.0:8000`).

5.  **Access in Browser:**
    Open your web browser and go to: `http://localhost:8000`

### Important GCS Permissions

For the application to function correctly, the Google Cloud identity (your user account via ADC, or the service account) needs appropriate permissions on the GCS bucket:

*   **To list objects and browse folders:**
    *   `storage.objects.list` permission (part of roles like "Storage Object Viewer" - `roles/storage.objectViewer`).
*   **To view object details (like size, content type):**
    *   `storage.objects.get` permission (also part of "Storage Object Viewer").
*   **To generate signed URLs (for accessing private objects):**
    *   If using a service account to sign URLs (common in deployed environments like Cloud Run), that service account needs the "Service Account Token Creator" role (`roles/iam.serviceAccountTokenCreator`) on itself, or on a service account designated for signing.
    *   If using your user ADC, your user account typically has these permissions implicitly for resources you own or have access to.

The simplest role that often covers browsing and viewing is **"Storage Object Viewer"** (`roles/storage.objectViewer`) granted on the target bucket.

## Using the App

*   The main page displays the contents (files and folders) of the root of your configured GCS bucket.
*   Click on folder names to navigate into them. Breadcrumbs at the top will help you navigate back.
*   Use the search bar to find files and folders. The search is performed within the current path if you are in a folder, or globally across the bucket if you are at the root and initiate a search.
*   Click on image files to view them directly.
*   Click on video files to open them in an embedded video player. The player includes standard controls, a timestamp display, and allows scrubbing (seeking) through the video.

## Running Tests

1.  Ensure you have set up the virtual environment and installed development dependencies (i.e., run `make install` or `pip install -r requirements-dev.txt`).
2.  Copy the test environment configuration file:
    ```bash
    cp .env.test.example .env.test
    ```
3.  Edit `.env.test` if needed. The default `GCS_BUCKET_NAME` ("pytest-gcs-media-browser-bucket") is mostly for configuration loading tests, as GCS interactions are mocked.
4.  Run tests:
    *   Using Makefile: `make test`
    *   Manually: `pytest tests/`

## Running with Docker (Local)

### 1. Build the Docker Image

*   Using Makefile: `make docker-build`
*   Manually: `docker build -t gcs-media-browser .`

### 2. Run the Docker Container

You'll need to pass your GCS bucket name and potentially credentials to the container. The `Dockerfile` exposes port 8000, which Uvicorn uses by default (or the `PORT` env var if set, e.g., by Cloud Run).

*   **Using a Service Account JSON key file:**
    This is generally the most reliable way for Docker.
    1.  Place your service account key file (e.g., `my-key.json`) in your project directory.
    2.  Run the container, mounting the key file and setting environment variables:
        ```bash
        docker run -p 8000:8000 \
            -e GCS_BUCKET_NAME="your-actual-bucket-name" \
            -e GOOGLE_APPLICATION_CREDENTIALS="/app/my-key.json" \
            -v "$(pwd)/my-key.json:/app/my-key.json:ro" \
            gcs-media-browser
        ```
        (Replace `my-key.json` and `your-actual-bucket-name` accordingly. `$(pwd)` ensures the correct host path.)
    *   The `Makefile` includes a `docker-run` target that assumes your key is named `gcp-credentials.json` in the project root. You might need to adjust it or your key file name.

*   **Using Application Default Credentials (ADC) from your local `gcloud` setup:**
    This involves mounting your local `gcloud` configuration directory.
    ```bash
    docker run -p 8000:8000 \
        -e GCS_BUCKET_NAME="your-actual-bucket-name" \
        -v "${HOME}/.config/gcloud:/root/.config/gcloud:ro" \
        gcs-media-browser
    ```
    Note: The path `/root/.config/gcloud` inside the container assumes the container user is `root` and `gcloud` looks for ADC there. This can vary.

## Deployment to Google Cloud Run

This application is designed for easy deployment to Google Cloud Run.

1.  **Build and Push the Docker Image to Google Container Registry (GCR) or Artifact Registry:**
    (Ensure your chosen registry is enabled in your GCP project.)
    ```bash
    # Authenticate Docker to your registry (choose one)
    # For Artifact Registry (recommended):
    gcloud auth configure-docker YOUR_REGION-docker.pkg.dev
    # For GCR (older, may be default for existing projects):
    # gcloud auth configure-docker

    export PROJECT_ID=$(gcloud config get-value project)

    # For Artifact Registry (replace YOUR_ARTIFACT_REPO_NAME and YOUR_REGION)
    export IMAGE_URI="YOUR_REGION-docker.pkg.dev/${PROJECT_ID}/YOUR_ARTIFACT_REPO_NAME/gcs-media-browser:latest"

    # For GCR
    # export IMAGE_URI="gcr.io/${PROJECT_ID}/gcs-media-browser:latest"

    docker build -t ${IMAGE_URI} .
    docker push ${IMAGE_URI}
    ```

2.  **Deploy to Cloud Run:**
    ```bash
    gcloud run deploy gcs-media-browser-service # Choose your Cloud Run service name
        --image ${IMAGE_URI} \
        --platform managed \
        --region YOUR_CLOUD_RUN_REGION \
        --allow-unauthenticated \  # Or configure IAM for authentication
        --set-env-vars GCS_BUCKET_NAME="your-actual-bucket-name" \
        --set-env-vars DEBUG="False" \
        # --service-account YOUR_SERVICE_ACCOUNT_EMAIL # Optional: Specify a service account for Cloud Run.
                                                      # Ensure this SA has necessary GCS permissions.
                                                      # If not specified, uses default Compute Engine SA.
    ```
    *   Replace `YOUR_CLOUD_RUN_REGION` with your desired region (e.g., `us-central1`).
    *   The Cloud Run service automatically provides the `PORT` environment variable, which the `Dockerfile`'s `CMD` instruction uses.

## Contributing

Refer to `AGENTS.md` for guidelines if an AI agent is assisting with development. For human contributions, please follow standard practices:

1.  Fork the repository.
2.  Create a feature branch.
3.  Make your changes.
4.  Write tests for your changes.
5.  Ensure all tests pass (`make test`).
6.  Lint and format your code (`make lint`, `make format` - requires flake8 and black).
7.  Submit a pull request.

## License

This project is distributed under the Apache License 2.0. (A `LICENSE` file has not been explicitly added as part of this automated task, but Apache 2.0 is a common choice for such open examples.)
```
