# Quick fix script to register storage and verify configuration
# This script registers the storage references that match app.yaml
# Usage: .\deployment\azure\apply-storage-fix.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$ContainerAppEnv = "env-wisdomai",
    [string]$StorageAccountName = "quotesstorage1423",
    [string]$DataShareName = "quotes-data",
    [string]$ChromaShareName = "chroma-db",
    [string]$DataStorageRefName = "quotesdata",
    [string]$ChromaStorageRefName = "chroma"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Applying Storage Fix ===" -ForegroundColor Green
Write-Host "This will register storage references that match your app.yaml" -ForegroundColor Cyan
Write-Host ""

# Get storage account key
Write-Host "Step 1: Getting storage account key..." -ForegroundColor Yellow
$storageKey = & $azCliPath storage account keys list --resource-group $ResourceGroupName --account-name $StorageAccountName --query "[0].value" --output tsv

if (-not $storageKey) {
    Write-Host "ERROR: Could not get storage account key" -ForegroundColor Red
    exit 1
}
Write-Host "SUCCESS: Storage account key retrieved" -ForegroundColor Green
Write-Host ""

# Check if storage exists and delete if needed
Write-Host "Step 2: Checking and cleaning up existing storage..." -ForegroundColor Yellow
$existingStorage = & $azCliPath containerapp env storage list --name $ContainerAppEnv --resource-group $ResourceGroupName --only-show-errors --output json | ConvertFrom-Json

# Delete data storage if it exists (we'll recreate it with correct settings)
$existingDataStorage = $existingStorage | Where-Object { $_.name -eq $DataStorageRefName }
if ($existingDataStorage) {
    Write-Host "Removing existing data storage to recreate with correct settings..." -ForegroundColor Yellow
    & $azCliPath containerapp env storage remove --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name $DataStorageRefName --yes --only-show-errors --output none
    if ($LASTEXITCODE -eq 0) {
        Write-Host "SUCCESS: Data storage removed" -ForegroundColor Green
    } else {
        Write-Host "WARNING: Could not remove data storage (may not exist or may be in use)" -ForegroundColor Yellow
    }
    Start-Sleep -Seconds 3
}

# Remove chroma storage if it exists (we'll recreate it with correct settings)
$existingChromaStorage = $existingStorage | Where-Object { $_.name -eq $ChromaStorageRefName }
if ($existingChromaStorage) {
    Write-Host "Removing existing chroma storage to recreate with correct settings..." -ForegroundColor Yellow
    & $azCliPath containerapp env storage remove --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name $ChromaStorageRefName --yes --only-show-errors --output none
    if ($LASTEXITCODE -eq 0) {
        Write-Host "SUCCESS: Chroma storage removed" -ForegroundColor Green
    } else {
        Write-Host "WARNING: Could not remove chroma storage (may not exist or may be in use)" -ForegroundColor Yellow
    }
    Start-Sleep -Seconds 3
}

# Register data storage
Write-Host "Step 3: Registering data storage '$DataStorageRefName' -> '$DataShareName'..." -ForegroundColor Yellow
& $azCliPath containerapp env storage set --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name $DataStorageRefName --azure-file-account-name $StorageAccountName --azure-file-account-key $storageKey --azure-file-share-name $DataShareName --access-mode ReadWrite --only-show-errors --output none

