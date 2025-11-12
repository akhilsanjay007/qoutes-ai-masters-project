# PowerShell script to set up Azure File Shares and upload data files
# Files will be mounted to the container at runtime (not downloaded)
# Usage: .\deployment\azure\setup-file-shares.ps1

param(
    [string]$ResourceGroup = "masters-project",
    [string]$StorageAccountName = "",
    [string]$Location = "eastus2",
    [string]$DataShareName = "quotes-data",
    [string]$ChromaShareName = "chroma-db"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
$rootDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

Write-Host "=== Setting up Azure File Shares for Data Mounting ===" -ForegroundColor Green
Write-Host ""

# Step 1: Create or get storage account
if ([string]::IsNullOrEmpty($StorageAccountName)) {
    # Check if storage account already exists
    $existingStorage = & $azCliPath storage account list --resource-group $ResourceGroup --query "[0].name" --output tsv
    if ($existingStorage) {
        $StorageAccountName = $existingStorage
        Write-Host "Using existing storage account: $StorageAccountName" -ForegroundColor Yellow
    } else {
        # Create new storage account with random suffix
        $randomSuffix = Get-Random -Maximum 9999
        $StorageAccountName = "quotesstorage$randomSuffix"
        Write-Host "Creating new storage account: $StorageAccountName" -ForegroundColor Cyan
        
        & $azCliPath storage account create `
            --name $StorageAccountName `
            --resource-group $ResourceGroup `
            --location $Location `
            --sku Standard_LRS `
            --kind StorageV2 `
            --enable-large-file-share
        
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Error: Failed to create storage account" -ForegroundColor Red
            exit 1
        }
        Write-Host "Storage account created successfully!" -ForegroundColor Green
    }
} else {
    Write-Host "Using specified storage account: $StorageAccountName" -ForegroundColor Cyan
}

Write-Host "Storage Account: $StorageAccountName" -ForegroundColor Green
Write-Host ""

# Step 2: Get storage account key
Write-Host "Step 1: Getting storage account key..." -ForegroundColor Yellow
$storageKey = & $azCliPath storage account keys list `
    --resource-group $ResourceGroup `
    --account-name $StorageAccountName `
    --query "[0].value" `
    --output tsv

if (-not $storageKey) {
    Write-Host "Error: Failed to get storage account key" -ForegroundColor Red
    exit 1
}
Write-Host "Storage key retrieved successfully" -ForegroundColor Green
Write-Host ""

# Step 3: Create file shares with large quota
Write-Host "Step 2: Creating file shares..." -ForegroundColor Yellow

# Create data share for quotes.jsonl (5 GB quota)
$dataShareExists = & $azCliPath storage share exists `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --name $DataShareName `
    --query "exists" `
    --output tsv

if ($dataShareExists -eq "false") {
    Write-Host "Creating file share: $DataShareName (5 GB quota)" -ForegroundColor Cyan
    & $azCliPath storage share create `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --name $DataShareName `
        --quota 5120
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to create data file share" -ForegroundColor Red
        exit 1
    }
    Write-Host "Data file share created successfully!" -ForegroundColor Green
} else {
    Write-Host "Data file share already exists: $DataShareName" -ForegroundColor Green
    # Update quota to ensure it's large enough
    & $azCliPath storage share update `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --name $DataShareName `
        --quota 5120
}

# Create chroma share for Chroma DB (10 GB quota for large database)
$chromaShareExists = & $azCliPath storage share exists `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --name $ChromaShareName `
    --query "exists" `
    --output tsv

if ($chromaShareExists -eq "false") {
    Write-Host "Creating file share: $ChromaShareName (10 GB quota)" -ForegroundColor Cyan
    & $azCliPath storage share create `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --name $ChromaShareName `
        --quota 10240
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to create chroma file share" -ForegroundColor Red
        exit 1
    }
    Write-Host "Chroma file share created successfully!" -ForegroundColor Green
} else {
    Write-Host "Chroma file share already exists: $ChromaShareName" -ForegroundColor Green
    # Update quota to ensure it's large enough
    & $azCliPath storage share update `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --name $ChromaShareName `
        --quota 10240
}

Write-Host ""

