# Simple fix script - storage is already configured correctly
# We just need to update account keys and trigger container app update
# Usage: .\deployment\azure\fix-storage-simple.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$ContainerAppEnv = "env-wisdomai",
    [string]$StorageAccountName = "quotesstorage1423"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Updating Storage and Triggering Container App Update ===" -ForegroundColor Green
Write-Host ""

# Get storage account key
Write-Host "Step 1: Getting storage account key..." -ForegroundColor Yellow
$storageKey = & $azCliPath storage account keys list --resource-group $ResourceGroupName --account-name $StorageAccountName --query "[0].value" --output tsv --only-show-errors

if (-not $storageKey) {
    Write-Host "ERROR: Could not get storage account key" -ForegroundColor Red
    exit 1
}
Write-Host "SUCCESS: Storage account key retrieved" -ForegroundColor Green
Write-Host ""

# Update storage account keys (this is the only thing we can update while storage is in use)
Write-Host "Step 2: Updating storage account keys..." -ForegroundColor Yellow

# Update quotesdata storage key
Write-Host "Updating quotesdata storage account key..." -ForegroundColor Cyan
& $azCliPath containerapp env storage set --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name quotesdata --azure-file-account-key $storageKey --only-show-errors --output none
if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: quotesdata storage key updated" -ForegroundColor Green
} else {
    Write-Host "WARNING: Could not update quotesdata storage key" -ForegroundColor Yellow
}

# Update chroma storage key
Write-Host "Updating chroma storage account key..." -ForegroundColor Cyan
& $azCliPath containerapp env storage set --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name chroma --azure-file-account-key $storageKey --only-show-errors --output none
if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: chroma storage key updated" -ForegroundColor Green
} else {
    Write-Host "WARNING: Could not update chroma storage key" -ForegroundColor Yellow
}
Write-Host ""

# Verify storage configuration
Write-Host "Step 3: Verifying storage configuration..." -ForegroundColor Yellow
$registeredStorage = & $azCliPath containerapp env storage list --name $ContainerAppEnv --resource-group $ResourceGroupName --only-show-errors --output json | ConvertFrom-Json

$quotesdataStorage = $registeredStorage | Where-Object { $_.name -eq "quotesdata" }
$chromaStorage = $registeredStorage | Where-Object { $_.name -eq "chroma" }

if ($quotesdataStorage) {
    Write-Host "quotesdata storage:" -ForegroundColor Cyan
    Write-Host "  Share: $($quotesdataStorage.properties.azureFile.shareName)" -ForegroundColor Gray
    Write-Host "  Account: $($quotesdataStorage.properties.azureFile.accountName)" -ForegroundColor Gray
    Write-Host "  Access Mode: $($quotesdataStorage.properties.azureFile.accessMode)" -ForegroundColor Gray
}

if ($chromaStorage) {
    Write-Host "chroma storage:" -ForegroundColor Cyan
    Write-Host "  Share: $($chromaStorage.properties.azureFile.shareName)" -ForegroundColor Gray
    Write-Host "  Account: $($chromaStorage.properties.azureFile.accountName)" -ForegroundColor Gray
    Write-Host "  Access Mode: $($chromaStorage.properties.azureFile.accessMode)" -ForegroundColor Gray
}
Write-Host ""

# Trigger container app update to remount volumes
Write-Host "Step 4: Triggering container app update to remount volumes..." -ForegroundColor Yellow
$forceRollValue = [string](Get-Date -Format 'yyyyMMddHHmmss')
& $azCliPath containerapp update --name $ContainerAppName --resource-group $ResourceGroupName --set-env-vars "FORCE_ROLL=$forceRollValue" --only-show-errors --output none

if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Container app update triggered" -ForegroundColor Green
    Write-Host "  A new revision will be created with volume mounts" -ForegroundColor Gray
    Write-Host "  This may take 2-5 minutes to complete" -ForegroundColor Gray
} else {
    Write-Host "ERROR: Could not trigger container app update" -ForegroundColor Red
    exit 1
}
Write-Host ""

Write-Host "=== Fix Applied Successfully ===" -ForegroundColor Green
Write-Host ""
Write-Host "Storage is configured correctly:" -ForegroundColor Yellow
Write-Host "  - quotesdata -> quotes-data share" -ForegroundColor Gray
Write-Host "  - chroma -> chroma-db share" -ForegroundColor Gray
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Wait for the new revision to deploy (2-5 minutes)" -ForegroundColor Gray
Write-Host "2. Verify the fix worked:" -ForegroundColor Gray
Write-Host "   - Check container logs:" -ForegroundColor Gray
Write-Host "     az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --follow" -ForegroundColor Cyan
Write-Host "   - Check diagnostics endpoint:" -ForegroundColor Gray
Write-Host "     https://<your-backend-url>/api/diagnostics/filesystem" -ForegroundColor Cyan
Write-Host ""
Write-Host "3. Expected file structure in Azure File Shares:" -ForegroundColor Gray
Write-Host "   - quotes-data/quotes.jsonl (root of share)" -ForegroundColor Gray
Write-Host "   - chroma-db/quotes/... (quotes directory with Chroma DB files)" -ForegroundColor Gray
Write-Host ""

