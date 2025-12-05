# Azure Deployment Guide

This guide explains how to deploy the File Search application to Microsoft Azure.

## Prerequisites

- Azure subscription
- Azure CLI installed (`az`)
- Docker installed
- OpenAI API key
- Pinecone API key

## Architecture Overview

```
Azure Cloud
├── Azure Blob Storage (file uploads)
├── Azure Cosmos DB (metadata)
├── Azure Container Registry (Docker images)
├── Azure App Service (backend API)
├── Azure Key Vault (secrets)
└── Azure Static Web Apps (frontend - optional)
```

## Quick Start

### 1. Login to Azure

```bash
az login
az account set --subscription "your-subscription-id"
```

### 2. Create Resource Group

```bash
az group create \
  --name file-search-rg \
  --location eastus
```

### 3. Deploy Infrastructure

```bash
az deployment group create \
  --resource-group file-search-rg \
  --template-file azure-deploy.bicep \
  --parameters \
    baseName=file-search \
    environment=prod \
    openaiApiKey="your-openai-key" \
    pineconeApiKey="your-pinecone-key"
```

### 4. Build and Push Docker Image

```bash
# Get ACR login server
ACR_NAME=$(az deployment group show \
  --resource-group file-search-rg \
  --name azure-deploy \
  --query properties.outputs.containerRegistryLoginServer.value \
  --output tsv)

# Login to ACR
az acr login --name ${ACR_NAME}

# Build and push image
docker build -t ${ACR_NAME}/file-search-backend:latest .
docker push ${ACR_NAME}/file-search-backend:latest
```

### 5. Restart Web App

```bash
az webapp restart \
  --resource-group file-search-rg \
  --name file-search-prod-app
```

## Manual Setup

### Step 1: Create Storage Account

```bash
az storage account create \
  --name filesearchstorage \
  --resource-group file-search-rg \
  --location eastus \
  --sku Standard_LRS \
  --kind StorageV2
```

### Step 2: Create Blob Container

```bash
az storage container create \
  --name file-uploads \
  --account-name filesearchstorage \
  --public-access off
```

### Step 3: Create Cosmos DB Account

```bash
az cosmosdb create \
  --name file-search-cosmos \
  --resource-group file-search-rg \
  --locations regionName=eastus failoverPriority=0
```

### Step 4: Create Cosmos DB Database and Container

```bash
# Create database
az cosmosdb sql database create \
  --account-name file-search-cosmos \
  --resource-group file-search-rg \
  --name file-search-db \
  --throughput 400

# Create container
az cosmosdb sql container create \
  --account-name file-search-cosmos \
  --resource-group file-search-rg \
  --database-name file-search-db \
  --name files \
  --partition-key-path "/id"
```

### Step 5: Create Key Vault

```bash
az keyvault create \
  --name file-search-kv \
  --resource-group file-search-rg \
  --location eastus
```

### Step 6: Store Secrets

```bash
az keyvault secret set \
  --vault-name file-search-kv \
  --name openai-api-key \
  --value "your-openai-key"

az keyvault secret set \
  --vault-name file-search-kv \
  --name pinecone-api-key \
  --value "your-pinecone-key"
```

### Step 7: Create Container Registry

```bash
az acr create \
  --name filesearchacr \
  --resource-group file-search-rg \
  --sku Basic \
  --admin-enabled true
```

### Step 8: Create App Service Plan

```bash
az appservice plan create \
  --name file-search-plan \
  --resource-group file-search-rg \
  --is-linux \
  --sku B1
```

### Step 9: Create Web App

```bash
az webapp create \
  --name file-search-app \
  --resource-group file-search-rg \
  --plan file-search-plan \
  --deployment-container-image-name filesearchacr.azurecr.io/file-search-backend:latest
```

### Step 10: Configure Web App

```bash
# Get connection strings
STORAGE_CONNECTION_STRING=$(az storage account show-connection-string \
  --name filesearchstorage \
  --resource-group file-search-rg \
  --output tsv)

COSMOS_ENDPOINT=$(az cosmosdb show \
  --name file-search-cosmos \
  --resource-group file-search-rg \
  --query documentEndpoint \
  --output tsv)

COSMOS_KEY=$(az cosmosdb keys list \
  --name file-search-cosmos \
  --resource-group file-search-rg \
  --query primaryMasterKey \
  --output tsv)

# Set environment variables
az webapp config appsettings set \
  --name file-search-app \
  --resource-group file-search-rg \
  --settings \
    AZURE_STORAGE_CONNECTION_STRING="${STORAGE_CONNECTION_STRING}" \
    AZURE_STORAGE_CONTAINER_NAME="file-uploads" \
    AZURE_COSMOS_ENDPOINT="${COSMOS_ENDPOINT}" \
    AZURE_COSMOS_KEY="${COSMOS_KEY}" \
    AZURE_COSMOS_DATABASE_NAME="file-search-db" \
    AZURE_COSMOS_CONTAINER_NAME="files" \
    OPENAI_API_KEY="@Microsoft.KeyVault(SecretUri=https://file-search-kv.vault.azure.net/secrets/openai-api-key/)" \
    PINECONE_API_KEY="@Microsoft.KeyVault(SecretUri=https://file-search-kv.vault.azure.net/secrets/pinecone-api-key/)"
```

### Step 11: Enable Managed Identity and Grant Key Vault Access

