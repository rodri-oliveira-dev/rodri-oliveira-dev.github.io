# Operação das releases

## Escolha do fluxo e interface

`deploy-pages.yml` é a release completa: plano e Apply condicionados do workload e de Diagnostic Settings, pacote e deploy do backend, Pages, metadados e pós-release. `deploy-site.yml` é o fluxo habitual para conteúdo e alterações exclusivamente do site. Seu preflight usa a última release completa, exige sucesso de backend e infraestrutura e bloqueia alterações em caminhos protegidos. Uma release completa posterior com falha impede o Site Only; não se volta silenciosamente a um baseline anterior.

Ambos aceitam os parâmetros operacionais opcionais `bump` (`patch`, `minor`, `major`; padrão `patch`) e `web_push_mode` (`dry-run`, `enqueue`; padrão `enqueue`). O Site Only também aceita `expected_sha`, usado somente para vincular uma solicitação editorial à HEAD da `main`; o fluxo completo aceita `validation_only` para executar CI sem iniciar release. O padrão permite despacho de release sem parâmetros, mas não supera gates. Falta de variável, de autorização versionada ou de pacote de rollback impede a operação; `enqueue` não vira `dry-run` automaticamente.

```powershell
gh workflow run deploy-pages.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main
gh workflow run deploy-site.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main
# Exemplo explícito sem escritas Web Push:
gh workflow run deploy-site.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f bump=minor -f web_push_mode=dry-run
```

PR e push em `main` preservam apenas CI no workflow completo. Releases manuais compartilham `production-release` sem cancelar execuções ativas. Preflight, aprovação, Terraform, diagnostics, backend, build/PDFs, Pages, smoke público, tag, GitHub Release, IndexNow e Web Push permanecem em jobs separados. O Site Only omite Terraform, diagnostics e backend. Ambos verificam os três PDFs, a allowlist de publicação, `.well-known/ai-catalog.json` e demais contratos discovery, páginas públicas e todos os jobs no resultado final. O SHA da `main` e o deployment efetivo são conferidos antes da publicação e dos metadados. Uma falha após Pages deixa a publicação concluída, mas a release como falha e o pós-release pendente.

## Publicação automática de artigos

As quatro origens editoriais usam `editorial-pr.yml` para exigir os gates do SHA do PR e tentar squash merge. Um PR pode continuar aberto com auto-merge pendente por política de branch ou conversa não resolvida; isso não solicita release. `AUTOMATION_PR_TOKEN`, quando configurado, propaga checks nativos. Com `GITHUB_TOKEN`, o workflow despacha explicitamente os checks no branch do PR, inclusive ADR Guard, Terraform e CI de backend/PDF do workflow completo em `validation_only`; nenhum job de release completa é executado nesse modo. A branch de conteúdo é gerada a partir da `main` atual, restaura os arquivos compartilhados e recompõe somente o catálogo, homepage, JSON-LD e sitemap necessários. Se a `main` avançar antes do push, a execução falha sem sobrescrever outro idioma e deve ser repetida.

Na configuração lida em 01/12/2026, `allow_auto_merge=false`; após os gates, o merge direto é tentado. Se ele for bloqueado, a tentativa de habilitar auto-merge falha com motivo no resumo e o PR permanece aberto. Caso auto-merge seja habilitado futuramente por decisão administrativa, o reconciliador também cobre sua conclusão tardia. Esta implementação não altera a configuração do repositório nem faz bypass das regras da `main`.

`editorial-publication.yml` é despachado pelas quatro automações após a tentativa de merge e também reconcilia PRs mesclados, despacho manual e, a cada hora, merges tardios ou eventos não propagados por `GITHUB_TOKEN`. O agendamento do DEV Community e do Hashnode não muda; a reconciliação da newsletter permanece apenas manual. O reconciliador exige PR editorial do próprio repositório efetivamente mesclado, mudança real desde a última GitHub Release, HEAD atual, baseline completa bem-sucedida e caminhos Site Only elegíveis. Ele aguarda os gates da HEAD na `main`; quando o merge por `GITHUB_TOKEN` não gerou push, despacha validações equivalentes e confere o SHA e a conclusão. Falha de gate ou mudança de HEAD impede o despacho. A aprovação continua uma única vez em `release-dev`, dentro do Site Only, após preflight.

As homepages editadas pelas automações pertencem ao app shell do PWA. Cada fluxo inclui a revisão determinística de `sw.js` no PR. O Site Only aceita essa mudança somente quando a diferença frente à última release completa se limita a `CACHE_VERSION` e ao mapa gerado de hashes, o código executável do worker permanece idêntico e a revisão valida no checkout publicado. Qualquer mudança de lógica do worker segue exigindo release completa.

Cada solicitação usa `bump=patch` e fixa `expected_sha`. Alteração no catálogo PT-BR usa `enqueue`, ainda condicionado aos controles operacionais da ADR 0025; somente EN/ES ou reconciliação sem novo item PT-BR usa `dry-run`. O backend continua elegendo exclusivamente artigos LinkedIn/PT-BR, portanto EN/ES não criam campanhas para inscritos PT-BR. A fila `production-release` do Site Only continua global e não cancela execuções. Antes de despachar, o reconciliador observa releases pendentes ou ativas; a verificação horária cobre a substituição de uma execução pendente, pois grupos de concorrência do Actions não são FIFO.

Revisão já publicada ou sem diferença editorial não gera nova release. Candidato inelegível informa o motivo no resumo e espera a release completa operada pelo responsável; a automação jamais a dispara. Falha anterior do Site Only não gera tentativas horárias repetidas: use `gh workflow run editorial-publication.yml --ref main` para revalidar e recuperar a publicação sem reimportar o artigo. Se Pages e GitHub Release já foram concluídos, recupere somente o pós-release pelo workflow `reconcile-web-push.yml` e suas autorizações; o Site Only rejeita uma segunda release da mesma revisão. Confirme HEAD, checks, deployment, tag, release e resumo de Web Push antes de uma nova tentativa.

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
