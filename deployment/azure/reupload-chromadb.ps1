# Script to re-upload ChromaDB database to Azure File Share
# This ensures all files including HNSW indices are uploaded correctly
# Usage: .\deployment\azure\reupload-chromadb.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$StorageAccountName = "quotesstorage1423",
    [string]$ChromaShareName = "chroma-db",
    [string]$LocalChromaPath = "chroma\quotes"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Re-uploading ChromaDB Database ===" -ForegroundColor Green
Write-Host "This will delete the existing ChromaDB on Azure and re-upload from local" -ForegroundColor Yellow
Write-Host ""

# Get root directory
$rootDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$chromaPath = Join-Path $rootDir $LocalChromaPath

if (-not (Test-Path $chromaPath)) {
    Write-Host "ERROR: ChromaDB not found at: $chromaPath" -ForegroundColor Red
    Write-Host "Please ensure the ChromaDB database exists locally" -ForegroundColor Yellow
    exit 1
}

# Get storage account key
Write-Host "Step 1: Getting storage account key..." -ForegroundColor Yellow
$storageKey = & $azCliPath storage account keys list --resource-group $ResourceGroupName --account-name $StorageAccountName --query "[0].value" --output tsv --only-show-errors

if (-not $storageKey) {
    Write-Host "ERROR: Could not get storage account key" -ForegroundColor Red
    exit 1
}
Write-Host "SUCCESS: Storage account key retrieved" -ForegroundColor Green
Write-Host ""

# Check ChromaDB size
$chromaSize = (Get-ChildItem -Path $chromaPath -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1MB
$fileCount = (Get-ChildItem -Path $chromaPath -Recurse -File).Count
Write-Host "Local ChromaDB size: $([math]::Round($chromaSize, 2)) MB ($fileCount files)" -ForegroundColor Cyan
Write-Host ""

# Step 2: Delete existing ChromaDB on Azure (optional - ask user)
Write-Host "Step 2: Cleaning existing ChromaDB on Azure..." -ForegroundColor Yellow
Write-Host "Deleting existing files in Azure File Share..." -ForegroundColor Cyan

# List and delete all files in the quotes directory
try {
    $existingFiles = & $azCliPath storage file list `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --share-name $ChromaShareName `
        --path "quotes" `
        --only-show-errors `
        --output json | ConvertFrom-Json
    
    if ($existingFiles) {
        Write-Host "Found $($existingFiles.Count) items to delete..." -ForegroundColor Cyan
        foreach ($item in $existingFiles) {
            if ($item.type -eq "file") {
                & $azCliPath storage file delete `
                    --account-name $StorageAccountName `
                    --account-key $storageKey `
                    --share-name $ChromaShareName `
                    --path "quotes/$($item.name)" `
                    --only-show-errors `
                    2>$null | Out-Null
            } elseif ($item.type -eq "directory") {
                # Recursively delete directory contents
                & $azCliPath storage file delete `
                    --account-name $StorageAccountName `
                    --account-key $storageKey `
                    --share-name $ChromaShareName `
                    --path "quotes/$($item.name)" `
                    --only-show-errors `
                    2>$null | Out-Null
            }
        }
    }
    
    # Also try to delete the quotes directory itself
    & $azCliPath storage directory delete `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --share-name $ChromaShareName `
        --name "quotes" `
        --only-show-errors `
        2>$null | Out-Null
    
    Write-Host "SUCCESS: Existing files deleted" -ForegroundColor Green
} catch {
    Write-Host "WARNING: Could not delete existing files (may not exist): $_" -ForegroundColor Yellow
}
Write-Host ""

# Step 3: Upload ChromaDB using AzCopy (preferred) or Azure CLI
Write-Host "Step 3: Uploading ChromaDB database..." -ForegroundColor Yellow

# Check for AzCopy
$azCopyPath = Join-Path $PSScriptRoot "azcopy\azcopy.exe"
$azCopyAvailable = Test-Path $azCopyPath

if (-not $azCopyAvailable) {
    Write-Host "AzCopy not found. Installing..." -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "install-azcopy.ps1")
    $azCopyAvailable = Test-Path $azCopyPath
}

