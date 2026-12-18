# ADR 0053 · Propor GA4 com Consent Mode básico

## Status

Proposed

## Context

O portfólio precisa medir a leitura e o uso dos recursos profissionais após escolha explícita. O identificador fornecido, `GTM-N7BRSN67`, tem prefixo de contêiner do Google Tag Manager. O JavaScript público do contêiner referenciou um único ID de destino GA4. A titularidade, o fluxo Web do domínio e os ajustes da propriedade exigem inspeção administrativa. A borda institucional já admite conexões com os endpoints de medição, e o header observado continua limitando Trusted Types a `pwa-worker`. Os currículos têm política dedicada. [Identificadores e destinos](https://developers.google.com/tag-platform/devguides/existing)

Foram avaliados o carregamento do contêiner GTM, a tag direta do fluxo Web e o Consent Mode avançado. O contêiner pode executar outras tags e variáveis configuradas remotamente. A instalação direta limita a configuração versionada a um fluxo GA4 e permite usar a desativação por Measurement ID. O modo avançado transmite sinais mesmo sem opt-in.

## Decision

Usar a tag direta `gtag.js` no fluxo GA4 associado ao contêiner depois de confirmar o ID `G-…`. Manter Consent Mode v2 básico com consentimento local e independente de Web Push. Bloquear a carga até haver opt-in, manter as três permissões publicitárias negadas e usar apenas os parâmetros definidos na [especificação](../specs/ga4-consent.md).

Manter a configuração pública desabilitada até a aprovação de privacidade, a identificação administrativa do fluxo e a homologação técnica. Propor a política Trusted Types `portfolio-analytics`, que aceita somente a URL exata da tag desse fluxo, e delimitar a meta CSP e os candidatos de borda às classes institucional e currículo.

## Consequences

- A recusa e a revogação preservam acesso, idioma, Web Push e leitura offline. O Service Worker não roteia nem guarda requisições analíticas.
- A cobertura depende de consentimento, conexão e compatibilidade da tag com as duas CSPs. Pesquisas e visitas com query string ou fragmento na entrada ficam fora da medição.
- A publicação da implementação desabilitada e a autorização para coletar dados são decisões independentes. O mantenedor homologa configuração, retenção, tráfego e reversão pelo [runbook](../privacy/analytics/runbook.md).
