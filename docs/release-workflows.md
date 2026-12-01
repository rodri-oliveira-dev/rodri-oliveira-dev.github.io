# Operação das releases manuais

## Escolha do fluxo e interface

`deploy-pages.yml` é a release completa: plano e Apply condicionados do workload e de Diagnostic Settings, pacote e deploy do backend, Pages, metadados e pós-release. `deploy-site.yml` é o fluxo habitual para conteúdo e alterações exclusivamente do site. Seu preflight usa a última release completa, exige sucesso de backend e infraestrutura e bloqueia alterações em caminhos protegidos. Uma release completa posterior com falha impede o Site Only; não se volta silenciosamente a um baseline anterior.

Ambos aceitam apenas `bump` (`patch`, `minor`, `major`; padrão `patch`) e `web_push_mode` (`dry-run`, `enqueue`; padrão `enqueue`). Ambos são opcionais. O padrão permite despacho sem parâmetros, mas não supera gates. Falta de variável, de autorização versionada ou de pacote de rollback impede a operação; `enqueue` não vira `dry-run` automaticamente.

```powershell
gh workflow run deploy-pages.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main
gh workflow run deploy-site.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main
# Exemplo explícito sem escritas Web Push:
gh workflow run deploy-site.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f bump=minor -f web_push_mode=dry-run
```

PR e push em `main` preservam apenas CI no workflow completo. Releases manuais compartilham `production-release` sem cancelar execuções ativas. Preflight, aprovação, Terraform, diagnostics, backend, build/PDFs, Pages, smoke público, tag, GitHub Release, IndexNow e Web Push permanecem em jobs separados. O Site Only omite Terraform, diagnostics e backend. Ambos verificam os três PDFs, a allowlist de publicação, `.well-known/ai-catalog.json` e demais contratos discovery, páginas públicas e todos os jobs no resultado final. O SHA da `main` e o deployment efetivo são conferidos antes da publicação e dos metadados. Uma falha após Pages deixa a publicação concluída, mas a release como falha e o pós-release pendente.

## Fonte de verdade operacional

As quatro variables **não secretas de repositório** abaixo são a única fonte declarativa do estado desejado da release. O preflight e os jobs sensíveis exigem literalmente `true` ou `false`; ausência ou outro valor bloqueia. Essa centralização evita depender de variables de Environment em jobs fora de seu escopo. Não configurar estes valores durante esta mudança de código.

| Variable | Escopo | Valor desejado após GO | Uso |
| --- | --- | --- | --- |
| `WEB_PUSH_PUBLIC_ENABLED` | Repository | `true` | Entrada pública da Function via Terraform; nunca depende do modo pós-release. |
| `WEB_PUSH_REAL_PROCESSING_ENABLED` | Repository | `true` | Kill switch de reconciliação real. |
| `WEB_PUSH_SENDER_ENABLED` | Repository | `true` | Kill switch do sender. |
| `MANUAL_WEB_PUSH_TEST_ENABLED` | Repository | `false` | Endpoint administrativo excepcional; a release normal rejeita `true`. |

`WEB_PUSH_MANUAL_TEST_ENABLED` no Environment `web-push-notifications-dev` é o kill switch já existente do **workflow administrativo de teste**, distinto do estado do endpoint Terraform. As variables de identidades, Cosmos e fila permanecem nos respectivos Environments; não se copiam credenciais para `release-dev`. A política pública não muda em `dry-run`, inclusive se já estiver habilitada. Se os valores acima faltarem, uma release convencional para no preflight para evitar desativação acidental.

Quando as evidências forem revisadas e o operador autorizar as mudanças administrativas, os comandos a seguir configuram somente as variables de repositório. **Não foram executados neste PR.** Conferir também os valores de `WEB_PUSH_MANUAL_TEST_ENABLED`, identidades e fila no Environment antes de qualquer enqueue.

```powershell
gh variable set WEB_PUSH_PUBLIC_ENABLED --body true --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io
gh variable set WEB_PUSH_REAL_PROCESSING_ENABLED --body true --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io
gh variable set WEB_PUSH_SENDER_ENABLED --body true --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io
gh variable set MANUAL_WEB_PUSH_TEST_ENABLED --body false --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io
```

## Autorização versionada e aprovação da execução

O proprietário decidiu em 01/12/2026 publicar o Web Push com os riscos residuais documentados na [ADR 0025](adr/0025-harmonizar-releases-e-autorizacao-operacional.md). [`operational-go.json`](privacy/web-push/operational-go.json) registra essa decisão na `main`; o script verifica o repositório e a referência versionada à ADR antes da aprovação e antes das escritas. As issues #155/#156/#167 preservam o histórico e não constituem prova de verificações não realizadas. Não são exigidos novos comentários GO ou novas rodadas de revisão documental. Os dois consentimentos separados do contrato `1.2.0` e os controles técnicos da release continuam obrigatórios.

A [auditoria de 30/11/2026](privacy/web-push/operational-go-audit.md) preserva as confirmações da release anterior, as leituras técnicas e suas limitações. O roteiro de novos comentários GO nela contido é histórico.

