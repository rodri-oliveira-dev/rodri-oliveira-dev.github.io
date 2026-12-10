# #365 — Auditoria integrada e runbook do gateway Web Push

**Escopo:** branch `feature/cloudflare-edge-api-gateway`, roadmap #357 e entregas #358–#364. Este documento descreve a implementação versionada e as ações operacionais **posteriores**, que exigem autorização humana. Nenhum recurso Cloudflare/Azure foi alterado e nenhum deploy foi feito nesta revisão. A ADR 0040 permanece `Proposed`; checks locais e merge não a aprovam.

## Matriz de evidências e aceite

| Issue | Entrega verificável na branch | Evidência e limite |
| --- | --- | --- |
| #358 | SDD, matriz de ameaças e ADR 0040 | `docs/specs/issue-358-cloudflare-edge-api-gateway-baseline.md`, `docs/adr/0040-propor-gateway-edge-para-web-push.md`, commit `ff292ff`; decisão ainda requer aceite humano. |
| #359 | Route exata `/api/*` desativada por padrão, ownership Terraform e scripts Wrangler sem route | `infra/terraform/cloudflare-edge`, `edge/cloudflare-worker/wrangler.jsonc`, commit `1f98af1`; teste Terraform com provider mock, sem State remoto. |
| #360 | Allowlist de três operações, HTTPS fixo, payload/headers/tempo/erros e `no-store` | `edge/cloudflare-worker/src/index.ts`, testes Miniflare, commits `54f4b47`, `75bfc93`; upstream mockado. |
| #361 | Chaves por função e identidade Entra com papel mínimo, validação no handler | `backend/notifications-functions`, testes .NET e Worker, commits `22a8c7d`, `698e227`; Easy Auth real e hostname direto exigem Azure isolado. |
| #362 | Limites por operação, Siteverify server-side, rejeição antes do Azure e cancelamento sem desafio | `edge/cloudflare-worker`, testes de abuso/replay/timeout/logs, commits `e7094de`, `4d7d4aa`; rate limit por localização e quotas reais não foram medidos. |
| #363 | Cliente same-origin, Turnstile acessível, i18n PT/EN/ES, CSP/TT e Service Worker sem cache de API | HTML/JS/`sw.js`, browser tests com transporte mockado, commits `c65d682`, `0fc8417`, `ca7927e`; instalação, permissões e Web Push reais exigem dispositivos. |
| #364 | Workflow independente de validação/publicação manual, proteção por Environment, logs fechados e quotas | `.github/workflows/edge-worker.yml`, `edge/deployment-policy.json`, `docs/specs/issue-364-edge-ci-observability.md`, commits `0e8f5f0`, `118fce0`, `b632415`; token e proteção efetivos exigem painel. |
| #365 | Rebase lógico da `main` atual, reconciliação #311, correção da fixture PWA e este runbook | Merge `e8de446`, testes e PR único. A regra Cloudflare candidata continua desativada até inventário, aprovação e prova no painel. |

