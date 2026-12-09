# #346 — Baseline e contrato da otimização editorial

## Status e escopo

SDD v1 — 08/12/2026 UTC. Roadmap [#345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345); primeira entrega [#346](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/346), sem dependências anteriores. Base imutável da main: `dbf8838b1bca8747e42ed5c1204694ec13639df7`. A branch `feature/editorial-deployment-optimization` não existia (GET retornou 404) e foi criada nesse SHA, sem sobrescrever referência. A presente especificação é proposta, não autorização operacional; ver [ADR 0038](../adr/0038-propor-publicacao-editorial-incremental.md). Não altera workflows, código de aplicação, sitemap, secrets, environments ou rulesets. A main e o site implantado são estados distintos.

Referências vigentes: [AGENTS](../../AGENTS.md), [automação](../../.github/AUTOMATION.md), [skill CI](../../.github/skills/portfolio-ci-automation/SKILL.md), [skill editorial](../../.github/skills/portfolio-content-sync/SKILL.md), [releases](../release-workflows.md), [classificação](../information-classification.md), [ADR 0025](../adr/0025-harmonizar-releases-e-autorizacao-operacional.md), [ADR 0026](../adr/0026-reconciliar-publicacao-editorial-com-site-only.md), [ADR 0034](../adr/0034-aprovar-plano-terraform-binario-antes-do-apply.md), [ADR 0036](../adr/0036-gerar-acervo-editorial-estatico-a-partir-dos-catalogos.md). Os status das decisões anteriores permanecem intactos.

## 1. Inventário observado no SHA base

| Produtor / consumidor | Gatilho atual | Processamento e gates atuais |
| --- | --- | --- |
| [import-newsletter-article](../../.github/workflows/import-newsletter-article.yml) | Manual | Importar metadados LinkedIn, renderizar/validar, publicar PR, chamar editorial-pr; só inserted/updated avança. |
| [sync-newsletter-articles](../../.github/workflows/sync-newsletter-articles.yml) | Manual | Reconciliação do catálogo/newsletter, renderização e PR se mudou; editorial-pr. |
| [sync-devto-articles](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/dbf8838b1bca8747e42ed5c1204694ec13639df7/.github/workflows/sync-devto-articles.yml) | Cron 10:15 UTC, manual, push main nos caminhos do importador | RSS DEV, catálogo, renderização/SEO/PWA, PR se mudou; editorial-pr. |
| [sync-hashnode-articles](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/dbf8838b1bca8747e42ed5c1204694ec13639df7/.github/workflows/sync-hashnode-articles.yml) | Cron 10:45 UTC, manual, push main nos caminhos do importador | RSS Hashnode, mesmo encadeamento separado. |
| [editorial-pr](../../.github/workflows/editorial-pr.yml) | workflow_call | quality → merge → reconcile. Token dedicado: checks nativos; GITHUB_TOKEN: dispatch explícito de oito workflows, incluindo Full validation_only e Terraform validate. Revalida SHA e origem antes de merge. |
| [editorial-publication](../../.github/workflows/editorial-publication.yml) | PR closed, manual, cron 7 * * * * | Prova merge editorial próprio, ancestralidade, diferença desde release, HEAD, baseline Full e elegibilidade acumulada; aguarda gates da main e solicita Site Only com expected_sha; nunca solicita Full automaticamente. |
| [deploy-pages](../../.github/workflows/deploy-pages.yml) | PR/push main = CI; manual validation_only = CI; manual release = Full | CI: backend test + build/PDF. Release: preflight, release-dev, plan/review/apply workload, diagnostics, pacote/rollback/backend, build/PDF, Pages, smoke, tag/release, IndexNow, Web Push, resultado. |
| [deploy-site](../../.github/workflows/deploy-site.yml) | Manual (também solicitado pelo reconciliador) | Preflight, release-dev, build/PDF, Pages, smoke, tag/release, IndexNow, Web Push, resultado; sem Terraform/backend. |
| [site-validation](../../.github/workflows/site-validation.yml) | PR, push main, manual | Product tests/coverage, Site validation, SonarQube Cloud. |
| [accessibility](../../.github/workflows/accessibility.yml) | PR, push main, manual | WCAG 2 AA accessibility; seletor de impacto. |
| [seo-validation](../../.github/workflows/seo-validation.yml) | PR, push main, manual | SEO metadata consistency. |
| [lighthouse](../../.github/workflows/lighthouse.yml) | PR, cron diário 00:00 UTC, manual | Lighthouse quality; PR incremental por dependências (2 runs/URL); manual/cron full (3); sem impacto comprovado publica sucesso explícito. Não há gatilho push main atualmente. |
| [actions-security](../../.github/workflows/actions-security.yml) | PR, push main, manual | zizmor security audit; preservar actionlint e pinning. |
| [adr-guard](../../.github/workflows/adr-guard.yml) | PR, push main, manual | Check somente leitura da estrutura/relacionamentos ADR. |
| [terraform-validation](../../.github/workflows/terraform-validation.yml) | PR, push main, manual | fmt/validate; operações protegidas separadas; despacho não confiável rejeitado. |
| [pwa](../../.github/workflows/pwa.yml) | PR/push main com filtros, manual | Offline cross-browser; validação de integridade do shell e experiência. |
| [indexnow](../../.github/workflows/indexnow.yml) | workflow_call após release | Verifica revisão e modo, prepara sitemap inteiro + feed, verifica ownership, submete URLs canônicas. |
| [web-push-post-release](../../.github/workflows/web-push-post-release.yml) | workflow_call após release | Prova publicação durável; enqueue exige gate de privacidade, OIDC segregado, prepare/claim, enqueue e persistência; dry-run somente leitura. |
| [reconcile-web-push](../../.github/workflows/reconcile-web-push.yml) | Manual | Recuperação pós-release sem redeploy; aprovação adicional em enqueue. |

### Contratos e consumidores de artefatos

- Catálogos: [LinkedIn](../../assets/data/newsletter-articles.json), [DEV](../../assets/data/devto-articles.json), [Hashnode](../../assets/data/hashnode-articles.json). Histórico cumulativo por URL; idioma comprovado PT-BR/EN/ES, und permanece para curadoria; não confundir plataforma com idioma. [Renderização](../../.github/scripts/render-editorial-library.py), [SEO](../../.github/scripts/sync-seo.py), feed newsletter e homepages/bibliotecas dos idiomas afetados. Mesmo URL deduplicada, republicações distintas preservadas. Rebase recompõe a partir da main atual sem perder mudanças de outras fontes.
- PWA: [política de shell](../../.github/pwa-shell-policy.json), [revisão](../../.github/scripts/pwa_revision.py), [worker](../../sw.js), [manifest](../../site.webmanifest). Depois de renderizar e SEO, gerar e conferir hashes; não tratar mudança executável como editorial. [Montagem](../../.github/scripts/assemble-site.py) verifica integridade antes/depois, allowlist pública e rejeita symlinks. Specs/ADRs não são publicados pelo Pages. Cache de PDFs não é cache de HTML ou SW.
- Release: [classificador](../../.github/scripts/site-only-release.py), [autorização](../../.github/scripts/release-authorization.py), [release](../../.github/scripts/site-release.py), [rollback backend](../../.github/scripts/backend-rollback.py), [Web Push](../../.github/scripts/web-push-release.py), [gates](../../.github/scripts/editorial-gates.py), [espera dos checks](../../.github/scripts/wait-newsletter-checks.py). Última Full bem-sucedida não pode mascarar Full posterior falha. Comparar diff acumulado e não apenas último PR.
- PDFs: [gerador](../../.github/scripts/generate-resume-pdf.mjs); Full CI, Full release e Site Only geram os três currículos; Pages e smoke exigem os três. PDF é derivado, não fonte versionada. Lighthouse: [seletor](../../.github/scripts/select-lighthouse-pages.cjs) e [configuração](../../lighthouserc.cjs); compara dependências base/head, configuração alterada força full; revisão sem contexto também full. Acessibilidade: [seletor](../../.github/scripts/select-accessibility-impact.cjs).

### Proteções verificadas por leitura GitHub

Main protegida; ruleset ativo [main](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/rules/23564679) exige PR, resolução das conversas, checks estritos atualizados, impede deleção e non-fast-forward; merge/squash permitidos. Checks obrigatórios: Site validation, WCAG 2 AA accessibility, Lighthouse quality, zizmor security audit, SEO metadata consistency. Ruleset ativo [Release tags](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/rules/23564188) cobre tags, restringe atualização/deleção/non-fast-forward. Sem bypass listado em ambos. O endpoint de branch protection retornou 403 para a integração; não inferir regras adicionais, nem validar configuração atual de environments/approvals pela documentação histórica.

O contrato editorial é mais amplo que o ruleset: wait-newsletter-checks.py exige os cinco acima mais ADR Guard, Terraform fmt and validate, Build and test notifications backend e Generate PDF and build static site (nove checks, oito workflows). Não confundir contagem de workflows com checks. Manter nomes e resultado efetivo; redução de trabalho não equivale a remover check.

## 2. Contrato-alvo (proposto, não implementado)

Classificar mudanças entre o SHA efetivamente publicado e o candidato, mais a comparação acumulada desde Full válida; obter ambos por evidência verificável. PR usa merge base e head exatos; antes da release, revalidar HEAD main e publicação. Considerar adições, exclusões, renomes (ambos os lados), paths indiretos e arquivos gerados. Precedência: inválido/desconhecido → bloquear; mudança protegida → Full manual; demais classes → menor escopo comprovado. Uma revisão idêntica/sem mudança publicável termina com no-op explícito, sem nova release editorial.

| Mudança comprovada | Perfil mínimo candidato | Gates e efeitos exigidos |
| --- | --- | --- |
| Catálogo de fonte reconhecida, HTML editorial gerado, feed, sitemap/JSON-LD e apenas revisão SW verificável | Editorial Only | Validar catálogo/idioma/deduplicação, geração determinística, SEO, shell, checks obrigatórios, WCAG/Lighthouse por impacto conservador, montagem e PDFs válidos, release-dev, Pages/smoke/tag/release e pós-release condicionado. |
| Alteração estática elegível além de editorial (currículo, UI, CSS, imagens, conteúdo institucional) | Site Only | Classificador acumulado, gates proporcionais sem remover checks, PDFs por fingerprint, build/smoke e release completa do site. Não acessa identidades de Terraform/backend. |
| Backend, infra, autorização, contratos de push, lógica do SW, workflow de release/qualidade ou política operacional | Full manual | CI, preflight, aprovação, planos exatos e respectivas aprovações, Apply condicionado, rollback/pacote/backend/smoke, build/Pages e pós-release. Não despachar automaticamente. |
| Diff misto editorial + estático | Site Only se todos elegíveis | União de impactos, sem ignorar arquivos. |
| Diff misto com caminho protegido | Full manual se todo escopo conhecido | Precedência protegida; sem fallback automático. |
| SHA/base ausente, comparação incompleta, caminho desconhecido, evidência inválida ou Full posterior falha | Bloqueado | Não promover para Full para esconder incerteza; explicar motivo, revisar e revalidar. |

Editorial Only não significa publicar um único HTML ou ignorar o shell: o artifact Pages permanece completo e coerente, incluindo PDFs comprovados. Em seletor de testes, dúvida de impacto significa ampliar para suíte/scan completo; se nem o teste completo pode ser executado, falhar. Em elegibilidade/autorização, dúvida bloqueia publicação.

### Evidência, identidade e fronteiras

Contrato lógico de evidência versionado a detalhar nas issues seguintes (não é schema executável nesta etapa): repository, workflow/producer, run_id, run_attempt, event, head_sha, base_sha, published_sha, full_baseline_sha/run, profile, policy_version/digest, diff e categorias, URLs afetadas e razão de seleção/fallback, nome do check, conclusão e escopo efetivamente executado, timestamps, artifact_id/digest, versão de ferramentas, estado de autorização. Não aceitar valores vindos exclusivamente de input do PR, cache, label, branch prefix ou summary. Verificar API GitHub, SHA, origem, conclusão, tentativa e checks da aplicação confiável; dados do feed e PR são não confiáveis, sanitizar e validar. Evidências de PR não substituem as da revisão efetivamente publicada. Ausência/expiração/falha/cancelamento/stale/skip inesperado bloqueiam promoção; no-op precisa de prova e nome de check estável. Não reutilizar aprovação de outra tentativa.

- PR/CI sem credenciais de publicação, actions pinadas, checkout sem persistir credenciais quando aplicável; escrita isolada do código não confiável. Preservar checks obrigatórios e validação explícita com os dois tipos de token. Não alterar ruleset ou thresholds sem autorização.
- Build sem OIDC Azure. Permissões de Pages e release somente nos jobs correspondentes, main e revisão aprovada; approval release-dev por execução. Full mantém as aprovações de planos binários e identidades separadas da ADR 0034; Site/Editorial não adquirem identidades de deploy backend/infra. Web Push mantém sua autorização e gates próprios.
- PDF (#344): fingerprint determinístico por idioma, cobrindo HTML/CSS, fontes/recursos transitivos, gerador, versões/configuração de browser/runtime e opções de impressão. Cache/artifact é aceleração não autoridade: validar manifesto, digest, conteúdo, origem, três PDFs, tamanho e integridade; chave ausente ou inválida regenera; não publicar parcial. Retenção de derivado proposta 7 dias, a confirmar na #344 (não alterar retenção existente nesta etapa).
- Lighthouse (#348): preservar thresholds, múltiplas medições e full periódico/manual; pós-merge usar impacto comprovado e evidência do SHA, não reutilizar resultado de outro commit. Asset compartilhado expande consumidores; remoção, renome, referência dinâmica ou grafo incompleto força full se incerto.
- Web Push (#351): somente novo artigo LinkedIn PT-BR efetivamente publicado é elegível para campanha real, sem confundir edições/EN/ES/und com novos itens. Dry-run sem Azure e sem escrita; não transformar falha de autorização de enqueue em dry-run silencioso. Deduplicação/idempotência, consentimento, kill switches, confirmação Pages + tag/release e limites preservados. Se etapa puder ser omitida, resultado explícito e prova de ausência de trabalho, inclusive reconciliação pendente.
- IndexNow (#352): comparar com publicação confirmada, enviar apenas URLs canônicas alteradas e feed se afetado; remoções tratadas explicitamente; shared changes expandem impacto. Sem diff comprovado, não submeter; incerteza bloqueia o incremental ou usa fallback completo autorizado e verificável, nunca enviar URL externa. Não submeter antes de publicação.

### Concorrência, rollback e retenção

Preservar grupo production-release por repositório, cancel-in-progress false para releases e diagnostics, sem prometer FIFO. Import RSS lê ambas fontes a cada execução, em uma base; falha de uma preserva catálogo anterior, distingue falha de feed vazio, sem apagar histórico. Refinamento da #347: falha parcial permite publicar somente a fonte saudável com status degradado explícito; ambas falham = erro, sem PR. Serializar atualização de catálogos compartilhados, verificar main antes do push e recompor se base avançou; sem force push ou overwrite. Reconciliação horária recupera merges tardios/eventos perdidos; releases em andamento ou pendentes impedem solicitação concorrente. Revalidar SHA e aprovação imediatamente antes de efeitos irreversíveis.

Antes de Pages: abortar, corrigir e solicitar nova execução aprovada. Depois de Pages: distinguir publicação efetiva de release integral; verificar SHA, deployment, tag e release; recuperar pós-release isoladamente, sem duplicar publicação/campanha. Rollback de site por revert revisado e nova release autorizada, não por manipulação de tags. Full conserva rollback de pacote backend de 90 dias, sem reverter Terraform/dados automaticamente. Não reabrir envio de notificações por mero rollback. Cache PWA segue revisão de conteúdo e preserva dados offline; validar atualização e recuperação. Nunca purgar cache em produção nesta etapa.

Retenção observada: workspaces de importação, Lighthouse e artifacts Web Push de 1 dia; pacote backend de 90 dias. Logs operacionais e exceções administrativas conforme ADR 0025, sem mudança. Evidência resumida pública por SHA permanece versionada/na issue; não publicar payloads privados, logs brutos, State, plans, credenciais ou dados de inscritos. Retenção de novas evidências: proposta de 7 dias para artifacts sanitizados, sumarização durável; confirmar custo e configuração na #355. Evidência expirada não vira sucesso.

## 3. Baseline empírica (somente leitura)

Coleta de runs existentes em 08/12/2026 UTC via GitHub REST /actions/runs e /actions/runs/{id}/jobs; segundos = completed_at - started_at para jobs executados. Skipped não tem duração útil (inclusive timestamps invertidos); não somar jobs paralelos nem confundir execução com espera de runner/aprovação. A tabela usa o último attempt disponível; todos attempt 1 exceto falha Site Only (2). SHA é head_sha do run, não necessariamente SHA do artifact. Modos enqueue/dry-run inferidos pelos jobs reais executados/omitidos; inputs não foram consultados diretamente. Links identificam a fonte.

| Run / fonte | SHA | Perfil e resultado | Duração por job, segundos |
| --- | --- | --- | --- |
| [48109460022](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48109460022) | 3f2feff35fc2e478f6dff8fb4ec5cfa3e97332e0 | Full manual, sucesso, enqueue observado | preflight 15; aprovação 3; plan 82; review 3; apply 93; pacote 61; diagnostics validate 10, plan 77, review 3, apply 68; backend 69; build 43 (PDF 32); Pages 23; smoke 11; tag 10; release 12; IndexNow 8; push evidence 8, gate 7, prepare 56, enqueue 61, persist 48; resultado 5. Backend CI skipped. |
| [47951689136](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/47951689136) | 86d284e0578f9c1e5a8071dcfd04f1124cdafa6a | Full manual, sucesso, dry-run observado | preflight 13; aprovação 4; plan 92; review 3; apply 88; pacote 53; diagnostics validate 10, plan 50, review 3, apply 64; backend 89; build 58 (PDF 46); Pages 19; smoke 10; tag 18; release 12; IndexNow 5; push evidence 10; resultado 3. Backend CI e quatro jobs push real skipped. |
| [48151422886](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48151422886) | 597327c8d920ae046cb438372ff0094bb4b1a007 | Site Only manual, sucesso, enqueue observado | preflight 20; aprovação 5; build 34 (PDF 23); Pages 21; smoke 11; tag 11; release 12; IndexNow 5; push evidence 8, gate 8, prepare 59, enqueue 73, persist 62; resultado 7. |
| [48140335197](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48140335197) | 597327c8d920ae046cb438372ff0094bb4b1a007 | Site Only manual, falha attempt 2 | preflight 16; aprovação 4; build 71 (PDF 60); Pages 23 (falha); resultado 5 (falha); demais skipped. Não incluir no benchmark de releases bem-sucedidas. |
| [48133099431](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48133099431) | fbe0d5a52701e8cd72192270acb3527e6b9d08ae | LinkedIn manual, sucesso | import 15; render 11; PR 25; quality 842; merge 10; reconcile 4. |
| [48038520362](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48038520362) | 86d284e0578f9c1e5a8071dcfd04f1124cdafa6a | DEV cron, sucesso, sem PR | fetch/render 14; publish e finalize skipped. |
| [48043226435](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48043226435) | 86d284e0578f9c1e5a8071dcfd04f1124cdafa6a | Hashnode cron, sucesso, sem PR | fetch/render 14; publish e finalize skipped. |
| [48173700778](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48173700778) | dbf8838b1bca8747e42ed5c1204694ec13639df7 | Reconciliador cron, sucesso | request 9. Sucesso do job não prova despacho. |
| [48133302390](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48133302390) | 44ba3cbeeff14157d785b89035af633d25bb3588 | Lighthouse PR editorial, sucesso | quality 835; collect 808 (2 runs por URL). |
| [48136102433](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48136102433) | 597327c8d920ae046cb438372ff0094bb4b1a007 | Site validation push main, sucesso | product tests 21; site validation 83; Sonar gate 89; demais skipped. |
| [48136102004](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48136102004) | 597327c8d920ae046cb438372ff0094bb4b1a007 | Accessibility push main, sucesso | WCAG 370. |
| [48136102681](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48136102681) | 597327c8d920ae046cb438372ff0094bb4b1a007 | Full workflow CI push main, sucesso, sem release | backend CI 39; build 42 (PDF 29); demais skipped. |

Logs de jobs de build Full 147648283186, Site Only 147779974550, Lighthouse 147714986096 e RSS 147381424082/147397642384 acessíveis pelo conector; não arquivar logs brutos. Dados de tempo obtidos por REST jobs, pois wrapper resumido não expôs timestamps. O modo Editorial Only ainda não existe, portanto não tem run histórico. Amostra pequena, revisões e modos diferentes: não inferir economia percentual, custo monetário, latência total ou comparabilidade causal. Gate editorial é espera de múltiplos checks, não somar com Lighthouse. Hipótese prioritária: reduzir escopo Lighthouse/gates antes de estimar benefício de PDF.

Benchmark #355: repetir pelo menos três vezes por cenário no mesmo tipo de runner, versões, conjunto de dados, SHA/fixture equivalente e modo; incluir cache frio/quente, mudanças reais/no-op e falhas separadas; simular efeitos externos sem deploy. Registrar número de URLs, medições/URL, jobs/steps, segundos por job e caminho crítico, fila/aprovação separadas, mediana/faixa e resultados dos gates. Comparar full/site/editorial apenas com carga equivalente, separar tempo humano e operações externas; se não houver amostra equivalente, declarar ausência. Não reportar custo sem dados de billing nem ganho sem medir.

## 4. Cenários de aceite e plano de teste

| ID | Dado / quando | Então / evidência esperada | Dono |
| --- | --- | --- | --- |
| B01 | DEV e Hashnode válidos, um ou ambos com novos itens | Um import/PR com união determinística, preservação de idiomas e históricos | #347 |
| B02 | RSS indisponível, malformado, vazio ou duplicado; main avançou | Preservar catálogo da fonte indisponível, publicar somente a saudável em modo degradado; falha dupla bloqueia; no-op sem PR, sem overwrite | #347 |
| B03 | Fingerprint idêntico/alterado, cache frio/corrompido/expirado | Reutilizar somente PDF verificado ou regenerar por idioma; três PDFs válidos | #344 |
| B04 | HTML isolado, CSS compartilhado, renome, exclusão, grafo incompleto, SHA inválido | Seleção determinística ou full; relatório e thresholds intactos; falha real bloqueia | #348 |
| B05 | Mudança editorial ou sem impacto em backend/infra | Checks estáveis, skip lógico justificado, nenhuma execução privilegiada; check ausente/falha não aprova | #349 |
| B06 | Editorial pura, Site estático, mistura protegida, SW gerado vs lógica, baseline inválida | Matriz da seção 2, diff acumulado, razões, testes negativos; nunca classificar desconhecido como seguro | #350 |
| B07 | Novo LinkedIn PT-BR, update, EN/ES, und, pendência ou retry | Enqueue somente elegível e aprovado, idempotência; dry-run sem escrita/OIDC, falha de gate bloqueia | #351 |
| B08 | URL adicionada/alterada/removida, recurso compartilhado, no-op, origem inválida | Payload canônico de publicação confirmada, prova de seleção, sem submissão prematura | #352 |
| B09 | Editorial Only elegível, aprovação ausente/stale, SHA divergente, artifact inválido | Release simulada completa e coerente ou bloqueio antes de mutação; validar resultado de todos os jobs | #353 |
| B10 | PR pendente, merge tardio, corrida HEAD, release em andamento/falha, no-op, Full necessário | Roteamento idempotente, revalidação, fila compartilhada; Full somente manual | #354 |
| B11 | Full, Site Only e Editorial Only com fixtures equivalentes, falhas antes/depois Pages | Regressão end-to-end, matriz/benchmark, rollback e recuperação, nenhuma produção acionada | #355 |
| B12 | Branch contém entregas e dependências comprovadas | PR único para main, CodeRabbitAI e checks, sem auto-merge; aprovação do proprietário antes de homologar | #356 |

Testes existentes a preservar/reexecutar conforme impacto: Python unittest em .github/scripts (test_sync_devto_articles, test_sync_hashnode_articles, test_import_newsletter, test_editorial_catalog, test_editorial_library, test_editorial_publication, test_wait_newsletter_checks, test_resume_pdf_order, test_pwa_revision, test_assemble_site, test_sync_seo, test_release_policy, test_site_release, test_release_authorization, test_release_workflow_authorization, test_site_only_smoke, test_indexnow_mode, test_web_push_release, test_web_push_privacy_contract); Node test-select-lighthouse-pages.mjs, test-select-accessibility-impact.cjs, test-site-i18n.cjs, test-pwa.cjs e cross-browser PWA. Fixtures/test doubles para API GitHub, RSS, Pages, Azure e IndexNow; não usar inscritos reais. Usar testes de contrato YAML, actionlint/zizmor quando YAML mudar. Comandos reproduzíveis no checkout Linux:

```bash
git diff --check main...HEAD
python3 -m unittest discover -s .github/scripts -p 'test_*.py'
node --test .github/scripts/test-select-lighthouse-pages.mjs
node .github/scripts/test-select-accessibility-impact.cjs
node .github/scripts/test-site-i18n.cjs
node .github/scripts/test-pwa.cjs
# Somente se houver YAML alterado, conforme configuração/versões do CI:
actionlint
zizmor .github/workflows
```

Nesta etapa apenas documentação; suíte funcional não altera comportamento e não é declarada executada. A validação obrigatória documental e eventuais limitações do ambiente são registradas na #346. Não despachar workflows de import, release ou reconciliação para validar esta entrega.

## 5. Migração, riscos e controles de mudança

Ordem estrita: #346 → #347 → #344 → #348 → #349 → #350 → #351 → #352 → #353 → #354 → #355 → #356. Cada issue registra commits/arquivos, evidências, comandos/resultados, bloqueios e dependências; se pré-requisito não comprovado, interromper. Não abrir PR intermediário. Manter issues abertas até merge. A inclusão de novos workflows/políticas na branch pode exigir Full manual aprovada após merge para restabelecer baseline; não dispensar essa necessidade usando o perfil editorial. Primeiro ativar após aprovação humana da proposta e validação integrada; evitar dois agendamentos ativos no cutover RSS. Nenhum switch de produção nesta etapa.

| Risco | Controle / verificação |
| --- | --- |
| Check obrigatório pendente ou falso verde | Nome estável, gate sempre presente, no-op comprovado, contrato por SHA e teste negativo. |
| Cache obsoleto ou envenenado | Fingerprint completo e verificação de digest/manifesto/proveniência; regenerar. |
| PWA stale ou shell parcial | Revisão determinística, artifact completo, testes offline e update. |
| Perda de artigos por concorrência | Base única, comparação HEAD, rebase, preservação de catálogos e reconciliação. |
| Release duplicada/campanha indevida | Evidência de publicação, idempotência, fila, autorização e recuperação isolada. |
| Ampliação de privilégios ou impacto não mapeado | Fronteiras, precedência protegida, fail-closed e Full manual quando comprovadamente necessário. |
| Benchmark enviesado | Cenários equivalentes, cache frio/quente, medir e separar fila/tempo humano; sem prometer ganhos. |

Alternativas: manter Site Only sem especialização reduz complexidade mas mantém trabalho repetido; novo pipeline duplicando todos os controles aumenta divergência; reutilizar etapas/contratos e classificador comum com perfil editorial oferece redução potencial sem eliminar controles. A decisão é proposta e não implica aprovação dos detalhes de implementação. Para rollback da iniciativa, reverter PR agregado sob revisão, restaurar gatilhos anteriores e validar gates; nunca reescrever main/tags nem acionar produção automaticamente.
