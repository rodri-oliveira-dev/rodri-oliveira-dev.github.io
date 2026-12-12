locals {
  environment_name         = "web-push-notifications-dev"
  github_actions_audiences = ["api://AzureADTokenExchange"]
  github_actions_issuer    = "https://token.actions.githubusercontent.com"
  github_actions_subject   = "repo:rodri-oliveira-dev@3470248/rodri-oliveira-dev.github.io@1350159615:environment:${local.environment_name}"
  resource_group_id        = "/subscriptions/${var.subscription_id}/resourceGroups/rg-portfolio-push-workload-dev"
  cosmos_account_id        = "${local.resource_group_id}/providers/Microsoft.DocumentDB/databaseAccounts/cos-portpush-dev-1350159615"
  cosmos_container_scope   = "${local.cosmos_account_id}/dbs/notifications/colls/subscriptions"
  campaign_queue_scope     = "${local.resource_group_id}/providers/Microsoft.Storage/storageAccounts/stportpushdev1350159615/queueServices/default/queues/web-push-campaigns"
  queue_sender_role_id     = "c6a89b2d-59bc-44d0-9896-0f6e12d7b80a"
  function_app_scope       = "${local.resource_group_id}/providers/Microsoft.Web/sites/func-portpush-dev-1350159615"
}

# Administrative ARM identity is separate from the notification sender and gateway.
# Its role is assigned only at the existing Function App. The GitHub Environment
# release-dev supplies central human approval; terraform-dev supplies OIDC.
resource "azuread_application" "diagnostic_window" {
  display_name            = "app-portfolio-push-diagnostic-window-dev"
  prevent_duplicate_names = true
  sign_in_audience        = "AzureADMyOrg"
  lifecycle { prevent_destroy = true }
}

resource "azuread_service_principal" "diagnostic_window" {
  client_id = azuread_application.diagnostic_window.client_id
  lifecycle { prevent_destroy = true }
}

resource "azuread_application_federated_identity_credential" "diagnostic_window" {
  application_id = azuread_application.diagnostic_window.id
  audiences      = local.github_actions_audiences
  display_name   = "github-web-push-diagnostic-window"
  issuer         = local.github_actions_issuer
  subject        = "repo:rodri-oliveira-dev@3470248/rodri-oliveira-dev.github.io@1350159615:environment:terraform-dev"
}

resource "azurerm_role_definition" "diagnostic_window" {
  name        = "Portfolio Web Push Diagnostic Window Operator"
  scope       = local.resource_group_id
  description = "Read and reconcile app settings on the single Web Push Function App."
  permissions {
    actions = [
      "Microsoft.Web/sites/read",
      "Microsoft.Web/sites/config/read",
      "Microsoft.Web/sites/config/write",
      "Microsoft.Web/sites/config/list/action",
    ]
  }
  assignable_scopes = [local.resource_group_id]
}

resource "azurerm_role_assignment" "diagnostic_window" {
  scope              = local.function_app_scope
  role_definition_id = azurerm_role_definition.diagnostic_window.role_definition_resource_id
  principal_id       = azuread_service_principal.diagnostic_window.object_id
}

resource "azuread_application" "manual_test_api" {
  display_name            = "app-portfolio-push-manual-test-api-dev"
  identifier_uris         = ["api://${var.tenant_id}/portfolio-web-push-manual-test-dev"]
  prevent_duplicate_names = true
  sign_in_audience        = "AzureADMyOrg"

  api {
    requested_access_token_version = 2
  }

  app_role {
    allowed_member_types = ["Application"]
    description          = "Accept and inspect one protected manual Web Push test."
    display_name         = "Send manual Web Push test"
    enabled              = true
    id                   = uuidv5("url", "portfolio-web-push:manual-test:send")
    value                = "WebPush.ManualTest.Send"
  }

  app_role {
    allowed_member_types = ["Application"]
    description          = "Invoke only the public Web Push API through the gateway."
    display_name         = "Invoke Web Push gateway API"
    enabled              = true
    id                   = uuidv5("url", "portfolio-web-push:gateway:invoke")
    value                = "WebPush.Gateway.Invoke"
  }

  lifecycle { prevent_destroy = true }
}

