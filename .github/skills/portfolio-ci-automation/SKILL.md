---
name: portfolio-ci-automation
description: >-
  Modificar ou revisar workflows GitHub Actions do portfólio,
  com permissões mínimas, segurança, checks obrigatórios,
  otimização de execução, deploy Pages, IndexNow e testes de CI.
---

# GitHub Actions e quality gates

## Inventário

Consultar `.github/AUTOMATION.md` e `.github/workflows/`. Os gates principais incluem `Site validation`, `SEO validation`, `Accessibility`, `Lighthouse CI` e `GitHub Actions security`. Outras automações fazem deploy do Pages, importação de conteúdo, saúde de links, IndexNow e otimização de imagens.

## Regras operacionais

1. Antes de editar um workflow, entender seus gatilhos, permissões, regras de branch, dependências e impacto nos checks obrigatórios.
2. Não remover um check obrigatório da execução de PR por filtros de `paths` sem garantir que o mesmo status seja publicado com sucesso quando o trabalho for irrelevante. Preferir um job sempre executado que faça skip lógico das tarefas custosas.
3. Seguir o padrão atual de pinning de GitHub Actions por SHA imutável; manter exceções explícitas em `zizmor.yml` e o princípio de permissões mínimas por workflow/job.
4. Não imprimir segredos, permitir execução não confiável de PR com credenciais privilegiadas, usar `pull_request_target` sem análise de ameaça ou fazer push direto à `main` protegida.
5. Não introduzir loops de automação, PRs duplicados ou commits sem diff. Em conteúdo automatizado, preservar catálogos e sincronização SEO determinística.
6. Quando o workflow gerar alterações efetivas no site, ele deve publicar no mesmo PR os artefatos associados, incluindo `sitemap.xml` e `lastmod` das URLs afetadas.
6a. Se um fluxo alterar qualquer recurso do `APP_SHELL`, gerar e validar a revisão com `pwa_revision.py` após a última renderização/etapa SEO; rastrear `sw.js` em detecção de diff, artefatos, rebase e commit. Simular o fluxo completo até o gate Site Only: uma revisão gerada sem mudança de código do worker é elegível; lógica alterada do worker permanece protegida. Cobrir os três fluxos editoriais em teste de contrato.
6b. Gates proporcionais #349 só reutilizam evidência integral de push recente da main com equivalência exata de insumos e escopo editorial gerado; manter nomes, resultados, evidência de run/attempt e fallback full. PR e validation_only preservados. Consultar `docs/specs/issue-349-proportional-editorial-gates.md`.
6c. Elegibilidade Editorial Only #350 exige publicação Pages/release confirmadas, baseline Full, diff acumulado e replay de cada PR same-repo, sem confiar em labels. Classificar somente; autorização, gates, approval e recheck continuam necessários. Consultar `docs/specs/issue-350-editorial-release-eligibility.md`.
6d. Web Push #351 usa build imutável sem OIDC, verificação de manifesto por job e no-work somente após reconciliação durável de pendências. Manter gates e segregação; dry-run sem Azure. Consultar `docs/specs/issue-351-web-push-orchestration.md`.
6e. IndexNow #352 mantém submit explícito e full default; incremental exige base publicada comprovada, diff acumulado, aprovação e SHA/tag efetivos. No-change não chama endpoint; fallback full somente explicitamente autorizado com prova íntegra. Consultar `docs/specs/issue-352-indexnow-incremental.md`.
6f. Editorial Only #353 exige SHA protegido, nove checks, aprovação por tentativa, cache-only dos três PDFs, artefato completo e smoke por hashes antes de tag/release. Miss bloqueia; recuperação pós-release exige nova aprovação e nunca redeploy. Preservar lock comum, privilégios separados e contratos Full/Site Only. Consultar `docs/specs/issue-353-editorial-only-workflow.md`.
6g. Roteamento #354 usa prova de main/diff acumulado/gates, lock do reconciliador e inventário dos três perfis; probe de cache somente leitura; dispatch único por SHA com receipt e aprovação no destino. Full nunca automático; retry_sha explícito e recovery somente comprovado; não perder pendências Web Push. Consultar `docs/specs/issue-354-editorial-routing.md`.
7. Não enfraquecer thresholds de WCAG, Lighthouse, segurança ou validação SEO para mascarar regressões. Lighthouse incremental pós-merge exige SHA exato da main, baseline publicada e ancestralidade; qualquer impacto incerto exige full. Preservar full diário/manual, check e relatórios, e não cancelar runs independentes da main.
8. Aplicar `docs/information-classification.md`: não publicar credenciais, dados de terceiros, resultados brutos de consultas autenticadas ou detalhes INTERNAL em issues, PRs, comentários, logs e artefatos. Sanitizar evidências antes da publicação e não criar arquivos temporários sensíveis no checkout.