if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Data storage registered successfully" -ForegroundColor Green
} else {
    Write-Host "ERROR: Failed to register data storage" -ForegroundColor Red
    Write-Host "You may need to manually delete and recreate the storage in Azure Portal" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# Register chroma storage
Write-Host "Step 4: Registering chroma storage '$ChromaStorageRefName' -> '$ChromaShareName'..." -ForegroundColor Yellow
& $azCliPath containerapp env storage set --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name $ChromaStorageRefName --azure-file-account-name $StorageAccountName --azure-file-account-key $storageKey --azure-file-share-name $ChromaShareName --access-mode ReadWrite --only-show-errors --output none

if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Chroma storage registered successfully" -ForegroundColor Green
} else {
    Write-Host "ERROR: Failed to register chroma storage" -ForegroundColor Red
    Write-Host "You may need to manually delete and recreate the storage in Azure Portal" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# Verify storage is registered
Write-Host "Step 5: Verifying storage registration..." -ForegroundColor Yellow
$registeredStorage = & $azCliPath containerapp env storage list --name $ContainerAppEnv --resource-group $ResourceGroupName --only-show-errors --output json | ConvertFrom-Json

$dataStorageRegistered = $registeredStorage | Where-Object { $_.name -eq $DataStorageRefName }
$chromaStorageRegistered = $registeredStorage | Where-Object { $_.name -eq $ChromaStorageRefName }

if ($dataStorageRegistered) {
    Write-Host "SUCCESS: Data storage '$DataStorageRefName' is registered" -ForegroundColor Green
    Write-Host "  Points to: $($dataStorageRegistered.properties.azureFile.shareName)" -ForegroundColor Gray
} else {
    Write-Host "ERROR: Data storage '$DataStorageRefName' is NOT registered" -ForegroundColor Red
}

if ($chromaStorageRegistered) {
    Write-Host "SUCCESS: Chroma storage '$ChromaStorageRefName' is registered" -ForegroundColor Green
    Write-Host "  Points to: $($chromaStorageRegistered.properties.azureFile.shareName)" -ForegroundColor Gray
} else {
    Write-Host "ERROR: Chroma storage '$ChromaStorageRefName' is NOT registered" -ForegroundColor Red
}
Write-Host ""

Write-Host "=== Storage Registration Complete ===" -ForegroundColor Green
Write-Host ""

# Step 6: Trigger container app update to remount volumes
Write-Host "Step 6: Triggering container app update..." -ForegroundColor Yellow
Write-Host "This will create a new revision to remount volumes with the registered storage" -ForegroundColor Cyan

# Verify container app exists
$null = & $azCliPath containerapp show --name $ContainerAppName --resource-group $ResourceGroupName --only-show-errors --output json 2>&1 | Out-Null

if ($LASTEXITCODE -eq 0) {
    Write-Host "Found container app: $ContainerAppName" -ForegroundColor Gray
    
    # Update FORCE_ROLL environment variable to trigger a new revision
    Write-Host "Updating FORCE_ROLL to trigger new revision..." -ForegroundColor Cyan
    $forceRollValue = [string](Get-Date -Format 'yyyyMMddHHmmss')
    
    & $azCliPath containerapp update --name $ContainerAppName --resource-group $ResourceGroupName --set-env-vars "FORCE_ROLL=$forceRollValue" --only-show-errors --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "SUCCESS: Container app update triggered" -ForegroundColor Green
        Write-Host "  A new revision will be created and volumes will be remounted" -ForegroundColor Gray
        Write-Host "  This may take 2-5 minutes to complete" -ForegroundColor Gray
    } else {
        Write-Host "WARNING: Could not trigger container app update" -ForegroundColor Yellow
        Write-Host "  You may need to manually update the container app" -ForegroundColor Gray
    }
} else {
    Write-Host "WARNING: Container app '$ContainerAppName' not found" -ForegroundColor Yellow
    Write-Host "  Please manually update your container app to trigger a new revision" -ForegroundColor Gray
}
Write-Host ""

Write-Host "=== Fix Applied Successfully ===" -ForegroundColor Green
Write-Host ""
Write-Host "Summary:" -ForegroundColor Yellow
Write-Host "  - Storage references registered in Container Apps environment" -ForegroundColor Green
Write-Host "  - Storage names match app.yaml configuration" -ForegroundColor Green
Write-Host "  - Container app revision triggered (if found)" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Wait for the new revision to deploy (2-5 minutes)" -ForegroundColor Gray
Write-Host "2. Verify the fix worked:" -ForegroundColor Gray
Write-Host "   - Check container logs:" -ForegroundColor Gray
Write-Host "     az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --follow" -ForegroundColor Cyan
Write-Host "   - Check diagnostics endpoint:" -ForegroundColor Gray
Write-Host "     https://<your-backend-url>/api/diagnostics/filesystem" -ForegroundColor Cyan
Write-Host ""
Write-Host "3. Expected results:" -ForegroundColor Gray
Write-Host "   - /app/data/quotes.jsonl should exist and be readable" -ForegroundColor Gray
Write-Host "   - /app/chroma/quotes/ should exist and contain Chroma DB files" -ForegroundColor Gray
Write-Host "   - chroma.sqlite3 should be present in /app/chroma/quotes/" -ForegroundColor Gray
Write-Host ""
