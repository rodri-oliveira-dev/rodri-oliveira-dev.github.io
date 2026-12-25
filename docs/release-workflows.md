# Operação das releases

O caminho convencional prepara os planos e artefatos antes da aprovação consolidada em `release-dev`. Para Pages já publicado com tag ou GitHub Release pendente, use `recover-release.yml` com o SHA publicado, o run original e a versão que ele planejou. A análise, os estados, a governança e os comandos da 1.21.0 estão no [runbook de aprovação consolidada e recuperação](specs/release-single-gate.md).

Quando a tentativa original comprova o deploy Pages, mas falha no smoke antes da tag e da release, o reconciliador editorial e a baseline Full reconhecem a sequência de recuperação autorizada de `recover-release.yml`: metadados com recibo v1 vinculado ao run, SHA, tag e publicação do bot; IndexNow com submissão comprovada; e Web Push com evidência durável (dry-run ou processamento autorizado). Os três runs devem ser distintos, completos, de primeira tentativa, com escopo e aprovação comprovados. O deployment Pages original também deve corresponder à prova histórica. A ausência ou ambiguidade de qualquer recibo mantém a publicação bloqueada; a recuperação não altera o resultado histórico da tentativa original, não autoriza novo deploy e não elimina os gates da próxima revisão. Uma recuperação pendente ocupa a fila de produção.


