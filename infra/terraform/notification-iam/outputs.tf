output "campaign_coordinator_client_id" {
  description = "Client ID não secreto para AZURE_WEB_PUSH_COORDINATOR_CLIENT_ID no Environment protegido."
  value       = azuread_application.campaign_coordinator.client_id
}

output "queue_sender_client_id" {
  description = "Client ID não secreto para AZURE_WEB_PUSH_ENQUEUE_CLIENT_ID no Environment protegido."
  value       = azuread_application.queue_sender.client_id
}

output "manual_test_api_audience" {
  description = "Audience protegida para WEB_PUSH_MANUAL_TEST_AUDIENCE e para Easy Auth."
  value       = azuread_application.manual_test_api.client_id
}

output "manual_test_api_resource" {
  description = "Application ID URI a configurar como WEB_PUSH_MANUAL_TEST_RESOURCE para solicitar o token v2."
  value       = one(azuread_application.manual_test_api.identifier_uris)
}

output "manual_test_api_client_id" {
  description = "Client ID não secreto da API administrativa para a configuração do Easy Auth."
  value       = azuread_application.manual_test_api.client_id
}

output "manual_test_caller_client_id" {
  description = "Client ID OIDC existente a configurar como AZURE_WEB_PUSH_MANUAL_TEST_CLIENT_ID."
  value       = azuread_application.campaign_coordinator.client_id
}

output "manual_test_caller_object_id" {
  description = "Object ID do chamador federado permitido pelo backend."
  value       = azuread_service_principal.campaign_coordinator.object_id
}

output "manual_test_api_issuer" {
  description = "Issuer Entra v2 exato para Easy Auth e validação do backend."
  value       = "https://login.microsoftonline.com/${var.tenant_id}/v2.0"
}

output "gateway_client_id" {
  description = "Client ID não secreto da aplicação exclusiva do gateway."
  value       = azuread_application.gateway.client_id
}

output "gateway_caller_object_id" {
  description = "Object ID não secreto do service principal exclusivo do gateway."
  value       = azuread_service_principal.gateway.object_id
}

output "diagnostic_window_client_id" {
  description = "Client ID não secreto para AZURE_WEB_PUSH_WINDOW_CLIENT_ID no Environment terraform-dev."
  value       = azuread_application.diagnostic_window.client_id
}
