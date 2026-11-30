# Automação e GitHub Actions

Este diretório concentra a automação de CI, qualidade, segurança e manutenção do portfólio.

A estratégia é manter o site estático simples, mas protegido por verificações automatizadas que cubram integridade do conteúdo, acessibilidade, segurança dos workflows, qualidade percebida, saúde de links externos e manutenção das próprias GitHub Actions.

## Instruções para agentes e skills

Agentes que modificam este repositório devem seguir o `AGENTS.md` da raiz, incluindo a regra obrigatória de atualizar `sitemap.xml` (datas `lastmod` das URLs afetadas) em toda mudança efetiva do site. As instruções especializadas ficam em `.github/skills/`, cobrindo SEO, idiomas, serviços, estudos de caso, acessibilidade, importação de conteúdo, WebMCP, currículo e workflows. Mudanças somente em documentação interna não alteram artificialmente o sitemap.

## WebMCP experimental (pt-BR, en e es-419)

A integração com agentes de navegador é feita por módulos JavaScript locais, somente leitura, sem backend. O registro das ferramentas depende de `document.modelContext` e de contexto seguro; navegadores sem suporte continuam usando o site normalmente.

- [Guia WebMCP em português](../docs/webmcp.pt-BR.md)
- [WebMCP guide in English](../docs/webmcp.en.md)
- [Guía de WebMCP en español](../docs/webmcp.es-419.md)
- Teste versionado: `node --test .github/scripts/test-webmcp.mjs` (executado automaticamente no gate `Site validation`).
- Teste de serviços: `node --test .github/scripts/test-webmcp-services.mjs` cobre os quatro contratos de serviços, paridade editorial PT-BR/EN/ES-419, rotas, simulação do registro e bfcache no mesmo gate.
- Publicação: `deploy-pages.yml` verifica os módulos JavaScript no artefato estático, sem configurar token experimental.

Nas páginas de serviços, o WebMCP adiciona quatro ferramentas somente de leitura às seis ferramentas gerais, totalizando dez ferramentas. Em outras páginas permanecem seis. As três versões (português, inglês e espanhol latino-americano) registram ferramentas WebMCP em navegadores compatíveis. A ativação em navegador de teste e a diferença entre CI com mocks e teste real estão descritas nos guias.

## Agent Readiness estático

Os contratos públicos em `.well-known` são gerados a partir de `.github/agent-readiness.json` e das cinco skills públicas por `.github/scripts/sync-agent-readiness.py`. O gate `Site validation` valida frontmatter, digests, referências, ARD v0.91, Poppy v1.0, Content Signals e drift determinístico. O assembly inclui `.well-known` na allowlist do Pages sem publicar `.github/skills` ou `.agents/skills`. Consulte [a documentação de Agent Readiness](../docs/agent-readiness.md) e a [ADR 0021](../docs/adr/0021-publicar-contratos-estaticos-agent-readiness.md).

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
| Azure OIDC Validation | [`azure-oidc-validation.yml`](workflows/azure-oidc-validation.yml) | Manual, somente `main` | Validar autenticação OIDC, acesso ao Resource Group, backend remoto e Blob Lease descartável |
| Site validation | [`site-validation.yml`](workflows/site-validation.yml) | Pull Request, push em `main` e manual | Validar HTML, links, ortografia e workflows |
| Release and Deploy | [`deploy-pages.yml`](workflows/deploy-pages.yml) | CI em PR/push; release manual em `main` | Coordenar workload, Function, Pages, tag, release e pós-release no mesmo SHA |
| Release and Deploy (Site Only) | [`deploy-site.yml`](workflows/deploy-site.yml) | Manual em `main` | Publicar apenas site/PDFs, tag, release, IndexNow e evidência Web Push dry-run, após provar ausência de mudanças protegidas |
| SEO validation | [`seo-validation.yml`](workflows/seo-validation.yml) | Pull Request, push em `main` e manual | Validar JSON-LD, sitemap, RSS discovery e consistência dos artefatos SEO |
| Accessibility | [`accessibility.yml`](workflows/accessibility.yml) | Pull Request, push em `main` e manual | Aplicar verificações automatizadas de WCAG 2 AA |
| GitHub Actions security | [`actions-security.yml`](workflows/actions-security.yml) | Pull Request, push em `main` e manual | Auditar a segurança da automação com zizmor |
| Lighthouse CI | [`lighthouse.yml`](workflows/lighthouse.yml) | Pull Request, diário às 21h de São Paulo e manual | Medir Performance, Accessibility, Best Practices e SEO |
| External link health | [`external-link-health.yml`](workflows/external-link-health.yml) | Semanal, manual e quando o próprio workflow muda em PR | Detectar link rot com uma verificação externa mais tolerante |
| Import newsletter article | [`import-newsletter-article.yml`](workflows/import-newsletter-article.yml) | Manual | Importar metadados e atualizar catálogo, homepage, RSS, JSON-LD e sitemap via Pull Request |
| Sync newsletter articles | [`sync-newsletter-articles.yml`](workflows/sync-newsletter-articles.yml) | Manual, somente fallback | Reconciliar manualmente os artefatos da newsletter caso necessário |
| Sync DEV Community articles | [`sync-devto-articles.yml`](workflows/sync-devto-articles.yml) | Diário e manual | Sincronizar os artigos em inglês a partir do DEV Community |
| Sync Hashnode articles | [`sync-hashnode-articles.yml`](workflows/sync-hashnode-articles.yml) | Diário e manual | Sincronizar os artigos em espanhol a partir do Hashnode |
| Notify IndexNow | [`indexnow.yml`](workflows/indexnow.yml) | Chamado por Release and Deploy após sucesso | Notificar mecanismos compatíveis com IndexNow sobre URLs publicadas |
| Reconcile Web Push notifications | [`reconcile-web-push.yml`](workflows/reconcile-web-push.yml) | Manual; dry-run padrão | Recuperar campanhas da última publicação efetiva sem repetir Terraform, backend ou Pages |
| Web Push - Manual Test | [`web-push-manual-test.yml`](workflows/web-push-manual-test.yml) | Manual, somente `main`, Environment protegido | Diagnosticar um único dispositivo designado sem release, deploy ou Terraform |
| Optimize Open Graph image | [`optimize-og-image.yml`](workflows/optimize-og-image.yml) | Push específico em `main` e manual | Gerar e validar o WebP e propor a atualização via Pull Request |

