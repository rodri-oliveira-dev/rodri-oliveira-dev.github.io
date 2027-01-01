# Automação e GitHub Actions

Este diretório concentra a automação de CI, qualidade, segurança e manutenção do portfólio.

A estratégia é manter o site estático simples, mas protegido por verificações automatizadas que cubram integridade do conteúdo, acessibilidade, segurança dos workflows, qualidade percebida, saúde de links externos e manutenção das próprias GitHub Actions.

## Instruções para agentes e skills

Agentes que modificam este repositório devem seguir o `AGENTS.md` da raiz, incluindo a regra obrigatória de atualizar `sitemap.xml` (datas `lastmod` das URLs afetadas) em toda mudança efetiva do site. As instruções especializadas ficam em `.agents/skills/`, cobrindo SEO, idiomas, serviços, estudos de caso, acessibilidade, importação de conteúdo, WebMCP, currículo e workflows. Mudanças somente em documentação interna não alteram artificialmente o sitemap.

A [política de classificação](../docs/information-classification.md) rege conteúdo público, evidências e relatórios. O gate `GitHub Actions security` executa `.github/scripts/check-information-disclosure.py` no checkout do PR, sem autenticação Azure, e emite apenas caminho, linha e regra. O [relatório da auditoria inicial](../docs/information-disclosure-audit.md) registra os limites da cobertura e exposições residuais.

