# #349 — Quality gates proporcionais

Etapa 05 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345), base feature `56323b2f6cd871254c5cf885370219e7c273a9fc`. Refinamento da [ADR 0038 Proposed](../adr/0038-propor-publicacao-editorial-incremental.md). Dependências #346, #347, #348 e #344 implementadas na branch; validações integradas pendentes, não equivalem a DoD integral.

## Inventário e contrato de proteção

Leitura de 08/12/2026: ruleset [main 23564679](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/rules/23564679) ativo, checks estritos, PR e resolução de conversas obrigatórios, sem bypass; checks Site validation, WCAG 2 AA accessibility, Lighthouse quality, zizmor security audit, SEO metadata consistency. Ruleset [Release tags 23564188](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/rules/23564188) ativo, sem bypass, impede deleção/update/non-fast-forward. O monitor wait-newsletter-checks.py exige adicionalmente ADR Guard, Terraform fmt and validate, Build and test notifications backend e Generate PDF and build static site. Os oito workflows atuais permanecem; nenhum check é publicado artificialmente ou removido. A reconciliação e preflight continuam a exigir seus resultados. Lighthouse incremental é despachado imediatamente se ausente; os sete workflows com gatilho push têm até 30 s para aparecer antes de disparar fallback de validação. Para merges cujo GITHUB_TOKEN não gera push, o reconciliador envia editorial_sha exato a backend (somente validation_only=true), Terraform (somente operation=validate) e WCAG; a prova é independente, com fallback integral. Todos os dispatches revalidam main e falha observada nunca é mascarada. Nenhuma mudança administrativa ou de ruleset necessária.

## Matriz

| Gate | Push ou dispatch editorial comprovado | Misto, desconhecido, sem evidência | PR e validation_only padrão |
|---|---|---|---|
| Site validation | Integral + schema, URL, HTML/RSS determinístico e PWA | Integral | Integral |
| SEO metadata consistency | Integral | Integral | Integral |
| Lighthouse quality | #348 incremental, baseline publicada e fallback | Full | Contrato #348 |
| WCAG 2 AA accessibility | Pa11y/axe somente home/bibliotecas afetadas; tokens, descoberta, sitemap, responsivo, teclado, adaptações e preferências integrais | Integral | [Seleção por impacto do PR](accessibility-impact-selection.md); manual padrão integral |
| zizmor e ADR Guard | Integral | Integral | Integral |
| Terraform fmt and validate | No-op explícito por evidência integral anterior e insumos idênticos | Integral | Integral |
| Build and test notifications backend | Reutilizar build/test comprovados; restore locked e auditoria de advisories atual | Integral | Integral |
| Generate PDF and build static site | Integral; PDF cache #344 se validado | Integral | Integral |

Implementação como componente equivalente `editorial-validation.py` integrado nos gates existentes, sem criar outro workflow redundante. O componente não autoriza release, não altera elegibilidade (#350), nem substitui o check SEO, o Lighthouse ou o artifact Pages. Full/Site Only de produção, approval, jobs de plan/apply, smoke, OIDC, tags e release preservados. Despacho manual e validation_only sem editorial_sha mantêm validação integral; PR não usa reutilização histórica. O modo explícito só modifica gates de CI, nunca os jobs de produção.

## Evidência e escopo

Somente primeiro attempt de push ou workflow_dispatch com editorial_sha explícito na main protegida, checkout limpo igual ao SHA do evento e main remota antes/depois da prova. Consultar até 30 runs push/dispatch do workflow exato, mais recente primeiro, no mesmo repositório/ref; evidência integral no máximo sete dias, conclusão e job/steps reais da tentativa exata, conclusão do job dentro da janela e mesmo label de runner GitHub-hosted Linux X64. Full release de produção não prova backend CI: só passar por release concluída com preflight e resultado final bem-sucedidos. Não usar run proporcional como produtor de evidência; atravessar apenas runs proporcionais explicitamente bem-sucedidos para chegar a uma execução integral original. Falha, ausência, cancelamento, origem divergente, step ausente, expiração, histórico ambíguo ou API indisponível => full; SHA/head divergente => bloqueio. Rerun => full. Limite temporal e ausência de comparação do patch efetivo do runtime são decisões conservadoras: configuração/pins/locks devem ser idênticos, tipo/label de runner igual. Advisories são dinâmicos: mesmo em reuse, instalar SDK, executar restore locked e renovar o audit de dependências; somente build/test deixam de ser repetidos. Manual/validation_only padrão e rerun continuam full. Nenhuma cadeia transitiva de no-ops.

Comparar base ancestral com head, hash SHA-256 da árvore completa de modos e blobs exceto allowlist editorial estrita. Exigir mudança de catálogo e somente modificações de arquivos regulares existentes. Qualquer outra mudança, inclusive docs, políticas, tooling, CSS/JS, dependências de backend, infra ou novos arquivos, exige full. Verificar schema, idioma, URL por fonte, data, duplicidade, história cumulativa; conferir HTML dos cards e bibliotecas e feed byte a byte com os geradores reais, limite do bloco JSON-LD, PWA hashes e template, homepage fora dos blocos gerados idêntica e sitemap apenas lastmod. SEO determinístico completo continua no workflow existente. A validação dos artefatos atuais roda também no Site validation e reprova drift. Acessibilidade seleciona URLs locais pelo diff e idiomas anterior/novo, não recebe URL arbitrária; mantém todos os demais testes e threshold zero. A primeira execução após mudança de política necessariamente é full.

Registrar modo, versão/digest da política, SHA do head e base, hashes iguais dos insumos, run/attempt/job original, paths e URLs no summary e artifact de 7 dias; ausência de artefato falha o job. Token somente leitura de Actions e contents para a prova, nenhum acesso Azure. Não usar o relatório como substituto de sucesso do gate atual. O resultado de no-op representa equivalência de insumos verificada, não execução de testes. Reverter mudanças por PR revisado ou usar manual/full; não modificar regras.

## Validação

```bash
python3 -m unittest discover -s .github/scripts -p 'test_editorial_validation.py'
python3 -B .github/scripts/editorial-validation.py validate
python3 -m unittest discover -s .github/scripts -p 'test_editorial_publication.py'
python3 -m unittest discover -s .github/scripts -p 'test_wait_newsletter_checks.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_policy.py'
python3 -m unittest discover -s .github/scripts -p 'test_site_release.py'
python3 -m unittest discover -s .github/scripts -p 'test_sync_seo.py'
python3 -m unittest discover -s .github/scripts -p 'test_pwa_revision.py'
node --test .github/scripts/test-select-lighthouse-pages.mjs
node --test .github/scripts/test-select-accessibility-impact.cjs
node --test .github/scripts/test-pa11y-editorial.cjs
git diff --check
actionlint
zizmor .github/workflows
```

Na #355/#356 validar a CI real e os três perfis, casos mistos e regressão de validation_only, sem deploy. Não afirmar redução de latência ou custo antes do benchmark comparável.
