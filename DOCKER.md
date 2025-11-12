# Docker Setup Guide

This guide explains how to build and run the Quotes Retrieval and Synthesis API using Docker.

## Prerequisites

- Docker installed on your system
- A `.env` file with your configuration (see [README.md](README.md) for environment variables)

## Quick Start

### 1. Create Environment File

Create a `.env` file in the repository root with your configuration:

```ini
# Server Configuration
PORT=8080

# Retrieval
RETRIEVAL_TOP_K=3
EMBEDDING_MODEL_NAME=sentence-transformers/all-mpnet-base-v2

# Paths
CHROMA_DB_DIR=chroma/quotes
QUOTES_DATA_PATH=data/quotes.jsonl

# Optional LLM generation (if used)
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
OPENAI_TEMPERATURE=0.0

# Optional Azure Speech (Text-to-Speech)
AZURE_SPEECH_KEY=your_azure_speech_key
AZURE_SPEECH_REGION=eastus
AZURE_SPEECH_VOICE_NAME=en-US-GuyNeural
AZURE_SPEECH_DEFAULT_STYLE=empathetic
AZURE_SPEECH_STYLE_DEGREE=1.3
AZURE_SPEECH_PROSODY_RATE=-15%
AZURE_SPEECH_PROSODY_PITCH=-3st
AZURE_SPEECH_PROSODY_VOLUME=-1dB
```

**Important**: Never commit your `.env` file to version control. It contains sensitive information like API keys.

### 2. Build the Docker Image

```bash
docker build -t quotes-api .
```

This will:
- Use Python 3.10-slim as the base image
- Install all dependencies from `requirements.txt`
- Copy application code only (data and chroma are excluded from the image)
- Set up the server to bind to `0.0.0.0` and listen on port 8080 (or `PORT` env var)

**Note**: The `data` and `chroma` directories are **not included** in the Docker image. You must mount them as volumes when running the container.

### 3. Run the Container

#### Basic Run (Port 8080)

**Important**: You must mount the `data` and `chroma` directories as volumes. The container will not work without them.

Linux/macOS:
```bash
docker run -p 8080:8080 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma:/app/chroma \
  quotes-api
```

Windows PowerShell:
```powershell
docker run -p 8080:8080 `
  --env-file .env `
  -v ${PWD}/data:/app/data `
  -v ${PWD}/chroma:/app/chroma `
  quotes-api
```

Windows CMD:
```cmd
docker run -p 8080:8080 --env-file .env -v %CD%\data:/app/data -v %CD%\chroma:/app/chroma quotes-api
```

#### Custom Port

If you want to use a different port (e.g., 3000):

Linux/macOS:
```bash
docker run -p 3000:3000 \
  -e PORT=3000 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma:/app/chroma \
  quotes-api
```

Windows PowerShell:
```powershell
docker run -p 3000:3000 `
  -e PORT=3000 `
  --env-file .env `
  -v ${PWD}/data:/app/data `
  -v ${PWD}/chroma:/app/chroma `
  quotes-api
```

#### Run in Background (Detached Mode)

Linux/macOS:
```bash
docker run -d -p 8080:8080 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma:/app/chroma \
  --name quotes-api \
  quotes-api
```

Windows PowerShell:
```powershell
docker run -d -p 8080:8080 `
  --env-file .env `
  -v ${PWD}/data:/app/data `
  -v ${PWD}/chroma:/app/chroma `
  --name quotes-api `
  quotes-api
```

## Configuration

### Port Configuration

The application reads the `PORT` environment variable at runtime. If not set, it defaults to `8080`.

- **Host Binding**: The app binds to `0.0.0.0`, making it accessible from outside the container
- **Port Mapping**: Use `-p <host-port>:<container-port>` to map container ports to host ports
- **Example**: `-p 8080:8080` maps host port 8080 to container port 8080

### Environment Variables

All configuration is loaded from environment variables (via `.env` file). Key variables:

- `PORT`: Server port (default: 8080)
- `OPENAI_API_KEY`: OpenAI API key for RAG functionality
- `AZURE_SPEECH_KEY`: Azure Speech Service key for TTS
- `CHROMA_DB_DIR`: Path to Chroma vector store (default: `chroma/quotes`)
- `QUOTES_DATA_PATH`: Path to quotes dataset (default: `data/quotes.jsonl`)

See [README.md](README.md) for the complete list of environment variables.

### Data Directories

The `data` and `chroma` directories are **required** and must be mounted as volumes when running the container:

- **`data/`**: Contains the quotes dataset (e.g., `quotes.jsonl`)
- **`chroma/`**: Contains the Chroma vector store (e.g., `chroma/quotes/`)

These directories are **not included** in the Docker image and must be available on the host system. Mount them as volumes using the `-v` flag or in `docker-compose.yml`.

### Secrets Management

**Never bake secrets into the Docker image!** The `.dockerignore` file excludes `.env` files from the build context.

