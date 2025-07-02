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

### Prerequisites

*   Python 3.8+
*   Google Cloud SDK (`gcloud`) installed and configured (for Application Default Credentials, or provide a service account key).
*   Access to a Google Cloud Storage bucket.
*   `make` (optional, for using Makefile commands).

### 1. Clone the Repository

```bash
git clone <repository-url>
cd gcs-media-browser # Or your chosen directory name
```

### 2. Create and Configure Environment Variables

Copy the example environment file and customize it with your settings:

```bash
cp .env.example .env
```

Edit `.env` and set the following required variable:

*   `GCS_BUCKET_NAME`: The name of your GCS bucket.

You may also need to set `GOOGLE_APPLICATION_CREDENTIALS` if you are using a service account JSON file for authentication, especially for local development if you haven't run `gcloud auth application-default login`.

```dotenv
# .env example
DEBUG=True
GCS_BUCKET_NAME="your-actual-bucket-name"
# GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json" # Uncomment and set if needed
```

### 3. Setup Virtual Environment and Install Dependencies

Using the Makefile:

```bash
make setup
make install
```

Alternatively, manually:

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Run the Application

Using the Makefile:

```bash
make run
```

This will start the Uvicorn server, typically at `http://0.0.0.0:8000`.

Alternatively, manually with Uvicorn:

```bash
uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000
```

The application will be accessible at `http://localhost:8000`.

## Running Tests

Ensure you have development dependencies installed (if you separated them, e.g., `pip install pytest pytest-mock`).

Copy `.env.test.example` to `.env.test` and configure it for your test environment if needed (though current tests primarily use mocks for GCS).

```bash
cp .env.test.example .env.test
# Edit .env.test if necessary
```

Using the Makefile:

```bash
make test
```

Alternatively, manually with Pytest:

```bash
pytest tests/
```

## Running with Docker (Local)

### 1. Build the Docker Image

Using the Makefile:

```bash
make docker-build
```

Alternatively, manually:

```bash
docker build -t gcs-media-browser .
```

### 2. Run the Docker Container

You'll need to pass your GCS bucket name and credentials to the container. The `Dockerfile` expects the application to run on port 8000 by default, or the port specified by the `PORT` environment variable (as used by Cloud Run).

**Using a Service Account JSON key file:**

If your `.env` file has `GOOGLE_APPLICATION_CREDENTIALS` set to a path *inside the container* (e.g., `/app/gcp-credentials.json`), you can use the `docker-run` Makefile target, which mounts a `gcp-credentials.json` from your project root to `/app/gcp-credentials.json` in the container.

```bash
# Ensure gcp-credentials.json exists in your project root
# and .env has GOOGLE_APPLICATION_CREDENTIALS=/app/gcp-credentials.json
make docker-run
```

Or, run manually specifying the environment variables and volume mount:
```bash
docker run -p 8000:8000 \
    -e GCS_BUCKET_NAME="your-actual-bucket-name" \
    -e GOOGLE_APPLICATION_CREDENTIALS="/app/your-keyfile-name.json" \
    -v /path/to/your/host/keyfile-name.json:/app/your-keyfile-name.json:ro \
    gcs-media-browser
```
Replace `/path/to/your/host/keyfile-name.json` with the actual path to your key file on your host, and `your-keyfile-name.json` with its name.

**Using Application Default Credentials (ADC) from your local `gcloud` setup:**

This involves mounting your local `gcloud` configuration directory into the container.
```bash
docker run -p 8000:8000 \
    -e GCS_BUCKET_NAME="your-actual-bucket-name" \
    -v ${HOME}/.config/gcloud:/root/.config/gcloud:ro \
    gcs-media-browser
```
Note: The user inside the Docker container might be different (often `root` in `python:slim` images), so the ADC path `/root/.config/gcloud` is common.

## Deployment to Google Cloud Run

This application is designed to be easily deployable to Google Cloud Run.

1.  **Build and Push the Docker Image to Google Container Registry (GCR) or Artifact Registry:**

    ```bash
    # Authenticate Docker to your registry
    gcloud auth configure-docker your-region-docker.pkg.dev # For Artifact Registry
    # OR
    # gcloud auth configure-docker # For GCR (gcr.io is being deprecated for new projects)

    # Get your Project ID
    export PROJECT_ID=$(gcloud config get-value project)

    # For Artifact Registry (replace YOUR_REPO_NAME and YOUR_REGION)
    # Ensure your Artifact Registry repository exists or create it.
    export IMAGE_URI="YOUR_REGION-docker.pkg.dev/${PROJECT_ID}/YOUR_REPO_NAME/gcs-media-browser:latest"
    docker build -t ${IMAGE_URI} .
    docker push ${IMAGE_URI}

    # For GCR (if still using it)
    # export IMAGE_URI="gcr.io/${PROJECT_ID}/gcs-media-browser:latest"
    # docker build -t ${IMAGE_URI} .
    # docker push ${IMAGE_URI}
    ```

2.  **Deploy to Cloud Run:**

    ```bash
    gcloud run deploy gcs-media-browser-service # Choose a service name
        --image ${IMAGE_URI} \
        --platform managed \
        --region YOUR_CLOUD_RUN_REGION \
        --allow-unauthenticated \ # Or configure authentication as needed
        --set-env-vars GCS_BUCKET_NAME="your-actual-bucket-name" \
        --set-env-vars DEBUG="False"
        # --service-account YOUR_SERVICE_ACCOUNT_EMAIL # Optional: If not using default Compute Engine SA.
                                                      # Ensure the SA has "Storage Object Viewer" on the bucket.
    ```
    The Cloud Run service will automatically provide the `PORT` environment variable, which the `Dockerfile`'s `CMD` instruction uses.

## Contributing

Refer to `AGENTS.md` for guidelines if an AI agent is assisting with development. For human contributions, please follow standard practices:

1.  Fork the repository.
2.  Create a feature branch.
3.  Make your changes.
4.  Write tests for your changes.
5.  Ensure all tests pass (`make test`).
6.  Lint and format your code (`make lint`, `make format`).
7.  Submit a pull request.

## License

This project is distributed under the Apache License 2.0. (A `LICENSE` file has not been explicitly added as part of this automated task, but Apache 2.0 is a common choice for such open examples.)
```
