# #365 — Auditoria integrada e runbook do gateway Web Push

**Escopo:** branch `feature/cloudflare-edge-api-gateway`, roadmap #357 e entregas #358–#364. Este documento descreve a implementação versionada e as ações operacionais **posteriores**, que exigem autorização humana. Nenhum recurso Cloudflare/Azure foi alterado e nenhum deploy foi feito nesta revisão. A ADR 0040 recebeu aceite humano em 10/12/2026; checks locais e merge não substituem esse aceite nem autorizam cutover.

## Matriz de evidências e aceite

| Issue | Entrega verificável na branch | Evidência e limite |
| --- | --- | --- |
| #358 | SDD, matriz de ameaças e ADR 0040 | `docs/specs/issue-358-cloudflare-edge-api-gateway-baseline.md`, `docs/adr/0040-propor-gateway-edge-para-web-push.md`, commit `ff292ff`; decisão aceita pelo proprietário em 10/12/2026; gates operacionais separados. |
| #359 | Route exata `/api/*` desativada por padrão, ownership Terraform e scripts Wrangler sem route | `infra/terraform/cloudflare-edge`, `edge/cloudflare-worker/wrangler.jsonc`, commit `1f98af1`; teste Terraform com provider mock, sem State remoto. |
| #360 | Allowlist de três operações, HTTPS fixo, payload/headers/tempo/erros e `no-store` | `edge/cloudflare-worker/src/index.ts`, testes Miniflare, commits `54f4b47`, `75bfc93`; upstream mockado. |
| #361 | Chaves por função e identidade Entra com papel mínimo, validação no handler | `backend/notifications-functions`, testes .NET e Worker, commits `22a8c7d`, `698e227`; Easy Auth real e hostname direto exigem teste isolado ou efêmero. |
| #362 | Limites por operação, Siteverify server-side, rejeição antes do Azure e cancelamento sem desafio | `edge/cloudflare-worker`, testes de abuso/replay/timeout/logs, commits `e7094de`, `4d7d4aa`; rate limit por localização e quotas reais não foram medidos. |
| #363 | Cliente same-origin, Turnstile acessível, i18n PT/EN/ES, CSP/TT e Service Worker sem cache de API | HTML/JS/`sw.js`, browser tests com transporte mockado, commits `c65d682`, `0fc8417`, `ca7927e`; instalação, permissões e Web Push reais exigem dispositivos. |
| #364 | Workflow independente de validação/publicação manual, proteção por Environment, logs fechados e quotas | `.github/workflows/edge-worker.yml`, `edge/cloudflare-worker/deployment-policy.json`, `docs/specs/issue-364-edge-ci-observability.md`, commits `0e8f5f0`, `118fce0`, `b632415`; token e proteção efetivos exigem painel. |
| #365 | Rebase lógico da `main` atual, reconciliação #311, correção da fixture PWA e este runbook | Merge `e8de446`, testes e PR único. A regra Cloudflare candidata continua desativada até inventário, aprovação e prova no painel. |

