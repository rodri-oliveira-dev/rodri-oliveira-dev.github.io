# Vincular o plano binário da Route Cloudflare ao Apply

## Status

Accepted

## Context

O State OIDC do root Cloudflare foi inicializado vazio e o diagnóstico com `activate_route=false` comprovou zero mudanças em recursos. A [ADR 0041](0041-preparar-custodia-do-plano-da-route-cloudflare.md) criou um contêiner privado, versionado e com retenção limitada para planos, além de um Environment protegido distinto para a Route. A [ADR 0034](0034-aprovar-plano-terraform-binario-antes-do-apply.md) descreve custódia de planos dos roots Azure, mas permanece `Proposed` e não define a execução deste root.

O próximo plano pode criar uma Route produtiva. A aprovação da janela e o diagnóstico sem recursos não autorizam sua ativação. O proprietário único precisa inspecionar privadamente o plano integral e aprovar os mesmos bytes antes do Apply. A publicação do Worker e a ativação da Route são responsabilidades distintas.

## Alternatives

- Recalcular o plano após a revisão: pode produzir bytes diferentes dos aprovados; rejeitado.
- Guardar o binário em artifact público, logs ou no contêiner de State: expõe ou mistura informações internas; rejeitado.
- Usar um token Cloudflare de escrita também no job de Plan: amplia a capacidade do estágio de planejamento; rejeitado inicialmente. Se o provider exigir token para planejar a criação, interromper e revisar o desenho antes de ampliar acesso.
- Fazer Apply na sessão administrativa local: o backend exige assertion OIDC externa e a sessão `az login` não a fornece automaticamente; rejeitado para este cutover.

## Decision

O proprietário aceitou em 11/12/2026 um workflow manual na revisão exata da `main`, com concorrência `production-release`. O job de Plan usa o Environment protegido `cloudflare-edge-state-production`, a identidade OIDC dedicada e **nenhum token Cloudflare**. Exige a referência pública a um comentário de aprovação explícita da Route, o Zone ID privado e atestações humanas de reconciliação de regras e quotas Free. Antes do plano, confere State vazio, contêiner privado e uma execução bem-sucedida do inventário autenticado protegido na mesma revisão. Um plano sem autenticação Cloudflare só prossegue se o provider o aceitar; falha não autoriza reutilizar o token de publicação nem remover controles.

O Plan produz um `.tfplan` temporário, valida JSON completo e aceita exclusivamente `cloudflare_workers_route.web_push_api[0]` com ação `create`, padrão, script e zone aprovados, sem imports, moves, deletes, replacements ou outros recursos. O binário e um manifesto privado são gravados em nomes únicos por run/tentativa no contêiner `tfplans-cloudflare-edge`, com versões imutáveis, SHA-256, identidade do State, digest da configuração e das variáveis, versão Terraform e validade de duas horas. O resumo público contém somente digests, versões, run/tentativa e prazo; nem plano nem State entram em logs, artifacts ou Git.

O proprietário baixa e inspeciona privadamente o plano integral. Só depois aprova o job de Apply no Environment `cloudflare-edge-route-production`, com Required Reviewer, `main` e sem bypass administrativo. O Apply recebe o token Cloudflare temporário restrito à zona e ao Worker e usa a mesma identidade OIDC de State/planos. Confere aprovação humana da tentativa atual, SHA e HEAD, versões e digests, State e configuração, prazo mínimo remanescente e allowlist antes de chamar `terraform apply` **no mesmo binário**, sem recalcular. Qualquer divergência bloqueia. O Apply e a mudança de fail mode/Route ainda requerem autorização operacional específica; aceitar esta ADR ou integrar o workflow não dispara a execução.

## Consequences

- O mesmo operador pode aprovar os dois gates em momentos diferentes; não é preciso inventar um segundo usuário. Os Environments separam o token Cloudflare do Plan, embora a identidade Azure seja a mesma do root. O risco residual da identidade compartilhada é limitado pelos escopos de contêiner, versão do blob, digest, revisão da `main` e aprovação posterior.
- Storage pode cobrar armazenamento, versões, leitura, escrita e lock. Cada execução remota exige autorização de custo própria; o fluxo não roda em PR/push.
- A inspeção privada precisa acontecer dentro de duas horas, com pelo menos cinco minutos restantes para iniciar o Apply. Expiração ou mudança de State/configuração requer novo plano e nova revisão.
- O inventário de Route, a origem Azure, Turnstile, CSP, quotas e inscrições legadas ainda exigem reconciliação real antes do cutover. Uma falha do Plan sem token Cloudflare exige nova decisão, não um bypass automático.
