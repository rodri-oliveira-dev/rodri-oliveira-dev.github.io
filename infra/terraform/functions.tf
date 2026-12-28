resource "azurerm_storage_account" "functions" {
  name                             = local.function_storage_name
  resource_group_name              = data.azurerm_resource_group.web_push.name
  location                         = data.azurerm_resource_group.web_push.location
  account_tier                     = "Standard"
  account_replication_type         = "LRS"
  account_kind                     = "StorageV2"
  access_tier                      = "Hot"
  https_traffic_only_enabled       = true
  min_tls_version                  = "TLS1_2"
  shared_access_key_enabled        = false
  default_to_oauth_authentication  = true
  public_network_access            = "Enabled"
  allow_nested_items_to_be_public  = false
  cross_tenant_replication_enabled = false
  local_user_enabled               = false

  # The storage account has its own principal; it receives no RBAC assignments.
  # The Function continues to use its dedicated user-assigned runtime identity.
  identity {
    type = "SystemAssigned"
  }

  blob_properties {
    versioning_enabled = true

    container_delete_retention_policy {
      days = 7
    }

    delete_retention_policy {
      days = 7
    }
  }

  tags = local.common_tags
}

resource "azurerm_storage_container" "function_releases" {
  name                  = local.deployment_container
  storage_account_id    = azurerm_storage_account.functions.id
  container_access_type = "private"
}

resource "azurerm_storage_queue" "campaigns" {
  name               = local.campaign_queue_name
  storage_account_id = azurerm_storage_account.functions.id
}

resource "azurerm_storage_queue" "campaigns_poison" {
  name               = local.poison_queue_name
  storage_account_id = azurerm_storage_account.functions.id
}

resource "azurerm_service_plan" "functions" {
  name                = local.function_plan_name
  resource_group_name = data.azurerm_resource_group.web_push.name
  location            = data.azurerm_resource_group.web_push.location
  os_type             = "Linux"
  sku_name            = "FC1"

  tags = local.common_tags
}

locals {
  site_allowed_origins = distinct(concat(
    [lower(var.site_public_origin)],
    sort([for origin in var.site_additional_origins : lower(origin)])
  ))

  # Apenas configuração não secreta; valores VAPID ficam exclusivamente no Key Vault.
  function_switch_names = jsondecode(file("${path.module}/function-switches.json"))
  function_app_settings = merge({
    AzureWebJobsStorage__accountName                    = azurerm_storage_account.functions.name
    AzureWebJobsStorage__credential                     = "managedidentity"
    AzureWebJobsStorage__clientId                       = azurerm_user_assigned_identity.functions_runtime.client_id
    CampaignQueue__queueServiceUri                      = azurerm_storage_account.functions.primary_queue_endpoint
    CampaignQueue__credential                           = "managedidentity"
    CampaignQueue__clientId                             = azurerm_user_assigned_identity.functions_runtime.client_id
    Notifications__CosmosEndpoint                       = "https://${local.cosmos_account_name}.documents.azure.com:443/"
    Notifications__CosmosDatabaseName                   = local.subscriptions_database
    Notifications__CosmosContainerName                  = local.subscriptions_container
    Notifications__SubscriptionRecoveryEpoch            = var.subscription_recovery_epoch
    Notifications__KeyVaultUri                          = azurerm_key_vault.vapid.vault_uri
    Notifications__DeploymentEnvironment                = var.environment
    Notifications__VapidSubject                         = "${lower(var.site_public_origin)}/"
    Notifications__VapidPublicKeySecretName             = "vapid-public-key"
    Notifications__VapidPrivateKeySecretName            = "vapid-private-key"
    Notifications__PublicLaunchEnabled                  = tostring(var.enable_public_web_push)
    Notifications__BookEditionsEnabled                  = tostring(var.enable_book_web_push)
    Notifications__AuthorialDestinationsEnabled         = tostring(var.enable_authorial_web_push)
    Notifications__PushTimeToLiveSeconds                = "86400"
    Notifications__RequestTimeoutSeconds                = "15"
    Notifications__AllowedOriginsJson                   = jsonencode(local.site_allowed_origins)
    Notifications__MaximumRequestBodyBytes              = "8192"
    Notifications__MaximumConcurrentRequestsPerInstance = "8"
    Notifications__CampaignQueueUri                     = "${azurerm_storage_account.functions.primary_queue_endpoint}${azurerm_storage_queue.campaigns.name}"
    Notifications__ManualTestEnabled                    = "false"
    Notifications__ManualTestWindowClosesAtUtc          = "1970-01-01T00:00:00Z"
    Notifications__ManualTestTimeToLiveSeconds          = "3600"
    Notifications__ManualTestRetentionSeconds           = "86400"
    Notifications__AdministrativeAudience               = var.manual_test_api_audience
    Notifications__AdministrativeIssuer                 = var.manual_test_api_issuer
    Notifications__AdministrativeCallerObjectId         = var.manual_test_caller_object_id
    GatewayAuthentication__Audience                     = var.manual_test_api_audience
    GatewayAuthentication__Issuer                       = var.manual_test_api_issuer
    GatewayAuthentication__CallerObjectId               = var.gateway_caller_object_id
    GatewayAuthentication__CallerClientId               = var.gateway_client_id
    AZURE_CLIENT_ID                                     = azurerm_user_assigned_identity.functions_runtime.client_id
    }, {
    for function_name in local.function_switch_names :
    "AzureWebJobs.${function_name}.Disabled" => tostring(!var.enable_public_web_push)
  })

  function_service_plan_id_segments = split("/", azurerm_service_plan.functions.id)
}

