output "route_pattern" {
  description = "Padrão planejado da rota, mesmo antes da ativação."
  value       = "https://rodrioliveira.com/api/*"
}

output "route_active_in_configuration" {
  description = "Indica somente a intenção declarada, não prova o estado da Cloudflare."
  value       = var.activate_route
}
