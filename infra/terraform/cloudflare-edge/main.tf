# Único recurso deste root: a Worker Route canônica. O script, bindings e secrets
# pertencem ao Wrangler; Turnstile é criado manualmente para evitar secret no State.
resource "cloudflare_workers_route" "web_push_api" {
  count = var.activate_route ? 1 : 0

  pattern = "https://rodrioliveira.com/api/*"
  script  = "portfolio-web-push-gateway-production"
  zone_id = var.zone_id

  lifecycle {
    prevent_destroy = true
  }
}
