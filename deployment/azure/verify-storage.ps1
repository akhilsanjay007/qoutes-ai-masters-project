# PowerShell script to verify Azure File Share contents and container access
# Usage: .\deployment\azure\verify-storage.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$StorageAccountName = "quotesstorage1423",
    [string]$DataShareName = "quotes-data",
    [string]$ChromaShareName = "chroma-db"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Verifying Azure File Share Contents ===" -ForegroundColor Green
Write-Host ""

# Get storage account key
$storageKey = az storage account keys list `
    --resource-group $ResourceGroupName `
    --account-name $StorageAccountName `
    --query "[0].value" `
    --output tsv

if (-not $storageKey) {
    Write-Host "ERROR: Could not get storage account key" -ForegroundColor Red
    exit 1
}

# Check data share
Write-Host "Checking Data Share: $DataShareName" -ForegroundColor Yellow
$dataFiles = az storage file list `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --share-name $DataShareName `
    --output json | ConvertFrom-Json

Write-Host "Files in $DataShareName:" -ForegroundColor Cyan
foreach ($file in $dataFiles) {
    $size = if ($file.properties.contentLength) { 
        "$([math]::Round($file.properties.contentLength / 1MB, 2)) MB" 
    } else { 
        "N/A" 
    }
    Write-Host "  - $($file.name) ($size) [$($file.type)]" -ForegroundColor Gray
}

$quotesFile = $dataFiles | Where-Object { $_.name -eq "quotes.jsonl" }
if ($quotesFile) {
    Write-Host "✓ quotes.jsonl found" -ForegroundColor Green
} else {
    Write-Host "✗ quotes.jsonl NOT found" -ForegroundColor Red
}
Write-Host ""

# Check chroma share
Write-Host "Checking Chroma Share: $ChromaShareName" -ForegroundColor Yellow
$chromaRootFiles = az storage file list `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --share-name $ChromaShareName `
    --output json | ConvertFrom-Json

Write-Host "Root level files/directories in $ChromaShareName:" -ForegroundColor Cyan
foreach ($item in $chromaRootFiles) {
    $size = if ($item.properties.contentLength) { 
        "$([math]::Round($item.properties.contentLength / 1MB, 2)) MB" 
    } else { 
        "N/A" 
    }
    Write-Host "  - $($item.name) ($size) [$($item.type)]" -ForegroundColor Gray
}

