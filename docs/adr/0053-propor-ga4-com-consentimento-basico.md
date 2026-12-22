# ADR 0053 · Propor GA4 com Consent Mode básico

## Status

Accepted

O mantenedor aprovou em 21/12/2026 a expiração fixa de até 90 dias, os avisos trilíngues e a ADR para o piloto restrito ao Chrome 159 desktop Windows x64. A autorização operacional cobre a validação do Worker candidato a 0% de tráfego e a restauração do Worker original. Merge, publicação do site e coleta pública exigem aceite explícito.

## Context

O portfólio precisa medir a leitura e o uso dos recursos profissionais após escolha explícita. O identificador fornecido, `GTM-N7BRSN67`, tem prefixo de contêiner do Google Tag Manager. O JavaScript público do contêiner referenciou um único ID de destino GA4. A inspeção fornecida pelo mantenedor em 18/12/2026 e a auditoria autenticada posterior confirmaram a associação da tag ao fluxo Web canônico. Os controles ainda pendentes estão no [runbook](../privacy/analytics/runbook.md). A homologação amostral das duas classes de borda resultou em 9 PASS e 0 FAIL, incluindo a política Trusted Types específica de Analytics. A compatibilidade da tag real permanece pendente. [Identificadores e destinos](https://developers.google.com/tag-platform/devguides/existing)

Foram avaliados o carregamento do contêiner GTM, a tag direta do fluxo Web e o Consent Mode avançado. O contêiner pode executar outras tags e variáveis configuradas remotamente. A instalação direta limita a configuração versionada a um fluxo GA4 e permite usar a desativação por Measurement ID. O modo avançado transmite sinais mesmo sem opt-in.

## Decision

Usar a tag direta `gtag.js` no fluxo GA4 associado ao contêiner depois de confirmar o ID `G-…`. Manter Consent Mode v2 básico com consentimento local e independente de Web Push. Bloquear a carga até haver opt-in, manter as três permissões publicitárias negadas e usar apenas os parâmetros definidos na [especificação](../specs/ga4-consent.md).

Manter a configuração pública desabilitada até a aprovação de privacidade, a identificação administrativa do fluxo e a homologação técnica. A sessão de coleta controlada usa substituição local do módulo em perfil autorizado. A política Trusted Types `portfolio-analytics` aceita somente a URL exata da tag desse fluxo. A meta CSP e as políticas de borda se limitam às classes institucional e currículo.

## Consequences

As homepages explicam a disponibilidade da coleta opcional, a escolha e sua independência das notificações. Os dados cobertos, a duração da preferência e dos cookies, a revogação e o contato permanecem no detalhe expansível do mesmo aviso.

- A recusa e a revogação preservam acesso, idioma, Web Push e leitura offline. O Service Worker bloqueia ou encaminha os transportes analíticos permitidos em memória, sem armazená-los.
- A cobertura depende de consentimento, conexão e compatibilidade da tag com as duas CSPs. Pesquisas e visitas com query string ou fragmento na entrada ficam fora da medição.
- A publicação da implementação desabilitada e a autorização para coletar dados são decisões independentes. O mantenedor homologa configuração, retenção, tráfego e reversão pelo [runbook](../privacy/analytics/runbook.md).

### Contenção implementada no candidato desativado

Uma reversão dos scripts ou dos headers HTTP só chega a clientes que recebem a resposta nova. Um documento que já carregou `gtag.js` sob uma versão sem contenção pode continuar usando o transporte do fornecedor. Pausar o contêiner GTM e filtrar relatórios também não interrompe o transporte que usa diretamente o Measurement ID.

A implementação exige a intercepção de uma sonda `keepalive` pelo Service Worker controlador antes de carregar a tag. A sonda de rede responde com negação. O Worker consulta a cada envio o estado público de uma rota exata no gateway Cloudflare existente, com `Cache-Control: no-store`, `credentials: omit`, sem referenciador e com timeout. O gateway recusa cookies e autorização, sem encaminhar à Azure nem registrar a requisição. Após ler a permissão, o Worker pede ao documento a confirmação vigente de consentimento e limita o transporte aos caminhos previstos. CORS com redirecionamento proibido protege o encaminhamento contra destinos alternativos. O Worker descarta envios quando o documento encerra ou a consulta falha. A negativa na borda chega a abas já abertas sem exigir uma versão nova do shell. [Evento fetch do Service Worker](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope/fetch_event) · [Fetch Standard](https://fetch.spec.whatwg.org/)

O protótipo do #499 e a integração em loopback cobrem a contenção de um shell antigo. A homologação da tag real em conjunto com o Worker, a latência da consulta e a propagação da negativa na borda são condições de ativação. As permissões de CSP adicionam somente a sonda exata às duas classes existentes. A primeira versão habilitada deve incluir o controle. Manter o Worker protetor durante o rollback. O endpoint usa a rota atual `/api/*` e a publicação protegida do mesmo Worker. O interruptor da borda fica negado por padrão. O piloto aprovado abrange Chrome 159 desktop Windows x64 em navegação comum. A configuração do candidato ainda mantém a lista elegível vazia. O portal segue em ambiente produtivo único.

A prova autorizada confirmou a permissão e a negativa por versões candidatas a 0% em uma amostra da borda, a retirada do override permissivo e a restauração do Worker original a 100%. Os relatórios processados e o smoke da release no domínio público continuam sujeitos aos critérios do runbook.

Uma negativa de transporte ou uma falha de confirmação encerra a coleta no documento solicitante. A preferência e os cookies da origem continuam sujeitos à recusa, revogação e expiração. A aquisição inicial do controle do Worker atualiza a mensagem de consentimento quando a tag conclui a inicialização.

O Worker preserva a cópia offline anterior de um artigo se a única diferença para o HTML verificado do catálogo for a permissão da sonda na meta CSP e se todas as imagens ainda corresponderem ao catálogo atual. A cópia mantém a política original e pode ser usada após a atualização do shell. A preservação depende de a cópia ainda existir quando o novo Worker assumir o controle. As verificações de revisão e a remoção de cópias retiradas continuam vigentes.

### Expiração de cookies no piloto

O Chrome 159 confirmou que `cookie_update: false`, mesmo no escopo global e no destino, não impediu a renovação do vencimento do cookie `_ga_*` durante a atualização do estado da sessão. Usar `cookie_expires: 0` para suprimir o prazo relativo do fornecedor e o atributo padrão `Expires` em `cookie_flags` para fixar a expiração dos dois cookies na data do primeiro aceite vigente. Um novo clique sobre um aceite vigente conserva a data original. A revogação continua excluindo os cookies da raiz. O teste com a tag real no Chrome desktop confirmou a mesma data após recarregar e aceitar novamente. [Configuração de cookies do Google](https://developers.google.com/analytics/devguides/collection/ga4/reference/config) · [Atributos de cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

Também foi comprovada a alternativa com `cookie_expires: 0` sem `Expires`. Nesse caso, os cookies pertencem à sessão do navegador. A alternativa exigiria avisos trilíngues sobre encerramento e restauração da sessão e reduziria a continuidade da identificação entre sessões. Usuários recorrentes poderiam aparecer como novos, com impacto nas métricas de usuários, sessões e atribuição. O candidato adota a expiração fixa. [Cookies e identificação](https://developers.google.com/tag-platform/security/concepts/cookies)
