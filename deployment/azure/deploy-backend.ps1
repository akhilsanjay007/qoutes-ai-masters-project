# PowerShell script to deploy backend to Azure Container Apps
# Usage: .\deployment\azure\deploy-backend.ps1 -ResourceGroup "masters-project" -BackendAppName "wisdomai-backend"

param(
    [string]$ResourceGroup = "masters-project",
    [string]$BackendAppName = "wisdomai-backend",
    [string]$AcrName = "acrwisdomai1778083446",
    [string]$EnvName = "env-wisdomai",
    [string]$ImageTag = "latest",
    [bool]$BuildImage = $true,
    [bool]$PushImage = $true,
    [bool]$Deploy = $true
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
$rootDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

Write-Host "=== Deploying Backend to Azure ===" -ForegroundColor Green
Write-Host "Resource Group: $ResourceGroup"
Write-Host "Backend App: $BackendAppName"
Write-Host "ACR: $AcrName"
Write-Host "Environment: $EnvName"
Write-Host "Image Tag: $ImageTag"
Write-Host "Build Image: $BuildImage"
Write-Host "Push Image: $PushImage"
Write-Host "Deploy: $Deploy"
Write-Host ""

# Step 1: Get ACR details
Write-Host "Step 1: Getting ACR details..." -ForegroundColor Yellow
$acrLoginServer = & $azCliPath acr show --name $AcrName --resource-group $ResourceGroup --query "loginServer" --output tsv
if (-not $acrLoginServer) {
    Write-Host "Error: Could not find ACR '$AcrName' in resource group '$ResourceGroup'" -ForegroundColor Red
    exit 1
}
Write-Host "ACR Login Server: $acrLoginServer" -ForegroundColor Green
Write-Host ""

# Step 2: Build Docker image
if ($BuildImage -eq $true) {
    Write-Host "Step 2: Building backend Docker image..." -ForegroundColor Yellow
    Write-Host "This may take 10-15 minutes..." -ForegroundColor Cyan
    Push-Location $rootDir
    try {
        docker build -f Dockerfile.backend -t quotes-api-backend:$ImageTag .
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

# Step 3: Tag and push image to ACR
if ($PushImage -eq $true) {
    Write-Host "Step 3: Tagging and pushing image to ACR..." -ForegroundColor Yellow
    $imageName = "${acrLoginServer}/quotes-api-backend:${ImageTag}"
    
    # Login to ACR
    & $azCliPath acr login --name $AcrName
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to login to ACR" -ForegroundColor Red
        exit 1
    }
    
    # Tag image
    docker tag "quotes-api-backend:$ImageTag" $imageName
    
    # Push image
    docker push $imageName
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to push image to ACR" -ForegroundColor Red
        exit 1
    }
    Write-Host "Image pushed successfully!" -ForegroundColor Green
    Write-Host ""
}

# Step 4: Deploy to Azure Container Apps
if ($Deploy -eq $true) {
    Write-Host "Step 4: Deploying to Azure Container Apps..." -ForegroundColor Yellow
    
    # Check if backend exists
    $null = & $azCliPath containerapp show --name $BackendAppName --resource-group $ResourceGroup --output json 2>&1 | Out-Null
    $backendExists = $LASTEXITCODE -eq 0
    
    if ($backendExists) {
        Write-Host "Backend container app already exists. Updating image..." -ForegroundColor Yellow
        
        # Update container app - this preserves existing environment variables and secrets
        & $azCliPath containerapp update `
            --name $BackendAppName `
            --resource-group $ResourceGroup `
            --image "${acrLoginServer}/quotes-api-backend:${ImageTag}"
        
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Error: Failed to update backend container app" -ForegroundColor Red
            exit 1
        }
        
        Write-Host "Backend updated successfully! (Environment variables and secrets preserved)" -ForegroundColor Green
    } else {
        Write-Host "Creating new backend container app..." -ForegroundColor Yellow
        
        # Create backend container app with default environment variables
        & $azCliPath containerapp create `
            --name $BackendAppName `
            --resource-group $ResourceGroup `
            --environment $EnvName `
            --image "${acrLoginServer}/quotes-api-backend:${ImageTag}" `
            --target-port 8000 `
            --ingress external `
            --env-vars `
                PORT=8000 `
                CHROMA_DB_DIR=chroma/quotes `
                QUOTES_DATA_PATH=data/quotes.jsonl `
                RETRIEVAL_TOP_K=3 `
                EMBEDDING_MODEL_NAME=sentence-transformers/all-mpnet-base-v2 `
                OPENAI_BASE_URL=https://api.openai.com/v1 `
                OPENAI_MODEL=gpt-4o-mini `
                OPENAI_TEMPERATURE=0.0 `
                AZURE_SPEECH_REGION=eastus `
            --registry-server $acrLoginServer `
            --cpu 2.0 `
            --memory 4.0Gi `
            --min-replicas 1 `
            --max-replicas 3
        
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Error: Failed to create backend container app" -ForegroundColor Red
            exit 1
        }
        
        Write-Host "Note: You may need to add secrets for OPENAI_API_KEY and AZURE_SPEECH_KEY manually" -ForegroundColor Yellow
        Write-Host "Use: az containerapp secret set --name $BackendAppName --resource-group $ResourceGroup --secrets openai-api-key=YOUR_KEY" -ForegroundColor Gray
    }
    
    Write-Host ""
    
    # Get backend URL
    Write-Host "Step 5: Getting backend URL..." -ForegroundColor Yellow
    $backendUrl = & $azCliPath containerapp show `
        --name $BackendAppName `
        --resource-group $ResourceGroup `
        --query "properties.configuration.ingress.fqdn" `
        --output tsv
    
    Write-Host ""
    Write-Host "=== Deployment Complete ===" -ForegroundColor Green
    Write-Host "Backend URL: https://$backendUrl" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "To view logs:" -ForegroundColor Yellow
    Write-Host "  & `"$azCliPath`" containerapp logs show --name $BackendAppName --resource-group $ResourceGroup --follow" -ForegroundColor Gray
    Write-Host ""
    Write-Host "To update secrets:" -ForegroundColor Yellow
    Write-Host "  & `"$azCliPath`" containerapp secret set --name $BackendAppName --resource-group $ResourceGroup --secrets openai-api-key=YOUR_KEY" -ForegroundColor Gray
    Write-Host "  & `"$azCliPath`" containerapp secret set --name $BackendAppName --resource-group $ResourceGroup --secrets azure-speech-key=YOUR_KEY" -ForegroundColor Gray
}
