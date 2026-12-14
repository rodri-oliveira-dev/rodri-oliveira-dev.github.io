# 0044 — Adotar Markdown versionado para artigos autorais multilíngues

## Status

Proposed

## Context

O site publica no GitHub Pages HTML estático e já apresenta publicações externas dos catálogos LinkedIn, DEV Community e Hashnode em `/publicacoes/`, `/en/publications/` e `/es/publicaciones/` (ADR 0036). Esses registros preservam seus links de origem e alimentam importadores, RSS, destaques e a cadeia de Web Push. Falta uma fonte versionada para artigos autorais hospedados no próprio domínio, com URLs estáveis e traduções explícitas. Unir os dois tipos de conteúdo no mesmo catálogo de origem mudaria a identidade operacional das importações e poderia confundir republicações com traduções.

As ADRs 0001, 0002, 0005, 0012, 0026, 0029, 0035, 0036 e 0038 delimitam geração estática, acervo externo, PWA e release. Esta decisão não aceita automaticamente as ADRs ainda propostas nem altera autorização de publicação.

## Decision

Propor `content/articles/<language>/<id>.md` como fonte privada de artigos autorais. Cada arquivo usa front matter YAML restrito e validado, identificador editorial único, `translation_id` comum às versões equivalentes e `status` explícito. O contrato detalhado, os formatos e as regras de validação estão em [editorial-content-contract.md](../specs/editorial-content-contract.md). O gerador futuro lerá apenas entradas `published`, produzirá HTML estático em `/artigos/<slug>/`, `/en/articles/<slug>/` ou `/es/articulos/<slug>/`, sempre com barra final, e manterá índices localizados nas três rotas base. O slug fica no idioma do artigo; datas e categorias não fazem parte da URL permanente. Traduções ausentes não serão fabricadas nem anunciadas em `hreflang`.

O conteúdo autoral e a biblioteca existente de publicações importadas do DEV Community coexistem como fontes e superfícies distintas. O acervo externo mantém seus catálogos, URLs originais, deduplicação e automações. A geração autoral usará o mesmo pipeline de montagem Pages e os contratos existentes de SEO, i18n, acessibilidade, PWA e release, sem CMS, banco, novo backend ou serviço de infraestrutura. Nenhuma publicação automática em plataformas externas decorre desta decisão.

`draft` é estado privado de fonte: o validador pode lê-lo, mas qualquer gerador de artefatos públicos deve usar a seleção `published`. A montagem Pages nunca copia `content/`; apenas HTML e recursos derivados aprovados podem entrar na allowlist pública. Antes de conectar os novos produtores ao sitemap, RSS, busca, WebMCP ou PWA, testes negativos devem comprovar que rascunhos não chegam a nenhum deles. A implementação é dividida em cinco etapas na mesma branch; a primeira estabelece contrato e validação sem criar URL pública.

Alternativas: CMS ou banco acrescentariam operação e infraestrutura desnecessárias; gerar páginas no navegador prejudicaria HTML indexável e leitura sem JavaScript; reutilizar o catálogo DEV.to apagaria a distinção entre autoria local e importação externa. Markdown versionado e geração determinística atendem ao escopo atual.

## Consequences

- Cada artigo publicado exige validação de metadados, revisão editorial e checagem de segurança antes de gerar HTML, SEO, sitemap e caches. Alterar `slug` muda a URL; deve ser tratado como migração explícita, não edição rotineira.
- `translation_id` permite variantes parciais, sem exigir três traduções de todo artigo. O seletor de idioma e `hreflang` devem anunciar somente variantes publicadas.
- O contrato usa um subconjunto intencional de YAML para evitar dependência nova. Sintaxe adicional requer extensão testada do validador e decisão de compatibilidade.
- Esta ADR permanece `Proposed` até aprovação humana explícita. A branch e seus commits não constituem merge, deploy ou aceite arquitetural.

## Destaques autorais nas homepages em inglês e espanhol

O build autoral gera os destaques e o JSON-LD de `/en/` e `/es/` a partir da mesma seleção de até quatro artigos publicados no idioma da página, em ordem decrescente de publicação. Essas homepages anunciam os feeds autorais dos seus idiomas. O fluxo externo continua mantendo os catálogos cumulativos e as páginas de publicações. A homepage em português continua com os destaques e a descoberta RSS da newsletter. A seleção vazia produz uma mensagem localizada e mantém o acesso à listagem autoral.
