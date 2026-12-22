# Contrato de conteúdo editorial autoral

## Escopo e fontes

A fonte de artigos hospedados no site é `content/articles/<language>/<id>.md`, com diretórios `pt-BR`, `en` e `es-419`. Esses arquivos são internos e não entram no artefato Pages. O acervo de publicações importadas de DEV Community continua em `assets/data/devto-articles.json`; seus links externos, histórico e automações permanecem independentes. O mesmo vale para os catálogos LinkedIn e Hashnode. Não há migração de conteúdo entre essas fontes nesta etapa.

O validador é `.github/scripts/editorial_content.py`. A interface de leitura para geradores é `load_articles(root, published_only=True)`, que valida **todos** os arquivos e retorna somente `published`. O estado `draft` nunca deve ser passado a renderizadores de HTML, índice, busca, sitemap, RSS, WebMCP ou cache PWA. A montagem do Pages exclui `content/` por allowlist. O gate `Site validation` executa o validador, o gerador estático e seus testes.

## Front matter

O arquivo UTF-8 começa com `---` na primeira linha e fecha o front matter com outra linha `---`. São aceitos campos escalares simples ou strings JSON entre aspas duplas; `tags` é uma lista YAML com itens `  - valor`. Campos desconhecidos, repetidos, mapas, sintaxe multilinha e YAML implícito são rejeitados. Texto livre com espaços ou acentos deve usar aspas duplas JSON. O corpo Markdown após o front matter deve conter texto. Não há artigo de exemplo versionado.

| Campo | Obrigatório | Regra |
| --- | --- | --- |
| `id` | Sim | Identidade editorial global e estável, ASCII minúsculo em `a-z`, `0-9` e hífen; coincide com o nome do arquivo. Nunca reutilizar. |
| `translation_id` | Sim | Identidade estável do conjunto de traduções, mesmo formato de `id`; no máximo um artigo por idioma em cada conjunto. |
| `title` | Sim | Texto não vazio, sem espaços nas pontas. |
| `seo_title` | Não | Título completo para `<title>`, Open Graph e Twitter Cards, sem espaços nas pontas. Quando omitido, os metadados usam `title` com o sufixo do site. |
| `description` | Sim | Resumo não vazio, sem espaços nas pontas. |
| `language` | Sim | Exatamente `pt-BR`, `en` ou `es-419`; igual ao diretório. |
| `slug` | Sim | Segmento localizado em ASCII minúsculo, números e hífens; único dentro do idioma. Evitar trocar após publicação. |
| `author` | Sim | Nome autoral não vazio, sem espaços nas pontas. |
| `tags` | Sim | Lista não vazia de identificadores únicos, no mesmo formato de `id`; metadado, sem segmentar a URL. |
| `published_at` | Sim | Data ISO válida `YYYY-MM-DD`, em UTC para metadados de publicação. Para rascunho, representa a data planejada, sem publicação pública. |
| `modified_at` | Não | Data ISO válida `YYYY-MM-DD`, igual ou posterior a `published_at`; preencher quando houver revisão publicada. |
| `status` | Sim | `draft` ou `published`; apenas `published` pode ser renderizado. |
| `cover_image` | Não | Caminho local entre aspas duplas, iniciado por `/assets/` e terminado em `.png`, `.jpg`, `.jpeg` ou `.webp`, sem query; exige `cover_alt`. |
| `cover_alt` | Se houver capa | Texto alternativo não vazio, sem espaços nas pontas; não usar como legenda automática. |

## URLs e internacionalização

O [guia de publicação](../authorial-publishing.md) descreve a operação editorial. O pipeline de infraestrutura, salvamento offline, WebMCP e classificação de release está documentado em [authorial-infrastructure.md](authorial-infrastructure.md).

| Idioma | Índice | Artigo |
| --- | --- | --- |
| Português brasileiro | `/artigos/` | `/artigos/<slug>/` |
| Inglês | `/en/articles/` | `/en/articles/<slug>/` |
| Espanhol latino-americano | `/es/articulos/` | `/es/articulos/<slug>/` |

As URLs usam a origem canônica `https://rodrioliveira.com/`, sem data nem categoria. `lang` usa `pt-BR`, `en` ou `es-419`; `hreflang` usa `pt-BR`, `en` ou `es`. Canonical, metadados sociais, JSON-LD e links de tradução apontam apenas para HTML publicado. Quando uma tradução faltar ou ainda for rascunho, o seletor informa a indisponibilidade e leva ao índice do idioma escolhido. A navegação principal leva aos índices autorais. Os catálogos importados continuam alimentando a newsletter, o RSS e os fluxos editoriais conforme suas fontes.

## Geração e experiência de leitura

Instalar as versões fixadas em `.github/requirements-editorial.txt` e executar `python3 .github/scripts/render-authorial-articles.py`. O comando valida todos os Markdown, transforma somente os publicados em HTML inicial e mantém os três índices mesmo quando vazios. `--check` verifica a correspondência sem alterar arquivos; páginas geradas de artigos que voltaram a rascunho são removidas na execução normal. Arquivos públicos não gerenciados dentro das rotas editoriais causam falha. Nenhum artigo autoral está publicado nesta etapa.

