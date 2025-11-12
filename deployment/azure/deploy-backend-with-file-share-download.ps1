# Deploy backend with download-at-startup from Azure File Shares
# This is a fallback if volume mounts don't work

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$ContainerAppEnv = "env-wisdomai",
    [string]$RegistryName = "acrwisdomai1778083446",
    [string]$ImageTag = "v3",
    [string]$StorageAccountName = "quotesstorage1423"
)

Write-Host "=== Deploy Backend with File Share Download ===" -ForegroundColor Green
Write-Host ""

# Suppress Azure CLI warnings
$env:AZURE_CORE_OUTPUT = "none"

# Get storage account key
Write-Host "Getting storage account key..." -ForegroundColor Yellow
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

# Build Docker image
Write-Host "Building Docker image..." -ForegroundColor Yellow
docker build -f Dockerfile.backend.with-storage -t $RegistryName.azurecr.io/quotes-api-backend:$ImageTag .

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker build failed" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Docker image built" -ForegroundColor Green
Write-Host ""

# Login to ACR
Write-Host "Logging in to Azure Container Registry..." -ForegroundColor Yellow
az acr login --name $RegistryName

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: ACR login failed" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Logged in to ACR" -ForegroundColor Green
Write-Host ""

# Push image to ACR
Write-Host "Pushing image to ACR..." -ForegroundColor Yellow
docker push $RegistryName.azurecr.io/quotes-api-backend:$ImageTag

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker push failed" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Image pushed to ACR" -ForegroundColor Green
Write-Host ""

# Update container app with new image and environment variables
Write-Host "Updating container app..." -ForegroundColor Yellow

# Get existing secrets
$existingSecrets = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --query "properties.template.containers[0].env[?secretRef!=null].{name:name,secretRef:secretRef}" `
    --output json | ConvertFrom-Json

# Prepare environment variables
$envVars = @(
    "QUOTES_DATA_PATH=/app/data/quotes.jsonl",
    "CHROMA_DB_DIR=/app/chroma/quotes",
    "STORAGE_ACCOUNT_NAME=$StorageAccountName"
)

# Add existing environment variables (non-secrets)
$existingEnvVars = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --query "properties.template.containers[0].env[?secretRef==null && name!='QUOTES_DATA_PATH' && name!='CHROMA_DB_DIR' && name!='STORAGE_ACCOUNT_NAME' && name!='STORAGE_ACCOUNT_KEY'].{name:name,value:value}" `
    --output json | ConvertFrom-Json

foreach ($var in $existingEnvVars) {
    $envVars += "$($var.name)=$($var.value)"
}

# Add secret references
$secretRefs = @()
foreach ($secret in $existingSecrets) {
    $secretRefs += "$($secret.name)=secretref:$($secret.secretRef)"
}

# Add storage account key as secret
$secretRefs += "STORAGE_ACCOUNT_KEY=secretref:storage-account-key"

# Update container app
az containerapp update `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --image "$RegistryName.azurecr.io/quotes-api-backend:$ImageTag" `
    --set-env-vars $envVars `
    --set-secrets $secretRefs `
    --output none

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Container app update failed" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Container app updated" -ForegroundColor Green
Write-Host ""

# Set storage account key secret if it doesn't exist
Write-Host "Setting storage account key secret..." -ForegroundColor Yellow
az containerapp secret set `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --secrets "storage-account-key=$storageKey" `
    --output none

if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Failed to set storage account key secret (might already exist)" -ForegroundColor Yellow
}

Write-Host "✓ Storage account key secret set" -ForegroundColor Green
Write-Host ""

Write-Host "=== Deployment Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "The container will download files from Azure File Shares at startup." -ForegroundColor Cyan
Write-Host "This may take 10-30 minutes for the first startup." -ForegroundColor Yellow
Write-Host ""
Write-Host "Monitor logs with:" -ForegroundColor Cyan
Write-Host "  az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --follow" -ForegroundColor Gray
Write-Host ""