Cada execução manual tem um único job com Required Reviewer em `release-dev`, após preflight e antes das mutações. O resumo mostra repositório, workflow, SHA, run, tentativa, escopo, modo Web Push, estado público e rollback selecionado. Os jobs posteriores conferem a revisão humana registrada, o deployment de aprovação e o job da **tentativa atual** pela API; reruns que não repetirem a aprovação falham fechados. `terraform-dev`, `diagnostics-dev`, `functions-dev`, `web-push-notifications-dev` e `github-pages` mantêm branch policy e identidades separadas, sem Required Reviewers extras. A leitura das regras efetivas em 30/11/2026 mostrou apenas `release-dev` com Required Reviewer e `prevent_self_review=false`, mas o Environment ainda permite bypass administrativo (`can_admins_bypass=true`). **Ajuste administrativo pendente:** desabilitar bypass no `release-dev` antes de afirmar que toda execução exige necessariamente uma aprovação humana. Esse ajuste não é realizado pelo workflow nem por este PR. Qualquer mudança futura deve preservar a segregação e a restrição à `main`.

O gate humano aprova o escopo delimitado pelos validadores, não um plano Terraform exato. Planos e State não transitam entre jobs. Workload e diagnostics planejam após a aprovação, validam manifestos sem valores, bloqueiam delete/replacement, e aplicam o arquivo efêmero exato no mesmo job. O workflow de manutenção de Diagnostic Settings ainda exige a confirmação própria; a chamada pela release usa a aprovação `release-dev` verificada. Não usar strings fixas para simular autorização.

## Rollback, exceções e recuperação

Antes de qualquer Terraform, `backend-rollback.py` percorre os deployments `functions-dev` do mais recente ao mais antigo até encontrar o último backend comprovadamente implantado e exige status bem-sucedido, workflow completo manual na `main`, job de backend e smoke aprovados, pacote não expirado, manifesto, checksum e commit ancestral distinto. Ele não exige sucesso das etapas posteriores da release que implantou o backend. O run ID, SHA e digest são fixados no preflight e revalidados antes do próximo deploy; registros da tentativa atual só são desconsiderados durante a revalidação no job de backend, quando vinculados ao run e à tentativa atuais e sem implantação iniciada. Uma falha anterior só pode ser desconsiderada se o job estiver concluído e os passos de deploy, smoke e rollback estiverem explicitamente `skipped`. Deployments concorrentes, evidência incompleta, falhas com possível mutação ou pacote inelegível bloqueiam a release; não há fallback indiscriminado para o último sucesso. A retenção do pacote é de 90 dias. Deployment do GitHub e smoke são as evidências automatizadas disponíveis; uma alteração externa na Azure não é detectável por elas e exige inspeção operacional antes da aprovação.

Falha de deploy ou smoke do backend tenta restaurar **somente o pacote** anterior e preserva a falha da release. Terraform, dados, contratos e Pages não são revertidos. Falha depois do backend pode ser retomada somente após confirmar o SHA atual, o deployment efetivo e a ausência de duplicação de tag, release e campanha; tags e releases são idempotentes e o Web Push usa reconciliação por campanha/ETag. Se o backend estiver em estado incerto, parar e investigar em vez de selecionar uma release antiga. Uma rerun de jobs falhos que não repetir o gate `release-dev` será rejeitada; iniciar nova execução aprovada quando necessário.

Bootstrap inicial, primeiro deploy sem rollback, Terraform destrutivo, migração/State e ativação do endpoint de teste não pertencem à release convencional. `terraform-diagnostics.yml` e `web-push-manual-test.yml` já cobrem as respectivas operações independentes. Para bootstrap/primeiro deploy, seguir o [runbook histórico de duas fases](../infra/terraform/README.md#primeiro-provisionamento-em-duas-fases-149) sob procedimento administrativo específico e aprovação humana; não criar um bypass na release normal. Alterações destrutivas exigem procedimento e revisão próprios. Nenhum workflow novo foi criado para isso.

## Web Push pós-release

Os dois fluxos chamam `web-push-post-release.yml` depois do Pages, tag e GitHub Release. `dry-run` valida SHA e publicação, produz resumo e artefato, sem OIDC, login Azure, escrita Cosmos ou envio. `enqueue` exige autorização versionada, kill switches explícitos, aprovação da tentativa atual e publicação mais recente para o SHA. Apenas as identidades OIDC segregadas do Environment `web-push-notifications-dev` coordenam campanhas e enviam IDs à fila; o Site Only não usa identidades de provisionamento ou deploy da Function. O subject federado observado para ambas as identidades em 30/11/2026 é o mesmo subject do Environment, sem vínculo ao nome do workflow. A identidade coordenadora está no escopo do container Cosmos e a de enqueue tem `Storage Queue Data Message Sender` na fila específica. Falha de reconciliação mantém o resultado final da release em falha, embora Pages já possa estar publicado.
