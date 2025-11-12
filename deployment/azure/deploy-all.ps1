# PowerShell script to deploy both backend and UI to Azure Container Apps
# Usage: .\deployment\azure\deploy-all.ps1

param(
    [string]$ResourceGroup = "masters-project",
    [string]$BackendAppName = "wisdomai-backend",
    [string]$UiAppName = "quotes-api-ui",
    [string]$AcrName = "acrwisdomai1778083446",
    [string]$EnvName = "env-wisdomai",
    [string]$ImageTag = "latest"
)

$ErrorActionPreference = "Stop"
$scriptDir = $PSScriptRoot

Write-Host "=== Deploying Full Stack to Azure ===" -ForegroundColor Green
Write-Host ""

# Deploy backend first
Write-Host "=== Deploying Backend ===" -ForegroundColor Cyan
& "$scriptDir\deploy-backend.ps1" `
    -ResourceGroup $ResourceGroup `
    -BackendAppName $BackendAppName `
    -AcrName $AcrName `
    -EnvName $EnvName `
    -ImageTag $ImageTag `
    -BuildImage $true `
    -PushImage $true `
    -Deploy $true

if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Backend deployment failed" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "=== Deploying UI ===" -ForegroundColor Cyan
& "$scriptDir\deploy-ui.ps1" `
    -ResourceGroup $ResourceGroup `
    -BackendAppName $BackendAppName `
    -UiAppName $UiAppName `
    -AcrName $AcrName `
    -EnvName $EnvName `
    -ImageTag $ImageTag `
    -BuildImage $true `
    -PushImage $true `
    -Deploy $true

if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: UI deployment failed" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "=== Full Stack Deployment Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Get URLs:" -ForegroundColor Yellow
& "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd" containerapp list --resource-group $ResourceGroup --query "[].{Name:name,URL:properties.configuration.ingress.fqdn}" --output table

