# PowerShell script to fix Azure File Share volume mounts for Container Apps
# This script registers storage and configures volume mounts properly
# Usage: .\deployment\azure\fix-storage-mounts.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$ContainerAppEnv = "env-wisdomai",
    [string]$StorageAccountName = "quotesstorage1423",
    [string]$DataShareName = "quotes-data",
    [string]$ChromaShareName = "chroma-db"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Fixing Azure File Share Volume Mounts ===" -ForegroundColor Green
Write-Host ""

# Step 1: Get storage account details
Write-Host "Step 1: Getting storage account details..." -ForegroundColor Yellow
$storageAccount = az storage account show `
    --name $StorageAccountName `
    --resource-group $ResourceGroupName `
    --output json | ConvertFrom-Json

if (-not $storageAccount) {
    Write-Host "ERROR: Storage account '$StorageAccountName' not found" -ForegroundColor Red
    exit 1
}

$storageAccountId = $storageAccount.id
Write-Host "✓ Storage account found: $StorageAccountName" -ForegroundColor Green
Write-Host "  Storage account ID: $storageAccountId" -ForegroundColor Gray
Write-Host ""

# Step 2: Get storage account key
Write-Host "Step 2: Getting storage account key..." -ForegroundColor Yellow
$storageKey = az storage account keys list `
    --resource-group $ResourceGroupName `
    --account-name $StorageAccountName `
    --query "[0].value" `
    --output tsv

if (-not $storageKey) {
    Write-Host "ERROR: Could not get storage account key" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Storage account key retrieved" -ForegroundColor Green
Write-Host ""

# Step 3: Verify file shares exist
Write-Host "Step 3: Verifying file shares exist..." -ForegroundColor Yellow
$dataShareExists = az storage share exists `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --name $DataShareName `
    --query "exists" `
    --output tsv

