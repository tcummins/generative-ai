# Use an official Python runtime as a parent image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Dependencies for Pillow (used by some libraries, good to have)
    libjpeg62-turbo \
    zlib1g \
    libfreetype6 \
    liblcms2-2 \
    libopenjp2-7 \
    libtiff5 \
    # Cleanup
    && apt-get purge -y --auto-remove -o APT::AutoRemove::RecommendsImportant=false \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY ./app /app/app

# Expose port 8000 (the port Uvicorn will run on)
EXPOSE 8000

# Command to run the application
# The PORT environment variable is automatically set by Cloud Run.
# We default to 8000 if it's not set (for local Docker runs).
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "${PORT:-8000}"]
