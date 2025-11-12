# PowerShell script to install AzCopy locally
# Usage: .\deployment\azure\install-azcopy.ps1

$ErrorActionPreference = "Stop"

$scriptDir = $PSScriptRoot
$azCopyDir = Join-Path $scriptDir "azcopy"

Write-Host "=== Installing AzCopy ===" -ForegroundColor Green
Write-Host ""

# Check if AzCopy is already installed
if (Test-Path (Join-Path $azCopyDir "azcopy.exe")) {
    Write-Host "AzCopy is already installed at: $azCopyDir" -ForegroundColor Green
    & (Join-Path $azCopyDir "azcopy.exe") --version
    exit 0
}

# Create azcopy directory
New-Item -ItemType Directory -Force -Path $azCopyDir | Out-Null

# Download AzCopy
Write-Host "Downloading AzCopy..." -ForegroundColor Yellow
$zipPath = Join-Path $env:TEMP "azcopy.zip"
Invoke-WebRequest -Uri "https://aka.ms/downloadazcopy-v10-windows" -OutFile $zipPath -UseBasicParsing

# Extract AzCopy
Write-Host "Extracting AzCopy..." -ForegroundColor Yellow
Expand-Archive -Path $zipPath -DestinationPath $env:TEMP\azcopy-extract -Force

# Find azcopy.exe in extracted files
$azCopyExe = Get-ChildItem -Path "$env:TEMP\azcopy-extract" -Recurse -Filter "azcopy.exe" | Select-Object -First 1

if ($azCopyExe) {
    # Copy to deployment/azure/azcopy directory
    Copy-Item $azCopyExe.FullName -Destination (Join-Path $azCopyDir "azcopy.exe") -Force
    Write-Host "AzCopy installed successfully at: $azCopyDir" -ForegroundColor Green
    
    # Test AzCopy
    & (Join-Path $azCopyDir "azcopy.exe") --version
    Write-Host ""
    Write-Host "AzCopy is ready to use!" -ForegroundColor Green
} else {
    Write-Host "Error: Could not find azcopy.exe in downloaded archive" -ForegroundColor Red
    exit 1
}

# Cleanup
Remove-Item $zipPath -Force -ErrorAction SilentlyContinue
Remove-Item "$env:TEMP\azcopy-extract" -Recurse -Force -ErrorAction SilentlyContinue