A revisão da `main` `3836a339` (#311) preservou o inventário observado de 10/10 Transform Rules, HSTS e CORS. O candidato de gateway desloca `/notificacoes/` da CSP Azure para uma regra própria com Turnstile. Para caber em dez regras, combina o header `Permissions-Policy` na regra global de expressão idêntica e remove a regra separada somente **no candidato**. A ordem e os literais gerados estão em `.github/security-edge-policy.json` e `docs/security/cloudflare-final-runbook.md`. A equivalência funcional e a quota devem ser conferidas no painel antes de qualquer mudança. O teste PWA completo foi corrigido para interceptar `/api/` same-origin; não chama Azure.

### Estado da prova

Os testes locais exercitam código versionado, mocks de Entra/Turnstile/Azure, fixture HTTP e provider Terraform mockado. `wrangler --dry-run` só valida bundle/configuração. Eles não provam token Cloudflare, proteções do GitHub Environment, rota, fail mode, Easy Auth real, chaves de função no host, bypass de hostname, widget real, limite por PoP, quotas da conta, logs de plataforma, instalação em dispositivo ou latência de produção. O PR é uma solicitação de revisão; a homologação e o cutover são decisões posteriores. Consultar também [#364](issue-364-edge-ci-observability.md), [#361](issue-361-cloudflare-azure-origin-authentication.md), [#362](issue-362-edge-abuse-protection.md) e [#363](issue-363-pwa-web-push-edge-migration.md).

## Atualização operacional — 10/12/2026

- PRs #377 e #379 integrados; Site Key pública produtiva e política versionada habilitada em #379, com [autorização restrita à publicação do script](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/365#issuecomment-7596809802).
- [Run 48628682418](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48628682418) concluiu os três jobs com sucesso no SHA `824e0a4f2dac34e86ab9cc208e1b39569272d354`; Wrangler publicou o script sem targets, versão `d237c128-cfdf-4444-9361-5f8d8ccd90e2`. Três bindings de rate limiting confirmados nos logs. Proprietário confirmou privadamente as dez configurações de runtime, incluindo `ENTRA_CLIENT_SECRET`, e ausência de Route, Custom Domain, workers.dev e previews ativos. Presença não prova validade funcional.
- Proprietário confirmou Apply IAM (3 adicionados, 1 alterado, 0 destruído), configuração das duas Variables Entra e consolidação da Permissions-Policy na regra global; HSTS de 604800 segundos. Revalidar consistência e quotas antes do cutover. Não repetir bootstrap nem republicar o Worker sem necessidade.
- Aceite formal da ADR 0040 e SDD #358–#365 registrado pelo proprietário em 10/12/2026, sem autorização de deploy/alterações produtivas. [Revisão documental 1.3.0](../privacy/web-push/governance-and-supplier-review.md) complementada; confirmação contratual, retenção e avaliação dos mecanismos aplicáveis continuam pendentes.
- Retomada: etapa 9, preparação do cutover. Full, Route/CSP, homologação real e encerramento continuam pendentes; não liberar inscrições reais nem declarar GO sem cumprir os gates correspondentes. As etapas históricas abaixo são preservadas como procedimento reproduzível, não como comandos a repetir.

## 1. Configuração manual Cloudflare

1. Inventariar, em registro privado, zona proxied, plano Free efetivo, Workers existentes, nomes de scripts, namespaces dos três bindings, 10 Transform Rules da #311, rota `/api/*`, quotas e políticas de cache/WAF. Não copiar IDs operacionais ou respostas administrativas para o PR.
2. Criar o único Worker produtivo vazio com o nome exato de `wrangler.jsonc`, sem route, `workers.dev` ou Preview URLs. Separar o operador de bootstrap (Workers Admin) do token de publicação. Não adotar um recurso existente nem modificar ruleset sem resolver ownership.
3. Usar o widget produtivo **existente** `portfolio-web-push-production`, modo Managed, hostname exato `rodrioliveira.com`, sem pre-clearance. Não criar outro widget. Testes locais usam chaves oficiais de teste e mocks; não colocar chave de teste em produção.
4. Manter Terraform como único dono da Route, inicialmente `activate_route=false`. Antes de ativar, validar o candidato de regras da #311, o fail mode **closed** da rota e ausência de cache de `/api/*`; registrar prova sanitizada e decisão humana. Não usar a regra de CSP Azure antiga para `/notificacoes/` após cutover.

## 2. API Token mínimo

Um administrador cria **um token account-owned**, limitado ao Worker existente por `Individual Worker > Editor`, com expiração e inventário privado. Esse escopo permite publicar o script e gerenciar seus secrets; não conceder Workers Admin, Workers Routes Write, DNS, Zone Settings, Turnstile Sites Write, KV/R2, Billing ou Global API Key. O token de rota é **outro**, temporário, limitado à zona e com Workers Routes Read/Write mais acesso necessário ao Worker; fica fora do workflow. Para rotação, emitir substituto com mesmo escopo, atualizar apenas o Environment protegido, provar publicação autorizada em produção aprovada, revogar o antigo. Não imprimir valores em comandos, logs ou issues. Referência: [autorização de Workers](https://developers.cloudflare.com/workers/authorization/workers/).

## 3. GitHub Secrets e Environments

Criar somente `edge-worker-production`. O Environment permite somente `main`, exige revisor humano e bloqueia bypass administrativo conforme política do mantenedor; conferir as opções efetivas no painel. Definir nele, e **não** no escopo de repositório/organização, secrets `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID`. Somente após verificar essas proteções, definir a variável `EDGE_DEPLOY_READY=true`. O workflow usa `contents: read`; não recebe OIDC, segredo Azure/Turnstile ou permissão de rota. `deployment-policy.json` foi habilitado por aprovação explícita versionada no PR #379; manter o gate protegido. Editorial, importações e Site Only não publicam Worker. O lock de publicação é compartilhado com releases protegidos.

## 4. Credenciais Azure Functions e Turnstile

Em teste isolado ou efêmero, validar o app role; na Azure existente, preparar sob aprovação o app role `WebPush.Gateway.Invoke` para a aplicação gateway, separada do papel de teste manual; configurar tenant, audiência, emissor, client ID e object ID no backend. Criar **chave nomeada por função** para config, registro e cancelamento; não usar master key, host key compartilhada nem CORS como autenticação. Guardar no secret store do Worker `ENTRA_CLIENT_SECRET`, `FUNCTION_KEY_CONFIG`, `FUNCTION_KEY_REGISTER`, `FUNCTION_KEY_REVOKE`, `TURNSTILE_SECRET` e `RATE_LIMIT_KEY_SECRET`. Configurar `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_SCOPE` e `TURNSTILE_HOSTNAME` para a única identidade produtiva, fora de arquivos públicos. Widget público e secret devem pertencer ao mesmo Worker. Conferir que `X-MS-*` forjado e chamada direta sem token/chave não passam. O Easy Auth atual conserva `requireAuthentication=false` para health/admin; a proteção das três funções depende do principal confiável e da validação no handler. Se a plataforma não entregar esse principal de forma confiável, bloquear cutover e revisar a ADR. Rotacionar uma chave por vez com sobreposição; nunca abrir a origem anonimamente como rollback.

O root `infra/terraform/notification-iam` produz os outputs **não secretos** `gateway_client_id` (Application/Client ID) e `gateway_caller_object_id` (Object ID do service principal). Após `apply` administrativo autorizado do IAM, o operador confere esses outputs em sessão privada e configura `GATEWAY_CLIENT_ID` e `GATEWAY_CALLER_OBJECT_ID` como **GitHub Actions Variables no escopo do repositório**, em **Settings → Secrets and variables → Actions → Variables**. Esse escopo é lido identicamente pelos Environments `terraform-plan-dev` e `terraform-dev` do único ambiente produtivo; não criar valores divergentes por Environment. O Full mapeia para `TF_VAR_gateway_client_id` e `TF_VAR_gateway_caller_object_id`, rejeita ausência, `disabled`, par parcial, UUID inválido ou zero antes do plano, e confere o digest dos identificadores antes do apply do plano binário aprovado. Não copiar valores reais para PR, logs ou frontend. O `ENTRA_CLIENT_SECRET` permanece exclusivamente no secret store do Worker; nem o root Terraform IAM nem GitHub recebem esse segredo.

A Site Key pública real do widget existente foi incorporada no PR #379, com testes, revisão PWA e sitemap. Avaliar o bootstrap e a configuração pública dinâmica antes de qualquer alteração de `enabled: false` estático. Turnstile é carregado após consentimento e verificado server-side somente no `POST`; `DELETE` por capacidade continua sem Turnstile. CSP candidata e Route continuam inativas até autorização específica. Service Worker ignora `/api/`.

O Wrangler declara `keep_vars: true` para preservar as variáveis não secretas configuradas no painel, especialmente `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID` e `ENTRA_SCOPE`. Confirmar presença e identidade esperada por inspeção privada após cada publicação; ausência de qualquer uma é NO-GO. O token de CI não recebe valores de runtime no workflow.

## 5. Provisionamento e ordem de implantação

1. **Revisão:** obter aprovação humana do PR, ADR (aceita em 10/12/2026), especificações, privacidade 1.3, regras #311 e plano de janela. Checks não aceitam a ADR. Preservar Web Push habilitado até a implantação.
2. **Merge separado:** após autorização específica do mantenedor, integrar o PR na `main`; push/PR só validam, não publicam backend, Pages ou Worker. Congelar publicações editoriais e dispatches Site Only/Editorial Only durante a janela; os três perfis e a publicação do Worker compartilham `production-release-{repository}`, mas o lock serializa execuções, não impede uma publicação editorial já iniciada antes da janela.
3. **IAM:** executar o root Terraform IAM em sessão administrativa aprovada, com plano e State privados, criando a identidade e app role `WebPush.Gateway.Invoke`; não confundir com o root workload do Full. Registrar apenas evidência sanitizada.
4. **GitHub Variables:** configurar os dois outputs IAM no escopo de repositório conforme seção 4, conferir UUIDs e par completo. O Full falha antes do plan se não estiverem válidos; o apply revalida contra o par usado no plano aprovado.
5. **Worker:** completar secrets e variáveis de runtime do Worker, inclusive Function Keys individuais e Secret Key Turnstile já existente, sem movê-los para Terraform/GitHub. Preparar a Site Key pública real do widget existente em mudança versionada separada e revisar sitemap/revisão PWA; se indisponível, novas inscrições seguem bloqueadas e o cutover fica pendente.
6. **Política de publicação:** aprovar em commit separado a política `edge/cloudflare-worker/deployment-policy.json` e as proteções do Environment; só então permitir `EDGE_DEPLOY_READY` mediante autorização operacional. Na revisão inicial ambos estavam desabilitados; #379 habilitou a política e o proprietário confirmou `EDGE_DEPLOY_READY=true` antes do run de publicação.
7. **Publicação Worker:** despachar `edge-worker.yml` manualmente na `main`, SHA exato e aprovação do Environment. Publicar script **sem Route**. `workers.dev` e preview desativados impedem prova HTTP pública prévia; dry-run/Miniflare não são homologação.
8. **Conferência e janela:** em registro privado, reconfirmar imediatamente antes do Full a ausência de inscrições legadas ativas; `DocumentCount=1` e o cancelamento conhecido não bastam isoladamente. Há risco de nova inscrição entre conferência e implantação; revalidar no início da janela e suspender se houver inscrição de terceiro. Abrir janela de manutenção com indisponibilidade temporária aprovada, manter congeladas publicações editoriais e registrar responsáveis/horários sem identificadores pessoais no PR.
9. **Full:** despacho manual `deploy-pages.yml` na `main` com `web_push_mode=dry-run` para o primeiro cutover, aprovações da release, plano binário e Environments existentes. Ordem real: preflight → plan → aprovação → apply do workload → pacote/diagnósticos → backend deploy e smoke de negação direta → build/Pages → smoke Pages → tag/release → IndexNow e Web Push dry-run. O Full publica o PWA `/api/` **antes** da Route, portanto o serviço pode responder 404 até o passo 10; não interpretar smoke de Pages como prova do gateway. O smoke direto só comprova saúde e rejeição sem credenciais, não chamada positiva Entra. Se o backend falhar e o rollback anterior for anônimo, não restaurá-lo. Para roll-forward, corrigir o código em novo PR/revisão aprovada da `main` e despachar outro Full autorizado: o preflight reconcilia apenas falhas de deployment protegido comprovadas por run, job, tentativa, SHA e etapas concluídas, registra digest dessas evidências e o revalida antes do deploy. Uma falha incerta, execução não confiável ou alteração concorrente continua bloqueada para recuperação administrativa separada; nunca ignorar o deployment fracassado.
10. **Route e CSP:** após Full e autorização separada, aplicar apenas o plano Cloudflare Route aprovado, `activate_route=true`, fail closed, e ativar a CSP candidata específica da página de notificações, após inspecionar quota/ordem das regras #311. A publicação do Worker não possui permissão de Route. A regra CSP e a Site Key devem estar prontas antes de novas inscrições; se Site Key faltar, manter o serviço em estado seguro e não declarar cutover concluído.
11. **Homologação real:** na janela e sem varredura ativa, verificar `GET` configuração, `POST` com consentimentos e Turnstile reais usando inscrição sintética controlada, `DELETE` por capacidade sem Turnstile, rejeição de chamada direta sem Entra/chave, headers, CSP/Trusted Types, `no-store`, três idiomas, Pages direto e PWA instalado. Verificar principal Easy Auth confiável, logs sanitizados, quotas e comportamento fail closed. Mocks e dry-runs não contam como prova real.
12. **Encerramento:** só encerrar a janela com operações e cancelamento funcionais, nenhuma inscrição legada ativa de terceiro e autorização humana registrada. Se não houver correção segura dentro da janela, manter origem autenticada, Route conforme dependência dos clientes `/api/` e Web Push indisponível até roll-forward; comunicar indisponibilidade sem divulgar dados de inscrição.

Com `workers.dev`, preview e Route desativados, o Worker publicado não dispõe de URL pública para homologação HTTP real antes do cutover. A prova funcional real ocorrerá na janela após ativação autorizada da Route. Sem essa prova, permanece NO-GO para encerramento da janela, mesmo com Miniflare, Wrangler dry-run e Playwright aprovados.

**GO de revisão/merge** requer diff, testes, checks e aprovação humana; não autoriza Worker nem cutover. **GO de Worker** requer política versionada habilitada em revisão posterior, SHA da `main`, Environment protegido, credenciais de runtime privadas e autorização de publicação sem Route. **GO de cutover** requer ainda revisão de privacidade 1.3.0 com termos e mecanismos aplicáveis avaliados, Site Key pública real, Variables Entra consistentes, ausência reconfirmada de inscrições legadas ativas, plano Full e Route/CSP aprovados separadamente, quotas/regras conferidas e janela assumida pelo proprietário. **GO de encerramento** exige prova real de autenticação sem bypass, três operações e cancelamento sem Turnstile. Se qualquer prova faltar, manter a janela/serviço indisponível e recuperar por roll-forward. Mocks, dry-run e testes desktop não equivalem a homologação real.

## 6. Comandos PowerShell/CLI

Comandos abaixo são de **validação local** e não exigem credenciais; executá-los a partir da raiz da branch. Os comandos de publicação são exemplos para procedimento **futuro aprovado**, não executados nesta issue.

```powershell
git switch feature/cloudflare-edge-api-gateway
git fetch origin main
git diff --check origin/main...HEAD
python .github/scripts/sync-seo.py
python -m unittest discover -s .github/scripts -p test_sync_seo.py
python -m unittest discover -s scripts/security -p 'test_zap*.py'
node .github/scripts/test-site-i18n.cjs
node --test .github/scripts/test-pwa.cjs .github/scripts/test-pwa-web-push.mjs .github/scripts/test-security-edge-policy.cjs
dotnet restore backend/notifications-functions/Notifications.Functions.slnx --locked-mode
dotnet build backend/notifications-functions/Notifications.Functions.slnx --no-restore --configuration Release
dotnet test backend/notifications-functions/Notifications.Functions.slnx --no-build --configuration Release
$env:OTEL_TRACES_EXPORTER = 'none'; $env:OTEL_METRICS_EXPORTER = 'none'; $env:OTEL_LOGS_EXPORTER = 'none'
terraform -chdir=infra/terraform/cloudflare-edge init -backend=false -input=false -lockfile=readonly
terraform -chdir=infra/terraform/cloudflare-edge validate -no-color
terraform -chdir=infra/terraform/cloudflare-edge test -no-color
Push-Location edge/cloudflare-worker
npm ci --ignore-scripts --no-audit --no-fund
npm run check
npm run dry-run:production
Pop-Location
```

Após aceite e proteção de Environment, o operador despacha `edge-worker.yml` na **main** com `target=production` e `expected_sha` igual ao SHA atual, aprova o Environment e revisa a execução. Não usar `wrangler deploy` local com token pessoal. O plano Terraform remoto e `apply` exigem autorização separada e revisão privada do State; não fazem parte do workflow do Worker.

Exemplo de despacho **futuro, após aprovação** (nunca reutilizar um SHA antigo):

```powershell
$expectedSha = (gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/git/ref/heads/main --jq .object.sha).Trim()
gh workflow run edge-worker.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f target=production -f expected_sha=$expectedSha
gh run list --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --workflow edge-worker.yml --limit 5
```

Somente após homologação, autorização separada da Route e plano privado revisado, o operador executa o root Terraform com credencial **temporária de rota**, nunca com o token de publicação. Os caminhos a seguir são arquivos privados fora do checkout e os valores não devem aparecer no terminal, PR ou artefatos:

```powershell
$privateBackend = '<arquivo-privado-backend.hcl>'
$privateVars = '<arquivo-privado-gateway.tfvars>'
$privatePlan = '<arquivo-privado-plano.tfplan>'
terraform -chdir=infra/terraform/cloudflare-edge init "-backend-config=$privateBackend"
terraform -chdir=infra/terraform/cloudflare-edge plan "-var-file=$privateVars" "-out=$privatePlan"
# Conferir o plano em ambiente privado e obter aprovação humana antes do apply.
terraform -chdir=infra/terraform/cloudflare-edge apply "$privatePlan"
```

O plano só deve conter a Route exata aprovada. Se indicar adoção, substituição ou remoção de recurso existente, **parar** e reconciliar ownership; não usar `terraform import` automaticamente. A verificação manual de fail mode closed e Transform Rules sucede o `apply` e precede o cutover.

## 7. Migração dos PWA legados

O Full publica o cliente `/api/` depois do backend e antes da Route; essa indisponibilidade temporária é aceita sob o gate de ausência de inscrições legadas ativas. Clientes instalados antigos podem continuar chamando Azure diretamente e falhar após exigir Function Keys. Se for identificada inscrição ativa de terceiro, interromper e reavaliar o cutover; `DocumentCount` não substitui essa conferência. A nova inscrição entre conferência e implantação é risco residual e deve provocar nova inspeção e decisão durante a janela. Não implantar ponte simultânea nem reabrir a origem. Requisições de API nunca entram no cache do Service Worker; falha offline não é êxito. Consentimento/versionamento 1.3 e transferência internacional ainda requerem revisão humana de privacidade/LGPD antes de inscrições reais.

## 8. Homologação funcional e de segurança

Em ambiente local ou efêmero isolado e com dados sintéticos, testar: três operações positivas; caminhos, métodos, traversal, SSRF, headers/credenciais forjados, corpos grandes e JSON inválido; Entra e Function key ausentes/incorretos; Siteverify positivo, hostname/action/tempo/expiração/replay/erro/timeout; concorrência e indisponibilidade do limiter; nenhuma rejeição alcançando Azure; cancelamento sem Turnstile; `Cache-Control: no-store`, UUID de correlação e logs sem IP bruto, token, payload ou segredo. Inspecionar CSP/Trusted Types/Cloudflare e CORS de PT/EN/ES em Chromium, Firefox, WebKit, iOS Safari, Android e Windows instalado; teclado, leitor de tela, instalação/atualização/offline/cancelamento. Comparar métricas, CPU, quota e custo da conta. Testes automatizados em desktop **não substituem** dispositivos físicos nem validação real de Azure/Cloudflare. A varredura DAST ativa só pode usar host isolado e autorização prevista na política #345/#351; não criar exigência nova de ataque à produção.

## 9. Rollback e recuperação

Antes do cutover, registrar revisão anterior, responsáveis, janela e contatos privados. Se falhar autenticação, quota, CSP, Turnstile ou cancelamento: parar avanço, conservar a origem **autenticada** e preservar a Route enquanto clientes publicados dependerem de `/api/`. O Full só restaura automaticamente um pacote anterior se o código da revisão incluir Function Keys e validação da identidade gateway nas três rotas; a primeira migração normalmente não tem esse pacote. Nesse caso, não há rollback seguro e funcional: manter Web Push indisponível e corrigir por roll-forward em novo Full aprovado. O seletor de pacote não promove a release falha a baseline bem-sucedida; mantém o pacote anterior apenas como referência imutável e vincula a cadeia de falhas protegidas a um digest conferido novamente antes do próximo deploy. Reverter apenas Worker/cliente pode não restaurar o caminho completo; não retirar Route nem retornar gatilhos `Anonymous`. Se uma inscrição ativa aparecer durante a janela, interromper e resolver em contexto privado conforme direitos do titular antes de encerrar. Rotação emergencial de API Token segue política operacional existente; não alterar kill switches nesta entrega. Confirmar recuperação com testes positivos e negativos reais.

## 10. Quotas, custos e riscos residuais

Workers Free: 100.000 requests/conta/dia, 10 ms CPU/invocação e 50 subrequests; ultrapassar quota pode causar Error 1027 e afetar inclusive cancelamento. Rate Limit bindings de 60/5/8 por 60 s (config/registro/cancelamento) são aproximados por localização, configurados no Worker produtivo, e não garantem limite global de custo Azure. Confirmar ocupação real e namespace no painel. Turnstile Free: até 20 widgets e dez hostnames por widget; verificar quota e política vigentes antes do bootstrap. Workers Logs Free: 0,5 GB de ingestão **compartilhada** por dia e sete dias de retenção segundo referência consultada em 09/12/2026; 100.000 requests/dia, amostra de 10% e 1 KiB/evento equivalem a cerca de 10 MiB/dia **ilustrativos**, antes de overhead/outros produtos. Monitorar 70%/90% da quota diária, erro 5xx, 429, latência e falha de cancelamento; os alertas são propostos, não provisionados. Não prometer custo zero ou SLA: o plano Free, rate limiting por PoP, hostname Azure público protegido por autenticação, navegadores legados, logs de plataforma e dependência de serviços externos são riscos residuais. Referências: [limites Workers](https://developers.cloudflare.com/workers/platform/limits/), [Rate Limit bindings](https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/), [Turnstile Free](https://developers.cloudflare.com/turnstile/plans/), [observabilidade](https://developers.cloudflare.com/observability/pricing/).
