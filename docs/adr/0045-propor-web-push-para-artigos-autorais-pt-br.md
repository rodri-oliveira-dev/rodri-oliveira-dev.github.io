# 0045 — Propor Web Push para artigos autorais em português brasileiro

## Status

Proposed

## Context

O fluxo Web Push pós-release reconcilia publicações aprovadas com identidades e campanhas duráveis. Ele usa a publicação bem-sucedida do Pages e a GitHub Release como evidência inicial. O portfólio agora hospeda suas próprias edições. A mesma obra pode aparecer no acervo do LinkedIn e no Markdown, e os Service Workers anteriores rejeitam os caminhos autorais.

O consentimento das versões vigentes cobre avisos de novos artigos em português brasileiro sob a mesma finalidade editorial. A ADR 0022 continua governando consentimento e revogação. A ADR 0032 governa a compatibilidade de cliques legados, a ADR 0040 governa o gateway e a ADR 0044 define as fontes autorais.

## Decision

Propor a reconciliação dos artigos autorais PT-BR no fluxo pós-release existente. O Markdown fornece a identidade por idioma e `translation_id`, com `original_url` explícita para a edição já vinculada ao LinkedIn. Nesse caso a campanha usa a chave histórica do LinkedIn e a baseline conserva também a identidade autoral. O catálogo do PWA e o HTML versionados vinculam título, URL e conteúdo ao SHA publicado. Antes do enqueue, a verificação compara os bytes do HTML e do Service Worker públicos com esse SHA, exige HTTP 200 direto e verifica a CSP HTTP da edição.

A Push API não informa ao backend qual versão do worker receberá a mensagem. A opção adotada acrescenta uma declaração opcional de capacidade ao registro existente. A página de notificações registra a versão 1 só quando o gateway anuncia a capacidade e o worker ativo canônico responde pelo canal local. Registros antigos permanecem válidos e recebem o fluxo legado. O consumidor exige a capacidade na leitura imediatamente anterior ao transporte autoral. O registro conserva o mesmo consentimento, período de validade e contrato de revogação. A mensagem mantém o formato v1, em português, com uma rota canônica autoral estrita.

O suporte tem autorização separada no pós-release e configuração desabilitada por padrão no aplicativo. O plano Full protegido vincula a configuração ao valor aprovado no preflight. Quando ativada, o smoke do backend exige que o gateway canônico anuncie a capacidade antes de Pages. O pós-release confirma novamente a capacidade antes do enqueue. As opções de enviar o destino novo para todas as inscrições, reclassificar o aceite do provedor como prova do cliente ou forçar a ativação de todos os workers foram consideradas inadequadas. O [runbook](../specs/authorial-web-push.md) detalha a ordem, as evidências, as filas pendentes e a reversão.

## Consequences

- Campanhas existentes e destinatários legados conservam sua identidade e seu destino. O consumidor mantém os estados terminais, o controle por geração, as tentativas limitadas e a ausência de garantia exactly-once no provedor.
- A primeira observação continua a semear a baseline. Uma publicação observada enquanto o destino autoral está desabilitado não gera campanhas retroativas ao reabrir o fluxo.
- A compatibilidade declarada descreve o worker ativo no registro, com validade limitada pela inscrição e sujeita ao contrato de continuidade durante atualização e rollback. Nenhum identificador adicional de dispositivo ou impressão digital é necessário.
- A configuração da aplicação, a autorização editorial, as evidências de teste em dispositivos e a confirmação pública exigem homologação separada. O PR não concede aprovação operacional.
