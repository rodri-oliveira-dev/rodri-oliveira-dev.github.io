variable "activate_route" {
  description = "Ativa a rota canônica somente após cutover autorizado e validado. O padrão não cria recursos."
  type        = bool
  default     = false
  nullable    = false
}

variable "activation_reference" {
  description = "Referência pública da aprovação operacional para ativar a rota; nunca incluir credenciais ou dados internos."
  type        = string
  default     = ""
  nullable    = false

  validation {
    condition     = !var.activate_route || can(regex("^https://github\\.com/rodri-oliveira-dev/rodri-oliveira-dev\\.github\\.io/issues/[0-9]+#issuecomment-[0-9]+$", var.activation_reference))
    error_message = "Uma ativação exige referência pública ao comentário de aprovação operacional na issue do repositório."
  }
}

variable "edge_rules_reconciled" {
  description = "Operador confirmou no painel as regras existentes, ordem, conflitos e ownership da rota. Não é prova automática."
  type        = bool
  default     = false
  nullable    = false

  validation {
    condition     = !var.activate_route || var.edge_rules_reconciled
    error_message = "Não ativar a rota sem reconciliação administrativa das regras existentes."
  }
}

variable "free_quota_verified" {
  description = "Operador confirmou no painel as quotas Free de Worker, rota e Turnstile; não é consulta automática."
  type        = bool
  default     = false
  nullable    = false

  validation {
    condition     = !var.activate_route || var.free_quota_verified
    error_message = "Não ativar a rota sem confirmação das quotas Free da conta."
  }
}

variable "zone_id" {
  description = "ID da zone canônica, fornecido apenas pelo ambiente privado; não versionar o valor real."
  type        = string
  default     = ""
  nullable    = false

  validation {
    condition     = !var.activate_route || can(regex("^[0-9a-f]{32}$", var.zone_id))
    error_message = "A ativação exige o zone_id hexadecimal de 32 caracteres."
  }
}