## Currículo HTML e PDF

Os currículos estão em [`../curriculo/index.html`](../curriculo/index.html), [`../en/resume/index.html`](../en/resume/index.html) e [`../es/curriculo/index.html`](../es/curriculo/index.html), com CSS compartilhado em [`../curriculo/curriculo.css`](../curriculo/curriculo.css). Cada botão de download aponta para `rodrigo-de-oliveira.pdf` na rota do idioma ativo.

O workflow [`deploy-pages.yml`](workflows/deploy-pages.yml) instala uma única vez Playwright/Chromium, produz os três PDFs A4 a partir dos HTMLs e do CSS e publica um único artifact com o site inteiro. Em Pull Requests, os PDFs são gerados, têm conteúdo, ordem de leitura e paginação validados e ficam disponíveis em um artifact de prévia, mas não são publicados. Merges na `main` não publicam. Somente o acionamento manual em `main` publica HTMLs e PDFs juntos, sem criar commits de binários na branch protegida.

**Configuração necessária:** em **Settings → Pages → Build and deployment → Source**, selecionar **GitHub Actions**. Sem essa configuração, o deploy nativo por branch pode publicar antes da release; o fluxo manual recusa executar. O ambiente `github-pages` deve permitir deploy somente da `main`. Essa opção substitui o deploy anterior direto da branch; por isso, o workflow publica o site estático completo e não apenas o PDF.

O gerador está em [`scripts/generate-resume-pdf.mjs`](scripts/generate-resume-pdf.mjs). Os PDFs não são mantidos como fonte no Git; o conteúdo editável são os três HTMLs e o CSS compartilhado.

As três versões são URLs canônicas indexáveis (`/curriculo/`, `/en/resume/` e `/es/curriculo/`) com metadados localizados, JSON-LD `ProfilePage`/`Person`/`BreadcrumbList`, `hreflang` recíproco, sitemap e notificações IndexNow. Cada homepage aponta para o currículo correspondente. As verificações de SEO, HTML, ortografia, Lighthouse e WCAG cobrem as três páginas.


## Release e publicação manual

### Autorização humana única

O fluxo normal de `Release and Deploy` publica no preflight um resumo sanitizado e aguarda exatamente um job `release_approval` no Environment `release-dev` antes do Terraform. Esse Environment não possui credenciais Azure; os Environments `terraform-dev`, `diagnostics-dev`, `functions-dev`, `web-push-notifications-dev` e `github-pages` continuam segregando identidades, variables, secrets e branch policies sem repetir a aprovação humana na release coordenada.

