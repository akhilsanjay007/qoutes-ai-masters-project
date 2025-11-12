# Script to rebuild and redeploy backend with ChromaDB fix
# Usage: .\deployment\azure\redeploy-backend-fix.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend",
    [string]$RegistryName = "acrwisdomai1778083446",
    [string]$ImageTag = "v3"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
$rootDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

Write-Host "=== Rebuilding and Redeploying Backend with ChromaDB Fix ===" -ForegroundColor Green
Write-Host ""

# Step 1: Build Docker image
Write-Host "Step 1: Building Docker image with ChromaDB fix..." -ForegroundColor Yellow
Write-Host "This may take 10-15 minutes..." -ForegroundColor Cyan
Push-Location $rootDir
try {
    docker build -f Dockerfile.backend -t quotes-api-backend:$ImageTag .
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Docker build failed" -ForegroundColor Red
        exit 1
    }
    Write-Host "SUCCESS: Docker image built" -ForegroundColor Green
} finally {
    Pop-Location
}
Write-Host ""

# Step 2: Login to ACR
Write-Host "Step 2: Logging in to Azure Container Registry..." -ForegroundColor Yellow
& $azCliPath acr login --name $RegistryName --only-show-errors
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: ACR login failed" -ForegroundColor Red
    exit 1
}
Write-Host "SUCCESS: Logged in to ACR" -ForegroundColor Green
Write-Host ""

# Step 3: Tag and push image
Write-Host "Step 3: Tagging and pushing image to ACR..." -ForegroundColor Yellow
$imageName = "${RegistryName}.azurecr.io/quotes-api-backend:${ImageTag}"

docker tag "quotes-api-backend:$ImageTag" $imageName
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to tag image" -ForegroundColor Red
    exit 1
}

docker push $imageName
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to push image to ACR" -ForegroundColor Red
    exit 1
}
Write-Host "SUCCESS: Image pushed to ACR" -ForegroundColor Green
Write-Host ""

# Step 4: Update container app
Write-Host "Step 4: Updating container app with new image..." -ForegroundColor Yellow
& $azCliPath containerapp update `
    --name $ContainerAppName `
    --resource-group $ResourceGroupName `
    --image $imageName `
    --only-show-errors `
    --output none

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to update container app" -ForegroundColor Red
    exit 1
}
Write-Host "SUCCESS: Container app updated" -ForegroundColor Green
Write-Host ""

Write-Host "=== Deployment Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "The new revision is being deployed with the ChromaDB fix." -ForegroundColor Cyan
Write-Host "This may take 2-5 minutes to complete." -ForegroundColor Yellow
Write-Host ""
Write-Host "Monitor the deployment:" -ForegroundColor Yellow
Write-Host "  az containerapp revision list --name $ContainerAppName --resource-group $ResourceGroupName" -ForegroundColor Cyan
Write-Host ""
Write-Host "Check logs after deployment:" -ForegroundColor Yellow
Write-Host "  az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --follow" -ForegroundColor Cyan
Write-Host ""
Write-Host "Test the API:" -ForegroundColor Yellow
Write-Host "  .\deployment\azure\check-api-status.ps1" -ForegroundColor Cyan
Write-Host ""

