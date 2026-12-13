# Contrato de conteúdo editorial autoral

## Escopo e fontes

A fonte de artigos hospedados no site é `content/articles/<language>/<id>.md`, com diretórios `pt-BR`, `en` e `es-419`. Esses arquivos são internos e não entram no artefato Pages. O acervo de publicações importadas de DEV Community continua em `assets/data/devto-articles.json`; seus links externos, histórico e automações permanecem independentes. O mesmo vale para os catálogos LinkedIn e Hashnode. Não há migração de conteúdo entre essas fontes nesta etapa.

O validador é `.github/scripts/editorial_content.py`. A interface de leitura para geradores é `load_articles(root, published_only=True)`, que valida **todos** os arquivos e retorna somente `published`. A seleção não altera os arquivos nem cria artefato público. O estado `draft` nunca deve ser passado a renderizadores de HTML, índice, busca, sitemap, RSS, WebMCP ou cache PWA. A montagem do Pages exclui `content/` por allowlist. O gate `Site validation` executa o validador e seus testes.

## Front matter

O arquivo UTF-8 começa com `---` na primeira linha e fecha o front matter com outra linha `---`. São aceitos campos escalares simples ou strings JSON entre aspas duplas; `tags` é uma lista YAML com itens `  - valor`. Campos desconhecidos, repetidos, mapas, sintaxe multilinha e YAML implícito são rejeitados. Texto livre com espaços ou acentos deve usar aspas duplas JSON. O corpo Markdown após o front matter deve conter texto. Não há artigo de exemplo versionado.

| Campo | Obrigatório | Regra |
| --- | --- | --- |
| `id` | Sim | Identidade editorial global e estável, ASCII minúsculo em `a-z`, `0-9` e hífen; coincide com o nome do arquivo. Nunca reutilizar. |
| `translation_id` | Sim | Identidade estável do conjunto de traduções, mesmo formato de `id`; no máximo um artigo por idioma em cada conjunto. |
| `title` | Sim | Texto não vazio, sem espaços nas pontas. |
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

| Idioma | Índice futuro | Artigo futuro |
| --- | --- | --- |
| Português brasileiro | `/artigos/` | `/artigos/<slug>/` |
| Inglês | `/en/articles/` | `/en/articles/<slug>/` |
| Espanhol latino-americano | `/es/articulos/` | `/es/articulos/<slug>/` |

As URLs usam a origem canônica `https://rodrioliveira.com/`, sem data nem categoria. `lang` usa `pt-BR`, `en` ou `es-419`; `hreflang` usa `pt-BR`, `en` ou `es`. Canonical, metadados sociais, JSON-LD e links de tradução devem apontar apenas para HTML efetivamente publicado. Quando uma tradução faltar ou ainda for rascunho, não se anuncia sua URL. O índice externo `/publicacoes/` e equivalentes conserva a semântica atual de links importados; a navegação entre os dois acervos será decidida na etapa de interface.

## Fases e publicação

1. Fundação: ADR, roadmap, contrato, validação e testes, sem páginas ou artigos novos.
2. Gerador estático, índices e páginas trilingues, com seleção pública estrita e testes de ausência de rascunhos.
3. Integração de navegação, busca e paridade de experiência, preservando a biblioteca externa.
4. Integração de SEO, RSS, WebMCP, PWA e quality gates; revisar classificadores de release antes de publicação.
5. Homologação integrada, documentação e PR único. Merge e deploy continuam fora do escopo desta sequência sem autorização própria.

O roadmap GitHub desta iniciativa registra as issues por etapa. Nenhuma etapa deve inserir artigos fictícios nem modificar o conteúdo editorial existente.