Diagnostics Apply, site-only, reconciliação Web Push em modo `enqueue` e teste manual são entradas mutáveis independentes e possuem seu próprio gate único. Workflows reutilizáveis verificam pela API de Deployments o `release-dev` bem-sucedido do mesmo run e SHA da execução; rejeição, cancelamento, falha ou chamada direta sem essa evidência bloqueiam a mutação. Planos, dry-runs e probes somente leitura não exigem aprovação. Baseline, migração coordenada, rollback e recuperação pós-release devem permanecer em registro operacional restrito.

**Publicação somente do site:** em **Actions → Release and Deploy (Site Only) → Run workflow**, selecionar `main` e o incremento SemVer. O workflow completo permanece inalterado. O preflight exige a última release completa bem-sucedida com evidência dos jobs e smoke do backend, ancestralidade e diferenças permitidas entre a revisão implantada e a main, além de todos os quality gates existentes. Alterações em backend, IaC, contratos Web Push protegidos (incluindo `sw.js`) ou caminhos não classificados exigem a release completa. Não há Apply nem credenciais Azure; Web Push somente em dry-run. Ambos compartilham a fila `production-release` e o Environment `github-pages`. Em caso de bloqueio, não contornar o gate: usar Release and Deploy. Se a main avançar antes do deploy, iniciar nova execução; tag/release exigem evidência de publicação não superada.

O fluxo exclusivo mantém paridade com o trecho de frontend da release completa para Node 24, Playwright 1.65.0, PDFs localizados, montagem por `assemble-site.py`, Actions pinadas de Pages, publicação, SemVer, tag imutável, GitHub Release e IndexNow. Suas divergências intencionais são controles adicionais: baseline da última release completa, revalidação imediatamente antes do deploy, evidência Pages antes dos metadados, smoke ampliado dos contratos públicos e Web Push estritamente em dry-run. O job final `release_result` usa `always()` e rejeita qualquer falha, cancelamento ou skip entre preflight, aprovação, build, Pages, smoke, tag, Release, IndexNow e evidência Web Push; ele não reverte uma publicação já concluída.

| Classificação site-only | Exemplos | Decisão |
| --- | --- | --- |
| Conteúdo e recursos públicos | `notificacoes/`, `privacidade-web-push/`, CSS, imagens e catálogos `.well-known` | Permitidos pela allowlist explícita/prefixos públicos existentes |
| Testes e validações somente frontend | testes PWA/browser e workflows de site, PWA, SEO, Lighthouse e acessibilidade listados individualmente | Permitidos por nomes exatos; novos caminhos continuam bloqueados |
| Contratos Web Push no navegador | `assets/js/web-push*.mjs` e `docs/contracts/web-push*` | Protegidos; exigem release completa |
| Política do service worker | `sw.js` | Protegida; exige release completa |
| Backend, IaC, identidade e caminhos desconhecidos | `backend/`, `infra/`, workflows/scripts da release completa e arquivos não classificados | Bloqueados em modo fail-closed |

Uma liberação futura de hotfix browser-side deve substituir o bloqueio por prefixo por uma classificação semântica revisada: implementação local sem mudança de endpoint, payload, consentimento, privacidade, cache ou compatibilidade poderia ser elegível; configuração, contratos, segurança e política do service worker continuariam protegidos. Essa proposta não está aprovada nem implementada: ampliar a allowlist de `web-push*` ou `sw.js` requer decisão humana explícita e atualização da ADR-0012.

O workflow `Release and Deploy` implementa a sequência coordenada definida na ADR 0012: preflight e gates automáticos → aprovação humana única em `release-dev` → plano/apply do workload Terraform → plano/apply de diagnostics → pacote, deploy e health check da Function → build do site/PDFs → deploy e smoke do Pages → tag → GitHub Release → IndexNow e reconciliação Web Push. A validação anterior ao gate exige as confirmações e os kill switches versionados e revalida os gates de privacidade antes da mutação. Testes físicos e observação do uso real pertencem à janela posterior à release e são registrados fora da documentação pública. Push e Pull Request executam somente build, testes e validações, sem credenciais Azure nem publicação.

O pós-release Web Push reutilizável recebe o SHA fixado pelo preflight e o valida contra o último deployment bem-sucedido do Pages e uma GitHub Release publicada para a mesma tag. O default `dry-run` não solicita OIDC nem escreve na Azure. `enqueue` exige #155/#156/#167 fechadas, confirmação `ENQUEUE`, switches explícitos, evidência do gate `release-dev` no mesmo run e o Environment de identidade `web-push-notifications-dev`. A identidade coordenadora fica restrita ao container Cosmos; a identidade de enqueue recebe somente `Storage Queue Data Message Sender` na fila `web-push-campaigns`. Falha desse estágio ocorre depois da publicação e não remove Pages, tag ou Release.

