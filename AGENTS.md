## Agent Instructions for GCS Media Browser App

This document provides guidance for AI agents working on this project.

### Architecture

This project follows a lightweight Domain-Driven Design (DDD) approach as outlined in the Google Cloud Community blog post: [Applying AI to the craft of software engineering](https://www.googlecloudcommunity.com/gc/Community-Blogs/Applying-AI-to-the-craft-of-software-engineering/ba-p/906918).

The key components are:

1.  **Functional Core (`app/core`):**
    *   Contains Pydantic models for data representation (e.g., GCS file objects).
    *   Houses business logic, including all interactions with Google Cloud Storage (listing files, generating URLs, etc.).
    *   **Crucially, this layer must not have dependencies on the API/UI (FastAPI, Jinja2) or specific infrastructure details beyond the GCS client library.**
    *   All functions should be pure Python and easily testable.

2.  **API Layer (`app/api`):**
    *   Built with FastAPI.
    *   Handles HTTP requests, routing, and request/response validation.
    *   Uses the functional core to perform business operations.
    *   Renders Jinja2 templates for the UI.
    *   Should remain thin, delegating complex logic to the core.

3.  **Templates (`app/templates`):**
    *   Jinja2 HTML templates for the user interface.
    *   Should receive data from the API layer (often Pydantic models from the core) and render it.
    *   Keep logic in templates to a minimum; display logic primarily.

4.  **Static Files (`app/static`):**
    *   CSS, JavaScript, and images for the frontend.

### Development Principles

*   **Separation of Concerns:** Strictly maintain the boundaries between the core, API, and UI layers.
*   **Pydantic for Data Modeling:** Use Pydantic models throughout the application for data consistency, from the core to API responses and template rendering.
*   **Testability:** Write unit tests for the functional core and integration tests for the API layer.
*   **Configuration:** Manage configuration (e.g., GCS bucket name, project ID) through environment variables or a dedicated configuration module, making it easy to switch between local development and Cloud Run.
*   **Cloud Run Deployment:** The application should be containerizable with a `Dockerfile` and runnable on Cloud Run. The `main.py` (or equivalent entry point) should be configured to start the Uvicorn server correctly.

### Google Cloud Storage Interaction

*   Use the `google-cloud-storage` Python client library.
*   Implement robust error handling for GCS operations.
*   Ensure that necessary permissions are considered (e.g., for listing objects, generating signed URLs if objects are not public).
*   Allow browsing by folders (prefixes in GCS).

### Frontend (Video/Image Display)

*   **Video Player:**
    *   Use the standard HTML5 `<video>` tag.
    *   Ensure controls are enabled.
    *   Display the current timestamp and total duration.
    *   Allow scrubbing (seeking) through the video.
*   **Image Display:**
    *   Use the standard `<img>` tag.

### Makefile

A `Makefile` is provided to streamline common development tasks. Use it for:
*   Setting up the virtual environment.
*   Installing dependencies.
*   Running linters/formatters.
*   Running tests.
*   Running the application locally.
*   Building the Docker container.

### Future Development

*   When adding new features, first consider how they fit into the existing architectural layers.
*   Update Pydantic models in the core if data structures change.
*   Add corresponding API endpoints and template modifications.
*   Always add tests for new functionality.

By adhering to these guidelines, we can maintain a clean, understandable, and extensible codebase, well-suited for AI-assisted development and collaboration.