O gerador usa Python-Markdown para blocos de código, tabelas, imagens, listas e citações, seguido de uma lista restrita de elementos e atributos em `nh3`. Links aceitam HTTPS, caminhos locais ou âncoras; imagens aceitam apenas arquivos locais em `/assets/`, com texto alternativo e existência verificada. O HTML final é escapado nos metadados e inclui CSP restritiva. A filtragem atua nos cartões do idioma atual. A busca básica usa título, resumo e temas. Quando há consulta, um módulo estático gerado por idioma pode acrescentar corpo, código e trechos ligados a seções do HTML; sem JavaScript, o índice completo e o texto dos artigos permanecem disponíveis. A listagem é cronológica e os artigos relacionados exigem tags comuns no mesmo idioma. A página informa tempo estimado, autoria, datas, trilha de navegação e opções de compartilhamento e cópia.

Guardar imagens de rascunhos em `content/articles/` até a publicação. O gerador rejeita rascunhos cuja capa ou imagem Markdown referencie um arquivo já presente em `/assets/`. Ao publicar, mover os arquivos necessários para `/assets/` e atualizar as referências. A montagem do Pages exclui `content/`, inclusive esses arquivos de mídia.

Depois de publicar ou revisar um Markdown, executar `python3 .github/scripts/build-authorial-site.py` e os testes de site. Esse comando coordena o gerador, RSS, `llms.txt`, sitemap, catálogo WebMCP e revisão PWA. Os três índices autorais entram no shell verificado da PWA. O módulo integral usa a política de cache de execução. O HTML de cada artigo fica disponível offline mediante salvamento explícito. Consulte a [especificação da consulta offline](issue-467-consulta-leitura-offline.md).

## SEO e descoberta autoral

Cada artigo publicado tem `title`, description, canonical autorreferente, `lang`, Open Graph, Twitter Card e URL absoluta da imagem de compartilhamento. A capa, quando publicada, é a imagem social; caso contrário, usa-se a imagem social localizada já existente. O JSON-LD inclui `BlogPosting`, `BreadcrumbList`, idioma, datas editoriais, imagem e referência à entidade `https://rodrioliveira.com/#person`. `hreflang` aponta apenas às traduções publicadas do mesmo `translation_id`; `x-default` aponta à versão portuguesa quando ela está publicada. Traduções sem português não inventam esse fallback. Os índices usam a mesma regra somente entre idiomas com artigos publicados.

Os três índices continuam acessíveis pelo menu, mesmo vazios. Um índice vazio emite `noindex,follow`, não aparece no sitemap nem anuncia `hreflang`; ao receber o primeiro artigo publicado, passa automaticamente a `index,follow` e entra no sitemap. Artigos publicados entram no sitemap com `lastmod` da publicação ou revisão editorial ao surgir uma URL; para páginas existentes, o sincronizador preserva a data anterior quando o HTML não mudou. Resultados de busca e filtros são locais ao navegador, sem URLs indexáveis próprias. `robots.txt` mantém o sitemap único do domínio.

Os feeds RSS 2.0 `/artigos/feed.xml`, `/en/articles/feed.xml` e `/es/articulos/feed.xml` são independentes da newsletter e dos importadores externos. Mesmo vazios, contêm canal, idioma e link `atom:self` válidos. Cada item publicado usa URL absoluta e `guid` estável derivado do `id`, sem depender do slug. Índices e artigos anunciam seu feed por `rel="alternate"`. O `llms.txt` lista dinamicamente apenas URLs de artigos publicados. O ARD continua como catálogo das cinco skills públicas; ele já aponta à skill de descoberta de escrita e não é um inventário de artigos, portanto não recebe entradas por publicação. O gate `.github/scripts/validate-authorial-seo.py` confronta Markdown, HTML, RSS, sitemap e `llms.txt`.

Estas escolhas seguem a documentação consultada em 2026-12-13: Google Search Central sobre [versões localizadas](https://developers.google.com/search/docs/specialty/international/localized-versions), [canonicals](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls), [dados estruturados de artigos](https://developers.google.com/search/docs/appearance/structured-data/article), [sitemaps e `lastmod`](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) e [`noindex`](https://developers.google.com/search/docs/crawling-indexing/block-indexing); RSS Advisory Board sobre [RSS 2.0](https://www.rssboard.org/rss-specification) e [descoberta automática](https://www.rssboard.org/rss-autodiscovery). O escopo pedido para a terceira etapa adiantou SEO e RSS previstos inicialmente na issue #414; a quarta etapa entregou WebMCP e revisão de release.

A interface foi revisada em 2026-12-13 com [HTML](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html), [navegação responsiva](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/navbar) e [tipografia](https://developer.chrome.com/docs/modern-web-guidance/guides/visual-design/typography) do Modern Web Guidance. A leitura usa HTML sem dependência de JavaScript e estilos com largura de texto e rolagem horizontal para código e tabelas.

## Fases e publicação

1. Fundação: ADR, roadmap, contrato, validação e testes, sem páginas ou artigos novos.
2. Gerador estático, índices e páginas trilingues, com seleção pública estrita e testes de ausência de rascunhos.
3. Integração de navegação, busca e paridade de experiência, preservando a biblioteca externa.
4. Integração de SEO, RSS, WebMCP, PWA e quality gates; revisar classificadores de release antes de publicação.
5. Homologação integrada, documentação e PR único. Merge e deploy exigem aprovação e release próprios.

O roadmap GitHub desta iniciativa registra as issues por etapa. Nenhuma etapa deve inserir artigos fictícios nem modificar o conteúdo editorial existente.
