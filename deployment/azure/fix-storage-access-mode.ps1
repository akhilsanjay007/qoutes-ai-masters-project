# Script to fix storage access mode from ReadOnly to ReadWrite
# Usage: .\deployment\azure\fix-storage-access-mode.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$ContainerAppEnv = "env-wisdomai",
    [string]$StorageAccountName = "quotesstorage1423"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Fixing Storage Access Mode ===" -ForegroundColor Green
Write-Host "Changing storage from ReadOnly to ReadWrite for ChromaDB" -ForegroundColor Cyan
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

# Check current storage configuration
Write-Host "Step 2: Checking current storage configuration..." -ForegroundColor Yellow
$chromaStorage = & $azCliPath containerapp env storage show --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name chroma --only-show-errors --output json | ConvertFrom-Json
$quotesStorage = & $azCliPath containerapp env storage show --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name quotesdata --only-show-errors --output json | ConvertFrom-Json

Write-Host "Current access modes:" -ForegroundColor Cyan
Write-Host "  chroma: $($chromaStorage.properties.azureFile.accessMode)" -ForegroundColor Gray
Write-Host "  quotesdata: $($quotesStorage.properties.azureFile.accessMode)" -ForegroundColor Gray
Write-Host ""

# Update chroma storage to ReadWrite
if ($chromaStorage.properties.azureFile.accessMode -eq "ReadOnly") {
    Write-Host "Step 3: Updating chroma storage to ReadWrite..." -ForegroundColor Yellow
    Write-Host "WARNING: This requires removing and recreating the storage (storage is in use)" -ForegroundColor Yellow
    Write-Host ""
    
    # We need to remove volume mounts first, then update storage, then re-add mounts
    Write-Host "Removing volume mounts from container app..." -ForegroundColor Cyan
    & $azCliPath containerapp update `
        --name $ContainerAppName `
        --resource-group $ResourceGroupName `
        --remove-env-vars "FORCE_ROLL" `
        --set "properties.template.containers[0].volumeMounts=[]" `
        --set "properties.template.volumes=[]" `
        --only-show-errors `
        --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "SUCCESS: Volume mounts removed" -ForegroundColor Green
        Start-Sleep -Seconds 5
        
        # Remove storage
        Write-Host "Removing chroma storage..." -ForegroundColor Cyan
        & $azCliPath containerapp env storage remove --name $ContainerAppEnv --resource-group $ResourceGroupName --storage-name chroma --yes --only-show-errors --output none
        Start-Sleep -Seconds 3
        
        # Recreate with ReadWrite
        Write-Host "Recreating chroma storage with ReadWrite access..." -ForegroundColor Cyan
        & $azCliPath containerapp env storage set `
            --name $ContainerAppEnv `
            --resource-group $ResourceGroupName `
            --storage-name chroma `
            --azure-file-account-name $StorageAccountName `
            --azure-file-account-key $storageKey `
            --azure-file-share-name chroma-db `
            --access-mode ReadWrite `
            --only-show-errors `
            --output none
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "SUCCESS: Chroma storage recreated with ReadWrite access" -ForegroundColor Green
        } else {
            Write-Host "ERROR: Failed to recreate chroma storage" -ForegroundColor Red
            exit 1
        }
        
        # Re-add volume mounts
        Write-Host "Re-adding volume mounts..." -ForegroundColor Cyan
        & $azCliPath containerapp update `
            --name $ContainerAppName `
            --resource-group $ResourceGroupName `
            --set "properties.template.volumes[0].name=quotesdata-vol" `
            --set "properties.template.volumes[0].storageType=AzureFile" `
            --set "properties.template.volumes[0].storageName=quotesdata" `
            --set "properties.template.volumes[1].name=chroma-vol" `
            --set "properties.template.volumes[1].storageType=AzureFile" `
            --set "properties.template.volumes[1].storageName=chroma" `
            --set "properties.template.containers[0].volumeMounts[0].volumeName=quotesdata-vol" `
            --set "properties.template.containers[0].volumeMounts[0].mountPath=/app/data" `
            --set "properties.template.containers[0].volumeMounts[1].volumeName=chroma-vol" `
            --set "properties.template.containers[0].volumeMounts[1].mountPath=/app/chroma" `
            --only-show-errors `
            --output none
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "SUCCESS: Volume mounts re-added" -ForegroundColor Green
        } else {
            Write-Host "WARNING: Volume mounts may need to be added manually" -ForegroundColor Yellow
        }
    } else {
        Write-Host "ERROR: Could not remove volume mounts" -ForegroundColor Red
        Write-Host "You may need to manually update the container app in Azure Portal" -ForegroundColor Yellow
    }
} else {
    Write-Host "chroma storage already has ReadWrite access" -ForegroundColor Green
}

# Update quotesdata storage to ReadWrite if needed
if ($quotesStorage.properties.azureFile.accessMode -eq "ReadOnly") {
    Write-Host "Updating quotesdata storage to ReadWrite..." -ForegroundColor Yellow
    & $azCliPath containerapp env storage set `
        --name $ContainerAppEnv `
        --resource-group $ResourceGroupName `
        --storage-name quotesdata `
        --azure-file-account-key $storageKey `
        --access-mode ReadWrite `
        --only-show-errors `
        --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "SUCCESS: quotesdata storage updated to ReadWrite" -ForegroundColor Green
    } else {
        Write-Host "WARNING: Could not update quotesdata storage (may need manual update)" -ForegroundColor Yellow
    }
} else {
    Write-Host "quotesdata storage already has ReadWrite access" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Fix Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Storage access modes updated. A new revision will be created." -ForegroundColor Cyan
Write-Host "Wait 2-5 minutes for the new revision to deploy." -ForegroundColor Yellow
Write-Host ""
Write-Host "Verify the fix:" -ForegroundColor Yellow
Write-Host "  .\deployment\azure\check-api-status.ps1" -ForegroundColor Cyan
Write-Host ""

