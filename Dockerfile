# Backend Dockerfile - FastAPI Python application
# This is the default Dockerfile (backend only)
# For separate containers, use Dockerfile.backend and Dockerfile.ui
# For docker-compose, see docker-compose.yml

FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000

# Install system dependencies if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch CPU-only first (before other requirements)
RUN pip install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

# Copy requirements file
COPY requirements.txt .

# Install remaining Python dependencies (torch is excluded from requirements.txt)
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Copy entrypoint script
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

# Create directories for data and chroma (will be mounted as volumes)
RUN mkdir -p /app/data /app/chroma

# Expose port (default 8000, but actual port is read from PORT env variable at runtime)
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.getenv('PORT', '8000'); urllib.request.urlopen(f'http://localhost:{port}/api/health')"

# Startup command: Run uvicorn server via entrypoint script
# Bind to 0.0.0.0 to accept connections from outside the container
# Read PORT from environment variable (defaults to 8000 if not set)
ENTRYPOINT ["/app/docker-entrypoint.sh"]