resource "azuread_service_principal" "manual_test_api" {
  client_id = azuread_application.manual_test_api.client_id
  lifecycle { prevent_destroy = true }
}

resource "azuread_application" "gateway" {
  display_name            = "app-portfolio-push-gateway-dev"
  prevent_duplicate_names = true
  sign_in_audience        = "AzureADMyOrg"

  lifecycle { prevent_destroy = true }
}

resource "azuread_service_principal" "gateway" {
  client_id = azuread_application.gateway.client_id
  lifecycle { prevent_destroy = true }
}

resource "azuread_app_role_assignment" "gateway_invoke" {
  app_role_id         = uuidv5("url", "portfolio-web-push:gateway:invoke")
  principal_object_id = azuread_service_principal.gateway.object_id
  resource_object_id  = azuread_service_principal.manual_test_api.object_id
}

resource "azuread_application" "campaign_coordinator" {
  display_name            = "app-portfolio-push-campaign-coordinator-dev"
  prevent_duplicate_names = true

  lifecycle {
    prevent_destroy = true
  }
}

resource "azuread_service_principal" "campaign_coordinator" {
  client_id = azuread_application.campaign_coordinator.client_id

  lifecycle {
    prevent_destroy = true
  }
}

resource "azuread_app_role_assignment" "campaign_coordinator_manual_test" {
  app_role_id         = uuidv5("url", "portfolio-web-push:manual-test:send")
  principal_object_id = azuread_service_principal.campaign_coordinator.object_id
  resource_object_id  = azuread_service_principal.manual_test_api.object_id
}

resource "azuread_application_federated_identity_credential" "campaign_coordinator" {
  application_id = azuread_application.campaign_coordinator.id
  audiences      = local.github_actions_audiences
  display_name   = "github-web-push-campaigns-dev"
  issuer         = local.github_actions_issuer
  subject        = local.github_actions_subject
}

resource "azapi_resource" "campaign_coordinator_role" {
  type      = "Microsoft.DocumentDB/databaseAccounts/sqlRoleDefinitions@2024-11-15"
  parent_id = local.cosmos_account_id
  name      = uuidv5("url", "${local.cosmos_container_scope}|campaign-coordinator")

  body = {
    properties = {
      assignableScopes = [local.cosmos_container_scope]
      permissions = [{
        dataActions = [
          "Microsoft.DocumentDB/databaseAccounts/readMetadata",
          "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/create",
          "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/read",
          "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/replace",
          "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/executeQuery",
          "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/readChangeFeed",
        ]
      }]
      roleName = "Portfolio campaign coordinator"
      type     = "CustomRole"
    }
  }
}

resource "azapi_resource" "campaign_coordinator_cosmos" {
  type      = "Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15"
  parent_id = local.cosmos_account_id
  name      = uuidv5("url", "${local.cosmos_container_scope}|${azuread_service_principal.campaign_coordinator.object_id}|data-contributor")

  body = {
    properties = {
      principalId      = azuread_service_principal.campaign_coordinator.object_id
      roleDefinitionId = azapi_resource.campaign_coordinator_role.id
      scope            = local.cosmos_container_scope
    }
  }
}

resource "azuread_application" "queue_sender" {
  display_name            = "app-portfolio-push-queue-sender-dev"
  prevent_duplicate_names = true

  lifecycle {
    prevent_destroy = true
  }
}

resource "azuread_service_principal" "queue_sender" {
  client_id = azuread_application.queue_sender.client_id

  lifecycle {
    prevent_destroy = true
  }
}

resource "azuread_application_federated_identity_credential" "queue_sender" {
  application_id = azuread_application.queue_sender.id
  audiences      = local.github_actions_audiences
  display_name   = "github-web-push-enqueue-dev"
  issuer         = local.github_actions_issuer
  subject        = local.github_actions_subject
}

resource "azurerm_role_assignment" "queue_sender" {
  principal_id       = azuread_service_principal.queue_sender.object_id
  scope              = local.campaign_queue_scope
  role_definition_id = "/subscriptions/${var.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/${local.queue_sender_role_id}"
  description        = "Permite somente adicionar IDs de campanha à fila Web Push privada."
}