if ($azCopyAvailable) {
    Write-Host "Using AzCopy for faster, more reliable upload..." -ForegroundColor Green
    Write-Host "This may take 15-30 minutes for large databases..." -ForegroundColor Yellow
    Write-Host ""
    
    # Generate SAS token
    $sasExpiry = (Get-Date).AddDays(1).ToString("yyyy-MM-ddTHH:mm:ssZ")
    $sasToken = & $azCliPath storage share generate-sas `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --name $ChromaShareName `
        --permissions rwdl `
        --expiry $sasExpiry `
        --output tsv `
        --only-show-errors
    
    if ($sasToken) {
        $storageAccountUrl = "https://${StorageAccountName}.file.core.windows.net"
        $destinationUrl = "${storageAccountUrl}/${ChromaShareName}/quotes"
        $destinationUrlWithSAS = "${destinationUrl}?${sasToken}"
        
        Write-Host "Uploading with AzCopy..." -ForegroundColor Cyan
        Write-Host "Source: $chromaPath" -ForegroundColor Gray
        Write-Host "Destination: $destinationUrl" -ForegroundColor Gray
        Write-Host ""
        
        # Use AzCopy with proper flags for Azure File Shares
        & $azCopyPath copy $chromaPath $destinationUrlWithSAS `
            --from-to LocalFileSMB `
            --recursive=true `
            --log-level=INFO `
            --overwrite=prompt
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host ""
            Write-Host "SUCCESS: ChromaDB uploaded successfully with AzCopy!" -ForegroundColor Green
        } else {
            Write-Host "ERROR: AzCopy upload failed" -ForegroundColor Red
            exit 1
        }
    } else {
        Write-Host "WARNING: Could not generate SAS token, falling back to Azure CLI" -ForegroundColor Yellow
        $azCopyAvailable = $false
    }
}

# Fallback to Azure CLI if AzCopy failed or unavailable
if (-not $azCopyAvailable) {
    Write-Host "Using Azure CLI for upload (slower but reliable)..." -ForegroundColor Yellow
    Write-Host "This may take 30-60 minutes for large databases..." -ForegroundColor Yellow
    Write-Host ""
    
    # Get all files recursively
    $files = Get-ChildItem -Path $chromaPath -Recurse -File
    $totalFiles = $files.Count
    $currentFile = 0
    
    Write-Host "Uploading $totalFiles files..." -ForegroundColor Cyan
    Write-Host ""
    
    foreach ($file in $files) {
        $currentFile++
        $relativePath = $file.FullName.Replace($chromaPath, "").TrimStart("\")
        $targetPath = "quotes/$relativePath".Replace("\", "/")
        
        # Create directory structure
        $directoryPath = Split-Path -Path $targetPath -Parent
        if ($directoryPath -and $directoryPath -ne "." -and $directoryPath -ne "quotes") {
            $dirParts = $directoryPath -split "/"
            $currentDir = ""
            foreach ($part in $dirParts) {
                if ($part) {
                    if ($currentDir) {
                        $currentDir = "$currentDir/$part"
                    } else {
                        $currentDir = $part
                    }
                    & $azCliPath storage directory create `
                        --account-name $StorageAccountName `
                        --account-key $storageKey `
                        --share-name $ChromaShareName `
                        --name $currentDir `
                        --only-show-errors `
                        2>$null | Out-Null
                }
            }
        }
        
        # Show progress
        if ($currentFile % 50 -eq 0 -or $currentFile -eq $totalFiles) {
            $percentComplete = [math]::Round(($currentFile / $totalFiles) * 100, 1)
            Write-Host "Progress: $currentFile/$totalFiles ($percentComplete%) - $relativePath" -ForegroundColor Gray
        }
        
        # Upload file
        & $azCliPath storage file upload `
            --account-name $StorageAccountName `
            --account-key $storageKey `
            --share-name $ChromaShareName `
            --source $file.FullName `
            --path $targetPath `
            --only-show-errors `
            --output none
        
        if ($LASTEXITCODE -ne 0) {
            Write-Host "ERROR: Failed to upload $relativePath" -ForegroundColor Red
            exit 1
        }
    }
    
    Write-Host ""
    Write-Host "SUCCESS: ChromaDB uploaded successfully with Azure CLI!" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Upload Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Wait a few minutes for Azure to sync the files" -ForegroundColor Cyan
Write-Host "2. Restart the container app to pick up the new database:" -ForegroundColor Cyan
Write-Host "   az containerapp revision restart --name wisdomai-backend --resource-group $ResourceGroupName" -ForegroundColor Gray
Write-Host "3. Test the API endpoint" -ForegroundColor Cyan
Write-Host ""

