# Script to check API status and logs on Azure
# Usage: .\deployment\azure\check-api-status.ps1

param(
    [string]$ResourceGroupName = "masters-project",
    [string]$ContainerAppName = "wisdomai-backend"
)

$ErrorActionPreference = "Stop"
$azCliPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

Write-Host "=== Checking API Status on Azure ===" -ForegroundColor Green
Write-Host ""

# Get backend URL
Write-Host "Step 1: Getting backend URL..." -ForegroundColor Yellow
$backendUrl = & $azCliPath containerapp show --name $ContainerAppName --resource-group $ResourceGroupName --query "properties.configuration.ingress.fqdn" --output tsv --only-show-errors

if (-not $backendUrl) {
    Write-Host "ERROR: Could not get backend URL" -ForegroundColor Red
    exit 1
}

$backendUrl = "https://$backendUrl"
Write-Host "Backend URL: $backendUrl" -ForegroundColor Cyan
Write-Host ""

# Test health endpoint
Write-Host "Step 2: Testing health endpoint..." -ForegroundColor Yellow
try {
    $healthResponse = Invoke-WebRequest -Uri "$backendUrl/api/health" -Method GET -UseBasicParsing -ErrorAction Stop
    if ($healthResponse.StatusCode -eq 200) {
        Write-Host "SUCCESS: Health check passed" -ForegroundColor Green
        Write-Host "Response: $($healthResponse.Content)" -ForegroundColor Gray
    } else {
        Write-Host "WARNING: Health check returned status $($healthResponse.StatusCode)" -ForegroundColor Yellow
    }
} catch {
    Write-Host "ERROR: Health check failed - $($_.Exception.Message)" -ForegroundColor Red
}
Write-Host ""

# Test diagnostics endpoint
Write-Host "Step 3: Checking diagnostics endpoint..." -ForegroundColor Yellow
try {
    $diagResponse = Invoke-WebRequest -Uri "$backendUrl/api/diagnostics/filesystem" -Method GET -UseBasicParsing -ErrorAction Stop
    if ($diagResponse.StatusCode -eq 200) {
        Write-Host "SUCCESS: Diagnostics endpoint accessible" -ForegroundColor Green
        $diagData = $diagResponse.Content | ConvertFrom-Json
        
        Write-Host "File System Status:" -ForegroundColor Cyan
        if ($diagData.file_checks.quotes_jsonl.exists) {
            Write-Host "  - quotes.jsonl: EXISTS" -ForegroundColor Green
            Write-Host "    Path: $($diagData.file_checks.quotes_jsonl.path)" -ForegroundColor Gray
            Write-Host "    Size: $([math]::Round($diagData.file_checks.quotes_jsonl.size / 1MB, 2)) MB" -ForegroundColor Gray
        } else {
            Write-Host "  - quotes.jsonl: NOT FOUND" -ForegroundColor Red
            Write-Host "    Path: $($diagData.file_checks.quotes_jsonl.path)" -ForegroundColor Gray
        }
        
        if ($diagData.file_checks.chroma_db.exists) {
            Write-Host "  - chroma_db: EXISTS" -ForegroundColor Green
            Write-Host "    Path: $($diagData.file_checks.chroma_db.path)" -ForegroundColor Gray
            if ($diagData.file_checks.chroma_db.contents) {
                Write-Host "    Files: $($diagData.file_checks.chroma_db.contents -join ', ')" -ForegroundColor Gray
            }
        } else {
            Write-Host "  - chroma_db: NOT FOUND" -ForegroundColor Red
            Write-Host "    Path: $($diagData.file_checks.chroma_db.path)" -ForegroundColor Gray
        }
    } else {
        Write-Host "WARNING: Diagnostics returned status $($diagResponse.StatusCode)" -ForegroundColor Yellow
    }
} catch {
    Write-Host "ERROR: Diagnostics check failed - $($_.Exception.Message)" -ForegroundColor Red
}
Write-Host ""

# Test RAG endpoint (simple test)
Write-Host "Step 4: Testing RAG endpoint..." -ForegroundColor Yellow
$testQuery = @{
    query = "What is wisdom?"
    top_k = 3
} | ConvertTo-Json