## Verificação

- Na revisão de Azure Functions Linux, conferir que cada nome do manifesto `infra/terraform/function-switches.json` existe como atributo `[Function(...)]`, usa PascalCase alfanumérico e tem App Setting correspondente. Conferir que as rotas HTTP e Function Keys específicas foram migradas sem abrir a origem.
- Para operações administrativas excepcionais, revisar coerência entre o valor desejado Terraform, o estado efetivo, os três switches do workflow, prazo, autorização, fechamento e reconciliação. Uma release normal não pode habilitar `Notifications__ManualTestEnabled`.

- Executar `actionlint` para YAML de workflow e `zizmor` para análise de segurança, conforme suas versões/configurações em CI.
- Rodar testes unitários dos scripts modificados e `git diff --check`.
- Para mudanças no PWA, testar respostas de rede enquanto a escrita do cache está lenta, recursos sem `Content-Length`, prazo vencido de mensagens assíncronas, duas abas salvando/removendo conteúdo e recuperação de páginas em cache sem índice local. Uma resposta HTTP 200 não deve virar fallback por demora de `cache.put`; uma operação expirada não deve aparecer como sucesso tardio.
- Avaliar nomes de checks que branch protection exige e conferir jobs no PR.
- `deploy-pages.yml` (Full): PR e push executam apenas validação; publicação real exclusivamente por despacho manual protegido na main, com gates e aprovação do SHA. Estabelece a baseline Full necessária aos demais perfis.
- `deploy-site.yml` (Site Only): despacho manual protegido (inclusive solicitação pelo reconciliador), sem credenciais Azure, com baseline Full bem-sucedida, escopo elegível e aprovação própria; compartilha concorrência e contratos de build, Pages, tags e releases.
- Full e Site Only usam a Composite Action de PDFs: geração automática integral em PR sem cache de produção; na main protegida, restore exato validado ou regeneração dos três PDFs em cache miss/incompatibilidade. A preparação nativa antecede a fingerprint; Chromium só é baixado na geração.
- `deploy-editorial.yml` (Editorial Only): execução protegida por SHA, baseline Full, escopo editorial comprovado, nove checks e aprovação própria; somente cache exato dos três PDFs, sem regeneração. O probe somente leitura não gera nem salva. Antes da solicitação, cache miss pode selecionar Site Only se elegível; miss após aprovação bloqueia, sem fallback automático ou reaproveitamento de aprovação. Full nunca é despachado automaticamente.
- Em `indexnow.yml`, manter notificações alinhadas às URLs realmente públicas; IndexNow não substitui sitemap nem SEO.

Documentar na descrição do PR os gatilhos afetados, checks executados e eventuais restrições de teste local.

O workflow `Web Push - Manual Test` é exclusivamente `workflow_dispatch` na `main`, usa o Environment `web-push-notifications-dev`, OIDC e o Secret `WEB_PUSH_TEST_SUBSCRIPTION_ID`. Preservar a confirmação exata, os três kill switches, a ausência de shell interpolation dos inputs e a proibição de Terraform, deploy, tags, releases ou fallback para inscritos editoriais.

O teste manual somente pode apontar para uma inscrição do próprio controlador, sob autorização administrativa separada por execução. O consentimento editorial de visitantes não autoriza diagnóstico. Mudança material no aviso exige nova versão sincronizada em frontend, backend, fixtures, documentação e testes antes de qualquer inscrição real. A decisão direta do proprietário em 01/12/2026 substituiu o comentário GO e as rodadas manuais de evidência como gate interno; a autorização versionada está na ADR 0025 e em `operational-go.json`, conforme `docs/release-workflows.md`. Nunca inferir validação operacional apenas do fechamento das issues.

## Homologação integrada (#355)

Consultar `docs/specs/issue-355-integrated-validation.md` para matriz B01–B12, evidências, rollback e benchmark. Baseline Lighthouse exige marcador de cobertura confiável da tentativa exata. Executar suites completas, lint e diff check no checkout integral; testes de recorte e mocks não comprovam a execução real de workflows. Nunca afirmar ganho sem medidas equivalentes nem promover release para validar a implementação.