resource "azapi_resource" "function_app" {
  count = var.create_function_app ? 1 : 0

  type      = "Microsoft.Web/sites@2024-11-01"
  parent_id = data.azurerm_resource_group.web_push.id
  name      = local.function_app_name
  location  = data.azurerm_resource_group.web_push.location
  tags      = local.common_tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.functions_runtime.id]
  }

  # A saída padrão já está desabilitada no provider. Não exportar a configuração.
  response_export_values = ["properties.defaultHostName"]

  body = {
    kind = "functionapp,linux"
    properties = {
      # O GET do Microsoft.Web normaliza somente o segmento do tipo para
      # `serverfarms`; o provider AzureRM expõe `serverFarms`. Preserve os
      # demais segmentos e normalize essa diferença para evitar update eterno.
      serverFarmId = join("/", [
        for index, segment in local.function_service_plan_id_segments :
        segment == "serverFarms" && try(local.function_service_plan_id_segments[index - 1] == "Microsoft.Web", false) ? "serverfarms" : segment
      ])
      enabled             = true
      httpsOnly           = true
      publicNetworkAccess = "Enabled"
      functionAppConfig = {
        deployment = {
          storage = {
            type  = "blobContainer"
            value = "${azurerm_storage_account.functions.primary_blob_endpoint}${azurerm_storage_container.function_releases.name}"
            authentication = {
              type                           = "UserAssignedIdentity"
              userAssignedIdentityResourceId = azurerm_user_assigned_identity.functions_runtime.id
            }
          }
        }
        runtime = {
          name    = "dotnet-isolated"
          version = "10.0"
        }
        scaleAndConcurrency = {
          instanceMemoryMB     = var.function_instance_memory_mb
          maximumInstanceCount = var.function_maximum_instance_count
          alwaysReady          = []
        }
      }
      siteConfig = {
        http20Enabled = true
        appSettings = [
          for name, value in local.function_app_settings : {
            name  = name
            value = value
          }
        ]
      }
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

# Flex persiste TLS e CORS no filho config/web. O GET do site não devolve TLS.
# Um único update_resource gerencia ambos sem escritas concorrentes no filho.
resource "azapi_update_resource" "function_tls_config" {
  count = var.create_function_app ? 1 : 0

  type        = "Microsoft.Web/sites/config@2024-11-01"
  resource_id = "${azapi_resource.function_app[0].id}/config/web"
  locks       = [azapi_resource.function_app[0].id]

  body = {
    properties = {
      minTlsVersion    = "1.2"
      scmMinTlsVersion = "1.2"
      cors = {
        allowedOrigins     = local.site_allowed_origins
        supportCredentials = false
      }
    }
  }
}

# The Microsoft.Web RP materializes authsettingsV2 with the site even while Easy
# Auth is disabled. Manage that existing child without importing it or owning its
# lifecycle. Easy Auth validates Entra tokens when supplied but keeps the public
# routes anonymous; the administrative function still validates the exact
# audience, issuer, caller object and app role from the authenticated principal.
resource "azapi_update_resource" "function_auth_settings" {
  count = var.create_function_app && var.manual_test_api_client_id != "disabled" ? 1 : 0

  type        = "Microsoft.Web/sites/config@2024-11-01"
  resource_id = "${azapi_resource.function_app[0].id}/config/authsettingsV2"
  locks       = [azapi_resource.function_app[0].id]

  body = {
    properties = {
      platform = {
        enabled        = true
        runtimeVersion = "~1"
      }
      globalValidation = {
        requireAuthentication       = false
        unauthenticatedClientAction = "AllowAnonymous"
      }
      identityProviders = {
        azureActiveDirectory = {
          enabled = true
          registration = {
            clientId     = var.manual_test_api_client_id
            openIdIssuer = var.manual_test_api_issuer
          }
          validation = {
            allowedAudiences = [var.manual_test_api_audience]
          }
        }
      }
      login = {
        tokenStore = {
          enabled = false
        }
      }
    }
  }
}

# O RP pode materializar estas políticas junto com o site. Atualizar o recurso
# existente, sem import ou DELETE, em vez de tentar criar um filho já existente.
# A disponibilidade de ambos os endpoints no Flex precisa de validação operacional.
resource "azapi_update_resource" "function_publishing_policy" {
  for_each = var.create_function_app ? toset(["ftp", "scm"]) : toset([])

  type        = "Microsoft.Web/sites/basicPublishingCredentialsPolicies@2024-11-01"
  resource_id = "${azapi_resource.function_app[0].id}/basicPublishingCredentialsPolicies/${each.key}"
  locks       = [azapi_resource.function_app[0].id]

  body = {
    properties = {
      allow = false
    }
  }
}
