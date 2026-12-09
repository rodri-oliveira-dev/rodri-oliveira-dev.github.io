# #355 — Validação integrada, evidências e recuperação

## Escopo e estado

Roadmap [#345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345). Base imutável da main: `dbf8838b1bca8747e42ed5c1204694ec13639df7`. Base desta etapa: `c3ca9ecfc8df8923b96d5ec398eb637e75fa02c1` (39 commits à frente, zero atrás). Branch exclusiva `feature/editorial-deployment-optimization`. A implementação e a validação parcial não equivalem ao aceite integral. ADRs 0038 e 0039 permanecem Proposed. Nenhum deploy, envio, PR, merge, aprovação, alteração de ambiente, secret ou ruleset nesta etapa. A #356 reserva o PR e deve manter os bloqueios visíveis.

## Rastreabilidade e inventário

Cada linha vincula o último SHA da entrega e o registro de evidência, incluindo as limitações herdadas. Evidência anterior não é contabilizada como reexecução da #355.

| Issue | Revisão | Evidência | Contrato |
| --- | --- | --- | --- |
| #346 | [d219fbe](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/d219fbef7b558c696060223960dc26b83d4dc7c4) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/346#issuecomment-7533255092) | Baseline e ADR; comparação histórica e contratos. |
| #347 | [3e701c1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/3e701c14cc87bebf9411cb6b941355553707151d) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/347#issuecomment-7533632017) | RSS único; EN/ES, no-op, falha parcial e rebase. |
| #344 | [436f999](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/436f99941b8bbae0e9dfd97f65e8ba9ba342e824) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/344#issuecomment-7533949333) | Fingerprint, cache e PDFs nos três idiomas. |
| #348 | [56323b2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/56323b2f6cd871254c5cf885370219e7c273a9fc) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/348#issuecomment-7534314315) | Seleção Lighthouse; cobertura e fallback. |
| #349 | [650654f](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/650654ff48f63e7e5050865bc7aacebfd865fb8e) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/349#issuecomment-7534828397) | Checks proporcionais, validade de evidência e fallback. |
| #350 | [7fa0dc4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/7fa0dc4646c8f5cf8f0f9f7c48e64f42cdcc9a52) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/350#issuecomment-7535225346) | Classificação e replay determinístico. |
| #351 | [0436690](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/0436690655fde375eb76ec17034178b552e08ceb1) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/351#issuecomment-7535512699) | Build único, custódia e no-work. |
| #352 | [28623fd](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/28623fdb4e85ac2e595f03a8573b510675a196a2) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/352#issuecomment-7536198130) | IndexNow incremental e prova de publicação. |
| #353 | [00ef9af](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/00ef9afb8c68803e0cd6d5557bf78b3520a2e58d) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/353#issuecomment-7541246931) | Editorial Only, aprovação, smoke e recovery. |
| #354 | [c3ca9ec](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/c3ca9ecfc8df8923b96d5ec398eb637e75fa02c1) | [registro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/354#issuecomment-7547316941) | Roteamento, concorrência e receipt. |

Em `6168fe915009d002b616154d95d93ee90269a8de`, o compare remoto mostra 41 commits, 75 caminhos alterados em relação à main e zero commits atrás. O inventário cobre: workflows/Composite Action; scripts de importação, classificação, roteamento, segurança, cache, Lighthouse, WCAG, smoke e pós-release; testes Python/Node; quatro arquivos C# de reconciliação/persistência/testes; skills, ADRs e specs. Não há mudança de conteúdo público ou de IaC nessa árvore. Os workflows DEV e Hashnode antigos foram substituídos pelo RSS único, não coexistem com o novo agendamento. Revisar o diff final por `git diff --name-status dbf8838..HEAD` e o compare da etapa publicado na issue.

## Correção de integração

A baseline histórica do Lighthouse não pode ser apenas um job verde: um run no-op sem prova não demonstra cobertura. O commit [6168fe9](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/6168fe915009d002b616154d95d93ee90269a8de) vincula repo/path, SHA, run, tentativa e job ao step `Record trusted main audit coverage`. Somente full com três medições e resultados bem-sucedidos, ou incremental/none com base verificada e SHA exato, produzem a marca na main protegida. Runs anteriores sem marca provocam full; thresholds, check e aprovação permanecem.

## Matriz de validação

Legenda: L = execução local nesta etapa, M = componente real com fronteiras externas simuladas, H = evidência histórica da issue (não reexecutada), P = pendente em checkout/CI ou operação autorizada. A matriz não atribui sucesso integral às linhas com P.

| Critério | Positivo e negativo | Evidência atual | Limite / pendência |
| --- | --- | --- | --- |
| B01 RSS | EN/ES, atualização do histórico, fonte falha e replay sem duplicação | H #347; M roteamento EN/ES no teste integrado | P parser real dos dois feeds e fixture de replay integral |
| B02 PDF | Fingerprint igual/diferente, cache hit/miss/corrompido, três idiomas | H #344; L Poppler nos 3 PDFs sintéticos e ordem incorreta rejeitada; M hashes na montagem | P suite de cache exato completa, Chromium real e restore/save Actions |
| B03 Lighthouse | Full, incremental, none, base sem cobertura, SHA/run/attempt diferentes | L 5 testes de baseline com marcador obrigatório | P coleta real, asserts e seletores Node com árvore completa |
| B04 Gates | Nove gates, ausência/falha, drift, fallback integral | H #349; M autorização e routing; nenhum gate dispensado | P suites completas de evidência backend/Terraform/WCAG, .NET, auditoria e acessibilidade |
| B05 Escopo | Editorial/site/full/blocked, PT/EN/ES, diff misto e proveniência | H #350; M matriz de roteamento | P replay real de PRs e bytes dos geradores/SEO/PWA |
| B06 Web Push | Build único, manifesto íntegro/tamper, no-work e pendências | L 5 testes build; M teste de custódia, pendências e falha parcial | P .NET build/test e mock integral do backend; sem Azure real |
| B07 IndexNow | URL afetada, remoção, base/SHA/deployment, no-change, host inválido | L 14 testes de payload; M prova de publicação e HTTP simulado | P workflow e CDN reais; sem submit real |
| B08 Editorial Only | Aprovação, montagem completa, smoke/hash, tag/release, pós-release | L/M teste integrado (Git real em diretório temporário, assemble real, HTTP/REST mock) | P cache nativo, workflow inteiro e smoke do artefato real |
| B09 Roteamento | PT enqueue, EN/ES dry-run, cache miss Site Only, Full manual, corrida e receipt | L 25 testes de roteamento | P dispatch API/GitHub Actions real em operação autorizada |
| B10 Proteção | Run/attempt/SHA, approval ausente, origem, estado publicado | L 9 testes autorização; M negativa de aprovação impede efeitos | P actionlint, zizmor, checks e settings efetivos do GitHub |
| B11 Equivalência e rollback | Mesmos arquivos nos 3 perfis, falha de smoke, post-release e reversão | L 5 cenários integrados, revert restaura árvore e tag original permanece; M serviços externos | P regressão full/site real, revisão dos recursos PWA e rollback operacional |
| B12 Homologação/PR | Evidências completas, CodeRabbit, checks, benchmark, aprovação humana | P #356 e fases autorizadas posteriores | Não abrir PR ou marcar checklist como completo nesta etapa |

Os testes integrados são registrados no Site validation no commit [d006746](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/d00674601650ffe5e0c4adf1803866254fe3f72b). O fixture usa conteúdo sintético e Git local, testa o assemblador real, equivalência byte a byte dos três artefatos, verificação de smoke, autorização com REST simulado, prova IndexNow, manifesto Web Push e rollback. Não reproduz os geradores editoriais reais, o ambiente Actions, cache nativo, PWA no navegador ou runtime .NET; não é homologação de deploy.

### Execução local registrada em 09/12/2026

Checkout integral indisponível: `git ls-remote https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io.git HEAD` retornou 128, Could not resolve host github.com. Foi reconstruído um recorte dos módulos/testes pelos blobs da branch, conferindo seus hashes Git. Dependências fora do recorte em testes de roteamento foram substituídas por stubs/mocks nos limites já simulados pela suíte. Comando `python3 -B -m unittest discover -s .github/scripts -p 'test_*.py'` nesse recorte, antes de adicionar o validador PDF independente: **63 testes, 0,555 s, OK**. Não é a descoberta integral do repositório.

| Suíte | Resultado |
| --- | --- |
| test_editorial_routing.py | 25 OK |
| test_release_authorization.py | 9 OK |
| test_editorial_integration.py | 5 OK |
| test_lighthouse_baseline.py | 5 OK |
| test_indexnow_payload.py | 14 OK |
| test_web_push_build.py | 5 OK |
| Total | 63 OK |

Blobs verificados do novo teste integrado `218d096482f7d45d96bcf5c633d686a8c137d345`, baseline Lighthouse `af42c7dec8caeda59961fa4392ae31e3a8328484` e teste correspondente `3ae677275920e171ad2e16618cf810e93e621606`. `git diff --cached --check` no recorte: exit 0. Não substitui o diff integral. `dotnet --info`, `actionlint -version` e `zizmor --version`: executáveis ausentes (127).

## Baseline e benchmark

A baseline #346/#344 contém medições do runner ubuntu-26.04. As seguintes durações foram reconferidas via API de jobs/steps (timestamps de início/fim, segundos; não representam CPU puro, nem faturamento). Cada ID aponta para execução histórica, não uma execução da feature.

| Run | Componente | Duração (s) |
| --- | --- | ---: |
| [48133099431](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48133099431) | Wait editorial PR | 842 |
| [48133302390](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48133302390) | Lighthouse collect / job | 808 / 835 |
| [48136102004](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48136102004) | WCAG job | 370 |
| [48136102433](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48136102433) | Site validation job | 83 |
| [48109460022](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48109460022) | Full PDF step / build job | 32 / 43 |
| [48109460022](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48109460022) | Web Push enqueue / complete | 61 / 48 |
| [48151422886](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48151422886) | Site Only PDF step / build job | 23 / 34 |
| [48151422886](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48151422886) | Web Push enqueue / complete | 73 / 62 |

Microbenchmark separado: Poppler (pdftotext em modo normal e layout, pdfinfo) validou três PDFs sintéticos A4, um por idioma, em 0,131 / 0,104 / 0,106 s, mediana 0,106 s. A inversão de seções no PDF EN foi rejeitada. Medição local não é geração Chromium, fingerprint, cache ou duração do runner GitHub; nenhuma comparação percentual é válida.

**Sem benchmark equivalente pós-feature.** Não alegar ganhos de tempo, custo, quantidade de auditorias efetivas, PRs ou releases. O desenho reduz trabalho potencial, não mede ganho. Comparação a executar:

- Fixar mesma imagem/versões de runner, revisão de cada variante, conjunto de entrada e diff equivalente, modos e flags; registrar SHA/run/attempt e fixture hash. Separar cold miss, warm hit, cache inválido, no-op e falhas.
- Pelo menos 3 repetições por variante/cenário; comparar medianas e amplitude. RSS EN, ES, EN+ES, LinkedIn PT, lote misto e no-op, currículo alterado, diff protegido. Registrar quantidade de PRs/requisições de release criados e efetivamente aceitos.
- Registrar Lighthouse URLs × medições, WCAG páginas, backend restore/audit/build/test, Terraform, PDF fingerprint/restore/generate/save, assemble, smoke e pós-release. Separar tempo de job/step, tempo total de runner somado (paralelismo), tempo de fila/lock, aprovação humana e tempo total de ponta a ponta. Não converter segundos de job em CPU ou custo sem telemetria de billing.
- No PR, apenas CI e fixtures sem credenciais, sem publicação, sem enqueue real; cache protegido e roteamento/produção não podem ser homologados por PR. Depois de merge autorizado, usar novas evidências da main e autorização separada para qualquer deploy. Coletar timestamps por `gh api repos/OWNER/REPO/actions/runs/RUN_ID/jobs?per_page=100` (paginar se necessário) e dados da tentativa correspondente. Aprovação e fila não observáveis em detalhes ficam como N/D, nunca zero presumido.

## Matriz de operação

| Alteração/estado | Perfil | PDFs | Pós-publicação |
| --- | --- | --- | --- |
| Editorial provado, cache exato íntegro, gates | Editorial Only | Cache-only | IndexNow incremental; PT enqueue autorizado / EN-ES dry-run |
| Editorial, cache ausente/inválido antes da seleção | Site Only se elegível | Restore ou geração completa | Contrato Site Only |
| Site elegível, não puramente editorial | Site Only | Restore ou geração completa | Contrato Site Only |
| Backend/IaC/protegida ou nova baseline Full necessária | Full manual, aprovação própria | Restore ou geração completa | Contrato Full |
| Nenhuma mudança | No-op | Sem release | Sem submit/enqueue |
| Prova ambígua, gates falhos, divergência SHA | Blocked | Sem release | Sem efeitos |
| Release já solicitada/ativa | Aguardar | Sem duplicar | Sem efeitos novos |
| Publicação parcial/receipt incerto | Investigar estado durável | Não repetir automaticamente | Recovery somente com prova e autorização |

O perfil Editorial Only mantém artefato completo, nunca publica apenas o diff. Cache miss após aprovação não transfere autorização; bloqueia antes de Pages. O reconciliador não concede autorização nem executa Full. A janela não atômica entre consulta de fila e dispatch externo é mitigada pelo lock e revalidação de destino, não eliminada.

## Rollback e recuperação

1. Antes de mutação: falha de gate, cache ou aprovação bloqueia. Conferir SHA, run/attempt, logs e artifacts, corrigir via branch/PR, nova solicitação com aprovação própria. Nunca mudar rulesets para passar checks.
2. Pages não comprovado ou metadata parcial: consultar deployments, revisão pública, tag/release e histórico; não presumir ausência de publicação por falha do run. Interromper automação de recuperação até determinar estado. Não reatribuir tags, não apagar histórico, não reutilizar aprovação.
3. Pós-release falhou com publicação completa: seguir #353/`operation=recover-post-release` com `recovery_run_id`, SHA exato da main publicada e nova aprovação. Não repetir Pages/tag/release; reconciliar pendências Web Push antes de concluir no-work. IndexNow retry somente após prova da publicação. Se main avançou ou prova insuficiente, intervenção humana conforme runbook; não forçar SHA antigo.
4. Rollback funcional: PR de revert para restaurar conteúdo/implementação anterior; gerar/validar novamente PDFs, SEO, PWA e artefato integral; publicar com perfil elegível, novo SHA, tag e release, aprovação própria. Nunca reset/force-push na main ou mover tag existente. Se workflows/política/backend mudaram, usar Full manual aprovada. Preserve campanhas e consentimento; não apagar Cosmos/Queue.
5. Verificar após ação autorizada: hashes publicados dos recursos e PDFs, smoke dos três idiomas, manifest/sw e shell PWA, cache/CDN, sitemap e canonical, tag/release/deployment, gates, IndexNow e estado Web Push. Registrar evidências sem segredos.

Rollback exercitado por fixture real Git: `git revert` restaura a árvore anterior e mantém a tag original imutável; nenhuma publicação real. A recuperação operacional permanece pendente.

## Checklist de homologação e comandos reproduzíveis

Executar no checkout integral, na branch, sem tokens de produção para fixtures:

```sh
git diff --check dbf8838b1bca8747e42ed5c1204694ec13639df7...HEAD
python3 -B -m unittest discover -s .github/scripts -p 'test_*.py'
node --test .github/scripts/test-select-lighthouse-pages.mjs .github/scripts/test-pa11y-editorial.cjs
node .github/scripts/test-select-accessibility-impact.cjs
node .github/scripts/test-pwa.cjs
node .github/scripts/test-site-i18n.cjs
dotnet restore backend/notifications-functions/Notifications.Functions.slnx --locked-mode
dotnet test backend/notifications-functions/Notifications.Functions.slnx --no-restore --configuration Release
actionlint
zizmor .github/workflows
```

Seguir os comandos exatos dos workflows para dependências, browser, testes de acessibilidade/SEO, audit, geração PDF e validação PWA. Gerar e montar somente em ambiente isolado, sem credenciais; inspecionar allowlist e recursos públicos do artefato real. Executar as suítes legadas de Full/Site Only e verificação de autorização/workflow. Garantir que os cinco checks da main e nove checks editoriais continuam com nomes e semântica. Checar lock, limites de permissões, pinning, checkout de revisão, ausência de OIDC no build/probe/dry-run, aprovação antes de mutação e cache sem leitura/escrita por contexto não confiável. Nenhuma alteração de ruleset/environment por esta spec.

- [x] Inventário remoto e rastreabilidade das entregas.
- [x] Testes integrados offline nos recortes disponíveis, rollback de fixture, correção de prova Lighthouse e validação local de PDF sintético.
- [ ] Checkout integral e suites legadas Python/Node/.NET, lint e diff check integral.
- [ ] Replay real RSS/SEO/PWA, Chromium/PDF, cache nativo, Lighthouse/WCAG e comparação de artefatos reais.
- [ ] Benchmark comparável e ausência de regressão bloqueante demonstrada.
- [ ] #356: PR único, revisão e checks; sem merge automático.
- [ ] Após aprovação e merge separados: baseline Full aprovada, homologação de perfis e monitoramento de efeitos duráveis.

**DoD #355 ainda não atingido:** documentação e implementação da suíte entregues; evidência de CI integral e benchmark equivalente indisponíveis neste ambiente. Não encerrar issue, não presumir aceite das ADRs, não promover implantação.