Instead:
1. Create a `.env` file locally (not in the image)
2. Use `--env-file .env` when running the container
3. Or pass environment variables directly: `-e OPENAI_API_KEY=sk-...`

## Docker Commands

### View Running Containers

```bash
docker ps
```

### View Logs

```bash
docker logs quotes-api
```

### Follow Logs (Real-time)

```bash
docker logs -f quotes-api
```

### Stop Container

```bash
docker stop quotes-api
```

### Remove Container

```bash
docker rm quotes-api
```

### Remove Image

```bash
docker rmi quotes-api
```

### Execute Commands in Running Container

```bash
docker exec -it quotes-api /bin/bash
```

## Health Check

The Docker image includes a health check that verifies the API is responding:

```bash
# Check container health status
docker ps
```

The health check:
- Runs every 30 seconds
- Times out after 10 seconds
- Allows 40 seconds for initial startup
- Retries 3 times before marking as unhealthy
- Checks the `/api/health` endpoint

## Testing

### Test the API

Once the container is running, test the health endpoint:

```bash
curl http://localhost:8080/api/health
```

### Access API Documentation

Open your browser to:
```
http://localhost:8080/docs
```

## Troubleshooting

### Port Already in Use

If port 8080 is already in use, either:
1. Stop the service using that port, or
2. Use a different port:

Linux/macOS:
```bash
docker run -p 3000:3000 \
  -e PORT=3000 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma:/app/chroma \
  quotes-api
```

Windows PowerShell:
```powershell
docker run -p 3000:3000 `
  -e PORT=3000 `
  --env-file .env `
  -v ${PWD}/data:/app/data `
  -v ${PWD}/chroma:/app/chroma `
  quotes-api
```

### Container Exits Immediately

Check the logs:
```bash
docker logs quotes-api
```

Common issues:
- Missing `.env` file or incorrect environment variables
- Missing volume mounts for `data/` and `chroma/` directories
- Data files or Chroma vector store not found (check volume mount paths)
- Port conflicts

### Permission Issues

If you encounter permission issues with mounted volumes:
- On Linux: Ensure the Docker user has access to mounted directories
- On Windows: Check Docker Desktop file sharing settings

### Missing Data or Chroma Directories

If the container fails to start or can't find data files:

1. **Verify directories exist on host**: Ensure `data/` and `chroma/` directories exist in your project root
2. **Check volume mount paths**: Verify the volume mount paths are correct
3. **Check file permissions**: Ensure the directories are readable by the container
4. **Verify data files**: Make sure `data/quotes.jsonl` and `chroma/quotes/` exist

Example to verify:
```bash
# Check if directories exist
ls -la data/
ls -la chroma/

# Check if required files exist
ls -la data/quotes.jsonl
ls -la chroma/quotes/
```

### Large Image Size

The image includes:
- Python dependencies (including PyTorch and sentence-transformers)
- Application code only

**Note**: Data files and Chroma vector store are **not** included in the image (mounted as volumes instead), which keeps the image smaller.

To further reduce image size:
- Use multi-stage builds (advanced)
- Use lighter base images (may require additional setup)

## Production Considerations

### Security

1. **Never commit `.env` files** to version control
2. Use Docker secrets or environment variable management in production
3. Consider using a non-root user in the container
4. Keep base images and dependencies updated

### Performance

1. **Resource Limits**: Set appropriate CPU and memory limits
   ```bash
   docker run -p 8080:8080 \
     --env-file .env \
     --memory="2g" \
     --cpus="2" \
     -v $(pwd)/data:/app/data \
     -v $(pwd)/chroma:/app/chroma \
     quotes-api
   ```

2. **Volume Mounts**: Data and chroma directories **must** be mounted as volumes (required, not optional). This allows:
   - Easy updates without rebuilding the image
   - Persistent storage across container restarts
   - Smaller Docker images
   - Easier backup and migration

3. **Multiple Instances**: Use a reverse proxy (nginx, traefik) for load balancing. Note: Multiple instances can share the same data/chroma volumes if using a shared filesystem or network storage.

### Monitoring

- Use Docker health checks (included)
- Monitor container logs
- Set up proper logging aggregation
- Use container orchestration (Docker Compose, Kubernetes) for production

## Docker Compose

Create a `docker-compose.yml` for easier management:

```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8080:8080"
    env_file:
      - .env
    environment:
      - PORT=8080
    volumes:
      # Required: Mount data and chroma directories
      - ./data:/app/data
      - ./chroma:/app/chroma
    healthcheck:
      test: ["CMD", "python", "-c", "import os, urllib.request; port = os.getenv('PORT', '8080'); urllib.request.urlopen(f'http://localhost:{port}/api/health')"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    restart: unless-stopped
```

**Note**: The `volumes` section is **required** - the container will not work without the data and chroma directories mounted.

Run with:
```bash
docker-compose up -d
```

## Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Project README](README.md)

