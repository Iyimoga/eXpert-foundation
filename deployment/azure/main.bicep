targetScope = 'resourceGroup'

@description('Azure region for the API and dashboard resources.')
param location string = resourceGroup().location

@description('Globally unique Container Apps environment name.')
param environmentName string

@description('Globally unique API Container App name.')
param apiAppName string

@description('Globally unique Azure Static Web App name.')
param dashboardName string

@description('Full OCI image reference for the API, for example ghcr.io/owner/expert-api:sha.')
param apiImage string

@description('PostgreSQL connection string for the restricted expert_app role. Must use sslmode=require.')
@secure()
param databaseUrl string

@description('GitHub Container Registry user that owns the private package.')
param registryUsername string

@description('GitHub PAT with read:packages only. Store it as a secure deployment parameter.')
@secure()
param registryReadToken string

@description('Optional OpenAI API key. Leave empty to keep deterministic mock mode.')
@secure()
param openAiApiKey string = ''

@description('OpenAI model identifier. Verify current availability and pricing before enabling live use.')
param openAiModel string = 'gpt-4o-mini'

@description('Maximum public widget messages per assistant in any rolling minute.')
@minValue(1)
@maxValue(10000)
param widgetRequestsPerMinute int = 60

@description('Maximum public widget messages per assistant per UTC day.')
@minValue(1)
@maxValue(1000000)
param widgetRequestsPerDay int = 1000

@description('Exact dashboard origins permitted by the API CORS policy.')
param allowedDashboardOrigins string = 'http://localhost:3000'

@description('Exact issuer URL from the Entra External ID OpenID configuration document.')
param oidcIssuer string

@description('API audience/client ID expected in Entra External ID access tokens.')
param oidcAudience string

@description('JWKS URL from the Entra External ID OpenID configuration document.')
param oidcJwksUrl string

@description('Resource name for the Container Apps Log Analytics workspace.')
param logAnalyticsName string

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: logAnalyticsName
  location: location
  properties: {
    retentionInDays: 30
    features: {
      enableLogAccessUsingOnlyResourcePermissions: true
    }
    sku: {
      name: 'PerGB2018'
    }
  }
}

resource containerEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: environmentName
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
  }
}

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: apiAppName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: containerEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      secrets: concat([
        {
          name: 'database-url'
          value: databaseUrl
        }
        {
          name: 'ghcr-read-token'
          value: registryReadToken
        }
      ], empty(openAiApiKey) ? [] : [{ name: 'openai-api-key', value: openAiApiKey }])
      registries: [
        {
          server: 'ghcr.io'
          username: registryUsername
          passwordSecretRef: 'ghcr-read-token'
        }
      ]
      ingress: {
        external: true
        allowInsecure: false
        targetPort: 8000
        transport: 'auto'
      }
    }
    template: {
      scale: {
        minReplicas: 0
        maxReplicas: 1
      }
      containers: [
        {
          name: 'api'
          image: apiImage
          resources: {
            cpu: 0.25
            memory: '0.5Gi'
          }
          env: concat([
            { name: 'APP_ENV', value: 'staging' }
            { name: 'APP_NAME', value: 'eXpert' }
            { name: 'PORT', value: '8000' }
            { name: 'DATABASE_URL', secretRef: 'database-url' }
            { name: 'LLM_PROVIDER', value: empty(openAiApiKey) ? 'mock' : 'openai' }
            { name: 'LLM_MODEL', value: openAiModel }
            { name: 'LLM_MAX_OUTPUT_TOKENS', value: '300' }
            { name: 'WIDGET_REQUESTS_PER_MINUTE', value: string(widgetRequestsPerMinute) }
            { name: 'WIDGET_REQUESTS_PER_DAY', value: string(widgetRequestsPerDay) }
            { name: 'ALLOWED_DASHBOARD_ORIGINS', value: allowedDashboardOrigins }
            { name: 'OIDC_ISSUER', value: oidcIssuer }
            { name: 'OIDC_AUDIENCE', value: oidcAudience }
            { name: 'OIDC_JWKS_URL', value: oidcJwksUrl }
          ], empty(openAiApiKey) ? [] : [{ name: 'LLM_API_KEY', secretRef: 'openai-api-key' }])
        }
      ]
    }
  }
}

resource dashboard 'Microsoft.Web/staticSites@2022-09-01' = {
  name: dashboardName
  location: location
  sku: {
    name: 'Free'
    tier: 'Free'
  }
}

output apiUrl string = 'https://${api.properties.configuration.ingress.fqdn}'
output dashboardUrl string = 'https://${dashboard.properties.defaultHostname}'