try {
    $ragResponse = Invoke-WebRequest -Uri "$backendUrl/api/rag" -Method POST -Body $testQuery -ContentType "application/json" -UseBasicParsing -ErrorAction Stop
    if ($ragResponse.StatusCode -eq 200) {
        Write-Host "SUCCESS: RAG endpoint is working" -ForegroundColor Green
        $ragData = $ragResponse.Content | ConvertFrom-Json
        Write-Host "Response preview:" -ForegroundColor Cyan
        if ($ragData.answer) {
            $preview = $ragData.answer.Substring(0, [Math]::Min(200, $ragData.answer.Length))
            Write-Host "  $preview..." -ForegroundColor Gray
        }
    } else {
        Write-Host "WARNING: RAG endpoint returned status $($ragResponse.StatusCode)" -ForegroundColor Yellow
        Write-Host "Response: $($ragResponse.Content)" -ForegroundColor Gray
    }
} catch {
    Write-Host "ERROR: RAG endpoint failed - $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $responseBody = $reader.ReadToEnd()
        Write-Host "Error details: $responseBody" -ForegroundColor Red
    }
}
Write-Host ""

# Show how to check logs
Write-Host "=== How to Check Logs ===" -ForegroundColor Green
Write-Host ""
Write-Host "1. View recent logs (last 100 lines):" -ForegroundColor Yellow
Write-Host "   az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --tail 100" -ForegroundColor Cyan
Write-Host ""
Write-Host "2. Follow logs in real-time:" -ForegroundColor Yellow
Write-Host "   az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --follow" -ForegroundColor Cyan
Write-Host ""
Write-Host "3. View logs with filtering (errors only):" -ForegroundColor Yellow
Write-Host "   az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --tail 500 | Select-String -Pattern 'error|Error|ERROR|exception|Exception|failed|Failed'" -ForegroundColor Cyan
Write-Host ""
Write-Host "4. View logs for specific revision:" -ForegroundColor Yellow
Write-Host "   az containerapp revision list --name $ContainerAppName --resource-group $ResourceGroupName" -ForegroundColor Cyan
Write-Host "   az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroupName --revision <revision-name>" -ForegroundColor Cyan
Write-Host ""

# Show API endpoints
Write-Host "=== Available API Endpoints ===" -ForegroundColor Green
Write-Host ""
Write-Host "Health & Diagnostics:" -ForegroundColor Yellow
Write-Host "  GET  $backendUrl/api/health" -ForegroundColor Cyan
Write-Host "  GET  $backendUrl/api/diagnostics/filesystem" -ForegroundColor Cyan
Write-Host "  GET  $backendUrl/api/version" -ForegroundColor Cyan
Write-Host "  GET  $backendUrl/api/metrics" -ForegroundColor Cyan
Write-Host ""
Write-Host "Quotes:" -ForegroundColor Yellow
Write-Host "  GET  $backendUrl/api/quotes/random?count=10" -ForegroundColor Cyan
Write-Host "  GET  $backendUrl/api/quotes?page=1&page_size=50" -ForegroundColor Cyan
Write-Host "  GET  $backendUrl/api/categories" -ForegroundColor Cyan
Write-Host "  GET  $backendUrl/api/authors" -ForegroundColor Cyan
Write-Host ""
Write-Host "RAG (Main Feature):" -ForegroundColor Yellow
Write-Host "  POST $backendUrl/api/rag" -ForegroundColor Cyan
Write-Host "     Body: {`"query`": `"your question here`", `"top_k`": 3}" -ForegroundColor Gray
Write-Host ""
Write-Host "TTS:" -ForegroundColor Yellow
Write-Host "  POST $backendUrl/api/tts" -ForegroundColor Cyan
Write-Host ""
Write-Host "API Documentation:" -ForegroundColor Yellow
Write-Host "  GET  $backendUrl/docs" -ForegroundColor Cyan
Write-Host ""

Write-Host "=== Quick Test Commands ===" -ForegroundColor Green
Write-Host ""
Write-Host "Test RAG endpoint with curl:" -ForegroundColor Yellow
Write-Host "curl -X POST `"$backendUrl/api/rag`" -H `"Content-Type: application/json`" -d '{\"query\": \"What is wisdom?\", \"top_k\": 3}'" -ForegroundColor Cyan
Write-Host ""
Write-Host "Test with PowerShell:" -ForegroundColor Yellow
Write-Host '$body = @{query = "What is wisdom?"; top_k = 3} | ConvertTo-Json' -ForegroundColor Cyan
Write-Host "Invoke-WebRequest -Uri `"$backendUrl/api/rag`" -Method POST -Body `$body -ContentType 'application/json'" -ForegroundColor Cyan
Write-Host ""

