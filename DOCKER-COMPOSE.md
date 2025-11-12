# Docker Compose Setup - Separate UI and Backend Containers

This guide explains how to run the Quotes API application with separate UI and backend containers using Docker Compose.

## Architecture

- **Backend Container**: FastAPI application running on port 8000
- **UI Container**: React application served by nginx on port 8080 (proxies `/api/*` to backend)
- **Network**: Both containers communicate via Docker network

## Prerequisites

- Docker and Docker Compose installed
- `.env` file with your configuration (see [README.md](README.md))
- `data/` and `chroma/` directories with your data files

## Quick Start

### 1. Build and Run with Docker Compose

```bash
docker-compose up -d --build
```

This will:
- Build both backend and UI containers
- Start both services
- Create a Docker network for communication
- Mount data and chroma directories as volumes

### 2. Access the Application

- **UI**: http://localhost:8080
- **Backend API**: http://localhost:8000/api/health
- **API Documentation**: http://localhost:8000/docs

### 3. View Logs

```bash
# All services
docker-compose logs -f

# Backend only
docker-compose logs -f backend

# UI only
docker-compose logs -f ui
```

### 4. Stop Services

```bash
docker-compose down
```

## Manual Container Management

### Build Individual Containers

```bash
# Build backend
docker build -f Dockerfile.backend -t quotes-api-backend .

# Build UI
docker build -f Dockerfile.ui -t quotes-api-ui .
```

### Run Containers Manually

**Backend:**
```bash
docker run -d -p 8000:8000 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma:/app/chroma \
  --name quotes-api-backend \
  quotes-api-backend
```

**UI:**
```bash
docker run -d -p 8080:80 \
  --name quotes-api-ui \
  quotes-api-ui
```

**Note**: When running manually, you need to create a Docker network and configure the UI container to connect to the backend:

```bash
# Create network
docker network create quotes-network

# Run backend with network
docker run -d -p 8000:8000 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/chroma:/app/chroma \
  --network quotes-network \
  --name quotes-api-backend \
  quotes-api-backend

# Run UI with network (update nginx.conf to use backend container name)
docker run -d -p 8080:80 \
  --network quotes-network \
  --name quotes-api-ui \
  quotes-api-ui
```

## Configuration

### Environment Variables

The backend container reads from `.env` file. Key variables:

- `PORT`: Backend port (default: 8000)
- `OPENAI_API_KEY`: OpenAI API key for RAG
- `AZURE_SPEECH_KEY`: Azure Speech Service key
- `CHROMA_DB_DIR`: Path to Chroma vector store
- `QUOTES_DATA_PATH`: Path to quotes dataset

The UI container uses:

- `BACKEND_URL`: Backend API URL (default: `http://backend:8000` for docker-compose)
  - For docker-compose: Uses service name `http://backend:8000`
  - For Azure: Set to backend service URL (e.g., `https://backend.azurecontainerapps.io`)
  - Can be overridden via environment variable in docker-compose.yml or Azure

### Port Configuration

- **Backend**: Exposes port 8000 (configurable via `PORT` env var)
- **UI**: Exposes port 80 internally, mapped to 8080 on host

### Volume Mounts

- `./data:/app/data`: Quotes dataset
- `./chroma:/app/chroma`: Chroma vector store

## Network Configuration

The containers communicate via a Docker bridge network (`quotes-network`). The UI container proxies API requests to the backend using the configurable `BACKEND_URL` environment variable.

### API Proxy

The nginx configuration in the UI container uses a template that proxies `/api/*` requests to the backend URL specified by the `BACKEND_URL` environment variable:

- **Docker Compose**: `BACKEND_URL=http://backend:8000` (uses service name)
- **Azure Deployment**: Set `BACKEND_URL` to your backend service URL (e.g., `https://backend.azurecontainerapps.io`)

This allows the UI to make API calls using relative paths (e.g., `/api/health`) regardless of the deployment environment.

## Troubleshooting

### UI Can't Connect to Backend

1. **Check network connectivity:**
   ```bash
   docker-compose exec ui ping backend
   ```

2. **Verify backend is healthy:**
   ```bash
   docker-compose ps
   ```

3. **Check backend logs:**
   ```bash
   docker-compose logs backend
   ```

### Port Conflicts

If ports 8000 or 8080 are already in use, modify `docker-compose.yml`:

```yaml
services:
  backend:
    ports:
      - "8001:8000"  # Change host port
  ui:
    ports:
      - "8081:80"    # Change host port
```

### Container Won't Start

1. **Check build logs:**
   ```bash
   docker-compose build --no-cache
   ```

2. **Verify data directories exist:**
   ```bash
   ls -la data/
   ls -la chroma/
   ```

3. **Check container logs:**
   ```bash
   docker-compose logs
   ```

## Development

### Rebuild After Code Changes

```bash
# Rebuild and restart
docker-compose up -d --build

# Rebuild specific service
docker-compose build backend
docker-compose up -d backend
```

### Development Mode

For development, you may want to run services separately:

1. **Backend (Docker):**
   ```bash
   docker-compose up backend
   ```

2. **UI (Local):**
   ```bash
   cd ui
   npm install
   npm run dev
   ```

The UI dev server will proxy API requests to `http://localhost:8000` (backend container).

## Production Considerations

### Security

1. **CORS**: Update CORS origins in `app/server/main.py` to allow only your UI domain
2. **Environment Variables**: Use Docker secrets or environment variable management
3. **Network**: Consider using a reverse proxy (nginx, traefik) in front of both containers
4. **SSL/TLS**: Use a reverse proxy with SSL certificates

### Performance

1. **Resource Limits**: Set CPU and memory limits in `docker-compose.yml`:
   ```yaml
   services:
     backend:
       deploy:
         resources:
           limits:
             cpus: '2'
             memory: 2G
   ```

2. **Scaling**: Scale backend containers:
   ```bash
   docker-compose up -d --scale backend=3
   ```

3. **Caching**: The UI container already includes caching headers for static assets

### Monitoring

- Use Docker health checks (already configured)
- Monitor container logs
- Set up logging aggregation
- Use container orchestration (Kubernetes) for production

## File Structure

```
.
├── docker-compose.yml          # Docker Compose configuration
├── Dockerfile.backend          # Backend container definition
├── Dockerfile.ui               # UI container definition
├── docker-entrypoint.sh        # Backend entrypoint script
├── ui/
│   ├── nginx.conf              # Nginx configuration for UI
│   └── ...
└── ...
```

## Additional Resources

- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Docker Networking](https://docs.docker.com/network/)
- [Nginx Documentation](https://nginx.org/en/docs/)
- [Project README](README.md)
- [Docker Guide](DOCKER.md)