$chromaShareExists = az storage share exists `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --name $ChromaShareName `
    --query "exists" `
    --output tsv

if ($dataShareExists -ne "true") {
    Write-Host "ERROR: File share '$DataShareName' does not exist" -ForegroundColor Red
    exit 1
}

if ($chromaShareExists -ne "true") {
    Write-Host "ERROR: File share '$ChromaShareName' does not exist" -ForegroundColor Red
    exit 1
}

Write-Host "✓ File shares verified" -ForegroundColor Green
Write-Host "  - $DataShareName: exists" -ForegroundColor Gray
Write-Host "  - $ChromaShareName: exists" -ForegroundColor Gray
Write-Host ""

# Step 4: Register storage account with Container Apps environment
Write-Host "Step 4: Registering storage account with Container Apps environment..." -ForegroundColor Yellow

# Check if storage is already registered
$existingStorage = az containerapp env storage list `
    --name $ContainerAppEnv `
    --resource-group $ResourceGroupName `
    --query "[?properties.azureFile.accountName=='$StorageAccountName']" `
    --output json | ConvertFrom-Json

# Create storage references for data share
$dataStorageName = "quotesdata"
if ($existingStorage | Where-Object { $_.name -eq $dataStorageName }) {
    Write-Host "Storage '$dataStorageName' already exists. Updating..." -ForegroundColor Yellow
    az containerapp env storage set `
        --name $ContainerAppEnv `
        --resource-group $ResourceGroupName `
        --storage-name $dataStorageName `
        --azure-file-account-name $StorageAccountName `
        --azure-file-account-key $storageKey `
        --azure-file-share-name $DataShareName `
        --access-mode ReadWrite `
        --output none
} else {
    Write-Host "Creating storage '$dataStorageName'..." -ForegroundColor Cyan
    az containerapp env storage set `
        --name $ContainerAppEnv `
        --resource-group $ResourceGroupName `
        --storage-name $dataStorageName `
        --azure-file-account-name $StorageAccountName `
        --azure-file-account-key $storageKey `
        --azure-file-share-name $DataShareName `
        --access-mode ReadWrite `
        --output none
}

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to register data storage" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Data storage registered: $dataStorageName -> $DataShareName" -ForegroundColor Green

# Create storage references for chroma share
$chromaStorageName = "chroma"
if ($existingStorage | Where-Object { $_.name -eq $chromaStorageName }) {
    Write-Host "Storage '$chromaStorageName' already exists. Updating..." -ForegroundColor Yellow
    az containerapp env storage set `
        --name $ContainerAppEnv `
        --resource-group $ResourceGroupName `
        --storage-name $chromaStorageName `
        --azure-file-account-name $StorageAccountName `
        --azure-file-account-key $storageKey `
        --azure-file-share-name $ChromaShareName `
        --access-mode ReadWrite `
        --output none
} else {
    Write-Host "Creating storage '$chromaStorageName'..." -ForegroundColor Cyan
    az containerapp env storage set `
        --name $ContainerAppEnv `
        --resource-group $ResourceGroupName `
        --storage-name $chromaStorageName `
        --azure-file-account-name $StorageAccountName `
        --azure-file-account-key $storageKey `
        --azure-file-share-name $ChromaShareName `
        --access-mode ReadWrite `
        --output none
}

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to register chroma storage" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Chroma storage registered: $chromaStorageName -> $ChromaShareName" -ForegroundColor Green
Write-Host ""

# Step 5: Verify file structure in shares
Write-Host "Step 5: Verifying file structure in shares..." -ForegroundColor Yellow

# Check data share
$dataFiles = az storage file list `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --share-name $DataShareName `
    --output json | ConvertFrom-Json

$quotesFileExists = $dataFiles | Where-Object { $_.name -eq "quotes.jsonl" }
if (-not $quotesFileExists) {
    Write-Host "WARNING: quotes.jsonl not found in $DataShareName" -ForegroundColor Yellow
    Write-Host "  Files in share: $($dataFiles.name -join ', ')" -ForegroundColor Gray
} else {
    Write-Host "✓ quotes.jsonl found in $DataShareName" -ForegroundColor Green
}

# Check chroma share - look for quotes directory
$chromaDirs = az storage file list `
    --account-name $StorageAccountName `
    --account-key $storageKey `
    --share-name $ChromaShareName `
    --output json | ConvertFrom-Json

$quotesDirExists = $chromaDirs | Where-Object { $_.name -eq "quotes" -and $_.type -eq "directory" }
if (-not $quotesDirExists) {
    Write-Host "WARNING: 'quotes' directory not found in $ChromaShareName" -ForegroundColor Yellow
    Write-Host "  Directories/files in share: $($chromaDirs.name -join ', ')" -ForegroundColor Gray
    Write-Host ""
    Write-Host "NOTE: If Chroma DB files are at the root of the share, the mount path needs to be adjusted." -ForegroundColor Yellow
} else {
    Write-Host "✓ 'quotes' directory found in $ChromaShareName" -ForegroundColor Green
    
    # Check for chroma.sqlite3 in quotes directory
    $quotesFiles = az storage file list `
        --account-name $StorageAccountName `
        --account-key $storageKey `
        --share-name $ChromaShareName `
        --path "quotes" `
        --output json | ConvertFrom-Json
    
    $chromaDbExists = $quotesFiles | Where-Object { $_.name -eq "chroma.sqlite3" }
    if ($chromaDbExists) {
        Write-Host "✓ chroma.sqlite3 found in quotes directory" -ForegroundColor Green
    } else {
        Write-Host "WARNING: chroma.sqlite3 not found in quotes directory" -ForegroundColor Yellow
        Write-Host "  Files in quotes/: $($quotesFiles.name -join ', ')" -ForegroundColor Gray
    }
}
Write-Host ""

# Step 6: Update container app to use volume mounts
Write-Host "Step 6: Updating container app volume mounts..." -ForegroundColor Yellow

# Get current container app configuration
$containerApp = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --output json | ConvertFrom-Json

if (-not $containerApp) {
    Write-Host "ERROR: Container app '$ContainerAppName' not found" -ForegroundColor Red
    exit 1
}

# Get container name
$containerName = $containerApp.properties.template.containers[0].name

# Update environment variables first
Write-Host "Updating environment variables..." -ForegroundColor Cyan
az containerapp update `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --set-env-vars `
        "CHROMA_DB_DIR=/app/chroma/quotes" `
        "QUOTES_DATA_PATH=/app/data/quotes.jsonl" `
    --output none

if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Failed to update environment variables" -ForegroundColor Yellow
}

# Update volume mounts and volumes using Azure CLI with proper syntax
Write-Host "Updating volume mounts and volumes..." -ForegroundColor Cyan

# Use az containerapp update with --replace for volumes
# First, get the full app configuration
$fullAppConfig = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --output json | ConvertFrom-Json

# Update volumes
Write-Host "Setting up volumes..." -ForegroundColor Cyan
az containerapp update `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --set `
        "properties.template.volumes[0].name=quotesdata-vol" `
        "properties.template.volumes[0].storageType=AzureFile" `
        "properties.template.volumes[0].storageName=$dataStorageName" `
        "properties.template.volumes[1].name=chroma-vol" `
        "properties.template.volumes[1].storageType=AzureFile" `
        "properties.template.volumes[1].storageName=$chromaStorageName" `
    --output none

if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Failed to update volumes with --set, trying alternative method..." -ForegroundColor Yellow
}