# Step 4: Upload quotes.jsonl to file share
Write-Host "Step 3: Uploading quotes.jsonl to file share..." -ForegroundColor Yellow
$quotesJsonlPath = Join-Path $rootDir "data\quotes.jsonl"
if (Test-Path $quotesJsonlPath) {
    $fileSize = (Get-Item $quotesJsonlPath).Length / 1MB
    Write-Host "File size: $([math]::Round($fileSize, 2)) MB" -ForegroundColor Cyan
    Write-Host "Uploading quotes.jsonl..." -ForegroundColor Cyan
    
    & $azCliPath storage file upload `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --share-name $DataShareName `
        --source $quotesJsonlPath `
        --path "quotes.jsonl"
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to upload quotes.jsonl" -ForegroundColor Red
        exit 1
    }
    Write-Host "quotes.jsonl uploaded successfully!" -ForegroundColor Green
} else {
    Write-Host "Error: quotes.jsonl not found at $quotesJsonlPath" -ForegroundColor Red
    exit 1
}
Write-Host ""

# Step 5: Upload Chroma DB to file share using AzCopy
Write-Host "Step 4: Uploading Chroma DB to file share..." -ForegroundColor Yellow
$chromaPath = Join-Path $rootDir "chroma\quotes"
if (Test-Path $chromaPath) {
    $chromaSize = (Get-ChildItem -Path $chromaPath -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1MB
    Write-Host "Chroma DB size: $([math]::Round($chromaSize, 2)) MB" -ForegroundColor Cyan
    Write-Host "Uploading to file share using AzCopy (this may take 15-30 minutes)..." -ForegroundColor Cyan
    Write-Host ""
    
    # Check if AzCopy is available (local installation)
    $azCopyPath = Join-Path $PSScriptRoot "azcopy\azcopy.exe"
    $azCopyAvailable = $false
    
    if (Test-Path $azCopyPath) {
        $azCopyAvailable = $true
        Write-Host "Found AzCopy at: $azCopyPath" -ForegroundColor Green
    } else {
        # Try to install AzCopy locally
        Write-Host "AzCopy not found. Installing locally..." -ForegroundColor Yellow
        & (Join-Path $PSScriptRoot "install-azcopy.ps1")
        if (Test-Path $azCopyPath) {
            $azCopyAvailable = $true
            Write-Host "AzCopy installed successfully!" -ForegroundColor Green
        }
    }
    
    # Also check system AzCopy
    if (-not $azCopyAvailable) {
        $systemAzCopyPaths = @(
            "azcopy",
            "$env:ProgramFiles\AzCopy\azcopy.exe",
            "${env:ProgramFiles(x86)}\Microsoft SDKs\Azure\AzCopy\AzCopy.exe"
        )
        
        foreach ($path in $systemAzCopyPaths) {
            try {
                $null = & $path --version 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $azCopyPath = $path
                    $azCopyAvailable = $true
                    Write-Host "Found system AzCopy at: $path" -ForegroundColor Green
                    break
                }
            } catch {
                continue
            }
        }
    }
    
    if ($azCopyAvailable) {
        # Get storage account connection string for AzCopy
        $connectionString = & $azCliPath storage account show-connection-string `
            --name $StorageAccountName `
            --resource-group $ResourceGroup `
            --query "connectionString" `
            --output tsv
        
        $sourcePath = $chromaPath.TrimEnd("\") + "\"
        $destinationUrl = "https://${StorageAccountName}.file.core.windows.net/${ChromaShareName}/quotes/"
        
        Write-Host "Running AzCopy sync..." -ForegroundColor Cyan
        Write-Host "Source: $sourcePath" -ForegroundColor Gray
        Write-Host "Destination: $destinationUrl" -ForegroundColor Gray
        Write-Host ""
        
        # Use AzCopy sync to upload to Azure File Share
        # AzCopy format for File Shares: azcopy sync <source> "https://<account>.file.core.windows.net/<share>/<path>?<SAS>" 
        # Or use: azcopy copy with account name and key
        
        # Create SAS token for the file share (or use account key directly)
        # For AzCopy with File Shares, we can use the account key in the URL
        $destinationUrl = "https://${StorageAccountName}.file.core.windows.net/${ChromaShareName}/quotes/"
        
        Write-Host "Uploading with AzCopy (this may take 15-30 minutes)..." -ForegroundColor Cyan
        Write-Host "This is a large upload (~6.6 GB) - please be patient..." -ForegroundColor Yellow
        Write-Host ""
        
        # Generate SAS token for the file share
        Write-Host "Generating SAS token for file share..." -ForegroundColor Cyan
        $sasExpiry = (Get-Date).AddDays(1).ToString("yyyy-MM-ddTHH:mm:ssZ")
        $sasToken = & $azCliPath storage share generate-sas `
            --account-name $StorageAccountName `
            --account-key $storageKey `
            --name $ChromaShareName `
            --permissions rwdl `
            --expiry $sasExpiry `
            --output tsv
        
        if (-not $sasToken) {
            Write-Host "Error: Failed to generate SAS token" -ForegroundColor Red
            $azCopyAvailable = $false
        } else {
            # Append SAS token to destination URL
            $destinationUrlWithSAS = "${destinationUrl}?${sasToken}"
            
            Write-Host "Uploading with AzCopy (this may take 15-30 minutes)..." -ForegroundColor Cyan
            Write-Host "This is a large upload (~6.6 GB) - please be patient..." -ForegroundColor Yellow
            Write-Host ""
            
            # Use AzCopy copy with SAS token and specify from-to for File Shares
            # For Azure File Shares (SMB), we use LocalFileSMB
            & $azCopyPath copy $sourcePath $destinationUrlWithSAS --from-to LocalFileSMB --recursive=true --log-level=INFO
            
            if ($LASTEXITCODE -ne 0) {
                Write-Host "Error: AzCopy upload failed" -ForegroundColor Red
                Write-Host "Trying Azure CLI as fallback..." -ForegroundColor Yellow
                $azCopyAvailable = $false
            } else {
                Write-Host ""
                Write-Host "Chroma DB uploaded successfully using AzCopy!" -ForegroundColor Green
            }
        }
    }
    
    if (-not $azCopyAvailable) {
        # Fallback to Azure CLI
        Write-Host "Using Azure CLI for upload (slower)..." -ForegroundColor Yellow
        
        $files = Get-ChildItem -Path $chromaPath -Recurse -File
        $totalFiles = $files.Count
        $currentFile = 0
        
        Write-Host "Total files to upload: $totalFiles" -ForegroundColor Cyan
        Write-Host ""
        
        # First, create the quotes directory in the file share
        Write-Host "Creating directory structure in file share..." -ForegroundColor Cyan
        & $azCliPath storage directory create `
            --account-name $StorageAccountName `
            --account-key $storageKey `
            --share-name $ChromaShareName `
            --name "quotes" `
            2>$null | Out-Null
        
        foreach ($file in $files) {
            $currentFile++
            $relativePath = $file.FullName.Replace($chromaPath, "").TrimStart("\")
            $targetPath = "quotes/$relativePath".Replace("\", "/")
            
            # Create directory structure in Azure File Share
            $directoryPath = Split-Path -Path $targetPath -Parent
            if ($directoryPath -and $directoryPath -ne "." -and $directoryPath -ne "quotes") {
                # Create directory path (Azure File Shares use forward slashes)
                $dirParts = $directoryPath -split "/"
                $currentDir = ""
                foreach ($part in $dirParts) {
                    if ($part) {
                        if ($currentDir) {
                            $currentDir = "$currentDir/$part"
                        } else {
                            $currentDir = $part
                        }
                        # Create directory (ignore errors if it exists)
                        & $azCliPath storage directory create `
                            --account-name $StorageAccountName `
                            --account-key $storageKey `
                            --share-name $ChromaShareName `
                            --name $currentDir `
                            2>$null | Out-Null
                    }
                }
            }
            
            # Upload file
            if ($currentFile % 10 -eq 0 -or $currentFile -eq $totalFiles) {
                $percentComplete = [math]::Round(($currentFile / $totalFiles) * 100, 1)
                Write-Host "Progress: $currentFile/$totalFiles ($percentComplete%) - $relativePath" -ForegroundColor Gray
            }
            
            # Ensure parent directory exists before uploading
            if ($directoryPath -and $directoryPath -ne "." -and $directoryPath -ne "quotes") {
                $parentDir = $directoryPath.Replace("\", "/")
                & $azCliPath storage directory create `
                    --account-name $StorageAccountName `
                    --account-key $storageKey `
                    --share-name $ChromaShareName `
                    --name $parentDir `
                    2>$null | Out-Null
            }
            
            & $azCliPath storage file upload `
                --account-name $StorageAccountName `
                --account-key $storageKey `
                --share-name $ChromaShareName `
                --source $file.FullName `
                --path $targetPath
            
            if ($LASTEXITCODE -ne 0) {
                Write-Host "Warning: Failed to upload $relativePath (Error: $LASTEXITCODE)" -ForegroundColor Yellow
            }
        }
        
        Write-Host ""
        Write-Host "Chroma DB uploaded successfully!" -ForegroundColor Green
    }
} else {
    Write-Host "Error: Chroma DB not found at $chromaPath" -ForegroundColor Red
    exit 1
}

Write-Host ""

# Step 6: Store storage account info
Write-Host "Step 5: Storing storage account information..." -ForegroundColor Yellow

# Save storage account info to a file for deployment scripts
$storageInfo = @{
    StorageAccountName = $StorageAccountName
    StorageAccountKey = $storageKey
    DataShareName = $DataShareName
    ChromaShareName = $ChromaShareName
    ResourceGroup = $ResourceGroup
    StorageAccountResourceGroup = $ResourceGroup
} | ConvertTo-Json

$storageInfoPath = Join-Path $rootDir "deployment\azure\storage-info.json"
$storageInfo | Out-File -FilePath $storageInfoPath -Encoding utf8 -Force
Write-Host "Storage information saved to: $storageInfoPath" -ForegroundColor Green
Write-Host ""

Write-Host "=== File Shares Setup Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Storage Account: $StorageAccountName" -ForegroundColor Cyan
Write-Host "Data File Share: $DataShareName" -ForegroundColor Cyan
Write-Host "Chroma File Share: $ChromaShareName" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Deploy backend with file share mounts:" -ForegroundColor Gray
Write-Host "   .\deployment\azure\deploy-backend-with-mounts.ps1 -StorageAccountName $StorageAccountName" -ForegroundColor Cyan
Write-Host ""
Write-Host "File shares will be mounted to the container at runtime." -ForegroundColor Green
Write-Host "No download is required - files are accessed directly from Azure File Shares." -ForegroundColor Green
