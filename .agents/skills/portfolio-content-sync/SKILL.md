---
name: portfolio-content-sync
description: >-
  Manter importação e sincronização de artigos da newsletter,
  DEV Community e Hashnode, seus catálogos JSON, HTML renderizado,
  RSS, SEO, sitemap e automações por Pull Request.
---

# Sincronização de artigos e feeds

## Canais e artefatos

- Newsletter/LinkedIn → `assets/data/newsletter-articles.json` → homepage `index.html`, `newsletter/feed.xml` e SEO.
- DEV Community e Hashnode → catálogos históricos preservados para reconciliação e Web Push.
- Markdown autoral publicado em PT-BR, EN e ES-419 → índices e feeds próprios; destaques com JSON-LD em `en/index.html` e `es/index.html`. As três homepages anunciam os feeds autorais localizados e da newsletter com rótulos distintos.
- Scripts: `.github/scripts/import-newsletter.py`, `render-newsletter.py`, `generate-newsletter-feed.py`, `generate-authorial-feeds.py` e `sync-seo.py`.

## Fluxo seguro

Para criação, tradução ou revisão material de conteúdo autoral, seguir a regra de SEO e GEO do [AGENTS.md](../../../AGENTS.md): carregar [portfolio-seo-content-strategy](../portfolio-seo-content-strategy/SKILL.md) e [portfolio-geo-visibility](../portfolio-geo-visibility/SKILL.md) antes da redação e [portfolio-seo-audit](../portfolio-seo-audit/SKILL.md) na revisão final das rotas afetadas. Conferir os índices autorais, feeds, linkagem contextual por idioma, identidade pública e artefatos de descoberta aplicáveis; registrar no PR o que foi verificado e o que não foi avaliado. Para sincronizações automatizadas de fontes externas, preservar a origem, a deduplicação e os contratos técnicos existentes, sem reescrever ou traduzir publicações importadas.

1. Reutilizar o fluxo da newsletter e a geração dos feeds autorais. O lote externo foi descontinuado conforme a [ADR 0048](../../../docs/adr/0048-concentrar-descoberta-editorial-em-artigos-autorais.md).
2. Validar URLs de origem, metadados de publicação, datas, idioma, deduplicação, limites e fallback em caso de fonte indisponível.
3. Preservar catálogos dos outros idiomas; não traduzir automaticamente nem associar artigos distintos como equivalentes.
4. Gerar HTML, RSS e JSON-LD pelos scripts versionados. Conferir que o conteúdo visível corresponde ao catálogo.
5. Executar `python3 .github/scripts/sync-seo.py` enquanto as páginas estiverem alteradas. Revisar `lastmod` das homepages impactadas; não atualizar datas das demais apenas porque a automação rodou.
6. As três homepages pertencem ao `APP_SHELL` do PWA. Depois do SEO, executar `python3 .github/scripts/pwa_revision.py --write` e validar com o mesmo script sem `--write`. Incluir `sw.js` gerado na detecção de mudanças, no artefato, no rebase editorial e no commit dos fluxos afetados, inclusive `sync-newsletter-articles.yml`. Se o rebase substituir arquivos compartilhados pela `main`, recalcular a revisão depois de renderizar o conteúdo.
7. Confirmar que a diferença de `sw.js` altera somente `CACHE_VERSION` e o mapa de hashes gerados. O Site Only aceita apenas essa revisão determinística e continua bloqueando alterações de código do worker; mudança de lógica exige release completo. Verificar o contrato com `test_editorial_publication.py` e `test_site_release.py`.
8. Preservar o padrão de branches/PRs e a ausência de push direto na `main`.

## Testes

- `python3 -m unittest discover -s .github/scripts -p 'test_sync_*articles.py'`
- `python3 -m unittest discover -s .github/scripts -p 'test_import_newsletter.py'`
- `python3 -m unittest discover -s .github/scripts -p 'test_sync_seo.py'`
- `git diff --check` e gates `Site validation`/`SEO validation`.

Uma atualização sem diff real deve terminar sem commit; não gerar `lastmod` artificial para forçar nova indexação.
