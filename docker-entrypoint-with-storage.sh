#!/bin/sh
# Docker entrypoint script that downloads data from Azure Storage and runs uvicorn

set -e

PORT=${PORT:-8000}

echo "Starting backend container..."
echo "PORT: $PORT"

# Create directories if they don't exist
mkdir -p /app/data /app/chroma/quotes

# Download quotes.jsonl from Azure File Share if not exists and storage is configured
if [ ! -f "/app/data/quotes.jsonl" ] && [ -n "$STORAGE_ACCOUNT_NAME" ] && [ -n "$STORAGE_ACCOUNT_KEY" ]; then
    echo "Downloading quotes.jsonl from Azure File Share..."
    python3 -c "
import os
import sys
from azure.storage.fileshare import ShareFileClient

try:
    storage_account_name = os.getenv('STORAGE_ACCOUNT_NAME')
    storage_account_key = os.getenv('STORAGE_ACCOUNT_KEY')
    share_name = 'quotes-data'
    file_name = 'quotes.jsonl'
    local_path = '/app/data/quotes.jsonl'
    
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    
    file_client = ShareFileClient(
        account_name=storage_account_name,
        account_key=storage_account_key,
        share_name=share_name,
        file_path=file_name
    )
    
    with open(local_path, 'wb') as f:
        data = file_client.download_file()
        data.readinto(f)
    
    file_size = os.path.getsize(local_path) / (1024 * 1024)
    print(f'Downloaded {file_name} ({file_size:.2f} MB) to {local_path}')
except Exception as e:
    print(f'Error downloading quotes.jsonl: {e}', file=sys.stderr)
    sys.exit(1)
"
fi

# Download Chroma DB from Azure Blob Storage if not exists and storage is configured
if [ ! -f "/app/chroma/quotes/chroma.sqlite3" ] && [ -n "$STORAGE_ACCOUNT_NAME" ] && [ -n "$STORAGE_ACCOUNT_KEY" ]; then
    echo "Downloading Chroma DB from Azure Blob Storage..."
    echo "This may take 10-30 minutes for large databases..."
    python3 -c "
import os
import sys
from azure.storage.blob import BlobServiceClient

try:
    storage_account_name = os.getenv('STORAGE_ACCOUNT_NAME')
    storage_account_key = os.getenv('STORAGE_ACCOUNT_KEY')
    container_name = 'chroma-db'
    local_path = '/app/chroma/quotes'
    
    os.makedirs(local_path, exist_ok=True)
    
    blob_service_client = BlobServiceClient(
        account_url=f'https://{storage_account_name}.blob.core.windows.net',
        credential=storage_account_key
    )
    
    container_client = blob_service_client.get_container_client(container_name)
    
    # List and download all blobs with prefix 'quotes/'
    blobs = list(container_client.list_blobs(name_starts_with='quotes/'))
    total_blobs = len(blobs)
    
    if total_blobs == 0:
        print('No blobs found in chroma-db container. Skipping download.')
        sys.exit(0)
    
    print(f'Found {total_blobs} files to download...')
    downloaded = 0
    
    for blob in blobs:
        # Remove 'quotes/' prefix and create local path
        relative_path = blob.name.replace('quotes/', '')
        local_file_path = os.path.join(local_path, relative_path)
        
        # Create directory if needed
        os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
        
        # Download blob
        blob_client = container_client.get_blob_client(blob.name)
        with open(local_file_path, 'wb') as f:
            download_stream = blob_client.download_blob()
            f.write(download_stream.readall())
        
        downloaded += 1
        if downloaded % 100 == 0 or downloaded == total_blobs:
            progress = (downloaded / total_blobs) * 100
            print(f'Progress: {downloaded}/{total_blobs} ({progress:.1f}%)')
    
    total_size = sum(os.path.getsize(os.path.join(local_path, f)) for f in os.listdir(local_path) if os.path.isfile(os.path.join(local_path, f))) / (1024 * 1024)
    print(f'Downloaded {downloaded} files from Chroma DB ({total_size:.2f} MB total)')
except Exception as e:
    print(f'Error downloading Chroma DB: {e}', file=sys.stderr)
    # Don't exit - allow container to start even if download fails
    print('Continuing without Chroma DB download...', file=sys.stderr)
"
else
    if [ -f "/app/chroma/quotes/chroma.sqlite3" ]; then
        echo "Chroma DB already exists. Skipping download."
    else
        echo "Storage account not configured. Skipping data download."
        echo "Set STORAGE_ACCOUNT_NAME and STORAGE_ACCOUNT_KEY environment variables to enable data download."
    fi
fi

echo "Starting uvicorn server..."
exec uvicorn app.server.main:app --host 0.0.0.0 --port "$PORT"
