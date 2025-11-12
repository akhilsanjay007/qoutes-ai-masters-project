#!/bin/sh
# Docker entrypoint script that downloads data from Azure File Shares and runs uvicorn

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
    
    print(f'Downloading {file_name} from {share_name}...')
    with open(local_path, 'wb') as f:
        data = file_client.download_file()
        data.readinto(f)
    
    file_size = os.path.getsize(local_path) / (1024 * 1024)
    print(f'✓ Downloaded {file_name} ({file_size:.2f} MB) to {local_path}')
except Exception as e:
    print(f'✗ Error downloading quotes.jsonl: {e}', file=sys.stderr)
    sys.exit(1)
"
fi

# Download Chroma DB from Azure File Share if not exists and storage is configured
if [ ! -f "/app/chroma/quotes/chroma.sqlite3" ] && [ -n "$STORAGE_ACCOUNT_NAME" ] && [ -n "$STORAGE_ACCOUNT_KEY" ]; then
    echo "Downloading Chroma DB from Azure File Share..."
    echo "This may take 5-15 minutes for large databases..."
    python3 -c "
import os
import sys
from azure.storage.fileshare import ShareFileClient, ShareDirectoryClient

def download_directory(account_name, account_key, share_name, directory_path, local_path):
    '''Recursively download a directory from Azure File Share'''
    try:
        dir_client = ShareDirectoryClient(
            account_name=account_name,
            account_key=account_key,
            share_name=share_name,
            directory_path=directory_path
        )
        
        # List files and directories
        items = list(dir_client.list_directories_and_files())
        
        for item in items:
            remote_path = f'{directory_path}/{item.name}' if directory_path else item.name
            local_file_path = os.path.join(local_path, item.name)
            
            if item.is_directory:
                # Recursively download subdirectory
                os.makedirs(local_file_path, exist_ok=True)
                download_directory(account_name, account_key, share_name, remote_path, local_file_path)
            else:
                # Download file
                file_client = ShareFileClient(
                    account_name=account_name,
                    account_key=account_key,
                    share_name=share_name,
                    file_path=remote_path
                )
                
                os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
                with open(local_file_path, 'wb') as f:
                    data = file_client.download_file()
                    data.readinto(f)
                
                file_size = os.path.getsize(local_file_path) / (1024 * 1024)
                print(f'  Downloaded: {item.name} ({file_size:.2f} MB)')
        
        return len([item for item in items if not item.is_directory])
    except Exception as e:
        print(f'Error downloading directory {directory_path}: {e}', file=sys.stderr)
        raise

try:
    storage_account_name = os.getenv('STORAGE_ACCOUNT_NAME')
    storage_account_key = os.getenv('STORAGE_ACCOUNT_KEY')
    share_name = 'chroma-db'
    directory_path = 'quotes'
    local_path = '/app/chroma/quotes'
    
    os.makedirs(local_path, exist_ok=True)
    
    print(f'Downloading Chroma DB from {share_name}/{directory_path}...')
    file_count = download_directory(storage_account_name, storage_account_key, share_name, directory_path, local_path)
    
    total_size = sum(
        os.path.getsize(os.path.join(root, f)) 
        for root, dirs, files in os.walk(local_path) 
        for f in files
    ) / (1024 * 1024)
    print(f'✓ Downloaded {file_count} files from Chroma DB ({total_size:.2f} MB total)')
except Exception as e:
    print(f'✗ Error downloading Chroma DB: {e}', file=sys.stderr)
    # Don't exit - allow container to start even if download fails
    print('⚠ Continuing without Chroma DB download...', file=sys.stderr)
"
else
    if [ -f "/app/chroma/quotes/chroma.sqlite3" ]; then
        echo "Chroma DB already exists. Skipping download."
    else
        if [ -z "$STORAGE_ACCOUNT_NAME" ] || [ -z "$STORAGE_ACCOUNT_KEY" ]; then
            echo "⚠ Storage account not configured. Skipping data download."
            echo "Set STORAGE_ACCOUNT_NAME and STORAGE_ACCOUNT_KEY environment variables to enable data download."
        fi
    fi
fi

echo "Starting uvicorn server..."
exec uvicorn app.server.main:app --host 0.0.0.0 --port "$PORT"

