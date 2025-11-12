# Deployment

Deploy the Quotes API to Azure Container Apps.

## Prerequisites

- Azure CLI installed and logged in
- Docker installed and running
- Azure resources created:
  - Resource Group: `masters-project`
  - Azure Container Registry: `acrwisdomai1778083446`
  - Container Apps Environment: `env-wisdomai`

## Quick Start

### Setup Storage (One-time)

Upload data to Azure File Shares:

```powershell
.\deployment\azure\setup-file-shares.ps1 -StorageAccountName quotesstorage1423
```

### Deploy Backend

Deploy backend with file download from Azure File Shares:

```powershell
.\deployment\azure\deploy-backend-with-file-share-download.ps1
```

### Deploy UI

```powershell
.\deployment\azure\deploy-ui.ps1
```

### Deploy Both

```powershell
.\deployment\azure\deploy-all.ps1
```

## Scripts

- `setup-file-shares.ps1` - Upload quotes.jsonl and Chroma DB to Azure File Shares
- `deploy-backend-with-file-share-download.ps1` - Deploy backend (downloads files at startup)
- `deploy-backend.ps1` - Deploy backend (without file download, for volume mounts)
- `deploy-ui.ps1` - Deploy UI
- `deploy-all.ps1` - Deploy both backend and UI

## Environment Variables

Backend secrets (set separately):
- `OPENAI_API_KEY` - OpenAI API key
- `AZURE_SPEECH_KEY` - Azure Speech Service key
- `STORAGE_ACCOUNT_KEY` - Storage account key (for file download)

## View Logs

```powershell
az containerapp logs show --name wisdomai-backend --resource-group masters-project --follow
```

## Troubleshooting

### Backend Cannot Connect to Data on Azure File Shares

If the backend is deployed but cannot access data from Azure File Shares, the storage references may not be registered in the Container Apps environment.

**Quick Fix:**

Run the storage fix script to register storage references and trigger a container app update:

```powershell
.\deployment\azure\apply-storage-fix.ps1
```

This script will:
1. Register storage references (`quotesdata` and `chroma`) in the Container Apps environment
2. Link them to the correct Azure File Shares (`quotes-data` and `chroma-db`)
3. Trigger a container app update to remount volumes

**Verify the Fix:**

1. Check container logs:
```powershell
az containerapp logs show --name wisdomai-backend --resource-group masters-project --follow
```

2. Check the diagnostics endpoint:
```
https://<your-backend-url>/api/diagnostics/filesystem
```

3. Verify storage is registered:
```powershell
.\deployment\azure\verify-storage.ps1
```

**Expected Results:**
- `/app/data/quotes.jsonl` should exist and be readable
- `/app/chroma/quotes/` should exist and contain Chroma DB files
- `chroma.sqlite3` should be present in `/app/chroma/quotes/`

### Additional Troubleshooting Scripts

- `verify-storage.ps1` - Verify file share contents and container configuration
- `fix-storage-mounts.ps1` - Comprehensive fix script with detailed diagnostics