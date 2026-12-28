variable "environment" {
  description = "Ambiente lógico usado em nomes e tags dos recursos."
  type        = string
  default     = "dev"
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment deve ser dev, staging ou prod."
  }
}

variable "create_function_app" {
  description = "False somente durante o bootstrap inicial, antes da atribuição separada de IAM de runtime."
  type        = bool
  default     = true
  nullable    = false
}

variable "function_instance_memory_mb" {
  description = "Memória por instância FC1 em MB."
  type        = number
  default     = 2048
  nullable    = false

  validation {
    condition     = contains([512, 2048, 4096], var.function_instance_memory_mb)
    error_message = "function_instance_memory_mb deve ser 512, 2048 ou 4096."
  }
}

variable "function_maximum_instance_count" {
  description = "Limite rígido de escala horizontal do plano Flex para conter custo e fan-out."
  type        = number
  default     = 2
  nullable    = false

  validation {
    condition     = var.function_maximum_instance_count >= 1 && var.function_maximum_instance_count <= 2
    error_message = "function_maximum_instance_count deve ficar entre 1 e 2 nesta baseline."
  }
}

variable "location" {
  description = "Região Azure prevista para os recursos de dados do backend Web Push."
  type        = string
  default     = "brazilsouth"
  nullable    = false

  validation {
    condition     = lower(var.location) == "brazilsouth"
    error_message = "A ADR 0009 exige que a região permaneça brazilsouth."
  }
}

variable "log_analytics_daily_quota_gb" {
  description = "Cap diário preventivo do Log Analytics em GB; pode haver pequena ultrapassagem faturável antes do bloqueio."
  type        = number
  default     = 0.1
  nullable    = false

  validation {
    condition     = var.log_analytics_daily_quota_gb >= 0.1 && var.log_analytics_daily_quota_gb <= 1
    error_message = "log_analytics_daily_quota_gb deve ficar entre 0.1 e 1 GB/dia."
  }
}

variable "log_analytics_retention_days" {
  description = "Retenção interativa do workspace; 30 dias evita retenção adicional cobrada."
  type        = number
  default     = 30
  nullable    = false

  validation {
    condition     = var.log_analytics_retention_days >= 30 && var.log_analytics_retention_days <= 31
    error_message = "log_analytics_retention_days deve ficar entre 30 e 31 dias para esta baseline de custo."
  }
}

variable "enable_public_web_push" {
  description = "Enable the public PT-BR subscription API, public VAPID configuration, and campaign processor only after the release gates are satisfied."
  type        = bool
  default     = false
  nullable    = false
}

variable "enable_book_web_push" {
  description = "Allow subscriptions and transport for official book editions through an approved Full release."
  type        = bool
  default     = false

  validation {
    condition     = !var.enable_book_web_push || var.enable_public_web_push
    error_message = "Book editions require public Web Push to be enabled."
  }
}

variable "enable_authorial_web_push" {
  description = "Allow the Function to advertise and deliver authorial destinations through the approved Full release."
  type        = bool
  default     = false
  nullable    = false

  validation {
    condition     = !var.enable_authorial_web_push || var.enable_public_web_push
    error_message = "Authorial destinations require public Web Push to be enabled."
  }
}

variable "site_public_origin" {
  description = "Origem HTTPS pública principal do site, sem barra final, caminho ou porta."
  type        = string
  nullable    = false

  validation {
    condition     = contains(["https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com"], lower(var.site_public_origin))
    error_message = "site_public_origin deve ser a origem HTTPS legada ou o novo apex exato."
  }
}

variable "site_additional_origins" {
  description = "Origens HTTPS adicionais explicitamente autorizadas durante uma transição."
  type        = list(string)
  default     = []
  nullable    = false

  validation {
    condition = alltrue([
      for origin in var.site_additional_origins :
      contains(["https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com"], lower(origin))
    ])
    error_message = "Cada origem adicional deve ser a origem HTTPS legada ou o novo apex exato."
  }
}