```bash
# Enable system-assigned managed identity
az webapp identity assign \
  --name file-search-app \
  --resource-group file-search-rg

# Get the identity's principal ID
PRINCIPAL_ID=$(az webapp identity show \
  --name file-search-app \
  --resource-group file-search-rg \
  --query principalId \
  --output tsv)

# Grant access to Key Vault
az keyvault set-policy \
  --name file-search-kv \
  --object-id ${PRINCIPAL_ID} \
  --secret-permissions get list
```

## CI/CD with Azure DevOps

The repository includes an `azure-pipelines.yml` file for automated deployments.

### Setup:

1. Create a new pipeline in Azure DevOps
2. Connect to your repository
3. Use the existing `azure-pipelines.yml` file
4. Configure the following variables:
   - `OPENAI_API_KEY` (secret)
   - `PINECONE_API_KEY` (secret)
   - `azureSubscription` (service connection)

### Pipeline Stages:

- **Build**: Builds and pushes Docker image to ACR
- **DeployDev**: Deploys to development environment (on `develop` branch)
- **DeployProd**: Deploys to production environment (on `main` branch)

## Monitoring and Logging

### Enable Application Insights

```bash
# Create Application Insights
az monitor app-insights component create \
  --app file-search-insights \
  --location eastus \
  --resource-group file-search-rg

# Get instrumentation key
INSTRUMENTATION_KEY=$(az monitor app-insights component show \
  --app file-search-insights \
  --resource-group file-search-rg \
  --query instrumentationKey \
  --output tsv)

# Configure Web App
az webapp config appsettings set \
  --name file-search-app \
  --resource-group file-search-rg \
  --settings \
    APPINSIGHTS_INSTRUMENTATIONKEY="${INSTRUMENTATION_KEY}"
```

### View Logs

```bash
# Stream logs
az webapp log tail \
  --name file-search-app \
  --resource-group file-search-rg

# Download logs
az webapp log download \
  --name file-search-app \
  --resource-group file-search-rg
```

## Scaling

### Scale Up (Vertical)

```bash
az appservice plan update \
  --name file-search-plan \
  --resource-group file-search-rg \
  --sku P1V2
```

### Scale Out (Horizontal)

```bash
az appservice plan update \
  --name file-search-plan \
  --resource-group file-search-rg \
  --number-of-workers 3
```

### Auto-scaling

```bash
az monitor autoscale create \
  --resource-group file-search-rg \
  --resource file-search-app \
  --resource-type Microsoft.Web/sites \
  --name autoscale-rules \
  --min-count 1 \
  --max-count 5 \
  --count 1

az monitor autoscale rule create \
  --resource-group file-search-rg \
  --autoscale-name autoscale-rules \
  --condition "CpuPercentage > 70 avg 5m" \
  --scale out 1
```

## Cost Optimization

### Estimated Monthly Costs (Production)

| Service | SKU | Cost/Month |
|---------|-----|------------|
| App Service | B1 | $13 |
| Cosmos DB | 400 RU/s | $24 |
| Blob Storage | 100 GB | $2 |
| Container Registry | Basic | $5 |
| Key Vault | Standard | $0.03 |
| **Total** | | **~$44** |

### Cost Saving Tips:

1. **Use Azure Reserved Instances** - Save up to 72% on App Service
2. **Enable Cosmos DB Autoscale** - Pay only for what you use
3. **Use Blob Storage Lifecycle Policies** - Move old files to Cool/Archive tier
4. **Monitor with Azure Cost Management** - Set budgets and alerts

## Security Best Practices

1. **Enable HTTPS Only**
   ```bash
   az webapp update \
     --name file-search-app \
     --resource-group file-search-rg \
     --https-only true
   ```

2. **Configure Custom Domain and SSL**
   ```bash
   az webapp config hostname add \
     --webapp-name file-search-app \
     --resource-group file-search-rg \
     --hostname yourdomain.com
   ```

3. **Enable Managed Identity** (already done above)

4. **Configure Network Security**
   ```bash
   # Restrict access to specific IPs
   az webapp config access-restriction add \
     --name file-search-app \
     --resource-group file-search-rg \
     --rule-name office-ip \
     --action Allow \
     --ip-address 1.2.3.4/32 \
     --priority 100
   ```

5. **Enable Diagnostic Logs**
   ```bash
   az webapp log config \
     --name file-search-app \
     --resource-group file-search-rg \
     --application-logging filesystem \
     --level information
   ```

## Troubleshooting

### Check Web App Status

```bash
az webapp show \
  --name file-search-app \
  --resource-group file-search-rg \
  --query state
```

### View Application Logs

```bash
az webapp log tail \
  --name file-search-app \
  --resource-group file-search-rg
```

### SSH into Container

```bash
az webapp ssh \
  --name file-search-app \
  --resource-group file-search-rg
```

### Test Health Endpoint

```bash
curl https://file-search-app.azurewebsites.net/api/v1/health
```

## Cleanup

To delete all resources:

```bash
az group delete \
  --name file-search-rg \
  --yes \
  --no-wait
```

## Additional Resources

- [Azure App Service Documentation](https://docs.microsoft.com/azure/app-service/)
- [Azure Cosmos DB Documentation](https://docs.microsoft.com/azure/cosmos-db/)
- [Azure Blob Storage Documentation](https://docs.microsoft.com/azure/storage/blobs/)
- [Azure Key Vault Documentation](https://docs.microsoft.com/azure/key-vault/)

