# PowerShell script to deploy UI to Azure Container Apps
# Usage: .\deployment\azure\deploy-ui.ps1 -ResourceGroup "masters-project" -BackendAppName "wisdomai-backend"

param(
    [string]$ResourceGroup = "masters-project",
    [string]$BackendAppName = "wisdomai-backend",
    [string]$UiAppName = "quotes-api-ui",
    [string]$AcrName = "acrwisdomai1778083446",
    [string]$EnvName = "env-wisdomai",
    [string]$ImageTag = "latest",
    [switch]$BuildImage = $true,
    [switch]$PushImage = $true,
    [switch]$Deploy = $true
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
$rootDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

Write-Host "=== Deploying UI to Azure ===" -ForegroundColor Green
Write-Host "Resource Group: $ResourceGroup"
Write-Host "Backend App: $BackendAppName"
Write-Host "UI App: $UiAppName"
Write-Host "ACR: $AcrName"
Write-Host "Environment: $EnvName"
Write-Host "Image Tag: $ImageTag"
Write-Host ""

# Step 1: Get backend URL
Write-Host "Step 1: Getting backend URL..." -ForegroundColor Yellow
$backendUrl = & $azCliPath containerapp show `
    --name $BackendAppName `
    --resource-group $ResourceGroup `
    --query "properties.configuration.ingress.fqdn" `
    --output tsv

if (-not $backendUrl) {
    Write-Host "Error: Could not find backend container app '$BackendAppName' in resource group '$ResourceGroup'" -ForegroundColor Red
    exit 1
}

Write-Host "Backend URL: https://$backendUrl" -ForegroundColor Green
Write-Host ""

# Step 2: Get ACR details
Write-Host "Step 2: Getting ACR details..." -ForegroundColor Yellow
$acrLoginServer = & $azCliPath acr show --name $AcrName --resource-group $ResourceGroup --query "loginServer" --output tsv
if (-not $acrLoginServer) {
    Write-Host "Error: Could not find ACR '$AcrName' in resource group '$ResourceGroup'" -ForegroundColor Red
    exit 1
}
Write-Host "ACR Login Server: $acrLoginServer" -ForegroundColor Green
Write-Host ""

# Step 3: Build Docker image
if ($BuildImage) {
    Write-Host "Step 3: Building UI Docker image..." -ForegroundColor Yellow
    Write-Host "This may take 5-10 minutes..." -ForegroundColor Cyan
    Push-Location $rootDir
    try {
        docker build -f Dockerfile.ui -t quotes-api-ui:$ImageTag .
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Error: Failed to build Docker image" -ForegroundColor Red
            exit 1
        }
        Write-Host "Image built successfully!" -ForegroundColor Green
    } finally {
        Pop-Location
    }
    Write-Host ""
}

# Step 4: Tag and push image to ACR
if ($PushImage) {
    Write-Host "Step 4: Tagging and pushing image to ACR..." -ForegroundColor Yellow
    $imageName = "${acrLoginServer}/quotes-api-ui:${ImageTag}"
    
    # Login to ACR
    & $azCliPath acr login --name $AcrName
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to login to ACR" -ForegroundColor Red
        exit 1
    }
    
    # Tag image
    docker tag "quotes-api-ui:$ImageTag" $imageName
    
    # Push image
    docker push $imageName
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to push image to ACR" -ForegroundColor Red
        exit 1
    }
    Write-Host "Image pushed successfully!" -ForegroundColor Green
    Write-Host ""
}

# Step 5: Deploy UI container app
if ($Deploy) {
    Write-Host "Step 5: Deploying UI container app..." -ForegroundColor Yellow
    
    # Check if UI exists
    $uiExists = & $azCliPath containerapp show --name $UiAppName --resource-group $ResourceGroup 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "UI container app already exists. Updating..." -ForegroundColor Yellow
        & $azCliPath containerapp update `
            --name $UiAppName `
            --resource-group $ResourceGroup `
            --image "${acrLoginServer}/quotes-api-ui:${ImageTag}" `
            --set-env-vars "BACKEND_URL=https://${backendUrl}"
    } else {
        Write-Host "Creating new UI container app..." -ForegroundColor Yellow
        & $azCliPath containerapp create `
            --name $UiAppName `
            --resource-group $ResourceGroup `
            --environment $EnvName `
            --image "${acrLoginServer}/quotes-api-ui:${ImageTag}" `
            --target-port 80 `
            --ingress external `
            --env-vars "BACKEND_URL=https://${backendUrl}" `
            --registry-server $acrLoginServer `
            --cpu 0.5 `
            --memory 1.0Gi `
            --min-replicas 1 `
            --max-replicas 2
    }
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to deploy UI container app" -ForegroundColor Red
        exit 1
    }
    
    Write-Host ""
    
    # Get UI URL
    Write-Host "Step 6: Getting UI URL..." -ForegroundColor Yellow
    $uiUrl = & $azCliPath containerapp show `
        --name $UiAppName `
        --resource-group $ResourceGroup `
        --query "properties.configuration.ingress.fqdn" `
        --output tsv
    
    Write-Host ""
    Write-Host "=== Deployment Complete ===" -ForegroundColor Green
    Write-Host "UI URL: https://$uiUrl" -ForegroundColor Cyan
    Write-Host "Backend URL: https://$backendUrl" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "To view logs:" -ForegroundColor Yellow
    Write-Host "  & `"$azCliPath`" containerapp logs show --name $UiAppName --resource-group $ResourceGroup --follow" -ForegroundColor Gray
}