O gate cobre as skills próprias em `.agents/skills/` e seus recursos. As exceções desse diretório são limitadas aos diretórios de terceiros listados no script e revisados na importação. [Procedência das skills](../docs/agent-skills.md#origens-fixadas).

## WebMCP experimental (pt-BR, en e es-419)

A integração com agentes de navegador é feita por módulos JavaScript locais, somente leitura, sem backend. O registro das ferramentas depende de `document.modelContext` e de contexto seguro; navegadores sem suporte continuam usando o site normalmente.

- [Guia WebMCP em português](../docs/webmcp.pt-BR.md)
- [WebMCP guide in English](../docs/webmcp.en.md)
- [Guía de WebMCP en español](../docs/webmcp.es-419.md)
- Teste versionado: `node --test .github/scripts/test-webmcp.mjs` (executado automaticamente no gate `Site validation`).
- Teste de serviços: `node --test .github/scripts/test-webmcp-services.mjs` cobre os quatro contratos de serviços, paridade editorial PT-BR/EN/ES-419, rotas, simulação do registro e bfcache no mesmo gate.
- Origin Trial: `.github/webmcp-origin-trial.json` é a fonte pública do token de primeira parte. Os geradores emitem a meta antes dos scripts. `SEO validation` verifica a cobertura, a consistência e a expiração. Consulte o [roteiro de renovação e homologação](../docs/specs/webmcp-origin-trial.md).

Nas páginas de serviços, o WebMCP adiciona cinco ferramentas às oito ferramentas gerais, totalizando treze. Uma das cinco, `generateContactDraft`, prepara um rascunho local para revisão e envio manual. As três versões (português, inglês e espanhol latino-americano) registram as ferramentas em navegadores compatíveis. Os guias descrevem o teste em navegador e a cobertura dos mocks.

## Agent Readiness estático

Os contratos públicos em `.well-known` são gerados a partir de `.github/agent-readiness.json` e das cinco skills públicas por `.github/scripts/sync-agent-readiness.py`. O gate `Site validation` valida frontmatter, digests, referências, ARD v0.91, Poppy v1.0, Content Signals e drift determinístico. O assembly inclui `.well-known` na allowlist do Pages sem publicar `.agents/skills`. Consulte [a documentação de Agent Readiness](../docs/agent-readiness.md) e a [ADR 0021](../docs/adr/0021-publicar-contratos-estaticos-agent-readiness.md).

## Página de serviços em português, inglês e espanhol

As páginas `/servicos/`, `/en/services/` e `/es/servicios/` utilizam o mesmo CSS `assets/css/servicos.css` e apresentam quatro frentes de atuação, a abordagem de trabalho, três experiências independentes anteriores e quatro estudos de caso públicos por idioma. As experiências históricas não representam contratos vigentes, endossos das empresas ou resultados atribuídos aos estudos de caso open source.

O conteúdo segue o modelo estático do site, sem formulário ou backend. Cada página possui canonical própria, `hreflang` recíproco (`pt-BR`, `en`, `es`, `x-default`), metadados sociais e JSON-LD `WebPage`/`Service`/`BreadcrumbList` vinculados aos identificadores estáveis de `Person` e `WebSite`. O gerador `.github/scripts/sync-seo.py` deriva as quatro categorias de serviço diretamente dos títulos visíveis e atualiza o sitemap com as três rotas, sem inventar preços, avaliações ou ofertas.

### Quality gates específicos

- `node .github/scripts/test-services.cjs`: verifica conteúdo, hierarquia e landmarks, links de idioma, projetos independentes, estudos de caso, URLs locais, canonical/hreflang, JSON-LD, sitemap e cobertura dos workflows.
- `Site validation`: executa o teste dedicado, `html-validate`, Lychee e CSpell nas três páginas.
- `Accessibility`: executa Pa11y (WCAG 2 AA) e verifica layout responsivo em 320, 360, 390, 768, 1024 e 1440 px, além de menu mobile por teclado, âncoras e navegação para outras rotas.
- `Lighthouse CI`: mede também as três páginas de serviços, com os mesmos budgets das demais páginas: desempenho ≥ 80% (aviso), acessibilidade 100% (bloqueante), boas práticas ≥ 95% (bloqueante) e SEO ≥ 95% (bloqueante).
- `Publish site with resume PDF`: testa a presença dos HTMLs PT/EN/ES e de `assets/css/servicos.css` no artefato de GitHub Pages.
- `SEO validation`: verifica a sincronização determinística e o vínculo do schema com conteúdo realmente publicado.

Para manutenção, edite as três traduções no mesmo PR e execute `python3 .github/scripts/sync-seo.py` após alterações nos títulos, descrições ou categorias de serviço. Revise o diff gerado de HTML e sitemap antes do commit. Alterações em navegação devem manter o acesso `Serviços / Services / Servicios` nas três homepages e testar que o menu móvel segue os links corretamente.

## Visão geral

| Workflow | Arquivo | Execução | Objetivo |
| --- | --- | --- | --- |
| ADR Guard | [`adr-guard.yml`](workflows/adr-guard.yml) | Pull Request para `main`, push em `main` e manual | Validar ADRs versionadas sem gerar ou aprovar decisões |
| Terraform validation | [`terraform-validation.yml`](workflows/terraform-validation.yml) | Todo Pull Request, push em `main` e manual; operações autenticadas somente na `main` | Validar IaC sem credenciais e manter apenas OIDC/plano diagnóstico fora da release |
| Cloudflare Worker validation and publication | [`edge-worker.yml`](workflows/edge-worker.yml) | PR para `main`, push em `main` e manual | Emitir `Cloudflare Edge Quality Gate`. A publicação do Worker exige despacho de produção na `main` protegida e aprovação no Environment. [ADR 0040](../docs/adr/0040-propor-gateway-edge-para-web-push.md) |
| Cloudflare Edge State OIDC proof | [`cloudflare-edge-state-oidc.yml`](workflows/cloudflare-edge-state-oidc.yml) | Manual, somente revisão exata da `main`, com Environment protegido | Validar federação OIDC; `state_read=true` consulta o contêiner; `backend_init=true` exige State ausente, inicializa e confere o State vazio criado. Cada modo exige confirmação própria; a inicialização escreve State e pode cobrar. Sem plan/apply, Cloudflare ou deploy |
| Cloudflare Edge resource-free baseline plan | [`cloudflare-edge-baseline-plan.yml`](workflows/cloudflare-edge-baseline-plan.yml) | Manual, somente revisão exata da `main`, com Environment protegido | Diagnosticar State vazio e `activate_route=false` com zero mudanças em recursos; somente as duas saídas declaradas podem ser inicializadas. Sem token Cloudflare ou binário de Apply. Não executar sem autorização de custo |
| Cloudflare Edge Route inventory | [`cloudflare-edge-route-inventory.yml`](workflows/cloudflare-edge-route-inventory.yml) | Manual, revisão exata da `main`, com Environment protegido | Consultar Routes da zona com token separado, sem publicar resposta bruta; exigir revisão privada se existir qualquer Route. Sem State, Terraform, Route ou deploy |
| Cloudflare Edge private Route plan and Apply | [`cloudflare-edge-route-plan.yml`](workflows/cloudflare-edge-route-plan.yml) | Manual, revisão exata da `main`, após aprovação pública da Route, inventário protegido na mesma revisão e dois Environments protegidos | Exigir State vazio, criar plano binário privado com allowlist de uma Route e prazo de duas horas; após inspeção privada e nova aprovação humana, aplicar exatamente o mesmo binário. Não despachar sem autorização específica de custo e cutover; a aprovação da ADR não autoriza execução |
| Azure OIDC Validation | [`azure-oidc-validation.yml`](workflows/azure-oidc-validation.yml) | Manual, somente `main` | Validar autenticação OIDC, acesso ao Resource Group, backend remoto e Blob Lease descartável |
| Site validation | [`site-validation.yml`](workflows/site-validation.yml) | Pull Request, push em `main` e manual | Validar HTML, links, ortografia e workflows |
| PWA cross-browser | [`pwa.yml`](workflows/pwa.yml) | PR, push em `main` e manual | Emitir `PWA Quality Gate`. Em mudanças com impacto ou classificação incerta, validar offline, consentimento de Analytics e headers em Chromium, Firefox e WebKit. |
| Secret Scanning - Workflow Logs | [`secret-scanning-logs.yml`](workflows/secret-scanning-logs.yml) | Conclusão dos workflows operacionais cadastrados | Inspecionar logs com `actions: read` e scanner central fixado pelo SHA do [PR #104](https://github.com/rodri-oliveira-dev/.github/pull/104) |
| Release and Deploy | [`deploy-pages.yml`](workflows/deploy-pages.yml) | CI em PR/push; release manual em `main` | Coordenar workload, Function, Pages, tag, release e pós-release no mesmo SHA |
| Backend rollback diagnostics | [`backend-rollback-diagnostics.yml`](workflows/backend-rollback-diagnostics.yml) | Despacho manual | Homologar o resolvedor do preflight, a integridade do pacote ancestral e a recuperação das evidências históricas com permissões somente de leitura |
| Release and Deploy (Site Only) | [`deploy-site.yml`](workflows/deploy-site.yml) | Despacho manual ou editorial na `main` | Publicar site/PDFs, tag, release, IndexNow e Web Push conforme autorização vigente, após provar ausência de mudanças protegidas |
| SEO validation | [`seo-validation.yml`](workflows/seo-validation.yml) | Pull Request, push em `main` e manual | Validar JSON-LD, sitemap, RSS discovery e consistência dos artefatos SEO |
| Accessibility | [`accessibility.yml`](workflows/accessibility.yml) | Pull Request, push em `main` e manual | Aplicar verificações automatizadas de WCAG 2 AA |
| GitHub Actions security | [`actions-security.yml`](workflows/actions-security.yml) | Pull Request, push em `main` e manual | Auditar a segurança da automação com zizmor |
| Lighthouse CI | [`lighthouse.yml`](workflows/lighthouse.yml) | Pull Request, diário às 21h de São Paulo e manual | Medir Performance, Accessibility, Best Practices e SEO |
| External link health | [`external-link-health.yml`](workflows/external-link-health.yml) | Semanal, manual e quando o próprio workflow muda em PR | Detectar link rot com uma verificação externa mais tolerante |
| Import newsletter article | [`import-newsletter-article.yml`](workflows/import-newsletter-article.yml) | Manual | Importar metadados e atualizar catálogo, homepage, RSS, JSON-LD e sitemap via Pull Request |
| Sync newsletter articles | [`sync-newsletter-articles.yml`](workflows/sync-newsletter-articles.yml) | Manual, somente fallback | Reconciliar manualmente os artefatos da newsletter caso necessário |
| Editorial PR gates and merge | [`editorial-pr.yml`](workflows/editorial-pr.yml) | Chamado pelas três automações editoriais | Exigir checks do SHA, merge ou auto-merge conforme branch protection |
| Reconcile editorial publication | [`editorial-publication.yml`](workflows/editorial-publication.yml) | Despacho editorial, PR mesclado, horário e manual | Solicitar Site Only patch somente após merge, gates e elegibilidade comprovados |
| Notify IndexNow | [`indexnow.yml`](workflows/indexnow.yml) | Chamado por Release and Deploy após sucesso | Notificar mecanismos compatíveis com IndexNow sobre URLs publicadas |
| Recover IndexNow | [`recover-indexnow.yml`](workflows/recover-indexnow.yml) | Novo despacho manual na main protegida, com aprovação de escopo | Retomar somente IndexNow quando a publicação e o histórico de tentativas comprovarem a falha isolada e a ausência de submissão anterior |
| Reconcile Web Push notifications | [`reconcile-web-push.yml`](workflows/reconcile-web-push.yml) | Manual; dry-run padrão | Recuperar campanhas da última publicação efetiva sem repetir Terraform, backend ou Pages |
| Web Push - Manual Test | [`web-push-manual-test.yml`](workflows/web-push-manual-test.yml) | Manual, somente `main`, Environment protegido | Diagnosticar um único dispositivo designado sem release, deploy ou Terraform |
| Optimize Open Graph image | [`optimize-og-image.yml`](workflows/optimize-og-image.yml) | Push específico em `main` e manual | Gerar e validar o WebP e propor a atualização via Pull Request |

Os feeds estáticos usam `COPYRIGHT_YEAR`, metadado versionado em [`scripts/rss_feed.py`](scripts/rss_feed.py), independente do relógio de execução. A virada do ano não invalida uma revisão existente. Para atualizar o ano editorial, altere essa constante em um PR de manutenção ou conteúdo, rode `python3 .github/scripts/generate-authorial-feeds.py` e `python3 .github/scripts/generate-newsletter-feed.py` e inclua os quatro XMLs. Essa atualização altera apenas o copyright dos canais. A validação SEO continua conferindo os arquivos versionados byte a byte; a publicação segue o fluxo normal de Pages.

## Currículo HTML e PDF

Os currículos estão em [`../curriculo/index.html`](../curriculo/index.html), [`../en/resume/index.html`](../en/resume/index.html) e [`../es/curriculo/index.html`](../es/curriculo/index.html), com CSS compartilhado em [`../curriculo/curriculo.css`](../curriculo/curriculo.css). Cada botão de download aponta para `rodrigo-de-oliveira.pdf` na rota do idioma ativo.

Os workflows [`deploy-pages.yml`](workflows/deploy-pages.yml) e [`deploy-site.yml`](workflows/deploy-site.yml) usam a [Composite Action](actions/resume-pdfs/action.yml): restauram apenas o conjunto PDF de fingerprint exato na main protegida, ou instalam Playwright/Chromium e geram os três PDFs A4. Ambos validam ordem e paginação e montam o único artifact com o site inteiro. PRs sempre geram, sem acesso ao cache de produção. Veja a [spec #344](../docs/specs/issue-344-resume-pdf-cache.md) para fallback e recuperação. Em Pull Requests, os PDFs são gerados, têm conteúdo, ordem de leitura e paginação validados e ficam disponíveis em um artifact de prévia, mas não são publicados. Merges na `main` não publicam. Somente o acionamento manual em `main` publica HTMLs e PDFs juntos, sem criar commits de binários na branch protegida.

**Configuração necessária:** em **Settings → Pages → Build and deployment → Source**, selecionar **GitHub Actions**. Sem essa configuração, o deploy nativo por branch pode publicar antes da release; o fluxo manual recusa executar. O ambiente `github-pages` deve permitir deploy somente da `main`. Essa opção substitui o deploy anterior direto da branch; por isso, o workflow publica o site estático completo e não apenas o PDF.

O gerador está em [`scripts/generate-resume-pdf.mjs`](scripts/generate-resume-pdf.mjs). Os PDFs não são mantidos como fonte no Git; o conteúdo editável são os três HTMLs e o CSS compartilhado.

As três versões são URLs canônicas indexáveis (`/curriculo/`, `/en/resume/` e `/es/curriculo/`) com metadados localizados, JSON-LD `ProfilePage`/`Person`/`BreadcrumbList`, `hreflang` recíproco, sitemap e notificações IndexNow. Cada homepage aponta para o currículo correspondente. As verificações de SEO, HTML, ortografia, Lighthouse e WCAG cobrem as três páginas.


## Quality gates proporcionais (#349)

Em push da main protegida ou despacho editorial explícito com editorial_sha, build/test do backend e Terraform podem reutilizar somente evidência integral anterior de até sete dias com todos os insumos não editoriais idênticos e escopo gerado comprovado; backend mantém restore locked e audit de advisories atual. WCAG pode medir somente home/bibliotecas afetadas no Pa11y, mantendo os demais testes. Cada job mantém seu nome e publica evidência do plano; falha ou dúvida exige full, SHA divergente bloqueia. PR e validation_only padrão preservam a validação integral anterior. Fallback do reconciliador envia editorial_sha em CI, nunca em release real. Site validation valida também o schema e os artefatos editoriais determinísticos; SEO, Lighthouse #348, montagem e PDF #344 permanecem. Veja a [spec #349](../docs/specs/issue-349-proportional-editorial-gates.md).

## Release e publicação editorial

O workflow `recover-release.yml` reaproveita o Pages efetivamente publicado, verifica o artefato original e finaliza metadados mediante aprovação própria. O Full convencional apresenta os dois planos privados e os digests dos artefatos antes de `release-dev`. Os detalhes e comandos estão no [runbook de aprovação consolidada](../docs/specs/release-single-gate.md).

A referência operacional atual é [docs/release-workflows.md](../docs/release-workflows.md). Os workflows de release são acionados por `workflow_dispatch`, compartilham concorrência e um gate humano em `release-dev`. As automações editoriais solicitam Site Only patch após merge comprovado; PR e push em `main` continuam apenas CI. `deploy-pages.yml` aceita despacho interno `validation_only`, que executa CI sem release, e `deploy-site.yml` aceita `expected_sha` para vincular a solicitação editorial à revisão. O Site Only preserva a baseline Full acumulada e usa o classificador central em `.github/scripts/site-only-release.py`: categorias explícitas de site, precedência de caminhos protegidos e bloqueio de desconhecidos. O reconciliador chama o mesmo guard. Ambos executam validações equivalentes de PDF, Pages, discovery, tag, release, IndexNow e Web Push. Para novos caminhos, revisar responsabilidade e execução antes de adicioná-los nominalmente; detalhes e diagnóstico estão no runbook.

As quatro variables operacionais de repositório e a autorização versionada estão descritas no runbook. Ausência de configuração, decisão versionada ou rollback elegível bloqueia antes de Terraform. Bootstrap e primeiro deploy exigem operação administrativa separada. O modo `dry-run` não usa OIDC nem Azure; `enqueue` depende dos gates de privacidade, switches e da aprovação da tentativa atual.

A [matriz de resiliência](../docs/specs/release-operational-resilience.md) descreve quando repetir uma leitura, recuperar uma etapa, interromper por estado ambíguo ou solicitar nova aprovação. Publicação e recuperação exigem despacho novo para obter comprovação da autorização. Os workflows de recuperação usam o lock da release e vinculam o plano à publicação original.

## Quality gates

### PWA

`PWA Quality Gate` aceita um no-op quando a comparação Git integral demonstra mudanças apenas na documentação interna permitida ou uma árvore idêntica. O seletor compara os pais do merge sintético no PR e o intervalo `before`/`after` no push. Em mudanças relevantes, diffs incertos e despachos manuais, o gate exige os três navegadores e confirma os steps de teste na revisão e tentativa correspondentes. A otimização de #572 mantém os contratos comuns no Chromium e o Chromium headless shell.

### Cloudflare Edge

`Cloudflare Edge Quality Gate` usa a mesma comparação integral. Mudanças no Worker, lockfiles, políticas, infraestrutura, contratos compartilhados ou em caminhos sem classificação exigem a validação completa da borda. O job exige auditoria de dependências, testes do Worker, dry-run, contratos Azure sem credenciais e Terraform com backend desabilitado e providers simulados. A autorização de publicação manual exige esse resultado na própria tentativa, além da política versionada e da aprovação no Environment.

### SonarQube Cloud

O [workflow SonarQube Cloud](workflows/sonar.yml) é chamado por [Site validation](workflows/site-validation.yml) em PRs internos para `main`, pushes em `main`, despacho manual em `main` e fallback editorial com origem e escopo verificados. A aprovação da tarefa Sonar, a revisão e a tentativa são exigidas pelo check `SonarQube required validation`. Os testes de produto produzem LCOV e Cobertura na mesma execução. Forks e Dependabot ficam fora do caminho com token e recebem o resultado bloqueante do consolidador. Consulte a [configuração e recuperação](../docs/sonarcloud-integration.md), a [ADR 0013](../docs/adr/0013-sonarqube-cloud-no-ci.md) e a [homologação e ativação](../docs/specs/issue-584-required-quality-gates.md).


### Terraform validation

O [`terraform-validation.yml`](workflows/terraform-validation.yml) executa `terraform fmt -check -recursive`, confere os lockfiles assinados para Linux, Windows e macOS, inicializa os roots `workload`, `identity-reconciliation`, `runtime-iam`, `diagnostics` e `notification-iam` com `terraform init -backend=false -input=false -lockfile=readonly` e aplica `terraform validate -no-color`. O gate roda em todo Pull Request, sem credenciais e sem acessar o backend remoto, para continuar publicando o status mesmo quando a mudança não envolve IaC. Os roots IAM possuem State exclusivo e nunca são aplicados pela release normal.

Execuções manuais deste workflow diagnóstico oferecem apenas `validate`, `validate-oidc` e `plan`. Operações autenticadas são rejeitadas fora de `refs/heads/main` e usam o Environment `terraform-dev`; nenhum `apply` independente existe. O único apply autorizado faz parte de `Release and Deploy`, depois do preflight e sob a mesma revisão imutável. `validate-oidc` comprova somente autenticação e leitura do Resource Group. Somente jobs autenticados recebem `id-token: write`; `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` e `AZURE_SUBSCRIPTION_ID` são mapeadas para OIDC/`ARM_*`, sem client secret.

### Rollback do Terraform

Não há rollback automático de infraestrutura. Se um `apply` falhar, não restaurar State, não executar `force-unlock` e não repetir a operação às cegas. Primeiro conferir recursos parcialmente alterados e o lease em uma sessão autorizada, preservar as versões/soft delete do backend e preparar uma mudança Terraform reversa em novo Pull Request. A reversão passa pelos mesmos `fmt`, `validate`, análise estática, `plan`, revisão e aprovação do Environment antes de outro `apply`. Reverter apenas o workflow ou o HCL não desfaz recursos Azure já alterados.

O workflow também verifica os checksums assinados de AzureRM e AzureAD para `linux_amd64`, `windows_amd64`, `darwin_amd64` e `darwin_arm64` com `terraform providers lock`, falhando se a geração alterar um lockfile versionado. O Terraform CLI é fixado em `1.17.2`, as actions usam SHA imutável, as credenciais do checkout não persistem e o `GITHUB_TOKEN` permanece em `contents: read`. Em PR, nenhum job executa `plan`, `import` ou `apply`, solicita token OIDC ou acessa a Azure.

### ADR Guard

O [workflow ADR Guard](workflows/adr-guard.yml) verifica os documentos em [`docs/adr`](../docs/adr/README.md) em todo PR para `main`, push em `main` e execução manual. O check é somente leitura e usa código fixado por SHA da release `v1.12.0`, runtime `1.12.0`, `contents: read` e `persist-credentials: false`.

O ADR Guard valida estrutura, nomes, status e relacionamentos; ele **não cria nem aprova decisões**. O registro e a passagem de `Proposed` para `Accepted` permanecem sob revisão humana. Para exigir o status antes do merge, habilitar `ADR Guard` nas regras de proteção de `main` após a primeira execução bem-sucedida.

### Site validation

O [`site-validation.yml`](workflows/site-validation.yml) é o gate estrutural principal do repositório.

Ele executa:

- teste de integridade i18n nas três homepages e nos cinco estudos de caso por idioma, incluindo idioma ativo, links equivalentes, canonical, hreflang, metadados, JSON-LD e recursos locais;
- `html-validate` nas três homepages, nas três páginas de serviços, no redirecionamento legado e em todos os estudos de caso PT/EN/ES;
- Lychee nos HTMLs e no `README.md` para detectar links inválidos;
- CSpell estrito para ortografia em português, inglês, espanhol e vocabulário técnico conhecido;
- `actionlint` para validar a sintaxe e a estrutura dos workflows do GitHub Actions.

O workflow roda em todo Pull Request, em todo push que chega à `main` e também pode ser executado manualmente.

LinkedIn e Medium são excluídos da verificação HTTP do Lychee porque esses serviços frequentemente rejeitam requisições automatizadas mesmo quando a URL é válida.

### SEO validation

O [`seo-validation.yml`](workflows/seo-validation.yml) valida os artefatos SEO gerados pelo repositório.

Ele verifica que:

- as três homepages anunciam o feed autoral do próprio idioma e o feed da newsletter Café com código, com rótulos distintos;
- as três homepages e todos os estudos possuem canonical própria e alternates recíprocos `pt-BR`, `en`, `es` e `x-default`;
- o JSON-LD estruturado permanece válido e consistente;
- os estudos de caso reutilizam os `@id` canônicos de `Person` e `WebSite`, identificam a página principal e mantêm uma identidade estável para o repositório descrito como `SoftwareSourceCode`;
- `sitemap.xml` corresponde ao inventário de páginas indexáveis, sem duplicação e com `lastmod` para todas as entradas;
- todos os slugs de estudos de caso existem nos três idiomas;
- a geração de `lastmod` preserva datas versionadas para páginas sem alteração, sem depender do dia em que o runner executa;
- executar [`scripts/sync-seo.py`](scripts/sync-seo.py) não produz diferenças não commitadas.

Esse último ponto funciona como um gate de drift: se catálogo, homepage, dados estruturados ou sitemap ficarem fora de sincronia, o Pull Request falha antes do merge.

O resumo de revisão de `lastmod` em PR usa o inventário e o grafo do Lighthouse para listar URLs que podem depender dos recursos compartilhados alterados. O escopo fica integral quando a comparação ou a dependência não pode ser determinada com segurança. A lista serve para revisão editorial das datas e a geração do sitemap segue determinística.

O smoke de Pages compartilhado por Full e Site Only verifica a política pública de robots, o inventário do sitemap e o idioma, canonical e indexabilidade das homepages e currículos amostrados. Usa as mesmas 26 rotas de leitura, com até quatro tentativas para falhas transitórias e respostas SEO desatualizadas por rota. Na recuperação, a referência vem do checkout da revisão publicada, mesmo quando a `main` já avançou.

### Accessibility

O fallback do Pages é auditado pelo Pa11y, axe e HTML_CodeSniffer em três URLs locais inexistentes. O servidor de testes entrega o HTML de `404.html` com status 404 e mantém o caminho solicitado. O workflow PWA cross-browser valida esse contrato, o idioma e a separação do fallback offline. A execução Chromium disponibiliza seis capturas como artefato `localized-404-screenshots`. Para auditorias Lighthouse que exigem 200, o arquivo estático direto na fixture permite medir o documento, com a auditoria de indexabilidade necessariamente reprovada pelo `noindex` intencional. As URLs indexáveis continuam com os thresholds do workflow normal. A comprovação de headers da borda permanece no [runbook](../docs/security/cloudflare-final-runbook.md#fallback-404-do-github-pages).

O check `WCAG 2 AA accessibility` é publicado em todos os PRs. O seletor reutiliza a comparação do merge do PR e o grafo de recursos do Lighthouse com o inventário próprio do Pa11y. Entradas internas classificadas permitem concluir sem instalar Pa11y, iniciar servidor ou executar navegador. Em mudanças de escopo conhecido, as suítes por página usam as URLs afetadas, e os testes de navegação também incluem as homepages ligadas aos destinos afetados. O resumo lista o modo, as URLs Pa11y e os resultados das suítes. Impacto global, desconhecido, mudanças no tooling e falha na comparação exigem cobertura integral.

Push para `main` e despacho manual continuam com a cobertura integral ou, quando comprovado pela política editorial, com a lista editorial aplicada apenas ao Pa11y. O teste responsivo, adaptações, contraste e os demais cenários comportamentais continuam integrais nesse fluxo. Os passos que comprovam cobertura pós-merge mantêm seus nomes. [Spec de seleção](../docs/specs/accessibility-impact-selection.md) · [Proporcionalidade editorial #349](../docs/specs/issue-349-proportional-editorial-gates.md)


As suítes de navegador acumulam falhas de cenários independentes por rota, viewport e tipo de validação, com detalhes no log e no `GITHUB_STEP_SUMMARY`. Interações dependentes continuam interrompendo o cenário em caso de falha para evitar erros em cascata; a execução prossegue para os outros cenários. Qualquer falha mantém o código de saída diferente de zero. O resumo final indica também suítes não executadas.

Em falhas do Pa11y, `diagnose-rendered-contrast.cjs` registra `violations` e `incomplete` separadamente, incluindo dados dos checks do axe. As suítes de navegador subsequentes executam mesmo se uma anterior falhar, desde que o servidor local tenha iniciado; o job continua bloqueante e o threshold do Pa11y permanece zero.

O contraste textual renderizado é verificado pelo axe no Pa11y CI sem exclusão global de `color-contrast`. O teste de tokens permanece complementar; casos inconclusivos (por exemplo, gradientes e imagens) e contraste não textual exigem avaliação adicional.

A suíte `scripts/test-accessibility-adaptations.cjs` complementa Pa11y com regressões de ampliação de fonte, reflow, espaçamento de texto e árvore AX do Chromium. Não substitui zoom nativo ou testes com leitores de tela.

O [`accessibility.yml`](workflows/accessibility.yml) sobe o site em um servidor HTTP local. O inventário completo em `.pa11yci.cjs` inclui homepages, currículos, serviços, estudos de caso, artigos e seus índices, a página de publicações, notificações, privacidade Web Push, bibliotecas offline e os fallbacks offline e 404 nos três idiomas. Os testes de fluxo offline com service worker cobrem a ativação e o comportamento em perda de conexão.

A configuração usa WCAG 2 AA como baseline e threshold zero para os problemas considerados pelo gate. O objetivo é detectar regressões de semântica, ARIA, estrutura e outras regras automatizáveis de acessibilidade antes do merge.

Arquivos relacionados:

- [`../.pa11yci.cjs`](../.pa11yci.cjs) — configuração do Pa11y CI e descoberta dinâmica dos estudos de caso;
- `index.html`, `en/index.html`, `es/index.html` e os três diretórios `case-studies/` — páginas verificadas;
- [`scripts/test-responsive.cjs`](scripts/test-responsive.cjs) — ausência de overflow, imagens quebradas ou seletor cortado em 320, 360, 390, 768, 1024 e 1440 px, além de abertura/fechamento do menu mobile por teclado nos três idiomas.

Alguns ajustes de CSP são aplicados apenas ao fixture efêmero usado pelo runner local. A política CSP publicada no site não é alterada pelo workflow.

### GitHub Actions security

O [`actions-security.yml`](workflows/actions-security.yml) executa o zizmor sobre a automação do repositório.

O gate bloqueia findings com:

- severidade `Medium` ou superior;
- confiança `Medium` ou superior.

O scanner cobre workflows e também o `dependabot.yml`. A política de pinning está em [`../zizmor.yml`](../zizmor.yml): novos actions devem usar referência imutável por SHA, com exceções explícitas e restritas para os actions legados já documentados na configuração.

Em Pull Requests, o workflow publica um comentário idempotente com:

- estado do security gate;
- quantidade de findings bloqueantes;
- distribuição por severidade e confiança;
- audit, localização e descrição quando houver findings;
- link para o run do GitHub Actions.

O relatório estruturado é produzido por [`scripts/summarize-zizmor.mjs`](scripts/summarize-zizmor.mjs).

### Lighthouse CI

O [`lighthouse.yml`](workflows/lighthouse.yml) serve o checkout localmente e usa o inventário de homepages, currículos, serviços, publicações, notificações, estudos de caso e artigos autorais indexáveis.

Em Pull Requests, o seletor compara o merge do PR com sua base e percorre as dependências locais em HTML, CSS, JavaScript e SVG nos dois snapshots. Cada URL afetada recebe duas medições. Artigos autorais podem incluir novos caminhos, catálogos, feeds, sitemap e dados gerados do PWA e WebMCP no mesmo diff. O seletor reconhece esses formatos e inclui as páginas que carregam o módulo de dados WebMCP alterado, inclusive por imports transitivos. Mudanças globais, configuração do Lighthouse ou impacto indeterminado exigem cobertura integral. Quando só há arquivos internos classificados, o check `Lighthouse quality` conclui sem instalar nem executar o Lighthouse.

Às 21h de São Paulo (`0 0 * * *` em UTC) e no despacho manual padrão, cada URL do inventário recebe três medições. O plano gera lotes de até 24 medições, com até quatro lotes simultâneos e as medições de cada URL juntas para os asserts por mediana. Os relatórios JSON e HTML ficam disponíveis por um dia, inclusive após falhas. A consolidação confere SHA, run, tentativa, cobertura e asserts antes de concluir o check. Uma nova tentativa com resultados ou plano de tentativa anterior exige reexecutar todos os jobs do workflow Lighthouse.

A reconciliação editorial pós-merge despacha `lighthouse.yml` com `mode=incremental`, `base_sha` da última release publicada e `head_sha` exato da main. A execução verifica a revisão, a origem da baseline, run e job Lighthouse históricos da tentativa correspondente e ancestralidade; sem prova de baseline, executa full (três medições por página), e SHA de head divergente bloqueia. Catálogos são mapeados por fonte e idioma real, `lastmod` isolado não amplia o scan e revisão gerada do worker só é ignorada quando o template e os hashes validam. PRs preservam duas medições por página afetada, cron e despacho manual padrão preservam três. Runs independentes da main não cancelam uns aos outros; apenas PRs supersedidos cancelam. Evidência do plano é registrada mesmo em no-op. Veja a [spec #348](../docs/specs/issue-348-lighthouse-incremental.md).

Os budgets estão definidos em [`../lighthouserc.cjs`](../lighthouserc.cjs):

| Categoria | Threshold | Enforcement |
| --- | ---: | --- |
| Performance | 80% | Warning |
| Accessibility | 100% | Blocking |
| Best Practices | 95% | Blocking |
| SEO | 95% | Blocking |

O audit `robots-txt` é a única exceção: o Lighthouse 13.0.3 ainda trata a diretiva oficial `Content-Signal` como erro. A configuração o exclui do score, enquanto `test_agent_readiness.py` mantém validação bloqueante da política exata, de `Allow: /` e do sitemap canônico. O threshold SEO e os demais audits não são reduzidos.

Em PRs do mesmo repositório, o workflow atualiza um comentário com modo, justificativa, páginas selecionadas, medições verificadas, scores e resultados. A execução sem impacto registra zero páginas e zero medições. Se a API de comentários falhar, o workflow emite um aviso e mantém o resultado da consolidação no check e no resumo da execução.

O resumo é produzido por [`scripts/summarize-lighthouse.mjs`](scripts/summarize-lighthouse.mjs).

### External link health

O [`external-link-health.yml`](workflows/external-link-health.yml) complementa a verificação rápida de links do `Site validation`.

Ele roda semanalmente e pode ser disparado manualmente. Em Pull Requests, é executado quando o próprio workflow é alterado, permitindo validar mudanças na configuração antes do merge.

Diferenças em relação ao link check do gate principal:

- timeout de 20 segundos;
- até 2 retries por link;
- `failIfEmpty` habilitado para impedir falso sucesso quando nenhum link é encontrado;
- relatório Markdown no Job Summary;
- comentário idempotente no PR quando executado em contexto de Pull Request.

Se o Lychee encontra links quebrados, o relatório é publicado antes de o passo final reprovar o gate.

## Automação de conteúdo

### Import newsletter article

O [`import-newsletter-article.yml`](workflows/import-newsletter-article.yml) é executado manualmente com uma URL de artigo e é o fluxo principal de atualização da newsletter no site.

O workflow tenta recuperar automaticamente título, descrição e data de publicação a partir da página pública. Quando a recuperação não é suficiente, aceita fallbacks manuais informados no `workflow_dispatch`.

O processo:

1. valida e acessa a URL informada;
2. extrai e normaliza os metadados disponíveis;
3. impede duplicidade de URL;
4. atualiza `assets/data/newsletter-articles.json` e mantém até 12 artigos ordenados por data de publicação;
5. executa [`scripts/render-newsletter.py`](scripts/render-newsletter.py) para renderizar a homepage;
6. executa [`scripts/generate-newsletter-feed.py`](scripts/generate-newsletter-feed.py) para regenerar o RSS;
7. executa [`scripts/sync-seo.py`](scripts/sync-seo.py) para sincronizar JSON-LD, RSS discovery e `sitemap.xml` com `lastmod`;
8. valida homepage, RSS e artefatos gerados e executa `git diff --check`;
9. cria uma branch `automation/import-newsletter-article-<run-id>` contendo catálogo e todos os artefatos gerados;
10. cria ou atualiza o Pull Request correspondente para `main`;
11. executa os quality gates aplicáveis, incluindo SEO validation;
12. mescla automaticamente o Pull Request somente quando todos os gates passam.

Cada execução usa uma branch derivada do `run-id`, evitando que uma nova importação sobrescreva outra importação ainda em revisão. Em uma reexecução do mesmo run, a branch correspondente é atualizada com `force-with-lease`.

O workflow não faz push direto para a `main`. Como ele já atualiza catálogo, homepage, RSS, JSON-LD e sitemap no mesmo ciclo da importação, o agendamento diário do `Sync newsletter articles` foi desativado por redundância.

A newsletter/LinkedIn renderiza os destaques de `index.html`. O build autoral renderiza os destaques, o JSON-LD e a descoberta RSS de `en/index.html` e `es/index.html` a partir do Markdown publicado. O lote DEV Community/Hashnode atualiza os catálogos e o acervo externo e rejeita mudanças nas homepages. As três homepages integram o app shell, por isso os fluxos recalculam `sw.js` depois do SEO. O rebase editorial restaura o worker da `main` antes desse cálculo. A elegibilidade Site Only exige revisão gerada e verificada e código do worker idêntico ao da última release completa.

### Sync RSS articles

O lote RSS de DEV Community e Hashnode foi retirado da árvore de workflows. Os catálogos históricos continuam disponíveis ao contrato de Web Push e as revisões anteriores permanecem rastreáveis. [ADR 0048](../docs/adr/0048-concentrar-descoberta-editorial-em-artigos-autorais.md)

### Sync newsletter articles

O [`sync-newsletter-articles.yml`](workflows/sync-newsletter-articles.yml) não possui mais execução agendada. O cron diário foi removido porque o [`import-newsletter-article.yml`](workflows/import-newsletter-article.yml) passou a cobrir integralmente a necessidade de atualização da newsletter e dos artefatos SEO no momento da importação.

O workflow permanece disponível somente por `workflow_dispatch` como mecanismo manual de reconciliação/fallback. Ele pode ser usado caso seja necessário regenerar a homepage, o RSS, o JSON-LD ou o sitemap a partir do catálogo persistido sem importar um novo artigo.

Quando executado manualmente, ele:

1. renderiza os quatro artigos mais recentes na homepage;
2. regenera o RSS;
3. sincroniza os metadados SEO e o sitemap;
4. valida o conteúdo gerado;
5. encerra sem alteração quando todos os artefatos já estão atualizados;
6. quando existe drift, cria ou atualiza a branch `automation/sync-newsletter-articles`, abre o Pull Request, exige os quality gates e tenta merge automático conforme a proteção da `main`.

Essa separação mantém uma ferramenta de recuperação operacional sem consumir runners diariamente para uma reconciliação que o fluxo principal já garante.

#### Token das automações com Pull Request

Os workflows de importação, sincronização e otimização da imagem Open Graph usam o `GITHUB_TOKEN` com permissões explícitas de `contents: write` e `pull-requests: write` quando nenhum token dedicado é configurado.

Para esses fluxos, o workflow compartilhado despacha e confere os gates explicitamente ao usar `GITHUB_TOKEN`. O GitHub coloca as execuções de PR disparadas pelo token integrado em estado de aprovação pendente. O secret opcional já existente `AUTOMATION_PR_TOKEN`, com acesso mínimo a conteúdo e Pull Requests, permite os checks nativos de PR sem essa aprovação inicial quando configurado. [Eventos e aprovações do GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow#triggering-a-workflow-from-a-workflow)

Quando `AUTOMATION_PR_TOKEN` existe, ele é preferido. Caso contrário, os workflows usam `github.token` como fallback e informam essa condição no Job Summary.

O reconciliador [`editorial-publication.yml`](workflows/editorial-publication.yml) atende os três fluxos após merge efetivo, inclusive auto-merge posterior ou merge manual. Ele valida a HEAD, a última release completa, os checks da revisão, releases pendentes e a elegibilidade Site Only. O modo Web Push é `dry-run` se apenas EN/ES ou artefatos sem novo item PT-BR mudaram; alteração no catálogo PT-BR mantém `enqueue` sob os gates existentes. A aprovação em `release-dev` é a única aprovação humana de release. Veja [ADR 0026](../docs/adr/0026-reconciliar-publicacao-editorial-com-site-only.md) e o [runbook](../docs/release-workflows.md).

### Sincronização do livro Engenharia .NET

[`sync-book.yml`](workflows/sync-book.yml) consulta a origem diariamente às 08h23 UTC e aceita despacho administrativo na `main` protegida. O job de leitura valida o catálogo e as edições estáveis `livro-*`. Candidatos editoriais mantêm a verificação de checksums e atestações da edição vigente e das edições novas ou com notas alteradas. Ausência de edição ou capítulo previamente publicado exige confirmação explícita pelo input correspondente. Um erro de consulta ou de verificação preserva a versão aprovada.

O coletor relê a seção opcional `Novidades desta edição` no `body` das releases oficiais. Uma edição com mudança real de notas passa novamente pela verificação dos arquivos e conserva a data original, a tag e o evento de publicação. Corrigir as notas no GitHub atualiza o snapshot v2 e a descrição do item RSS após o fluxo de revisão. Alterações no texto técnico ficam na release oficial.

A listagem paginada de Releases também alimenta a contagem de PDF e EPUB no snapshot independente de downloads. Uma observação que só muda a métrica aproveita os metadados do catálogo verificado e evita baixar os livros durante a própria contagem. A coleta preserva o último snapshot válido diante de dados incompletos e termina antes do job de escrita quando catálogo, contagens e IDs permanecem iguais. [SDD de downloads e rollback](../docs/specs/issue-593-book-downloads.md)

O job de escrita usa apenas `GITHUB_TOKEN` e a branch dedicada `editorial/sync-book`. A branch recebe os snapshots e os derivados conforme o diff. Atualizações exclusivamente métricas se limitam ao JSON de downloads, às páginas, ao sitemap e à revisão PWA. A pessoa responsável pode aprovar no GitHub as execuções dos checks e revisar o PR. A publicação segue os gates de release, incluindo a prova de borda antes da distribuição do Pages. [Runbook de publicação](../docs/release-workflows.md#downloads-do-livro-engenharia-net) · [SDD editorial](../docs/specs/issue-549-engenharia-dotnet-livro-vivo.md#operação-editorial-e-recuperação)

### IndexNow

O [`indexnow.yml`](workflows/indexnow.yml) é chamado somente após deploy e GitHub Release bem-sucedidos. A execução usa o sitemap do mesmo SHA publicado e inclui o RSS. Como uma release pode acumular vários PRs, a submissão inclui todas as URLs do sitemap em vez de usar o diff do último push. O padrão `submit` mantém o POST; `skip-preparatory` é escolha manual independente do Web Push, limitada ao checkpoint legado, e registra zero POST. A automação editorial mantém o padrão. Não há agendamento independente nem notificação por merge. Em falha, verificar a publicação e o modo antes de qualquer recuperação.

## Segurança operacional do Web Push

### Gate preventivo de migração das Function Keys (#404)

Quando o manifesto de nomes internos mudar, o Full exige confirmação no despacho e, **depois** do deploy do backend, dois artefatos sanitizados da mesma SHA, run e tentativa: leitura Azure das duas Functions e da chave individual nomeada; leitura Cloudflare dos nomes de secrets e do deployment mais recente, criado após o backend e com uma versão em 100% do tráfego. O token de publicação do Worker é usado apenas em GET no Environment protegido; valores de Function Keys e secrets são capturados somente em memória e descartados. A aprovação final no `edge-worker-production` ocorre após essas verificações e exige comentário exato gerado com desafio da prova técnica, atestando inscrição e cancelamento do dispositivo próprio com Turnstile real e preservação da configuração. O verificador lê o histórico de aprovação do mesmo run e falha fechado se faltar qualquer elemento. Pages e release dependem do job final. O fluxo não cria chaves nem publica Worker; o operador faz essas mudanças apenas sob autorização separada.

O workflow `Web Push - Manual Test` grava um artefato de 30 dias com SHA/run/tentativa, `correlationId` opaco e estado observado limitado a enumeração fechada; não contém ID de inscrição, título, corpo, URL, token ou payload. Um estado `ProviderAccepted` comprova aceitação pelo provedor, nunca recebimento visual. Falha de polling deixa `ObservationUnavailable`/`ObservationIncomplete`, não sucesso terminal. O [runbook #404](../docs/specs/issue-404-web-push-migration-evidence-gate.md) descreve operação, classificação e testes. Nenhuma nova execução produtiva é requerida para testar esta alteração de CI.

## Descoberta e mensuração de SEO e GEO

O site publica HTML estático com conteúdo, navegação, canonical, `hreflang` e JSON-LD disponíveis sem execução de JavaScript. O `robots.txt` permite o rastreamento público e referencia o sitemap. Essa regra geral já permite Googlebot, Bingbot e OAI-SearchBot; não há uma exceção específica para GPTBot porque descoberta em busca e eventual uso para treinamento são decisões distintas, e a política atual do proprietário não exige um tratamento diferente. A finalidade de cada crawler da OpenAI deve ser reavaliada pela [documentação oficial](https://developers.openai.com/api/docs/bots) antes de qualquer mudança.

Não há `llms.txt`: o projeto não depende desse arquivo para descoberta e não existe benefício demonstrado que justifique manter uma segunda representação do conteúdo. Os sinais canônicos continuam sendo o HTML visível, os dados estruturados, os links internos e o sitemap.

Os arquivos de verificação do Google Search Console e do Bing Webmaster Tools já estão publicados na raiz. Eles comprovam a preparação técnica, mas este repositório não contém credenciais nem acesso aos painéis e, portanto, não registra números externos como se fossem resultados validados.

### Rotina mensal de acompanhamento

Use sempre o mesmo intervalo mensal e compare-o ao período anterior e, quando houver volume suficiente, ao mesmo mês do ano anterior.

| Dimensão | Fonte | Procedimento | Interpretação |
| --- | --- | --- | --- |
| URLs indexadas | Search Console e Bing Webmaster Tools | Conferir sitemap, relatórios de indexação e inspeção das 19 URLs canônicas | **Indexação** confirma elegibilidade no índice; não comprova impressão, clique ou citação |
| Impressões e cliques orgânicos | Relatórios de desempenho dos dois buscadores | Exportar totais e segmentar por país, idioma, página e dispositivo | **Impressão** é aparição no resultado; **clique** é visita originada nesse resultado |
| Consultas profissionais | Dimensão de consultas | Acompanhar grupos factuais como arquitetura de software, .NET, C#, modernização, sistemas distribuídos, integrações, APIs, cloud, DDD e observabilidade, sem esperar correspondência exata em consultas anonimizadas | Tendência de descoberta por competência; não é evidência de contratação nem de domínio temático isoladamente |
| Páginas de entrada orgânica | Dimensão de páginas | Comparar homepages e estudos de caso por impressões, cliques e CTR | Identifica quais conteúdos levam visitas; CTR deve ser lida junto com consulta e posição |
| Citações por mecanismos de IA | Painel ou relatório oficial do provedor, quando disponível | Registrar provedor, resposta/consulta, URL citada e data; separar referência navegacional de citação usada na resposta | **Citação** não equivale a indexação nem garante uma visita |
| Visitas provenientes de IA | Logs ou analytics já disponíveis na hospedagem, se houver | Separar referrals identificáveis, como links com origem do provedor, sem inferir tráfego não atribuído | **Visita** comprova acesso; não prova que a página foi citada ou indexada pelo provedor |

Para Google, use o [relatório de desempenho do Search Console](https://support.google.com/webmasters/answer/7576553) para consultas, páginas, impressões, cliques e CTR e a inspeção de URL para confirmar o estado de indexação. No Bing Webmaster Tools, verifique Search Performance, Site Explorer/URL Inspection e o histórico de submissões do sitemap e do IndexNow. O sucesso HTTP do workflow de IndexNow confirma apenas a aceitação da notificação; não garante rastreamento ou inclusão no índice.

Registre a evolução em uma planilha externa ou issue restrita com: mês, fonte, definição da métrica, valor, variação absoluta, variação percentual e observações sobre mudanças editoriais ou técnicas. Não armazene neste repositório exports com consultas potencialmente sensíveis, credenciais ou identificadores de usuários.

### Optimize Open Graph image

O [`optimize-og-image.yml`](workflows/optimize-og-image.yml) gera `assets/social/rodrigo-de-oliveira-og.webp` a partir da imagem PNG de origem.

Ele roda manualmente ou quando, na `main`, muda:

- o próprio workflow;
- `assets/social/rodrigo-de-oliveira-og.png`.

O processo:

1. parte sempre do estado atual da `main`;
2. gera o WebP com Pillow, qualidade 80 e as mesmas dimensões do PNG;
3. reprova a execução se as dimensões mudarem ou se o arquivo final atingir 300 KB;
4. encerra sem commit quando o WebP já está atualizado;
5. quando há mudança, cria um commit na branch fixa `automation/optimize-og-image`;
6. cria ou atualiza um único Pull Request dessa branch para `main`;
7. deixa o asset otimizado passar pelos quality gates antes do merge;
8. registra dimensões, tamanho do arquivo, estado da alteração e Pull Request no Job Summary.

O workflow não faz mais push direto para a `main`. O checkout usa credenciais não persistentes, e uma nova otimização atualiza a branch automatizada com `force-with-lease`, evitando sobrescrever silenciosamente uma alteração remota inesperada.

## Dependabot

O [workflow de validação do Worker](workflows/edge-worker.yml) audita as dependências npm após instalar o lockfile e antes do check e dos dry-runs. O gate inclui dependências de desenvolvimento, bloqueia a partir de `moderate` e emite um resultado operacional distinto para indisponibilidade ou relatório inválido. A publicação autorizada depende da validação no mesmo run. A geração de cobertura para Sonar usa o mesmo lockfile e evita uma consulta redundante ao serviço de advisories. [Rastreabilidade da #515](../docs/specs/issue-515-integrated-security-hardening.md#auditoria-npm)

O [`dependabot.yml`](dependabot.yml) mantém as GitHub Actions, os pacotes NuGet do backend de notificações, as dependências npm de `/.github/frontend-motion` e `/edge/cloudflare-worker`, e os providers dos seis roots Terraform (incluindo `/infra/terraform/cloudflare-edge`) atualizados, preservando o pinning por SHA das actions.

A política é:

- verificação semanal às segundas-feiras, 09:00 em `America/Sao_Paulo`;
- GitHub Actions, NuGet e npm: atualizações minor e patch agrupadas; npm mantém os diretórios independentes; major em PRs individuais;
- NuGet e npm: grupo separado para security updates, quando habilitados no repositório;
- TypeScript no Worker: limite temporário abaixo de `6.1.0`, conforme a faixa de peer dependency de `@typescript-eslint/parser` e `@typescript-eslint/eslint-plugin` 8.76.0. Remover o `ignore` quando ambos suportarem a nova versão e `npm ci`, auditoria e `npm run check` passarem;
- Terraform: agrupamento por nome de provider entre os seis roots, quando as restrições de versão forem compatíveis, sem misturar providers distintos;
- limite configurado de 2 PRs de version updates por entrada de atualização (não é um limite global); security updates usam o limite separado e fixo de 10 PRs do GitHub;
- cooldown de 7 dias para version updates, sem atrasar security updates;
- commits com prefixo `ci` para actions e `build` para NuGet, npm e Terraform.

Os PRs continuam sujeitos aos checks existentes, revisão humana e fluxo manual de release. A configuração não autoriza apply, deploy ou alteração de state; mudanças de provider devem preservar os lockfiles e os checksums multiplataforma exigidos pela CI.

A cobertura Terraform precisa ser confirmada no primeiro ciclo: o CLI fixado no repositório (1.17.2) excede a faixa documentada do Dependabot (até 1.15.x na data da revisão). Não reduzir a versão do CLI nem relaxar os gates para acomodar o bot. A descoberta dos três projetos `.csproj` no diretório configurado e a compatibilidade com a solução SLNX também devem ser confirmadas no primeiro ciclo.

Versões de ferramentas instaladas diretamente nos workflows (por exemplo, Playwright, Lighthouse CI e SDKs/CLIs) não passam a ser monitoradas apenas com esta configuração. A adoção de manifestos e lockfiles dedicados à CI requer mudança separada e validação de instalação reproduzível. O frontend publicado permanece estático: Motion tem manifesto e lockfile próprios para rastrear a biblioteca vendorizada. PRs que atualizem Motion devem sincronizar os arquivos vendorizados, referências e licença e passar pelos checks existentes antes do merge. Confirmar a descoberta dos dois manifests npm e do sexto root Terraform no primeiro ciclo do Dependabot após o merge.

Referência: [opções do Dependabot](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference) e [ecossistemas compatíveis](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories).

## Relatórios em Pull Requests

Três workflows publicam feedback diretamente na conversa do PR:

| Workflow | Marcador do comentário | Conteúdo |
| --- | --- | --- |
| Lighthouse CI | `<!-- lighthouse-ci-report -->` | Scores e status dos quality gates |
| GitHub Actions security | `<!-- zizmor-security-report -->` | Findings e status do security gate |
| External link health | `<!-- external-link-health-report -->` | Contagens, redirects, erros e status do link gate |

Os marcadores tornam os comentários idempotentes: novas execuções atualizam o comentário existente em vez de criar um novo comentário para cada commit.

## ZAP DAST

O nome visual do workflow é `ZAP DAST` (anteriormente `OWASP ZAP`). O caminho `owasp-zap.yml` permanece estável. O badge nos READMEs indica o estado operacional do workflow; o resultado de segurança deve ser consultado no relatório consolidado, pois `ALERTS` em modo informativo pode coexistir com uma execução bem-sucedida.

O [workflow independente](workflows/owasp-zap.yml) executa domingo às 05:00 UTC e manualmente na `main`. Os jobs de frontend e backend público são passivos e limitados a métodos e rotas explícitos; o active scan usa somente o host de Functions descartável em rede Docker interna. Não há gatilho por PR, push, deploy ou release. A seleção manual vazia e refs diferentes de `main` falham antes do checkout. Os relatórios sanitizados ficam em artifacts por 7 dias. Consulte o [runbook](../docs/security/owasp-zap.md) e a ADR 0028 Proposed.

O agendamento usa `site_role=canonical` e `backend_second_role=none`. Uma execução manual pode escolher explicitamente `legacy` ou `destination` para o frontend e um segundo Origin apenas na origem Azure direta após aprovação do CORS correspondente. O gateway canônico recebe quatro GET/OPTIONS e a origem direta oito por padrão (doze com Origin adicional), com teto total de dezesseis. A seleção não segue redirects nem autoriza uma baseline pública sem aprovação operacional separada. O diagnóstico versionado preserva somente campos sanitizados por ocorrência e distingue alerta de falha operacional. O schema 3 registra papel de destino e códigos fechados de falha por fase, sem registrar credenciais ou respostas brutas.

## Princípios de segurança e manutenção

Os workflows seguem algumas regras comuns:

- permissões do `GITHUB_TOKEN` são mantidas no menor escopo necessário para cada job;
- actions novas devem ser fixadas por SHA sempre que possível;
- checks usados como gates de PR não dependem de filtros de caminho que poderiam impedir a emissão do status obrigatório;
- runs anteriores do mesmo contexto são cancelados quando isso é seguro, reduzindo consumo desnecessário de runner;
- workflows que precisam escrever no repositório mantêm essa permissão explícita e limitada ao caso operacional;
- automações de conteúdo devem preferir branch + Pull Request em vez de push direto para a `main` protegida;
- relatórios são publicados antes do enforcement final quando isso é necessário para preservar o diagnóstico de uma falha.

### Medição de tempo e recursos da CI

[A SDD do roadmap #572](../docs/specs/issue-572-ci-cd-performance.md) descreve o protocolo de medição com `.github/scripts/measure-workflows.py`. A ferramenta consulta metadados de runs, tentativas, jobs e steps em modo somente leitura. As comparações devem fixar evento, escopo, revisão, runner, cache e cobertura. A [homologação integrada](../docs/specs/issue-578-ci-cd-integrated-validation.md) registra os checkpoints, as condições de equivalência e o rollback.

Em PR, o Lighthouse reconhece a lista nominal de manutenção de CI do seu seletor. O PWA instala o headless shell no job Chromium, conserva Firefox e WebKit e verifica os contratos independentes de engine uma vez. A suíte responsiva reutiliza o processo Chromium com contexto novo por caso de layout. Em PR de escopo comprovado, a inicialização Terraform compartilha downloads verificados apenas dentro do job e segue validando todos os roots. A prova editorial e os modos manuais integrais têm os mesmos contratos de cobertura anteriores.

## Arquivos relacionados

Além dos workflows, a automação depende destes arquivos:

- [`dependabot.yml`](dependabot.yml) — atualização agrupada de GitHub Actions, NuGet, npm e Terraform;
- [`../zizmor.yml`](../zizmor.yml) — política do scanner de segurança;
- [`../lighthouserc.cjs`](../lighthouserc.cjs) — URLs, número de runs e budgets do Lighthouse;
- [`../.pa11yci.cjs`](../.pa11yci.cjs) — configuração de acessibilidade e descoberta das páginas;
- [`scripts/render-newsletter.py`](scripts/render-newsletter.py) — renderização dos artigos;
- [`scripts/generate-newsletter-feed.py`](scripts/generate-newsletter-feed.py) — geração do RSS;
- [`scripts/sync-seo.py`](scripts/sync-seo.py) — sincronização de JSON-LD, RSS discovery e sitemap;
- [`scripts/summarize-lighthouse.mjs`](scripts/summarize-lighthouse.mjs) — resumo e comentário do Lighthouse;
- [`scripts/summarize-zizmor.mjs`](scripts/summarize-zizmor.mjs) — resumo e comentário do zizmor.

Ao alterar um workflow ou um desses arquivos de suporte, o Pull Request deve permanecer verde nos gates aplicáveis antes do merge.

A baseline RBAC atual da identidade de deploy é `Reader` no Resource Group e `Storage Blob Data Contributor` no contêiner `tfstate`; não há permissão de provisionamento concedida. A reconciliação de identidade verifica as atribuições diretas nos escopos conhecidos por pós-condições de data sources, em plano local do operador autorizado. O CI sem credenciais não comprova essa baseline efetiva. Antes do primeiro apply, revisar os papéis específicos dos recursos modelados, a separação de IAM e a aprovação do plano efetivo; ver [baseline e riscos](../infra/terraform/README.md#baseline-rbac-de-bootstrap-e-evolução).

### Azure OIDC Validation

O [workflow](workflows/azure-oidc-validation.yml) é exclusivamente manual e o job autenticado roda apenas na `main`. Reutiliza as três variáveis Azure existentes e `id-token: write`; não executa com credenciais em PRs. Valida o Resource Group, testa escrita, aquisição/liberação de lease de 60 segundos e exclusão de um blob sintético descartável em `tfstate/_validation/`, inicializa o backend remoto com OIDC e executa `terraform validate`. Não executa plan/apply/import nem publica state ou credenciais. O teste de lease não representa concorrência entre dois processos Terraform; a retenção do armazenamento pode manter versões do blob de teste. Veja [bootstrap e riscos](../infra/terraform/README.md). Após aprovação e merge, execute manualmente e registre o link na issue #139.
> **Web Push público:** a release completa lê o estado desejado de `WEB_PUSH_PUBLIC_ENABLED` e exige autorização versionada do proprietário na ADR 0025 e em `operational-go.json`; a ausência desse registro bloqueia antes do Terraform. O estado das issues #155/#156/#167 é histórico e não é usado como prova de validações técnicas. Site Only pode reconciliar campanhas após publicação, sem alterar IaC, backend, inscrições públicas ou contratos protegidos. Consulte [o runbook atual](../docs/release-workflows.md).

### Elegibilidade Editorial Only (#350)

O componente `.github/scripts/editorial-release.py` classifica editorial/site/full/blocked por SHA da main protegida, publicação Pages e release correspondentes, baseline Full e histórico first-parent. Reproduz cada PR editorial same-repo em clone local descartável, com geradores confiáveis e comparação byte a byte. Não autoriza release; integração e roteamento estão implementados nas #353/#354, com homologação pendente. Veja a [spec #350](../docs/specs/issue-350-editorial-release-eligibility.md).

### Web Push: build único e no-work (#351)

Em enqueue, o workflow reutilizável compila uma vez sem OIDC, verifica manifesto SHA-256 vinculado à revisão/run/attempt em cada consumidor e preserva os logins segregados e gates. Prepare reconcilia estado durável mesmo sem artigo novo; apenas ausência comprovada de elegíveis e pendências omite enqueue/complete. Dry-run não compila nem autentica Azure. Artefato inválido/expirado bloqueia; recuperar com execução integral autorizada. Veja a [spec #351](../docs/specs/issue-351-web-push-orchestration.md).

O despacho manual de recuperação vinculado a run, SHA e tag da publicação emite evidência v1 para tentativa única ou v2 para múltiplas tentativas. Exige aprovação própria, publicação efetiva e ausência comprovada de pendências ao encerrar o enqueue. A prova valida cada tentativa e admite progressão cronológica da falha entre jobs Web Push. Consulte a [spec #378](../docs/specs/issue-378-web-push-recovery.md).

Full, Site Only e Editorial Only verificam os bytes públicos do Service Worker, catálogos e páginas autorais elegíveis antes da tag. O Web Push reutiliza o verificador e repete leituras transitórias dentro de um prazo fixo. A prova independente da GitHub Release permite que o smoke bloqueie antes dos metadados. [Runbook #483](../docs/release-workflows.md#recuperar-o-web-push-da-1200-483)

### IndexNow incremental (#352)

O workflow reutilizável mantém `mode=submit` e `scope=full` por padrão. Editorial Only informa base_sha/base_deployment_id do preflight e tag/SHA publicados; o seletor verifica deployments/releases, ancestralidade e diff, envia somente URLs canônicas afetadas, inclusive remoções/feed. Fallback full explícito apenas para impacto incerto com prova íntegra; ausência/ambiguidade bloqueia. No-change não chama endpoint. Aprovação central, ownership HTTPS e retries limitados preservados; falha pós-publicação é visível e não desfaz Pages. Consulte a [spec #352](../docs/specs/issue-352-indexnow-incremental.md).

### Editorial Only (#353)

`deploy-editorial.yml` integra classificação #350, nove gates, aprovação release-dev, cache-only de PDFs, montagem integral, Pages/smoke por hashes, tag/release e pós-processamento #351/#352. Compartilha lock de produção sem cancelamento ativo. Miss ou invalidez do cache bloqueia antes de Pages; Site Only aprovado permanece alternativa. Recuperação explícita de pós-release exige nova aprovação e evidência durável do run original, sem redeploy. Veja a [spec #353](../docs/specs/issue-353-editorial-only-workflow.md). Roteamento integrado na #354; homologação integral pendente.

### Roteamento editorial (#354)

O reconciliador sinalizado por PR fechado/importadores ou cron horário prova SHA, baseline, diff acumulado, origem e gates, consulta os três perfis, sonda cache PDF somente leitura e revalida plano antes de solicitar Editorial Only ou Site Only (patch, expected_sha, modo Web Push derivado). Full apenas diagnóstico. Requisição não equivale à aprovação; receipt exato e histórico evitam retries implícitos. Retry_sha é explícito e exige main exata; falha pós-publicação admite recovery #353 somente com prova e nova aprovação, ou bloqueia para reconciliação manual. Consulte [spec #354](../docs/specs/issue-354-editorial-routing.md).

### Validação integrada (#355)

Consulte [matriz, benchmark e rollback](../docs/specs/issue-355-integrated-validation.md). O marcador `Record trusted main audit coverage` exige cobertura Lighthouse comprovada na main protegida e tentativa exata; sem marca, full. O teste integrado do Site validation usa fixtures e mocks, sem deploy ou envio. Checkout, CI e benchmark equivalentes pendentes não são aprovações. A #356 reserva a abertura do PR.

### Secret Scanning de logs

O scanner central mantém as regras padrão do Gitleaks. O [PR central #102](https://github.com/rodri-oliveira-dev/.github/pull/102) acrescenta classificação posterior ao scan para correspondências exatas de metadados públicos previamente verificados em logs de release. O [PR central #104](https://github.com/rodri-oliveira-dev/.github/pull/104) vincula as exceções aos pares exatos de caminho e ID do workflow de origem, não ao nome de exibição da execução. Os demais achados continuam bloqueantes. Consulte o [contrato fixado](https://github.com/rodri-oliveira-dev/.github/blob/312f42b4052c8a321706d655317765ee50e9ce1f/docs/workflow-log-secret-scanning.md).
