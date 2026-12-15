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
- DEV Community e Hashnode → catálogos cumulativos em `assets/data/` → acervo externo nas páginas de publicações.
- Markdown autoral publicado em inglês e espanhol → índices, feeds próprios e destaques com JSON-LD em `en/index.html` e `es/index.html`.
- Scripts: `.github/scripts/import-newsletter.py`, `render-newsletter.py`, `generate-newsletter-feed.py`, `sync-devto-articles.py`, `sync-hashnode-articles.py` e `sync-seo.py`.

## Fluxo seguro

1. Preferir workflows existentes (`import-newsletter-article.yml`, `sync-rss-articles.yml`), sem recriar importadores paralelos. Durante a suspensão da sincronização automática externa, o lote DEV Community e Hashnode aceita apenas despacho manual na `main`. A reativação de gatilhos requer mudança versionada e revisão conforme a [ADR 0044](../../../docs/adr/0044-adotar-fonte-markdown-para-artigos-autorais.md#suspensão-temporária-da-sincronização-automática-de-dev-community-e-hashnode).
2. Validar URLs de origem, metadados de publicação, datas, idioma, deduplicação, limites e fallback em caso de fonte indisponível.
3. Preservar catálogos dos outros idiomas; não traduzir automaticamente nem associar artigos distintos como equivalentes.
4. Gerar HTML, RSS e JSON-LD pelos scripts versionados. Conferir que o conteúdo visível corresponde ao catálogo.
5. Executar `python3 .github/scripts/sync-seo.py` enquanto as páginas estiverem alteradas. Revisar `lastmod` das homepages impactadas; não atualizar datas das demais apenas porque a automação rodou.
6. As três homepages pertencem ao `APP_SHELL` do PWA. Depois do SEO, executar `python3 .github/scripts/pwa_revision.py --write` e validar com o mesmo script sem `--write`. Incluir `sw.js` gerado na detecção de mudanças, no artefato, no rebase editorial e no commit de cada um dos três fluxos, inclusive `sync-newsletter-articles.yml`. Se o rebase substituir arquivos compartilhados pela `main`, recalcular a revisão depois de renderizar o conteúdo.
7. Confirmar que a diferença de `sw.js` altera somente `CACHE_VERSION` e o mapa de hashes gerados. O Site Only aceita apenas essa revisão determinística e continua bloqueando alterações de código do worker; mudança de lógica exige release completo. Verificar o contrato com `test_editorial_publication.py` e `test_site_release.py`.
8. Preservar o padrão de branches/PRs e a ausência de push direto na `main`.

## Testes

- `python3 -m unittest discover -s .github/scripts -p 'test_sync_*articles.py'`
- `python3 -m unittest discover -s .github/scripts -p 'test_import_newsletter.py'`
- `python3 -m unittest discover -s .github/scripts -p 'test_sync_seo.py'`
- `git diff --check` e gates `Site validation`/`SEO validation`.

Uma atualização sem diff real deve terminar sem commit; não gerar `lastmod` artificial para forçar nova indexação.