variable "enable_manual_web_push_test" {
  description = "Legacy release input. Conventional Terraform runs must keep the administrative endpoint closed."
  type        = bool
  default     = false
  nullable    = false

  validation {
    condition     = !var.enable_manual_web_push_test
    error_message = "The administrative window is managed only by its separate approved operation."
  }

  validation {
    condition = (
      alltrue([
        var.manual_test_api_audience == "disabled",
        var.manual_test_api_client_id == "disabled",
        var.manual_test_api_issuer == "disabled",
        var.manual_test_caller_object_id == "disabled",
        ]) || alltrue([
        !contains(["", "disabled"], trimspace(var.manual_test_api_audience)),
        !contains(["", "disabled"], trimspace(var.manual_test_api_client_id)),
        !contains(["", "disabled"], trimspace(var.manual_test_api_issuer)),
        !contains(["", "disabled"], trimspace(var.manual_test_caller_object_id)),
      ])
      ) && (
      !var.enable_manual_web_push_test || alltrue([
        !contains(["", "disabled"], trimspace(var.manual_test_api_audience)),
        !contains(["", "disabled"], trimspace(var.manual_test_api_client_id)),
        !contains(["", "disabled"], trimspace(var.manual_test_api_issuer)),
        !contains(["", "disabled"], trimspace(var.manual_test_caller_object_id)),
      ])
    )
    error_message = "Manual Web Push identity metadata must be either fully disabled or fully configured; activation requires all four values."
  }
}

variable "manual_test_api_audience" {
  description = "Expected Entra audience for the protected manual-test API, produced by the notification-iam root."
  type        = string
  default     = "disabled"
  nullable    = false
}

variable "manual_test_api_client_id" {
  description = "Client ID of the Entra API application used by Easy Auth; no secret is accepted."
  type        = string
  default     = "disabled"
  nullable    = false
}

variable "manual_test_api_issuer" {
  description = "Exact tenant-specific Entra v2 issuer expected by Easy Auth and the application."
  type        = string
  default     = "disabled"
  nullable    = false
}

variable "manual_test_caller_object_id" {
  description = "Exact object ID of the federated GitHub Actions service principal authorized to invoke manual tests."
  type        = string
  default     = "disabled"
  nullable    = false
}

variable "gateway_client_id" {
  description = "Client ID não secreto da aplicação Entra exclusiva do Worker."
  type        = string
  default     = "disabled"
  nullable    = false

  validation {
    condition = (
      (var.gateway_client_id == "disabled" && var.gateway_caller_object_id == "disabled") ||
      (can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.gateway_client_id)) &&
        can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.gateway_caller_object_id)) &&
        var.manual_test_api_client_id != "disabled" &&
        var.manual_test_api_audience != "disabled" &&
      var.manual_test_api_issuer != "disabled")
    )
    error_message = "A identidade gateway exige ambos os UUIDs e a API Entra configurada."
  }
}

variable "gateway_caller_object_id" {
  description = "Object ID não secreto do service principal exclusivo do Worker."
  type        = string
  default     = "disabled"
  nullable    = false

  validation {
    condition     = var.gateway_caller_object_id == "disabled" || can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.gateway_caller_object_id))
    error_message = "gateway_caller_object_id deve ser disabled ou um UUID."
  }
}

variable "subscription_recovery_epoch" {
  description = "Non-secret marker stored with subscriptions; rotate it after a restore before any reactivation."
  type        = string
  default     = "baseline-2026-11-26"
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{0,63}$", var.subscription_recovery_epoch))
    error_message = "subscription_recovery_epoch must contain 1-64 lowercase letters, digits, or hyphens."
  }
}

variable "resource_group_name" {
  description = "Nome do Resource Group existente que receberá os recursos do backend Web Push."
  type        = string
  default     = "rg-portfolio-push-workload-dev"
  nullable    = false

  validation {
    condition     = lower(trimspace(var.resource_group_name)) != "rg-portfolio-push-dev"
    error_message = "O Resource Group do Terraform State não pode receber recursos do workload."
  }
}

variable "resource_name_suffix" {
  description = "Sufixo público e estável para nomes Azure globalmente únicos; não deve conter credenciais ou identificadores privados."
  type        = string
  default     = "1350159615"
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9]{4,11}$", var.resource_name_suffix))
    error_message = "resource_name_suffix deve ter de 4 a 11 caracteres minúsculos ou numéricos para preservar os limites dos nomes Azure."
  }
}

variable "subscription_id" {
  description = "ID da assinatura Azure que contém os recursos do backend Web Push."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.subscription_id))
    error_message = "subscription_id deve ser um UUID válido."
  }
}

variable "tenant_id" {
  description = "ID do tenant Microsoft Entra usado pela assinatura Azure."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.tenant_id))
    error_message = "tenant_id deve ser um UUID válido."
  }
}
