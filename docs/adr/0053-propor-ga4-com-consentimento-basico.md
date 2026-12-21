# ADR 0053 · Propor GA4 com Consent Mode básico

## Status

Proposed

## Context

O portfólio precisa medir a leitura e o uso dos recursos profissionais após escolha explícita. O identificador fornecido, `GTM-N7BRSN67`, tem prefixo de contêiner do Google Tag Manager. O JavaScript público do contêiner referenciou um único ID de destino GA4. A inspeção fornecida pelo mantenedor em 18/12/2026 e a auditoria autenticada posterior confirmaram a associação da tag ao fluxo Web canônico. Os controles ainda pendentes estão no [runbook](../privacy/analytics/runbook.md). A homologação amostral das duas classes de borda resultou em 9 PASS e 0 FAIL, incluindo a política Trusted Types específica de Analytics. A compatibilidade da tag real permanece pendente. [Identificadores e destinos](https://developers.google.com/tag-platform/devguides/existing)

Foram avaliados o carregamento do contêiner GTM, a tag direta do fluxo Web e o Consent Mode avançado. O contêiner pode executar outras tags e variáveis configuradas remotamente. A instalação direta limita a configuração versionada a um fluxo GA4 e permite usar a desativação por Measurement ID. O modo avançado transmite sinais mesmo sem opt-in.

## Decision

Usar a tag direta `gtag.js` no fluxo GA4 associado ao contêiner depois de confirmar o ID `G-…`. Manter Consent Mode v2 básico com consentimento local e independente de Web Push. Bloquear a carga até haver opt-in, manter as três permissões publicitárias negadas e usar apenas os parâmetros definidos na [especificação](../specs/ga4-consent.md).

Manter a configuração pública desabilitada até a aprovação de privacidade, a identificação administrativa do fluxo e a homologação técnica. A sessão controlada descrita no runbook utiliza somente substituição local do módulo em perfil autorizado, sem alteração de produção ou criação de mecanismo público de ativação. A decisão permanece Proposed. Propor a política Trusted Types `portfolio-analytics`, que aceita somente a URL exata da tag desse fluxo, e delimitar a meta CSP e os candidatos de borda às classes institucional e currículo.

## Consequences

As homepages exibem um aviso breve sobre a coleta desativada, a escolha e sua independência das notificações. Os dados cobertos, a duração da preferência e dos cookies, a revogação e o contato permanecem no detalhe expansível do mesmo aviso.

- A recusa e a revogação preservam acesso, idioma, Web Push e leitura offline. O Service Worker não roteia nem guarda requisições analíticas.
- A cobertura depende de consentimento, conexão e compatibilidade da tag com as duas CSPs. Pesquisas e visitas com query string ou fragmento na entrada ficam fora da medição.
- A publicação da implementação desabilitada e a autorização para coletar dados são decisões independentes. O mantenedor homologa configuração, retenção, tráfego e reversão pelo [runbook](../privacy/analytics/runbook.md).

### Contenção de clientes PWA em avaliação

Uma reversão dos scripts ou dos headers HTTP só chega a clientes que recebem a resposta nova. Um documento que já carregou `gtag.js` sob uma versão sem contenção pode continuar usando o transporte do fornecedor. Pausar o contêiner GTM e filtrar relatórios também não interrompe o transporte que usa diretamente o Measurement ID.

A alternativa em avaliação exige que toda versão capaz de iniciar a tag valide o protocolo do Service Worker controlador e confirme que uma sonda `keepalive` foi interceptada. Para cada requisição analítica coberta pela CSP, o Worker consultaria um estado público mínimo da mesma origem, com resposta `Cache-Control: no-store` e `credentials: omit`. O endpoint recusaria solicitações com cookies. Só uma resposta de estado válida e explicitamente habilitada permitiria o envio. Falha, timeout, redirecionamento ou resposta inválida do controle bloquearia a requisição. A contenção seria aplicada antes da primeira versão habilitada e permaneceria instalada durante o rollback. Nenhuma requisição negada seria persistida para reenvio. [Intercepção de recursos por Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope/fetch_event)

O protótipo roda exclusivamente em loopback. Uma adoção futura exigiria medir o custo da verificação por requisição, comprovar a autoridade e a propagação do estado na borda existente e validar todos os transportes usados pela tag real em dispositivos compatíveis. Clientes sem um Worker compatível manteriam a coleta desabilitada. O protótipo e esta proposta não alteram a implantação, a CSP nem o Service Worker versionado do site.
