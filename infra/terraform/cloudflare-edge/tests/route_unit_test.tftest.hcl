mock_provider "cloudflare" {}

run "route_is_absent_by_default" {
  command = plan

  assert {
    condition     = length(cloudflare_workers_route.web_push_api) == 0
    error_message = "O plano padrão não pode criar uma Worker Route."
  }
}

run "approved_route_is_exact" {
  command = plan

  variables {
    activate_route        = true
    activation_reference  = "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/359#issuecomment-1234567890"
    edge_rules_reconciled = true
    free_quota_verified   = true
    zone_id               = "0123456789abcdef0123456789abcdef"
  }

  assert {
    condition     = length(cloudflare_workers_route.web_push_api) == 1 && cloudflare_workers_route.web_push_api[0].pattern == "https://rodrioliveira.com/api/*" && cloudflare_workers_route.web_push_api[0].script == "portfolio-web-push-gateway-production"
    error_message = "Somente a rota canônica aprovada pode ser planejada."
  }
}

run "route_without_approval_is_rejected" {
  command = plan

  variables {
    activate_route        = true
    edge_rules_reconciled = true
    free_quota_verified   = true
    zone_id               = "0123456789abcdef0123456789abcdef"
  }

  expect_failures = [var.activation_reference]
}

run "route_without_zone_is_rejected" {
  command = plan

  variables {
    activate_route        = true
    activation_reference  = "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/359#issuecomment-1234567890"
    edge_rules_reconciled = true
    free_quota_verified   = true
  }

  expect_failures = [var.zone_id]
}

run "route_without_free_quota_confirmation_is_rejected" {
  command = plan

  variables {
    activate_route        = true
    activation_reference  = "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/359#issuecomment-1234567890"
    edge_rules_reconciled = true
    zone_id               = "0123456789abcdef0123456789abcdef"
  }

  expect_failures = [var.free_quota_verified]
}

run "route_without_existing_rules_reconciliation_is_rejected" {
  command = plan

  variables {
    activate_route       = true
    activation_reference = "https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/359#issuecomment-1234567890"
    free_quota_verified  = true
    zone_id              = "0123456789abcdef0123456789abcdef"
  }

  expect_failures = [var.edge_rules_reconciled]
}