A revisão da `main` `3836a339` (#311) preservou o inventário observado de 10/10 Transform Rules, HSTS e CORS. O candidato de gateway desloca `/notificacoes/` da CSP Azure para uma regra própria com Turnstile. Para caber em dez regras, combina o header `Permissions-Policy` na regra global de expressão idêntica e remove a regra separada somente **no candidato**. A ordem e os literais gerados estão em `.github/security-edge-policy.json` e `docs/security/cloudflare-final-runbook.md`. A equivalência funcional e a quota devem ser conferidas no painel antes de qualquer mudança. O teste PWA completo foi corrigido para interceptar `/api/` same-origin; não chama Azure.

### Estado da prova

Os testes locais exercitam código versionado, mocks de Entra/Turnstile/Azure, fixture HTTP e provider Terraform mockado. `wrangler --dry-run` só valida bundle/configuração. Eles não provam token Cloudflare, proteções do GitHub Environment, rota, fail mode, Easy Auth real, chaves de função no host, bypass de hostname, widget real, limite por PoP, quotas da conta, logs de plataforma, instalação em dispositivo ou latência de produção. O PR é uma solicitação de revisão; a homologação e o cutover são decisões posteriores. Consultar também [#364](issue-364-edge-ci-observability.md), [#361](issue-361-cloudflare-azure-origin-authentication.md), [#362](issue-362-edge-abuse-protection.md) e [#363](issue-363-pwa-web-push-edge-migration.md).

## 1. Configuração manual Cloudflare

1. Inventariar, em registro privado, zona proxied, plano Free efetivo, Workers existentes, nomes de scripts, namespaces dos três bindings, 10 Transform Rules da #311, rota `/api/*`, quotas e políticas de cache/WAF. Não copiar IDs operacionais ou respostas administrativas para o PR.
2. Criar os scripts vazios dev, staging e production com os nomes exatos de `wrangler.jsonc`, sem route, `workers.dev` ou Preview URLs. Separar o operador de bootstrap (Workers Admin) do token de publicação. Não adotar um recurso existente nem modificar ruleset sem resolver ownership.
3. Criar widget Turnstile **Managed** por ambiente, com hostname exato; produção apenas `rodrioliveira.com`, sem wildcard/pre-clearance. Dev usa chaves oficiais de teste em host isolado; staging requer hostname próprio. Confirmar disponibilidade de widgets/hostnames no painel.
4. Manter Terraform como único dono da Route, inicialmente `activate_route=false`. Antes de ativar, validar o candidato de regras da #311, o fail mode **closed** da rota e ausência de cache de `/api/*`; registrar prova sanitizada e decisão humana. Não usar a regra de CSP Azure antiga para `/notificacoes/` após cutover.

## 2. API Token mínimo

Um administrador cria **um token account-owned por ambiente**, limitado ao Worker existente por `Individual Worker > Editor`, com expiração e inventário privado. Esse escopo permite publicar o script e gerenciar seus secrets; não conceder Workers Admin, Workers Routes Write, DNS, Zone Settings, Turnstile Sites Write, KV/R2, Billing ou Global API Key. O token de rota é **outro**, temporário, limitado à zona e com Workers Routes Read/Write mais acesso necessário ao Worker; fica fora do workflow. Para rotação, emitir substituto com mesmo escopo, atualizar apenas o Environment protegido, provar publicação autorizada no ambiente, revogar o antigo. Não imprimir valores em comandos, logs ou issues. Referência: [autorização de Workers](https://developers.cloudflare.com/workers/authorization/workers/).

## 3. GitHub Secrets e Environments

Criar `edge-worker-dev`, `edge-worker-staging` e `edge-worker-production`. Cada Environment permite somente `main`, exige revisor humano e bloqueia bypass administrativo conforme política do mantenedor; conferir as opções efetivas no painel. Definir nele, e **não** no escopo de repositório/organização, secrets `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID`. Somente após verificar essas proteções, definir a variável `EDGE_DEPLOY_READY=true`. O workflow usa `contents: read`; não recebe OIDC, segredo Azure/Turnstile ou permissão de rota. `deployment-policy.json` permanece desabilitado até aprovação explícita versionada. Editorial, importações e Site Only não publicam Worker. O lock de publicação é compartilhado com releases protegidos.

## 4. Credenciais Azure Functions e Turnstile

Em Azure isolado, provisionar o app role `WebPush.Gateway.Invoke` para a aplicação gateway, separada do papel de teste manual; configurar tenant, audiência, emissor, client ID e object ID no backend. Criar **chave nomeada por função** para config, registro e cancelamento; não usar master key, host key compartilhada nem CORS como autenticação. Guardar no secret store do Worker `ENTRA_CLIENT_SECRET`, `FUNCTION_KEY_CONFIG`, `FUNCTION_KEY_REGISTER`, `FUNCTION_KEY_REVOKE`, `TURNSTILE_SECRET` e `RATE_LIMIT_KEY_SECRET`. Configurar `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_SCOPE` e `TURNSTILE_HOSTNAME` por ambiente, fora de arquivos públicos. Widget público e secret devem pertencer ao mesmo ambiente. Conferir que `X-MS-*` forjado e chamada direta sem token/chave não passam. O Easy Auth atual conserva `requireAuthentication=false` para health/admin; a proteção das três funções depende do principal confiável e da validação no handler. Se a plataforma não entregar esse principal de forma confiável, bloquear cutover e revisar a ADR. Rotacionar uma chave por vez com sobreposição; nunca abrir a origem anonimamente como rollback.

## 5. Provisionamento e ordem de implantação

1. Aprovar ADR/privacidade, inventário #311 e plano privado; preparar IAM e autenticação Azure em ambiente isolado, com Route desativada.
2. Criar scripts, widgets, secrets e Environments segregados; conferir nomes de binding/namespace e quotas.
3. Publicar cliente PWA preparado mantendo compatibilidade da versão instalada. Publicar Worker **sem route** em dev, staging, production apenas por despachos separados, revisados e aprovados.
4. Provar host direto Azure protegido, contrato HTTP, antiabuso, cancelamento, logs, CSP, cache e coexistência dos clientes; fechar qualquer lacuna antes de exposição.
5. Autorizar por mudança separada e plano privado a Route exata via Terraform, fail closed e candidato de regras Cloudflare. Fazer cutover gradual monitorado. Não ligar Route por Wrangler nem alterar DNS/TLS/WAF como efeito colateral.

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
npm run dry-run:staging
npm run dry-run:production
Pop-Location
```

Após aceite e proteção de Environment, o operador despacha `edge-worker.yml` na **main** com `target=dev|staging|production` e `expected_sha` igual ao SHA atual, aprova o Environment e revisa a execução. Não usar `wrangler deploy` local com token pessoal. O plano Terraform remoto e `apply` exigem autorização separada e revisão privada do State; não fazem parte do workflow do Worker.

Exemplo de despacho **futuro, após aprovação** (repetir por ambiente, nunca reutilizar um SHA antigo):

```powershell
$expectedSha = (gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/git/ref/heads/main --jq .object.sha).Trim()
gh workflow run edge-worker.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f target=dev -f expected_sha=$expectedSha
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

Publicar primeiro os três clientes localizados que chamam `/api/`; manter Service Worker antigo e atualização progressiva conforme [runbook de transição de origem](../pwa-origin-transition-runbook.md). Clientes instalados antigos podem continuar chamando Azure diretamente e perder inscrição/cancelamento quando chaves por função forem exigidas. Medir a janela sem registrar identificadores pessoais; comunicar atualização e oferecer canal de cancelamento operacional protegido. Não ativar a exigência na origem antes de comprovar um caminho de cancelamento acessível, inclusive offline posterior e falha do Turnstile. Requisições de API nunca entram no cache do Service Worker; falha offline não é êxito. Consentimento/versionamento 1.3 e transferência internacional ainda requerem revisão humana de privacidade/LGPD antes de inscrições reais.

## 8. Homologação funcional e de segurança

Em ambiente isolado e com dados sintéticos, testar: três operações positivas; caminhos, métodos, traversal, SSRF, headers/credenciais forjados, corpos grandes e JSON inválido; Entra e Function key ausentes/incorretos; Siteverify positivo, hostname/action/tempo/expiração/replay/erro/timeout; concorrência e indisponibilidade do limiter; nenhuma rejeição alcançando Azure; cancelamento sem Turnstile; `Cache-Control: no-store`, UUID de correlação e logs sem IP bruto, token, payload ou segredo. Inspecionar CSP/Trusted Types/Cloudflare e CORS de PT/EN/ES em Chromium, Firefox, WebKit, iOS Safari, Android e Windows instalado; teclado, leitor de tela, instalação/atualização/offline/cancelamento. Comparar métricas, CPU, quota e custo da conta. Testes automatizados em desktop **não substituem** dispositivos físicos nem validação real de Azure/Cloudflare. A varredura DAST ativa só pode usar host isolado e autorização prevista na política #345/#351; não criar exigência nova de ataque à produção.

## 9. Rollback e recuperação

Antes do cutover, registrar revisão anterior, owners, janela e contatos privados. Se falhar autenticação, quota, CSP, Turnstile ou cancelamento: parar avanço, desativar Route conforme ownership/controle aprovado, conservar a origem **autenticada**, e restaurar Worker/cliente anterior por nova execução aprovada na main ou revert revisado. Não fazer fallback `Anonymous` nem reutilizar master key. Se o cliente legado não puder cancelar, manter canal operacional autenticado para revogação e comunicar a falha sem expor inscrição. Rotação emergencial de API Token: bloquear `EDGE_DEPLOY_READY`, revogar token, auditar e emitir substituto; secrets runtime são rotacionados separadamente. Confirmar recuperação com testes positivos e negativos antes de encerrar o incidente.

## 10. Quotas, custos e riscos residuais

Workers Free: 100.000 requests/conta/dia, 10 ms CPU/invocação e 50 subrequests; ultrapassar quota pode causar Error 1027 e afetar inclusive cancelamento. Rate Limit bindings de 60/5/8 por 60 s (config/registro/cancelamento) são aproximados por localização, configuráveis por ambiente, e não garantem limite global de custo Azure. Confirmar ocupação real e namespace no painel. Turnstile Free: até 20 widgets e dez hostnames por widget; verificar quota e política vigentes antes do bootstrap. Workers Logs Free: 0,5 GB de ingestão **compartilhada** por dia e sete dias de retenção segundo referência consultada em 09/12/2026; 100.000 requests/dia, amostra de 10% e 1 KiB/evento equivalem a cerca de 10 MiB/dia **ilustrativos**, antes de overhead/outros produtos. Monitorar 70%/90% da quota diária, erro 5xx, 429, latência e falha de cancelamento; os alertas são propostos, não provisionados. Não prometer custo zero ou SLA: o plano Free, rate limiting por PoP, hostname Azure público protegido por autenticação, navegadores legados, logs de plataforma e dependência de serviços externos são riscos residuais. Referências: [limites Workers](https://developers.cloudflare.com/workers/platform/limits/), [Rate Limit bindings](https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/), [Turnstile Free](https://developers.cloudflare.com/turnstile/plans/), [observabilidade](https://developers.cloudflare.com/observability/pricing/).