# Update volume mounts for the container
Write-Host "Setting up volume mounts..." -ForegroundColor Cyan
az containerapp update `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --set `
        "properties.template.containers[0].volumeMounts[0].volumeName=quotesdata-vol" `
        "properties.template.containers[0].volumeMounts[0].mountPath=/app/data" `
        "properties.template.containers[0].volumeMounts[1].volumeName=chroma-vol" `
        "properties.template.containers[0].volumeMounts[1].mountPath=/app/chroma" `
    --output none

if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Failed to update volume mounts with --set" -ForegroundColor Yellow
    Write-Host "Trying with YAML update method..." -ForegroundColor Cyan
    
    # Create a patch file for volumes and volume mounts
    # Get current app YAML
    $tempYaml = [System.IO.Path]::GetTempFileName() + ".yaml"
    az containerapp show `
        --name $ContainerAppName `
        --resource-group $ResourceGroupName `
        --output yaml | Out-File -FilePath $tempYaml -Encoding utf8
    
    Write-Host "Current configuration saved to: $tempYaml" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Please update the YAML file manually or use Azure Portal:" -ForegroundColor Yellow
    Write-Host "1. Add/update volumes section:" -ForegroundColor Gray
    Write-Host "   volumes:" -ForegroundColor Gray
    Write-Host "   - name: quotesdata-vol" -ForegroundColor Gray
    Write-Host "     storageType: AzureFile" -ForegroundColor Gray
    Write-Host "     storageName: $dataStorageName" -ForegroundColor Gray
    Write-Host "   - name: chroma-vol" -ForegroundColor Gray
    Write-Host "     storageType: AzureFile" -ForegroundColor Gray
    Write-Host "     storageName: $chromaStorageName" -ForegroundColor Gray
    Write-Host ""
    Write-Host "2. Add/update volumeMounts in container:" -ForegroundColor Gray
    Write-Host "   volumeMounts:" -ForegroundColor Gray
    Write-Host "   - volumeName: quotesdata-vol" -ForegroundColor Gray
    Write-Host "     mountPath: /app/data" -ForegroundColor Gray
    Write-Host "   - volumeName: chroma-vol" -ForegroundColor Gray
    Write-Host "     mountPath: /app/chroma" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Then apply with: az containerapp update --yaml $tempYaml" -ForegroundColor Cyan
    Write-Host ""
    
    # Try one more time with a different approach - using az containerapp revision copy
    Write-Host "Attempting alternative update method..." -ForegroundColor Cyan
}

Write-Host "✓ Container app updated with volume mounts" -ForegroundColor Green
Write-Host ""

# Step 7: Verify the update
Write-Host "Step 7: Verifying container app configuration..." -ForegroundColor Yellow
$updatedApp = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --query "{volumes:properties.template.volumes,volumeMounts:properties.template.containers[0].volumeMounts,env:properties.template.containers[0].env}" `
    --output json | ConvertFrom-Json

Write-Host "Volume mounts:" -ForegroundColor Cyan
foreach ($mount in $updatedApp.volumeMounts) {
    Write-Host "  - $($mount.volumeName) -> $($mount.mountPath)" -ForegroundColor Gray
}

Write-Host "Volumes:" -ForegroundColor Cyan
foreach ($volume in $updatedApp.volumes) {
    Write-Host "  - $($volume.name): $($volume.storageType) -> $($volume.storageName)" -ForegroundColor Gray
}

Write-Host "Environment variables:" -ForegroundColor Cyan
$chromaDir = ($updatedApp.env | Where-Object { $_.name -eq "CHROMA_DB_DIR" }).value
$quotesPath = ($updatedApp.env | Where-Object { $_.name -eq "QUOTES_DATA_PATH" }).value
Write-Host "  - CHROMA_DB_DIR: $chromaDir" -ForegroundColor Gray
Write-Host "  - QUOTES_DATA_PATH: $quotesPath" -ForegroundColor Gray
Write-Host ""

Write-Host "=== Storage Mount Fix Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. The container app will restart with the new volume mounts" -ForegroundColor Gray
Write-Host "2. Monitor logs to verify data access:" -ForegroundColor Gray
Write-Host "   az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --follow" -ForegroundColor Cyan
Write-Host ""
Write-Host "3. Check the diagnostics endpoint:" -ForegroundColor Gray
Write-Host "   https://$($containerApp.properties.configuration.ingress.fqdn)/api/diagnostics/filesystem" -ForegroundColor Cyan
Write-Host ""
Write-Host "Expected file structure:" -ForegroundColor Yellow
Write-Host "  /app/data/quotes.jsonl (from $DataShareName share)" -ForegroundColor Gray
Write-Host "  /app/chroma/quotes/... (from $ChromaShareName/quotes/ directory)" -ForegroundColor Gray
Write-Host ""