`Reconcile Web Push notifications` resolve o mesmo registro durável da publicação e chama apenas esse pós-release. Ele não contém jobs de Terraform, Function deploy ou Pages. Claims Cosmos, ETags, lease, três tentativas, backoff limitado e máximo de 25 campanhas por rodada tornam replay e concorrência recuperáveis; duplicação de mensagem ainda é possível entre enqueue e persistência do resultado, portanto o contrato não é exactly-once.

1. Aguarde no SHA da `main` os gates obrigatórios de site, acessibilidade, segurança de Actions, SEO, ADR, Terraform e o CI de `Release and Deploy` disparado por push.
2. Na primeira implantação, execute antes o modo `bootstrap_foundation_only=true`, com `APPLY`, sem destruição, first deploy ou rollback; esse modo para após a infraestrutura base, sem Function App, Pages, tag ou release. Configure IAM de runtime e VAPID conforme o [runbook](../infra/terraform/README.md#primeiro-provisionamento-em-duas-fases-149). Para a release completa, em **Actions → Release and Deploy → Run workflow**, selecione `main`, o incremento SemVer e informe `APPLY`. Selecione exatamente um modo de recuperação: `allow_first_backend_deploy=true` somente na primeira publicação, ou o run ID de uma release anterior bem-sucedida cujo pacote será usado em rollback.
3. Após a aprovação única em `release-dev`, o Environment `terraform-dev` fornece a identidade ao job de plano/apply. O workflow cria um plano efêmero, publica somente endereços, ações e fingerprint, bloqueia exclusões/substituições sem o input explícito e aplica exatamente o arquivo validado, sem replan. O root de reconciliação de identidade nunca é aplicado. `diagnostics-dev` segue o mesmo padrão em identidade, State e job separados; a allowlist do manifesto impede recursos e ações inesperados.
   As variables não secretas `SITE_PUBLIC_ORIGIN` e `SITE_ADDITIONAL_ORIGINS` desse Environment são obrigatórias; o último valor é um array JSON, inicialmente `[]`. O Terraform usa ambas para CORS nativo e validação de origem do backend. Após o apply, o job lê `sites/config/web` e falha se a allowlist persistida ou `supportCredentials=false` divergir.
4. O Environment `functions-dev` usa identidade OIDC de deploy separada. O pacote inclui manifesto com SHA e checksum, fica retido por 90 dias e um rollback só aceita pacote íntegro de um commit ancestral. Falha de health preserva a execução como falha mesmo quando o rollback recupera o serviço.
   O smoke do backend verifica GET com todas as origens autorizadas, VAPID, preflights POST/DELETE reais, ausência de wildcard/credenciais/cabeçalhos duplicados, origens negadas e proteção administrativa. A falha bloqueia `build` e o Pages; o rollback do backend continua disponível, mas não reverte o CORS no Terraform. Consultar o [runbook](../docs/privacy/web-push/cors-domain-transition.md).
5. O Pages é montado por allowlist; `backend`, `infra`, `.github`, `.agents`, arquivos Terraform e configurações locais não entram no artifact. Tag e release são idempotentes e só ocorrem após os dois smoke tests.

Use **Re-run failed jobs** apenas enquanto o SHA selecionado continuar sendo a ponta da `main`. O workflow nunca move tag, não reaplica um manifesto Terraform diferente e não aceita pacote de rollback de uma linha divergente. Não há rollback automático de infraestrutura: uma reversão exige novo código Terraform, revisão, plano e aprovação.

Configuração externa necessária para a #149: Pages com source `GitHub Actions`; Environments `terraform-dev`, `functions-dev` e `github-pages` protegidos e restritos à `main`; credenciais federadas com subjects imutáveis próprios; RG de State existente `rg-portfolio-push-dev` preservado; RG de workload `rg-portfolio-push-workload-dev` criado manualmente; permissões mínimas derivadas e validadas para provisionamento e deploy; papéis de dados do runtime e secrets VAPID configurados entre as duas fases; RBAC de deploy no recurso criado antes de aprovar `functions-dev`. Campanhas, inscrições públicas e envio permanecem desabilitados. Consulte a [ADR 0012](../docs/adr/0012-controlar-publicacao-por-release-manual.md).

## Quality gates

### SonarQube Cloud

O [workflow SonarQube Cloud](workflows/sonar.yml) é chamado por [Site validation](workflows/site-validation.yml) em PRs para main, pushes em main e despacho manual em main, condicionado à ativação explícita, confiança do PR e sucesso dos testes de produto. O job de testes JavaScript gera LCOV uma vez e o scanner consome o artefato da mesma execução. Os demais checks continuam independentes; forks e Dependabot não recebem o token. O [workflow de sincronização](workflows/sonar-quality-issues.yml) é manual e opt-in. Consulte a [configuração, ativação e limites](../docs/sonarcloud-integration.md) e a [ADR 0013](../docs/adr/0013-sonarqube-cloud-no-ci.md). Não adicionar o check obrigatório antes da validação end-to-end.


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

- `index.html` e `en/index.html` possuem RSS autodiscovery, sem atribuir uma tradução inexistente à homepage espanhola;
- as três homepages e todos os estudos possuem canonical própria e alternates recíprocos `pt-BR`, `en`, `es` e `x-default`;
- o JSON-LD estruturado permanece válido e consistente;
- os estudos de caso reutilizam os `@id` canônicos de `Person` e `WebSite`, identificam a página principal e mantêm uma identidade estável para o repositório descrito como `SoftwareSourceCode`;
- `sitemap.xml` contém exatamente as 22 URLs indexáveis (incluindo três serviços), sem duplicação, e possui `lastmod` para todas elas;
- os cinco slugs de estudos de caso existem nos três idiomas;
- a geração de `lastmod` preserva datas versionadas para páginas sem alteração, sem depender do dia em que o runner executa;
- executar [`scripts/sync-seo.py`](scripts/sync-seo.py) não produz diferenças não commitadas.

Esse último ponto funciona como um gate de drift: se catálogo, homepage, dados estruturados ou sitemap ficarem fora de sincronia, o Pull Request falha antes do merge.

### Accessibility

O check `WCAG 2 AA accessibility` é publicado em todos os PRs. O job sempre executa os testes unitários do seletor de impacto e compara os SHAs do PR via Git (three-dot diff, incluindo exclusões e os dois caminhos de renomes). Quando todos os arquivos alterados pertencem à lista conservadora de entradas internas (por exemplo Terraform, documentação interna e workflows de infraestrutura), registra sucesso sem instalar Pa11y, iniciar servidor ou executar navegador. Qualquer entrada desconhecida, alteração de site, dependência compartilhada, configuração ou ferramenta da auditoria exige a suíte completa. Contexto ausente ou falha de comparação também exige auditoria completa. Em todo push para `main` e em execução manual a suíte completa continua obrigatória, independentemente do diff. Não há filtro de paths no gatilho nem alteração de thresholds; o resumo explicita quando não houve scan. O seletor e seus testes ficam em `scripts/select-accessibility-impact.cjs` e `scripts/test-select-accessibility-impact.cjs`.


As suítes de navegador acumulam falhas de cenários independentes por rota, viewport e tipo de validação, com detalhes no log e no `GITHUB_STEP_SUMMARY`. Interações dependentes continuam interrompendo o cenário em caso de falha para evitar erros em cascata; a execução prossegue para os outros cenários. Qualquer falha mantém o código de saída diferente de zero. O resumo final indica também suítes não executadas.

Em falhas do Pa11y, `diagnose-rendered-contrast.cjs` registra `violations` e `incomplete` separadamente, incluindo dados dos checks do axe. As suítes de navegador subsequentes executam mesmo se uma anterior falhar, desde que o servidor local tenha iniciado; o job continua bloqueante e o threshold do Pa11y permanece zero.

O contraste textual renderizado é verificado pelo axe no Pa11y CI sem exclusão global de `color-contrast`. O teste de tokens permanece complementar; casos inconclusivos (por exemplo, gradientes e imagens) e contraste não textual exigem avaliação adicional.

A suíte `scripts/test-accessibility-adaptations.cjs` complementa Pa11y com regressões de ampliação de fonte, reflow, espaçamento de texto e árvore AX do Chromium. Não substitui zoom nativo ou testes com leitores de tela.

O [`accessibility.yml`](workflows/accessibility.yml) sobe o site em um servidor HTTP local e executa Pa11y CI contra as três homepages, currículos e páginas de serviços, além de todos os estudos de caso e das três páginas de fallback offline em português, inglês e espanhol. A avaliação direta do fallback não substitui testes do fluxo offline com service worker.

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

O [`lighthouse.yml`](workflows/lighthouse.yml) sobe o site localmente e executa Lighthouse CI contra `/`, `/en/`, `/es/`, os três currículos, as três páginas de serviços e todos os estudos de caso trilíngues descobertos.

Em Pull Requests, o seletor incremental compara a branch com a base, considera arquivos adicionados, modificados, renomeados e excluídos e percorre as dependências locais referenciadas por HTML, CSS e JavaScript. Cada página afetada é medida duas vezes. Recursos compartilhados selecionam todas as páginas dependentes; mudanças na configuração ou nos scripts do Lighthouse, falhas na comparação e impactos incertos provocam uma auditoria completa. Alterações apenas internas mantêm o check obrigatório verde sem iniciar o navegador.

Às 21h de São Paulo (`0 0 * * *` em UTC) e em execuções manuais, todas as páginas são medidas três vezes a partir da branch padrão. Em todos os modos, os valores usados para os gates são agregados pela mediana. Os relatórios JSON e HTML ficam disponíveis como artifact por um dia, inclusive quando o quality gate falha.

Os budgets estão definidos em [`../lighthouserc.cjs`](../lighthouserc.cjs):

| Categoria | Threshold | Enforcement |
| --- | ---: | --- |
| Performance | 80% | Warning |
| Accessibility | 100% | Blocking |
| Best Practices | 95% | Blocking |
| SEO | 95% | Blocking |

O audit `robots-txt` é a única exceção: o Lighthouse 13.0.3 ainda trata a diretiva oficial `Content-Signal` como erro. A configuração o exclui do score, enquanto `test_agent_readiness.py` mantém validação bloqueante da política exata, de `Allow: /` e do sitemap canônico. O threshold SEO e os demais audits não são reduzidos.

Em Pull Requests, o workflow mantém um único comentário atualizado com os scores das homepages e de todos os estudos de caso, os thresholds e o resultado de cada gate.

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

As automações preservam os idiomas de publicação: newsletter/LinkedIn renderiza PT-BR em `index.html`, DEV Community renderiza EN em `en/index.html` e Hashnode renderiza ES-419 em `es/index.html`. Cada fluxo valida que os catálogos e feeds dos outros idiomas não foram alterados; somente metadados SEO compartilhados e determinísticos podem ser atualizados. Não há tradução automática nem equivalência entre artigos externos.

### Sync Hashnode articles

O [`sync-hashnode-articles.yml`](workflows/sync-hashnode-articles.yml) consulta diariamente o RSS público de **Arquitectura en Código**, na mesma frequência diária da integração DEV Community, e também aceita `workflow_dispatch`.

O fluxo:

1. baixa e valida RSS 2.0 ou Atom com a biblioteca padrão do Python;
2. aceita somente URLs HTTPS de `rodri-oliveira-dev.hashnode.dev`;
3. normaliza, deduplica e ordena título, URL, descrição, data e tags em `assets/data/hashnode-articles.json`;
4. preserva o último catálogo válido se o feed estiver vazio, indisponível ou sem itens válidos;
5. renderiza até quatro artigos entre os marcadores `HASHNODE_ARTICLES` de `es/index.html`;
6. sincroniza RSS autodiscovery, JSON-LD e sitemap;
7. encerra sem commit quando não existe diff;
8. caso haja mudança, cria ou atualiza a branch e o único PR `automation/sync-hashnode-articles`, executa os quality gates e deixa o merge para revisão manual.

Para executar manualmente, abra **Actions → Sync Hashnode articles → Run workflow**. Para investigar falhas, confira primeiro o passo de download/validação do RSS, depois o resumo do job e o diff do PR. HTTP 403 geralmente indica bloqueio ao cliente do feed; resposta vazia, XML inválido, data inválida ou URL de outra origem encerram a execução sem apagar o catálogo vigente.

Ao adicionar outra fonte no futuro, mantenha um catálogo e marcadores exclusivos por idioma, valide esquema/host HTTPS antes de qualquer escrita, preserve o último estado válido e limite o workflow aos artefatos editoriais sob sua responsabilidade.

O resultado detalhado da recuperação de metadados também é escrito no Job Summary.

### Sync newsletter articles

O [`sync-newsletter-articles.yml`](workflows/sync-newsletter-articles.yml) não possui mais execução agendada. O cron diário foi removido porque o [`import-newsletter-article.yml`](workflows/import-newsletter-article.yml) passou a cobrir integralmente a necessidade de atualização da newsletter e dos artefatos SEO no momento da importação.

O workflow permanece disponível somente por `workflow_dispatch` como mecanismo manual de reconciliação/fallback. Ele pode ser usado caso seja necessário regenerar a homepage, o RSS, o JSON-LD ou o sitemap a partir do catálogo persistido sem importar um novo artigo.

Quando executado manualmente, ele:

1. renderiza os quatro artigos mais recentes na homepage;
2. regenera o RSS;
3. sincroniza os metadados SEO e o sitemap;
4. valida o conteúdo gerado;
5. encerra sem alteração quando todos os artefatos já estão atualizados;
6. quando existe drift, cria ou atualiza a branch `automation/sync-newsletter-articles` e abre o Pull Request correspondente.

Essa separação mantém uma ferramenta de recuperação operacional sem consumir runners diariamente para uma reconciliação que o fluxo principal já garante.

#### Token das automações com Pull Request

Os workflows de importação, sincronização e otimização da imagem Open Graph usam o `GITHUB_TOKEN` com permissões explícitas de `contents: write` e `pull-requests: write` quando nenhum token dedicado é configurado.

O GitHub pode exigir aprovação manual para iniciar os workflows de um Pull Request criado ou atualizado pelo próprio `GITHUB_TOKEN`. Para permitir que esses gates sejam iniciados automaticamente, pode ser configurado o secret opcional `AUTOMATION_PR_TOKEN`, contendo um token dedicado com acesso mínimo ao repositório para conteúdo e Pull Requests.

Quando `AUTOMATION_PR_TOKEN` existe, ele é preferido. Caso contrário, os workflows usam `github.token` como fallback e informam essa condição no Job Summary.

### IndexNow

O [`indexnow.yml`](workflows/indexnow.yml) é chamado somente após deploy e GitHub Release bem-sucedidos. A execução usa o sitemap do mesmo SHA publicado e inclui o RSS. Como uma release pode acumular vários PRs, a submissão inclui todas as URLs do sitemap em vez de usar o diff do último push. Não há agendamento independente nem notificação por merge. Em falha, reexecute o job de notificação.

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

O [`dependabot.yml`](dependabot.yml) mantém as GitHub Actions, os pacotes NuGet do backend de notificações e os providers dos cinco roots Terraform atualizados, preservando o pinning por SHA das actions.

A política é:

- verificação semanal às segundas-feiras, 09:00 em `America/Sao_Paulo`;
- GitHub Actions e NuGet: atualizações minor e patch agrupadas por ecossistema; major em PRs individuais;
- NuGet: grupo separado para security updates, quando habilitados no repositório;
- Terraform: agrupamento por nome de provider entre os cinco roots, quando as restrições de versão forem compatíveis, sem misturar providers distintos;
- limite configurado de 2 PRs de version updates por entrada de atualização (não é um limite global); security updates usam o limite separado e fixo de 10 PRs do GitHub;
- cooldown de 7 dias para version updates, sem atrasar security updates;
- commits com prefixo `ci` para actions e `build` para NuGet e Terraform.

Os PRs continuam sujeitos aos checks existentes, revisão humana e fluxo manual de release. A configuração não autoriza apply, deploy ou alteração de state; mudanças de provider devem preservar os lockfiles e os checksums multiplataforma exigidos pela CI.

A cobertura Terraform precisa ser confirmada no primeiro ciclo: o CLI fixado no repositório (1.17.2) excede a faixa documentada do Dependabot (até 1.15.x na data da revisão). Não reduzir a versão do CLI nem relaxar os gates para acomodar o bot. A descoberta dos três projetos `.csproj` no diretório configurado e a compatibilidade com a solução SLNX também devem ser confirmadas no primeiro ciclo.

Versões de ferramentas instaladas diretamente nos workflows (por exemplo, Playwright, Lighthouse CI e SDKs/CLIs) não passam a ser monitoradas apenas com esta configuração. A adoção de manifestos e lockfiles dedicados à CI requer mudança separada e validação de instalação reproduzível. O frontend permanece sem dependências NPM.

Referência: [opções do Dependabot](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference) e [ecossistemas compatíveis](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories).

## Relatórios em Pull Requests

Três workflows publicam feedback diretamente na conversa do PR:

| Workflow | Marcador do comentário | Conteúdo |
| --- | --- | --- |
| Lighthouse CI | `<!-- lighthouse-ci-report -->` | Scores e status dos quality gates |
| GitHub Actions security | `<!-- zizmor-security-report -->` | Findings e status do security gate |
| External link health | `<!-- external-link-health-report -->` | Contagens, redirects, erros e status do link gate |

Os marcadores tornam os comentários idempotentes: novas execuções atualizam o comentário existente em vez de criar um novo comentário para cada commit.

## Princípios de segurança e manutenção

Os workflows seguem algumas regras comuns:

- permissões do `GITHUB_TOKEN` são mantidas no menor escopo necessário para cada job;
- actions novas devem ser fixadas por SHA sempre que possível;
- checks usados como gates de PR não dependem de filtros de caminho que poderiam impedir a emissão do status obrigatório;
- runs anteriores do mesmo contexto são cancelados quando isso é seguro, reduzindo consumo desnecessário de runner;
- workflows que precisam escrever no repositório mantêm essa permissão explícita e limitada ao caso operacional;
- automações de conteúdo devem preferir branch + Pull Request em vez de push direto para a `main` protegida;
- relatórios são publicados antes do enforcement final quando isso é necessário para preservar o diagnóstico de uma falha.

## Arquivos relacionados

Além dos workflows, a automação depende destes arquivos:

- [`dependabot.yml`](dependabot.yml) — atualização agrupada de GitHub Actions, NuGet e Terraform;
- [`../zizmor.yml`](../zizmor.yml) — política do scanner de segurança;
- [`../lighthouserc.cjs`](../lighthouserc.cjs) — URLs, número de runs e budgets do Lighthouse;
- [`../.pa11yci.cjs`](../.pa11yci.cjs) — configuração de acessibilidade e descoberta das páginas;
- [`scripts/render-newsletter.py`](scripts/render-newsletter.py) — renderização dos artigos;
- [`scripts/generate-newsletter-feed.py`](scripts/generate-newsletter-feed.py) — geração do RSS;
- [`scripts/sync-devto-articles.py`](scripts/sync-devto-articles.py) — catálogo e renderização da publicação inglesa;
- [`scripts/sync-hashnode-articles.py`](scripts/sync-hashnode-articles.py) — catálogo e renderização da publicação espanhola;
- [`scripts/sync-seo.py`](scripts/sync-seo.py) — sincronização de JSON-LD, RSS discovery e sitemap;
- [`scripts/summarize-lighthouse.mjs`](scripts/summarize-lighthouse.mjs) — resumo e comentário do Lighthouse;
- [`scripts/summarize-zizmor.mjs`](scripts/summarize-zizmor.mjs) — resumo e comentário do zizmor.

Ao alterar um workflow ou um desses arquivos de suporte, o Pull Request deve permanecer verde nos gates aplicáveis antes do merge.

A baseline RBAC atual da identidade de deploy é `Reader` no Resource Group e `Storage Blob Data Contributor` no contêiner `tfstate`; não há permissão de provisionamento concedida. A reconciliação de identidade verifica as atribuições diretas nos escopos conhecidos por pós-condições de data sources, em plano local do operador autorizado. O CI sem credenciais não comprova essa baseline efetiva. Antes do primeiro apply, revisar os papéis específicos dos recursos modelados, a separação de IAM e a aprovação do plano efetivo; ver [baseline e riscos](../infra/terraform/README.md#baseline-rbac-de-bootstrap-e-evolução).

### Azure OIDC Validation

O [workflow](workflows/azure-oidc-validation.yml) é exclusivamente manual e o job autenticado roda apenas na `main`. Reutiliza as três variáveis Azure existentes e `id-token: write`; não executa com credenciais em PRs. Valida o Resource Group, testa escrita, aquisição/liberação de lease de 60 segundos e exclusão de um blob sintético descartável em `tfstate/_validation/`, inicializa o backend remoto com OIDC e executa `terraform validate`. Não executa plan/apply/import nem publica state ou credenciais. O teste de lease não representa concorrência entre dois processos Terraform; a retenção do armazenamento pode manter versões do blob de teste. Veja [bootstrap e riscos](../infra/terraform/README.md). Após aprovação e merge, execute manualmente e registre o link na issue #139.
> **Web Push público (28/11/2026):** a primeira ativação usa exclusivamente `Release and Deploy`, com `enable_public_web_push=true`, `ENABLE-PUBLIC-WEB-PUSH`, modo `enqueue` e `ENQUEUE`. O preflight exige #155/#156/#167 fechadas antes do Terraform. `Release and Deploy (Site Only)` permanece para mudanças posteriores estritamente do site e não pode alterar IaC, backend ou os contratos protegidos.
