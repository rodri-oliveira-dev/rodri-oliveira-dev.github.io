# ADR 0053 · Propor GA4 com Consent Mode básico

## Status

Accepted

A [ADR 0057](0057-propor-eligibilidade-e-recuperacao-ga4.md) propõe revisar os critérios de elegibilidade e a recuperação após falhas. As condições abaixo registram a decisão original do piloto.

A [ADR 0058](0058-propor-ga4-em-pwa-instalado.md) propõe estender a elegibilidade ao PWA instalado com autorização independente.

O mantenedor aprovou em 21/12/2026 a expiração fixa de até 90 dias, os avisos trilíngues e a ADR para o piloto restrito ao Chrome 159 desktop Windows x64. A janela de validação a 0% e a restauração do Worker original foram concluídas no PR #500. Em 22/12/2026, o mantenedor aceitou explicitamente o risco residual dos relatórios processados, com confirmação pós-deploy e retorno a `deny-v1` em caso de divergência ou pendência ao fim da janela de processamento. O aceite está registrado no [runbook](../privacy/analytics/runbook.md#decisão-do-mantenedor-em-22122026).

## Context

O portfólio precisa medir a leitura e o uso dos recursos profissionais após escolha explícita. O identificador fornecido, `GTM-N7BRSN67`, tem prefixo de contêiner do Google Tag Manager. O JavaScript público do contêiner referenciou um único ID de destino GA4. A inspeção fornecida pelo mantenedor em 18/12/2026 e a auditoria autenticada posterior confirmaram a associação da tag ao fluxo Web canônico. A amostra das duas classes de borda resultou em 9 PASS e 0 FAIL. A homologação da tag real no Chrome elegível, incluindo o vencimento dos cookies, a CSP e Trusted Types, está registrada no [runbook](../privacy/analytics/runbook.md). [Identificadores e destinos](https://developers.google.com/tag-platform/devguides/existing)

Foram avaliados o carregamento do contêiner GTM, a tag direta do fluxo Web e o Consent Mode avançado. O contêiner pode executar outras tags e variáveis configuradas remotamente. A instalação direta limita a configuração versionada a um fluxo GA4 e permite usar a desativação por Measurement ID. O modo avançado transmite sinais mesmo sem opt-in.

## Decision

Usar a tag direta `gtag.js` no fluxo GA4 confirmado `G-2FV9XXP4RE`. Manter Consent Mode v2 básico com consentimento local e independente de Web Push. Bloquear a carga até haver opt-in, manter as três permissões publicitárias negadas e usar apenas os parâmetros definidos na [especificação](../specs/ga4-consent.md).

Publicar uma única Full com a configuração do piloto habilitada para Chrome 159 desktop Windows x64 em abas do navegador e com `approvedInstalled: false`. Publicar primeiro o código de contenção do Worker em negativa. Liberar manualmente `PORTFOLIO_ANALYTICS=allow-v1` após o smoke da Full. A política Trusted Types `portfolio-analytics` aceita somente a URL exata da tag desse fluxo. A meta CSP e as políticas de borda se limitam às classes institucional e currículo.

O mantenedor aprovou em 22/12/2026 o uso local de User-Agent Client Hints após o consentimento para distinguir x64 de ARM64 com o mesmo User-Agent reduzido. Exigir `architecture=x86` e `bitness=64` antes de carregar a tag. Usar os dois valores somente para a decisão local e manter a coleta bloqueada na ausência de confirmação.

## Consequences

As homepages explicam a disponibilidade da coleta opcional, a escolha e sua independência das notificações. Os dados cobertos, a duração da preferência e dos cookies, a revogação e o contato permanecem no detalhe expansível do mesmo aviso.

- A recusa e a revogação preservam acesso, idioma, Web Push e leitura offline. O Service Worker bloqueia ou encaminha os transportes analíticos permitidos em memória, sem armazená-los.
- A cobertura depende de consentimento, conexão e compatibilidade da tag com as duas CSPs. Pesquisas e visitas com query string ficam fora da medição. A implementação do piloto também excluía todos os fragmentos. A [ADR 0057](0057-propor-eligibilidade-e-recuperacao-ga4.md#implementação-da-elegibilidade-por-âncoras-públicas) descreve a regra vigente para âncoras públicas.
- O responsável mantém a negativa na borda durante a publicação e o smoke inicial. O mantenedor registra configuração, retenção, tráfego e reversão pelo [runbook](../privacy/analytics/runbook.md).
- Rede e Tempo real confirmaram os três envios controlados. A nova consulta de 22/12 retornou zero linhas para cada evento, deixando a confirmação das cinco dimensões processadas **PENDENTE**. O mantenedor reconsulta as amostras controladas até 48 horas após o smoke. A amostra pós-deploy usa o SHA publicado em uma sessão autorizada com a borda em negativa. A confirmação exige atribuição à sessão conforme o procedimento de monitoramento e rollback.

### Contenção no Service Worker

Uma reversão dos scripts ou dos headers HTTP só chega a clientes que recebem a resposta nova. Um documento que já carregou `gtag.js` sob uma versão sem contenção pode continuar usando o transporte do fornecedor. Pausar o contêiner GTM e filtrar relatórios também não interrompe o transporte que usa diretamente o Measurement ID.

A implementação exige a intercepção de uma sonda `keepalive` pelo Service Worker controlador antes de carregar a tag. A sonda de rede responde com negação. O Worker consulta a cada envio o estado público de uma rota exata no gateway Cloudflare existente, com `Cache-Control: no-store`, `credentials: omit`, sem referenciador e com timeout. O gateway recusa cookies e autorização, sem encaminhar à Azure nem registrar a requisição. Após ler a permissão, o Worker pede ao documento a confirmação vigente de consentimento e limita o transporte aos caminhos previstos. CORS com redirecionamento proibido protege o encaminhamento contra destinos alternativos. O Worker descarta envios quando o documento encerra ou a consulta falha. A negativa na borda chega a abas já abertas sem exigir uma versão nova do shell. [Evento fetch do Service Worker](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope/fetch_event) · [Fetch Standard](https://fetch.spec.whatwg.org/)

O protótipo do #499 e a integração em loopback cobrem a contenção de um shell antigo. A homologação da tag real com o Worker e a prova de propagação por override estão registradas no #500. As permissões de CSP adicionam somente a sonda exata às duas classes existentes. A primeira versão habilitada inclui o controle. Manter o Worker protetor durante o rollback. O endpoint usa a rota atual `/api/*` e a publicação protegida do mesmo Worker. O interruptor da borda fica negado por padrão. O portal segue em ambiente produtivo único.

A prova autorizada confirmou a permissão e a negativa por versões candidatas a 0% em uma amostra da borda, a retirada do override permissivo e a restauração do Worker original a 100%. Os relatórios processados e o smoke da release no domínio público continuam sujeitos aos critérios do runbook.

Uma negativa de transporte ou uma falha de confirmação encerra a coleta no documento solicitante. A preferência e os cookies da origem continuam sujeitos à recusa, revogação e expiração. A aquisição inicial do controle do Worker atualiza a mensagem de consentimento quando a tag conclui a inicialização.

O Worker preserva a cópia offline anterior de um artigo se a única diferença para o HTML verificado do catálogo for a permissão da sonda na meta CSP e se todas as imagens ainda corresponderem ao catálogo atual. A cópia mantém a política original e pode ser usada após a atualização do shell. A preservação depende de a cópia ainda existir quando o novo Worker assumir o controle. As verificações de revisão e a remoção de cópias retiradas continuam vigentes.

### Expiração de cookies no piloto

O Chrome 159 confirmou que `cookie_update: false`, mesmo no escopo global e no destino, não impediu a renovação do vencimento do cookie `_ga_*` durante a atualização do estado da sessão. Usar `cookie_expires: 0` para suprimir o prazo relativo do fornecedor e o atributo padrão `Expires` em `cookie_flags` para fixar a expiração dos dois cookies na data do primeiro aceite vigente. Um novo clique sobre um aceite vigente conserva a data original. A revogação continua excluindo os cookies da raiz. O teste com a tag real no Chrome desktop confirmou a mesma data após recarregar e aceitar novamente. [Configuração de cookies do Google](https://developers.google.com/analytics/devguides/collection/ga4/reference/config) · [Atributos de cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

Também foi comprovada a alternativa com `cookie_expires: 0` sem `Expires`. Nesse caso, os cookies pertencem à sessão do navegador. A alternativa exigiria avisos trilíngues sobre encerramento e restauração da sessão e reduziria a continuidade da identificação entre sessões. Usuários recorrentes poderiam aparecer como novos, com impacto nas métricas de usuários, sessões e atribuição. O candidato adota a expiração fixa. [Cookies e identificação](https://developers.google.com/tag-platform/security/concepts/cookies)