# Check quotes directory
$quotesDir = $chromaRootFiles | Where-Object { $_.name -eq "quotes" -and $_.type -eq "directory" }
if ($quotesDir) {
    Write-Host "✓ 'quotes' directory found" -ForegroundColor Green
    Write-Host ""
    Write-Host "Files in quotes/ directory:" -ForegroundColor Cyan
    
    $quotesFiles = az storage file list `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --share-name $ChromaShareName `
        --path "quotes" `
        --output json | ConvertFrom-Json
    
    $fileCount = 0
    $totalSize = 0
    foreach ($file in $quotesFiles) {
        $fileCount++
        if ($file.properties.contentLength) {
            $totalSize += $file.properties.contentLength
        }
        if ($fileCount -le 10) {
            $size = if ($file.properties.contentLength) { 
                "$([math]::Round($file.properties.contentLength / 1KB, 2)) KB" 
            } else { 
                "N/A" 
            }
            Write-Host "  - $($file.name) ($size)" -ForegroundColor Gray
        }
    }
    
    if ($fileCount -gt 10) {
        Write-Host "  ... and $($fileCount - 10) more files" -ForegroundColor Gray
    }
    
    Write-Host "Total files: $fileCount" -ForegroundColor Cyan
    Write-Host "Total size: $([math]::Round($totalSize / 1MB, 2)) MB" -ForegroundColor Cyan
    
    $chromaDbFile = $quotesFiles | Where-Object { $_.name -eq "chroma.sqlite3" }
    if ($chromaDbFile) {
        Write-Host "✓ chroma.sqlite3 found" -ForegroundColor Green
    } else {
        Write-Host "✗ chroma.sqlite3 NOT found" -ForegroundColor Red
    }
} else {
    Write-Host "✗ 'quotes' directory NOT found at root level" -ForegroundColor Red
    Write-Host ""
    Write-Host "NOTE: Chroma DB files might be at the root of the share." -ForegroundColor Yellow
    Write-Host "If so, the CHROMA_DB_DIR should be set to /app/chroma (not /app/chroma/quotes)" -ForegroundColor Yellow
}
Write-Host ""

# Check container app configuration
Write-Host "Checking Container App Configuration" -ForegroundColor Yellow
$containerApp = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --query "{volumes:properties.template.volumes,volumeMounts:properties.template.containers[0].volumeMounts,env:properties.template.containers[0].env}" `
    --output json | ConvertFrom-Json

Write-Host "Volume Mounts:" -ForegroundColor Cyan
if ($containerApp.volumeMounts -and $containerApp.volumeMounts.Count -gt 0) {
    foreach ($mount in $containerApp.volumeMounts) {
        Write-Host "  - $($mount.volumeName) -> $($mount.mountPath)" -ForegroundColor Gray
    }
} else {
    Write-Host "  ✗ No volume mounts configured" -ForegroundColor Red
}

Write-Host "Volumes:" -ForegroundColor Cyan
if ($containerApp.volumes -and $containerApp.volumes.Count -gt 0) {
    foreach ($volume in $containerApp.volumes) {
        Write-Host "  - $($volume.name): $($volume.storageType) -> $($volume.storageName)" -ForegroundColor Gray
    }
} else {
    Write-Host "  ✗ No volumes configured" -ForegroundColor Red
}

Write-Host "Environment Variables:" -ForegroundColor Cyan
$chromaDir = ($containerApp.env | Where-Object { $_.name -eq "CHROMA_DB_DIR" })
$quotesPath = ($containerApp.env | Where-Object { $_.name -eq "QUOTES_DATA_PATH" })

if ($chromaDir) {
    Write-Host "  - CHROMA_DB_DIR: $($chromaDir.value)" -ForegroundColor Gray
} else {
    Write-Host "  ✗ CHROMA_DB_DIR not set" -ForegroundColor Red
}

if ($quotesPath) {
    Write-Host "  - QUOTES_DATA_PATH: $($quotesPath.value)" -ForegroundColor Gray
} else {
    Write-Host "  ✗ QUOTES_DATA_PATH not set" -ForegroundColor Red
}
Write-Host ""

# Summary
Write-Host "=== Summary ===" -ForegroundColor Green
$allGood = $true

if (-not $quotesFile) {
    Write-Host "✗ quotes.jsonl not found in file share" -ForegroundColor Red
    $allGood = $false
}

if (-not $quotesDir) {
    Write-Host "✗ quotes directory not found in chroma-db share" -ForegroundColor Red
    $allGood = $false
}

if (-not $containerApp.volumeMounts -or $containerApp.volumeMounts.Count -eq 0) {
    Write-Host "✗ No volume mounts configured in container app" -ForegroundColor Red
    $allGood = $false
}

if (-not $containerApp.volumes -or $containerApp.volumes.Count -eq 0) {
    Write-Host "✗ No volumes configured in container app" -ForegroundColor Red
    $allGood = $false
}

if ($allGood) {
    Write-Host "✓ All checks passed!" -ForegroundColor Green
    Write-Host ""
    Write-Host "If the backend still can't access data, check:" -ForegroundColor Yellow
    Write-Host "1. Container logs for errors" -ForegroundColor Gray
    Write-Host "2. Diagnostics endpoint: /api/diagnostics/filesystem" -ForegroundColor Gray
    Write-Host "3. File permissions in Azure File Shares" -ForegroundColor Gray
} else {
    Write-Host ""
    Write-Host "Issues found. Run fix-storage-mounts.ps1 to fix them:" -ForegroundColor Yellow
    Write-Host "  .\deployment\azure\fix-storage-mounts.ps1" -ForegroundColor Cyan
}

Write-Host ""