Em cada root Terraform, a sonda refresh-only compara o que o provider observa agora com a observação vinculada ao plano aprovado. Se houver bloqueio antes de Apply, confira o código sanitizado, o resultado do workload e o último deployment Pages. Após corrigir a causa ou reconciliar efeitos comprovados, use um dispatch novo com revisão dos dois planos. Uma retomada de metadados se aplica somente quando Pages já publicou a revisão que se pretende formalizar. [Runbook de custódia Terraform](terraform-plan-review.md#interrupção-validação-e-rollback)

## Escolha do fluxo e interface

`deploy-pages.yml` é a release completa: plano e Apply condicionados do workload e de Diagnostic Settings, pacote e deploy do backend, Pages, metadados e pós-release. `deploy-site.yml` é o fluxo habitual para conteúdo e alterações exclusivamente do site. Seu preflight usa a última release completa, exige sucesso de backend e infraestrutura e bloqueia alterações em caminhos protegidos. Uma release completa posterior com falha impede o Site Only; não se volta silenciosamente a um baseline anterior.

Em um checkout limpo da revisão atual da `main`, com `gh` autenticado para leitura, consulte o perfil antes de despachar.

```powershell
python -B .github/scripts/editorial-release.py query --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io
```

O JSON informa a publicação e a baseline Full válidas, o SHA candidato, o diff acumulado, os caminhos protegidos e os não classificados. A consulta usa as mesmas regras do preflight. Editorial Only exige proveniência editorial e cache exato dos três PDFs. Site Only cobre mudanças elegíveis do site. Full é exigida por caminhos protegidos. Caminhos desconhecidos exigem revisão. Com evidências suficientes, `dispatch_cli` mostra o comando para revisão manual. O workflow revalida os gates e a aprovação. Se a baseline estiver bloqueada por pós-processamento pendente, consulte a recuperação da publicação efetiva antes de decidir sobre outra release.

### Elegibilidade do Site Only

O classificador único em `.github/scripts/site-only-release.py` é usado também pelo reconciliador editorial. Ele compara **todas** as alterações da última Full bem-sucedida até o SHA candidato, inclusive as de PRs anteriores. A classificação tem esta ordem: caminho inválido; backend, `infra/`, workflows, operações de release e contratos Web Push protegidos; exceções verificadas para a revisão gerada de `sw.js` e para o adaptador exato `validation_only` do workflow Full; categorias explícitas de site; caminho desconhecido. O último não é presumido seguro: exige revisão do novo caminho e inclusão deliberada em uma categoria, com teste de regressão. Exclusões e renomeações também aparecem no diff (`--no-renames`) e passam pelas mesmas regras.

São elegíveis páginas e recursos estáticos, catálogos editoriais, currículos, traduções, SEO, documentação e evidências, CSpell, Lighthouse, rascunhos em `.github/drafts/` com tipos revisados, skills de manutenção e os scripts **explicitamente enumerados** de geração, teste, evidência e DAST do site. `.github/security-edge-policy.json` só é elegível enquanto continuar proposta declarativa desabilitada; não autoriza aplicar regras de borda. O `sw.js` só entra no Site Only se sua diferença for a revisão determinística, com template executável idêntico e hashes validados. Alteração de lógica exige Full.

Use Full para `backend/`, `infra/`, workflows de release ou qualidade, autenticação, identidades, contratos Web Push, autorização operacional e scripts de provisionamento, deploy e release. A precedência protegida vale mesmo que um arquivo também esteja numa árvore de conteúdo ou tenha nome iniciado por `test_`. Para um caminho novo em `.github/scripts/` ou `scripts/`, revise quem o executa, permissões, efeitos e dependências antes de adicioná-lo à lista nominal. Não inclua uma árvore inteira nem trate o prefixo `test` como prova. Atualize `test_release_policy.py` e `test_site_release.py`, valide um diff misto e preserve a baseline Full.

A política protege explicitamente `.gitattributes`, `.github/dependabot.yml`, o escopo `edge/cloudflare-worker/` e o teste de homologação operacional de borda; o teste de regressão de UX PWA é elegível nominalmente. Alterações do Worker continuam sujeitas ao fluxo próprio de implantação de borda, não autorizado pelo reconciliador ou pelo simples resultado Full.

O reconciliador registra `Eligibility diagnostic` no log e resumo quando a classificação não permite despacho: classificação, motivo controlado, fase da prova (se falhou), caminhos protegidos e não classificados com a categoria e o motivo de cada regra (quando determinados). Full comprovado termina sem solicitação automática; caminhos desconhecidos ou prova inválida continuam bloqueando, mesmo com caminhos protegidos. Não imprime respostas de API, exceções brutas ou prova integral.

O preflight imprime SHA candidato, run/SHA da baseline, total acumulado, categorias elegíveis, caminhos protegidos e desconhecidos com motivo e tipo exigido. Falha da baseline é identificada separadamente; sem baseline válida não há Site Only. Se aparecer caminho protegido, use Full. Se aparecer apenas caminho desconhecido, classifique-o e revise a política. Quando a classificação exigir editar `.github/scripts/site-only-release.py`, essa edição também é protegida: após a revisão, execute uma Full aprovada para estabelecer a nova baseline antes de tentar Site Only novamente. Não contorne os gates nem use Full para ocultar uma classificação incompleta. A comparação da execução com falha em 08/12/2026 foi `1ac26be` → `86d284e` (63 caminhos); os 23 antes recusados pertenciam a categorias do site. A revisão `sw.js` desse intervalo só pode ser aprovada quando a validação determinística passar no checkout Linux do candidato.

Ambos aceitam os parâmetros operacionais opcionais `bump` (`patch`, `minor`, `major`; padrão `patch`), `web_push_mode` (`dry-run`, `enqueue`; padrão `enqueue`) e `indexnow_mode` (`submit`; padrão `submit`). O checkpoint preparatório legado foi encerrado no código; a submissão exige o domínio canônico e continua condicionada à autorização específica da release. O Site Only também aceita `expected_sha`, usado somente para vincular uma solicitação editorial à HEAD da `main`; o fluxo completo aceita `validation_only` para executar CI sem iniciar release. O padrão permite despacho de release sem parâmetros, mas não supera gates. Falta de variável, de autorização versionada ou de pacote de rollback impede a operação; `enqueue` não vira `dry-run` automaticamente.

```powershell
gh workflow run deploy-pages.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main
gh workflow run deploy-site.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main
# Exemplo explícito sem escritas Web Push:
gh workflow run deploy-site.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f bump=minor -f web_push_mode=dry-run
```

PR e push em `main` preservam apenas CI no workflow completo. Releases manuais compartilham `production-release` sem cancelar execuções ativas. Preflight, aprovação, Terraform, diagnostics, backend, build/PDFs, Pages, smoke público, tag, GitHub Release, IndexNow e Web Push permanecem em jobs separados. O Site Only omite Terraform, diagnostics e backend. Ambos usam `.github/actions/resume-pdfs/action.yml` para reutilizar somente um conjunto de PDFs com fingerprint exato na main protegida ou gerar integralmente; PRs geram sem cache de produção. O [contrato #344](specs/issue-344-resume-pdf-cache.md) detalha dependências, fallback e recuperação de chave imutável corrompida. Ambos verificam os três PDFs, a allowlist de publicação, `.well-known/ai-catalog.json` e demais contratos discovery, páginas públicas e todos os jobs no resultado final. O SHA da `main` e o deployment efetivo são conferidos antes da publicação e dos metadados. Uma falha após Pages deixa a publicação concluída, mas a release como falha e o pós-release pendente.

## Publicação automática de artigos

Os três fluxos editoriais usam `editorial-pr.yml` para exigir os gates do SHA do PR e tentar squash merge. Um PR pode continuar aberto com auto-merge pendente por política de branch ou conversa não resolvida; isso não solicita release. `AUTOMATION_PR_TOKEN`, quando configurado, propaga checks nativos. Com `GITHUB_TOKEN`, o workflow despacha explicitamente os checks no branch do PR, inclusive ADR Guard, Terraform e CI de backend/PDF do workflow completo em `validation_only`; nenhum job de release completa é executado nesse modo. A branch de conteúdo é gerada a partir da `main` atual, restaura os arquivos compartilhados e recompõe somente os catálogos, homepages, JSON-LD e sitemap necessários. Se a `main` avançar antes do push, a execução falha sem sobrescrever outro idioma e deve ser repetida.

Na configuração lida em 01/12/2026, `allow_auto_merge=false`; após os gates, o merge direto é tentado. Se ele for bloqueado, a tentativa de habilitar auto-merge falha com motivo no resumo e o PR permanece aberto. Caso auto-merge seja habilitado futuramente por decisão administrativa, o reconciliador também cobre sua conclusão tardia. Esta implementação não altera a configuração do repositório nem faz bypass das regras da `main`.

`editorial-publication.yml` é despachado pelos fluxos editoriais após a tentativa de merge. Também reconcilia PRs mesclados por despacho manual e a cada hora, incluindo merges tardios e eventos que `GITHUB_TOKEN` não propagou. DEV Community e Hashnode compartilham `sync-rss-articles.yml`, disponível apenas por despacho manual na `main` durante a suspensão dos gatilhos automáticos. Em falha parcial, o lote preserva o catálogo indisponível e permite que a fonte saudável prossiga com status degradado. A reconciliação da newsletter permanece apenas manual. [Contrato do lote RSS](specs/issue-347-unified-rss.md)

O reconciliador exige PR editorial do próprio repositório efetivamente mesclado, mudança real desde a última GitHub Release, HEAD atual, baseline completa bem-sucedida e caminhos Site Only elegíveis. Ele aguarda os gates da HEAD na `main`. Quando o merge por `GITHUB_TOKEN` não gera push, despacha validações equivalentes e confere o SHA e a conclusão. Falha de gate ou mudança de HEAD impede o despacho. A aprovação continua uma única vez em `release-dev`, dentro do Site Only, após preflight. Alterar o workflow RSS ou o classificador exige uma Full aprovada após o merge para estabelecer a nova baseline.

As homepages editadas pelas automações pertencem ao app shell do PWA. Cada fluxo inclui a revisão determinística de `sw.js` no PR. O Site Only aceita essa mudança somente quando a diferença frente à última release completa se limita a `CACHE_VERSION` e ao mapa gerado de hashes, o código executável do worker permanece idêntico e a revisão valida no checkout publicado. Qualquer mudança de lógica do worker segue exigindo release completa.

Cada solicitação usa `bump=patch` e fixa `expected_sha`. Alteração no catálogo PT-BR usa `enqueue`, ainda condicionado aos controles operacionais da ADR 0025; somente EN/ES ou reconciliação sem novo item PT-BR usa `dry-run`. O backend continua elegendo exclusivamente artigos LinkedIn/PT-BR, portanto EN/ES não criam campanhas para inscritos PT-BR. A fila `production-release` do Site Only continua global e não cancela execuções. Antes de despachar, o reconciliador observa releases pendentes ou ativas; a verificação horária cobre a substituição de uma execução pendente, pois grupos de concorrência do Actions não são FIFO.

Revisão já publicada ou sem diferença editorial não gera nova release. Candidato inelegível informa o motivo no resumo e espera a release completa operada pelo responsável; a automação jamais a dispara. Falha anterior à publicação não gera tentativas horárias repetidas. O comando `gh workflow run editorial-publication.yml --ref main` realiza somente reconciliação normal. Após confirmar que não houve publicação parcial, que a tentativa anterior não publicou Pages e que o SHA ainda é a main atual, solicite retry explícito com `gh workflow run editorial-publication.yml --ref main -f retry_sha=<SHA-atual-da-main>`. Estado indeterminado ou publicação parcial exige reconciliação operacional, não novo deploy. Se Pages e GitHub Release já foram concluídos, recupere somente o pós-release pelo workflow `reconcile-web-push.yml` e suas autorizações; o Site Only rejeita uma segunda release da mesma revisão. Confirme HEAD, checks, deployment, tag, release e resumo de Web Push antes de uma nova tentativa.

## Fonte de verdade operacional

As variables **não secretas de repositório** abaixo definem o estado desejado da release. O preflight e os jobs sensíveis só aceitam `true` ou `false`. A ausência de configuração para os destinos autorais mantém a Function no estado padrão `false`. Essa centralização evita depender de variables de Environment em jobs fora de seu escopo.

| Variable | Escopo | Valor desejado após GO | Uso |
| --- | --- | --- | --- |
| `WEB_PUSH_PUBLIC_ENABLED` | Repository | `true` | Entrada pública da Function via Terraform; nunca depende do modo pós-release. |
| `WEB_PUSH_REAL_PROCESSING_ENABLED` | Repository | `true` | Kill switch de reconciliação real. |
| `WEB_PUSH_SENDER_ENABLED` | Repository | `true` | Kill switch do sender. |
| `MANUAL_WEB_PUSH_TEST_ENABLED` | Repository | `false` | Endpoint administrativo excepcional; a release normal rejeita `true`. |
| `WEB_PUSH_AUTHORIAL_APP_ENABLED` | Repository | `false` até homologação | Somente Full. Alimenta o plano Terraform protegido e, quando ativado, exige comprovação pelo gateway antes de Pages. |

`WEB_PUSH_AUTHORIAL_APP_ENABLED` configura a Function pela release Full. Em modo `enqueue`, `WEB_PUSH_AUTHORIAL_DESTINATIONS_ENABLED` exige a prova autoral no pós-release. Com a prova exigida, a Function precisa estar habilitada para destinos autorais e o gateway canônico precisa encaminhar `X-Web-Push-Authorial-Click: 1`. Se o indicador faltar, o pós-release falha antes de enfileirar campanhas. A homologação por etapas e o rollback estão no [runbook de Web Push autoral](specs/authorial-web-push.md#homologação-e-ativação).

`WEB_PUSH_MANUAL_TEST_ENABLED` no Environment `web-push-notifications-dev` é o kill switch já existente do **workflow administrativo de teste**, distinto do estado do endpoint Terraform. As variables de identidades, Cosmos e fila permanecem nos respectivos Environments; não se copiam credenciais para `release-dev`. O modo `dry-run` controla a reconciliação após a release. As quatro variables operacionais preexistentes continuam obrigatórias no preflight.

A janela excepcional de diagnóstico usa `web-push-diagnostic-window.yml`, separada da release Full. Terraform declara `Notifications__ManualTestEnabled=false` e expiração vencida; qualquer `enable_manual_web_push_test=true` é rejeitado no plano. A identidade ARM da janela é distinta da identidade de envio, federada ao Environment protegido `terraform-dev` e atribuída apenas à Function App; o job anterior exige aprovação central no `release-dev`. Uma abertura dura de 1 a 30 minutos e o backend nega testes após a expiração, inclusive se o fechamento operacional for interrompido. O operador executa `status`, `open`, testes individuais em `web-push-manual-test.yml`, `close` e novamente `status`; cada alteração exige confirmação exata e aprovação dos Environments. O status efetivo usado pelo emissor vem de `GET /api/web-push/test/window/status` com o mesmo token Entra e papel administrativo, sem acesso ARM. A janela pode causar reinicialização da Function e drift temporário; uma release convencional concorrente compartilha o lock e pode reconciliar para fechado. Após interrupção, executar `close` autorizado e verificar tanto o estado ARM quanto a API; não inferir fechamento só do prazo.

Quando nomes internos de funções mudarem em relação à última Full comprovada, o Full exige `function_key_migration_confirmation=MIGRATE-FUNCTION-KEYS` no despacho e pausa após o deploy do backend no Environment existente `<EDGE_WORKER_ENVIRONMENT>`. O aprovador confere, em evidência privada, novas Function Keys por função, atualização autorizada dos secrets do Worker e funcionamento de registro/cancelamento antes de liberar Pages. Ausência de baseline também exige o gate. Esse gate não abre a janela administrativa nem autoriza deploy do Worker por si só; comandos de secret/publicação requerem autorização específica. Consultar [#399](specs/issue-399-linux-functions-manual-window.md).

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

Cada execução manual conserva o gate de escopo com Required Reviewer em `release-dev`, após preflight e antes das mutações. O resumo mostra repositório, workflow, SHA, run, tentativa, escopo, modos IndexNow/Web Push, estado público e rollback selecionado. Os jobs posteriores conferem a revisão humana registrada, o deployment de aprovação e o job autorizado pela API. Os três perfis e as recuperações exigem novo despacho para obter autorização verificável, pois o parecer da API é associado ao run e pode ser herdado por um rerun. Os novos gates `terraform-workload-review-dev` e `terraform-diagnostics-review-dev` aprovam, separadamente, os planos exatos depois de calculados e não concedem OIDC. O mesmo proprietário pode despachar o workflow e aprovar os gates distintos; isso exige `prevent_self_review=false`, Required Reviewer e `can_admins_bypass=false`. `terraform-dev`, `diagnostics-dev`, `functions-dev`, `web-push-notifications-dev` e `github-pages` mantêm branch policy e identidades separadas. A leitura efetiva em 03/12/2026 confirmou Required Reviewer, `prevent_self_review=false` e `can_admins_bypass=false` em `release-dev`; os novos Environments ainda dependem de intervenção administrativa. Qualquer mudança futura deve preservar a segregação técnica e a restrição à `main`.

O gate `release-dev` aprova o escopo. Para cada root, um job com identidade de planejamento grava o plano binário e um manifesto em contêiner exclusivo na conta privada de State; o revisor inspeciona o arquivo integral pelo [procedimento PowerShell](terraform-plan-review.md) e autoriza o Environment específico do plano. A conta do workload foi excluída da custódia porque a Function herda acesso a seus contêineres. O job de Apply usa outra identidade, verifica a aprovação da tentativa atual, a versão e os digests dos blobs, SHA, State, configuração, regra de retenção e validade antes de aplicar **o mesmo arquivo**. Não há replan depois da aprovação nem publicação de plano/State em artifacts, logs ou summaries. Os validadores existentes continuam bloqueando delete/replacement. Sem armazenamento privado, retenção, OIDC, RBAC e Environment de revisão configurados por intervenção administrativa aprovada, o Apply falha fechado. O workflow de manutenção de Diagnostic Settings ainda exige a confirmação própria; a chamada pela release usa a aprovação `release-dev` verificada. A [ADR 0034](adr/0034-aprovar-plano-terraform-binario-antes-do-apply.md) permanece `Proposed`.

## Rollback, exceções e recuperação

Antes de qualquer Terraform, `backend-rollback.py` exige uma baseline de backend com deployment bem-sucedido, Full manual na `main`, deploy e smoke aprovados, pacote válido e commit ancestral distinto. O preflight fixa o run, SHA e SHA-256 do ZIP e o digest das evidências de recuperação. O job de backend revalida esses valores antes do deploy. A retenção de pacotes e comprovantes é de 90 dias.

O resolvedor percorre os deployments `functions-dev` do mais recente para o mais antigo. Um registro da tentativa atual só é desconsiderado durante a revalidação, antes de iniciar o deploy. Falhas anteriores seguem regras específicas:

- **Sem mutação.** Deploy, smoke e rollback estão explicitamente `skipped` em job concluído.
- **Roll-forward já previsto.** O backend da tentativa falha era protegido, o SHA é ancestral distinto e o histórico confirma a falha de deploy ou smoke com rollback ignorado. O workflow do SHA histórico confirma o gate por `outcome` quando o GitHub mascara a falha na API.
- **Pacote restaurado.** Deployment, run e job da tentativa concluída confirmam aprovação, verificação de linhagem e rollback bem-sucedido. O job também precisa comprovar os checks posteriores e vincular o ZIP restaurado ao run, SHA e checksum da baseline bem-sucedida. Em execuções novas, as etapas de saúde e proteção da origem e o comprovante `backend-rollback-<run>-<tentativa>` fornecem essa prova. Para o contrato histórico do incidente abaixo, o resolvedor exige o workflow exato e extrai do log do job vinculado somente o identificador do pacote, seu SHA-256 e o marcador emitido após a asserção de saúde.

A recuperação autoriza selecionar o pacote ancestral comprovado para uma nova Full sujeita às aprovações normais. A tentativa malsucedida continua em falha. Rollback de pacote preserva Terraform, App Settings, dados e Pages no estado atingido antes da restauração. Evidência de CI vincula o artefato ao deploy e aos checks descritos. O responsável ainda deve verificar mutações feitas fora da automação e o estado efetivo da Azure antes da aprovação.

Em 14/12/2026, o preflight do run `49422231399` encontrou o backend da 1.15.0 implantado no mesmo SHA do candidato e bloqueou a tentativa antes das mutações. O Full continua sujeito à ancestralidade distinta quando a intenção da release é alterar apenas a configuração. A [ADR 0046](adr/0046-propor-release-de-configuracao-no-mesmo-sha.md) propõe um caminho dedicado com evidência da configuração e recuperação próprias. [Evidência e escopo da falha](security/cloudflare-final-runbook.md#tentativa-de-release-no-mesmo-sha)

### Diagnóstico somente leitura do rollback

Execute **Backend rollback diagnostics** na revisão a validar. O job usa o mesmo runner e checkout integral do preflight. Concede somente `actions`, `contents` e `deployments` em leitura. A leitura de Pages pertence ao planejamento da release. Um novo diagnóstico cancela a execução anterior para a mesma referência em um grupo exclusivo do workflow. Chama `backend-rollback.py resolve` para selecionar e baixar o pacote ancestral, conferir o manifesto e o SHA-256 do ZIP e validar os vínculos e as evidências das tentativas anteriores. O resumo registra a baseline e o digest das evidências. Quando há recuperação de log legado, o passo registra os status HTTP e o tamanho do log validado. O workflow opera apenas no GitHub Actions, sem Environment, OIDC ou acesso administrativo à Azure.

```powershell
gh workflow run backend-rollback-diagnostics.yml --ref main
```

No [preflight que falhou](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49587773107), o runner tinha `Actions: read`. A [reprodução isolada](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49589098946) obteve metadados do job e encontrou saída `1` e zero bytes em `gh api` para o log com `gh` 2.106.0. Com o mesmo `GITHUB_TOKEN`, a API devolveu HTTP 302 e a URL assinada devolveu HTTP 200 com 45.804 bytes. Com a credencial local, a versão 2.94.0 retornou o log e a 2.106.0 reproduziu a recusa das sequências ANSI presentes nas marcações do runner. A recusa do `gh` acontece ao processar a resposta de texto redirecionada. [Comportamento documentado pelo GitHub CLI](https://github.com/cli/cli/security/advisories/GHSA-4946-22jg-pg7m)

O resolvedor faz a requisição autenticada à API e segue imediatamente um único redirecionamento HTTPS, sem transmitir o token ao destino. O log fica em memória, com limite de 2 MiB e validação de UTF-8 e dos marcadores originais. O diagnóstico diferencia autorização da API (`401`/`403`), limite de requisições, indisponibilidade, redirecionamento ausente ou rejeitado, tamanho excessivo e conteúdo inválido. Um `403` no destino indica rejeição da URL assinada nessa etapa. O GitHub documenta validade de um minuto para essa URL. O resumo contém apenas mensagens controladas pelo resolvedor, sem corpo de erro, URL assinada, credenciais ou trechos do log. [Endpoint de download de logs de job](https://docs.github.com/en/rest/actions/workflow-jobs#download-job-logs-for-a-workflow-run)

### Incidente do gateway autoral

No [run 49519670894](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49519670894), preflight, Terraform Plan, Apply, deploy e smoke da origem Azure passaram. O probe autoral falhou na borda. A API mostrou `success` no passo de smoke por causa de `continue-on-error`. O rollback confirmou a restauração do pacote ancestral e o check de saúde posterior passou. A App Setting `Notifications__AuthorialDestinationsEnabled` permaneceu `true`. Pages, GitHub Release e notificações não foram executados. O probe identificado por `Python-urllib/3.12` recebeu HTTP 403 com código Cloudflare 1010. A identificação `RodriOliveira-ReleaseVerifier/1.0` recebeu HTTP 200, `application/json` e `X-Web-Push-Authorial-Click: 1`. [Cloudflare Error 1010](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1010/)

Os smokes Full, Site Only e Editorial Only e as provas autorais de gateway, HTML e Service Worker usam o identificador explícito. Os dois clientes do Web Push autoral eram os que usavam o User-Agent padrão do `urllib`. O smoke da origem Azure já tinha um identificador próprio e passou a compartilhar a constante. Lychee, Lighthouse, DAST e a homologação de borda são clientes independentes dos probes de release e seguem seus próprios contratos.

### Recuperação operacional

1. Preserve os vínculos do deployment e da tentativa, os artefatos do ancestral e as evidências sanitizadas. Compare o run, SHA e checksum registrados no rollback com o manifesto e os bytes do ZIP baixado do run ancestral. Confirme a decisão de rollback autenticado e a ancestralidade até o novo SHA da `main`.
2. Com acesso administrativo já autorizado, confronte privadamente o histórico de implantação da Function e o pacote ativo com essa prova. Quando possível, calcule o hash do ZIP ativo com acesso somente leitura. Confirme saúde e rejeição anônima da origem, o estado efetivo das App Settings e o estado do Terraform. Use a verificação do [gateway autoral](specs/authorial-web-push.md#diagnóstico-do-gateway) para o estado esperado e confirme no GitHub que Pages, tag e release correspondem ao histórico real. Preserve somente resultados sanitizados.
3. Confirme o diagnóstico de rollback no GitHub Actions para o SHA corrigido. Com a prova completa, inicie uma **nova** Full desse SHA na `main`, com novo preflight, aprovações de escopo e do plano exato e Web Push em `dry-run`. Para este incidente, mantenha `WEB_PUSH_AUTHORIAL_DESTINATIONS_ENABLED` desligado. Revise o plano à luz das configurações que o rollback deixou aplicadas.
4. Se logs ou artefatos expiraram, a restauração falhou ou a Azure divergir do histórico, mantenha a release bloqueada. Registre privadamente o resultado da inspeção, abra um incidente ou PR de recuperação vinculado ao deployment específico e submeta o procedimento de reconciliação ao mantenedor. Exija prova da configuração, da identidade e da integridade do pacote ativo ou uma restauração administrativa separadamente autorizada a partir de artefato íntegro com ancestralidade comprovada. Registre a nova evidência durável com aprovação humana antes de alterar o resolvedor para reconhecê-la. Preserve os deployments falhos e as tags para auditoria.

Falha depois do backend pode ser retomada após confirmar o SHA atual, o deployment efetivo e a ausência de duplicação de tag, release e campanha. Tags e releases são idempotentes e o Web Push usa reconciliação por campanha e ETag. Para falha exclusiva do pós-release, `reconcile-web-push.yml` permite recuperação `dry-run` sem Apply, deploy, tag, GitHub Release ou IndexNow. `enqueue` conserva aprovação e deduplicação próprias. A verificação da publicação usa a tag exata declarada no workflow e valida sua correspondência com o SHA do Pages.

Bootstrap inicial, primeiro deploy sem rollback, Terraform destrutivo, migração/State e ativação do endpoint de teste não pertencem à release convencional. `terraform-diagnostics.yml`, `web-push-diagnostic-window.yml` e `web-push-manual-test.yml` cobrem as respectivas operações independentes. Para bootstrap/primeiro deploy, seguir o [runbook histórico de duas fases](../infra/terraform/README.md#primeiro-provisionamento-em-duas-fases-149) sob procedimento administrativo específico e aprovação humana; não criar um bypass na release normal. Alterações destrutivas exigem procedimento e revisão próprios. A janela administrativa possui workflow próprio e não substitui o procedimento de bootstrap.

## Web Push pós-release

Os três perfis chamam `web-push-post-release.yml` depois do Pages, tag e GitHub Release. `dry-run` valida SHA e publicação, produz resumo e artefato, sem OIDC, login Azure, escrita Cosmos ou envio. `enqueue` exige autorização versionada, kill switches explícitos, aprovação da tentativa atual e publicação mais recente para o SHA. Apenas as identidades OIDC segregadas do Environment `web-push-notifications-dev` coordenam campanhas e enviam IDs à fila; o Site Only não usa identidades de provisionamento ou deploy da Function. O subject federado observado para ambas as identidades em 30/11/2026 é o mesmo subject do Environment, sem vínculo ao nome do workflow. A identidade coordenadora está no escopo do container Cosmos e a de enqueue tem `Storage Queue Data Message Sender` na fila específica. Falha de reconciliação mantém o resultado final da release em falha, embora Pages já possa estar publicado.

### Lighthouse pós-merge incremental (#348)

O reconciliador despacha `lighthouse.yml` na main com `mode=incremental`, `base_sha` da última release publicada e `head_sha` exato. O workflow confere a base pelo histórico de releases e evidência do run/job Lighthouse da tentativa correspondente e compara a árvore da revisão efetiva. Sem base comprovada, full; head divergente bloqueia. O modo manual padrão e o cron continuam full. O relatório do plano informa base, head, URLs, modo e medições; os budgets e o check `Lighthouse quality` permanecem. Consulte [spec #348](specs/issue-348-lighthouse-incremental.md).

### Quality gates proporcionais (#349)

Os gates preservam nomes e execução no candidato. Em push editorial comprovado da main ou dispatch CI explícito com editorial_sha, build/test do backend e Terraform reutilizam evidência integral recente (restore locked e advisory audit do backend continuam atuais) e WCAG restringe somente Pa11y ao impacto provado. PR, validation_only padrão e release continuam com seus contratos; fallback full se qualquer insumo ou evidência divergir. O [contrato #349](specs/issue-349-proportional-editorial-gates.md) registra política, retenção, matriz e limites.

### Elegibilidade Editorial Only (#350)

A [política de elegibilidade](specs/issue-350-editorial-release-eligibility.md) usa o classificador comum Site Only, a publicação Pages e release correspondentes, a baseline Full e a reconstrução determinística de todos os merges editoriais acumulados. A classificação não equivale a autorização; Full continua manual e bloqueio não deve ser convertido em aprovação. Workflow e roteamento estão implementados nas #353/#354, com homologação pendente.

### Web Push proporcional (#351)

[Contrato SDD](specs/issue-351-web-push-orchestration.md): build imutável por execução, sem rebuild nos três consumidores; no-work somente depois da reconciliação Cosmos. Preservar dry-run, aprovação, flags, consentimento, identidades e recuperação sem redeploy. Nenhuma autorização implícita de envio.

### IndexNow incremental (#352)

[Contrato SDD](specs/issue-352-indexnow-incremental.md): Full permanece default, incremental exige base de publicação capturada antes do deploy, prova Pages/release/approval por SHA, diff acumulado, ownership HTTPS e retries limitados. Resultado de notificação é independente da evidência durável de publicação; falha não é suprimida. Integração Editorial Only nas #353/#354.

### Editorial Only (#353)

[Contrato SDD](specs/issue-353-editorial-only-workflow.md). Novo perfil exclusivamente manual/API, expected_sha obrigatório, bump patch, web_push_mode auto, operation release. Prova editorial e aprovação por tentativa; exige cache exato dos três PDFs, sem geração em miss, montagem integral, smoke por hashes antes de tag/release. IndexNow incremental sem fallback e Web Push conforme diff. Lock compartilhado com Full/Site Only.

Para cache indisponível, avaliar Site Only e solicitar aprovação própria. Falhas isoladas seguem os workflows específicos de IndexNow (#367) ou Web Push (#378). Para as demais falhas pós-release elegíveis, despachar Editorial Only com `operation=recover-post-release`, `recovery_run_id` do run que concluiu Pages, smoke, tag e release e `expected_sha` ainda igual à main publicada. Se uma recuperação tiver concluído apenas IndexNow, informe novamente o run que publicou e confira que o novo plano inclui somente Web Push. O mesmo princípio vale quando o Web Push concluiu primeiro. Aprove o novo escopo em `release-dev`. Se a revisão avançou ou se o resultado anterior é incerto, interrompa e investigue. [Contrato Editorial Only](specs/issue-353-editorial-only-workflow.md#recuperação)

### Roteamento automático (#354)

[Contrato SDD](specs/issue-354-editorial-routing.md). Reconcile editorial publication (workflow_dispatch, relay de PR fechado e cron horário) prova SHA e baseline, aguarda gates, sonda cache sem geração e solicita o perfil apropriado com expected_sha. Editorial puro + cache íntegro: Editorial Only; miss ou site elegível: Site Only; protegida: Full manual; ambígua: bloqueio. O run ID devolvido e os motivos ficam no resumo; release-dev continua obrigatório. Dispatch sem retry_sha não repete falhas. Uma execução concorrente `cancelled` na primeira tentativa, do mesmo SHA e workflow, cujo inventário completo de jobs da tentativa retorne zero, é ignorada como não despachada (#371), sem exigir retry_sha. Ausência apenas do job de despacho, inventário incompleto, erro de API ou rerun não comprovam essa condição. O run ID ignorado é registrado no resumo; outras tentativas incertas ou que exijam retry explícito preservam seu bloqueio. Para repetir falha comprovadamente pré-publicação, revisar Actions/Pages e informar retry_sha da main atual. Se o step de despacho foi comprovadamente ignorado em um job falho, retry_sha exato permite nova avaliação mesmo sem execução de release. Para solicitação aceita, o recibo nos logs do job deve identificar o perfil e o ID exatos da execução de release comprovadamente anterior ao Pages. Recibo ausente, ambíguo, expirado ou sem correspondência bloqueia mesmo com SHA explícito; falha anterior de outra execução não substitui essa prova. Tentativas anteriores sem prova completa, inclusive reruns ambíguos, exigem reconciliação operacional. Para falha isolada de IndexNow comprovada por `indexnow_only_failure`, o roteamento retorna `manual-recovery` nos três perfis e bloqueia novas publicações até a recuperação autorizada por `recover-indexnow.yml` (#367), mesmo se `retry_sha` for igual ao SHA publicado. Para as demais falhas pós-release Editorial Only elegíveis, com main igual à publicação, retry_sha seleciona recuperação #353; novo approval, sem redeploy. Nos demais casos de main avançada, perfil legado ou metadata incompleta, bloquear e seguir recuperação operacional autorizada descrita na spec, sem perder pendências de campanhas. Não iniciar Full automaticamente.

### Recuperação isolada IndexNow (#367)

Quando somente IndexNow e o gate agregado falharem, com publicação e Web Push comprovadamente completos, use a recuperação independente. O workflow exige a main protegida, SHA publicado, run original e confirmação explícita do escopo full; nova aprovação release-dev vinculada à revisão do workflow. O código corrigido roda na revisão atual da main, mas sitemap, feed e chave são lidos exclusivamente do SHA publicado. Para Editorial Only, inclui também URLs do sitemap anterior (remoções). Não executa Pages, Terraform, backend, tags/releases ou Web Push.

A prova exige publicação atual, tag/release correspondente, associação ao job Pages original e histórico completo até a tentativa mais recente. Os únicos jobs com estado `failure` devem ser IndexNow e o gate agregado. Preflight, aprovações, build de publicação, Pages, smoke, tag, release e validação da evidência durável de Web Push devem estar em `success`, assim como as etapas de infraestrutura/backend da Full ou o post-guard Editorial Only, quando aplicáveis. Para a Full, os três gates de migração de chaves, se presentes, devem estar todos bem-sucedidos ou todos ignorados.

- Dry-run Web Push: os três jobs de gate de privacidade/kill switches, build do orquestrador e reconciliação devem estar todos `skipped`, assim como enqueue e persistência de resultados.
- Web Push enqueue: os três jobs devem estar todos `success`; enqueue e persistência devem estar ambos `success` ou ambos `skipped` (no-work). Estados mistos não são aceitos.
- Full: o job de CI `Build and test notifications backend` deve estar `skipped`; o build/package/deploy de produção e as etapas obrigatórias do Full devem ter sucesso.

Tentativas parciais preservam a proveniência do primeiro job executado fora da etapa que falhou, mesmo quando o GitHub devolve novos IDs para registros herdados. Cada tentativa deve provar que o envio foi ignorado ou que o fornecedor recusou a submissão. Jobs ausentes ou inesperados, estado ambíguo e publicação superada bloqueiam. A prova da nova operação fica vinculada ao run, tentativa, SHA publicado, revisão do workflow e digest do plano. O reconciliador e a baseline Full reconhecem a recuperação comprovada. O histórico de falha permanece disponível e os próximos releases continuam sujeitos à classificação de caminhos. [Matriz operacional e de teste](specs/release-operational-resilience.md#matriz-operacional-e-de-teste)

#### Recuperar exclusivamente o IndexNow da release 1.19.0

Na primeira tentativa da Full, o checkout de IndexNow falhou na conexão com o GitHub. Na segunda, o checkout concluiu e a verificação de aprovação humana `release-dev` falhou. O step de submissão foi ignorado nas duas. Pages, backend, smoke, tag e GitHub Release concluíram na primeira tentativa. O deployment vigente foi correlacionado ao job Pages original e a tag 1.19.0 ao mesmo SHA. [Run original](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50374861039) · [Release 1.19.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.19.0)

Depois de integrar a correção e concluir os checks, confirme que a release 1.19.0 ainda é a publicação efetiva e que não houve outra submissão de recuperação. Aguarde o lock de produção ficar disponível e despache na `main` protegida.

```powershell
gh workflow run recover-indexnow.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f source_run_id=50374861039 -f published_sha=00cd77aabd66f9683ca6823f05ddcaa49e163a41 -f confirm_full_sitemap=true
```

No novo run, confira origem, tentativa 2, SHA, tag 1.19.0 e digest do plano de sitemap completo. Só então aprove `release-dev` e acompanhe o recibo do envio. Se Pages tiver sido sucedido, o plano divergir ou houver dúvida sobre aceite de um envio anterior, interrompa e investigue. O procedimento preserva o deployment, o backend, os metadados de release e a cadeia Web Push existentes.

### Recuperação isolada de Web Push (#378)

Se Pages, smoke, tag, GitHub Release, IndexNow e os gates do perfil concluíram e só Web Push e o agregador falharam, confirme o run original, SHA e tag da publicação efetiva. Após autorização para a operação, despache na main protegida. O workflow exibirá o plano e aguardará uma aprovação própria em `release-dev`.

```powershell
gh workflow run reconcile-web-push.yml --ref main -f mode=enqueue -f source_run_id=123456 -f published_sha=<SHA-publicado> -f published_tag=1.2.3
```

O run prova enqueue concluído e ausência de pendências, ou no-work validado. Dry-run valida a publicação para diagnóstico. Um enqueue sem vínculo explícito reconcilia operacionalmente campanhas. Para o roteador e a baseline Full, a prova v1 cobre a origem de tentativa única e a v2 cobre reruns parciais comprovados. O status histórico da release continua em falha. O SHA publicado pode anteceder a revisão protegida do workflow quando Pages e release ainda correspondem à publicação original. A próxima publicação continua sujeita ao diff, baseline, gates e aprovação.

Se a prova estiver ausente, o deployment tiver sido sucedido antes da recuperação, o lote ainda tiver pendências, ou os jobs indicarem falha mista, investigue a publicação efetiva e as pendências antes de autorizar outra operação. Para falha exclusiva de IndexNow use o fluxo #367. Falhas mistas seguem reconciliação operacional do perfil, com prova própria de cada componente. Preserve Pages, backend, tag e GitHub Release durante a recuperação Web Push. [Contrato SDD](specs/issue-378-web-push-recovery.md)

### Recuperar o Web Push da 1.20.0 (#483)

A [Full 1.20.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50509813490) concluiu Pages, smoke, tag, GitHub Release e IndexNow. O Web Push recebeu HTTP 200 com bytes divergentes na primeira tentativa. Na segunda, a leitura passou e a autorização bloqueou por exigir despacho novo. O log antigo não nomeava o artefato. A propagação do Pages e a resposta de cache são hipóteses para investigação.

Depois do merge da correção, confirme que a 1.20.0 continua sendo a publicação efetiva e que a fila de produção está disponível. Faça um novo despacho e confira a tag, o SHA, as duas tentativas de origem e a prova v2 no plano antes da aprovação em `release-dev`.

```powershell
gh workflow run reconcile-web-push.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f mode=enqueue -f source_run_id=50509813490 -f published_sha=c43cb7432734bc07326d5918ccf2617840e2ccc0 -f published_tag=1.20.0
```

| Diagnóstico | Ação |
| --- | --- |
| HTTP transitório ou bytes divergentes com headers válidos | Deixe as leituras automáticas terminarem. Cada artefato tem até quatro tentativas e 35 segundos no total, com pausas de 1, 2 e 4 segundos quando houver orçamento. |
| Divergência persistente, TLS, redirect, Content-Type ou CSP inválidos | Investigue o caminho indicado, o SHA do deployment e os headers da resposta canônica. A partir do checkout do SHA publicado, rode `python -B <checkout-atualizado>/.github/scripts/web-push-release.py verify-public-assets --expected-sha <SHA>` para repetir apenas as leituras. |
| GitHub Release criada com Web Push pendente ou gate de autorização exigindo despacho novo | Use a recuperação isolada com nova aprovação, se o histórico provar falha exclusiva e a publicação ainda for efetiva. |
| Pages servindo conteúdo sem smoke ou sem tag/release, publicação sucedida ou histórico ambíguo | Reconcilie o estado efetivo e os efeitos já ocorridos antes de autorizar outra operação. |

Reserve uma nova release para publicar outra revisão ou para um caso em que a reconciliação demonstre que a publicação esperada não pode ser concluída isoladamente. Se for preciso publicar uma revisão que inclua esta alteração de workflows, o perfil exigido é Full. A correção do workflow pode ser usada pela recuperação da 1.20.0 assim que estiver na `main` protegida.

### Validação integrada e recuperação (#355)

[Runbook e matriz de operação](specs/issue-355-integrated-validation.md): evidência Lighthouse por tentativa com marcador explícito, regressões offline, limites de CI, baseline histórica e plano de benchmark. Falha parcial exige determinar estado durável antes de recovery; rollback via PR de revert e nova publicação aprovada, jamais mover tags ou resetar main. Status proposto e homologação pendente; nenhuma execução operacional autorizada por esta documentação.

Antes de reverter os workflows de recuperação, confira se a publicação vigente ou a baseline Full usa um recibo v2. Preserve os leitores compatíveis quando forem necessários para que a prova já registrada continue utilizável. [Reversão dos workflows](specs/release-operational-resilience.md#reversão-dos-workflows)
