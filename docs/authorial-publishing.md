# Publicação de artigos autorais

Este guia descreve a publicação de artigos escritos para o site. As publicações externas continuam no acervo de **Publicações**, com os catálogos do LinkedIn, DEV Community e Hashnode. A [ADR 0044](adr/0044-adotar-fonte-markdown-para-artigos-autorais.md) registra a decisão arquitetural. O [contrato editorial](specs/editorial-content-contract.md) define os campos e formatos.

## Criar e traduzir

Antes de redigir, aplicar a revisão obrigatória de SEO e GEO do [AGENTS.md](../AGENTS.md). Consultar [portfolio-seo-content-strategy](../.github/skills/portfolio-seo-content-strategy/SKILL.md) e [portfolio-geo-visibility](../.github/skills/portfolio-geo-visibility/SKILL.md) para definir audiência, intenção de busca por idioma, títulos e descrições, fontes e autoria, e links contextuais úteis para conteúdos e evidências existentes. Não inventar métricas de demanda ou prometer citações. Revisar materialmente o conteúdo apenas dentro do escopo autorizado; rascunhos continuam excluídos das superfícies públicas.

1. Copie os modelos em [`docs/templates/articles/`](templates/articles/) para `content/articles/pt-BR/`, `content/articles/en/` e `content/articles/es-419/`. Renomeie cada arquivo para `<id>.md`. Os modelos ficam fora do conjunto publicado e nunca devem ser copiados sem substituir seus marcadores.
2. Escolha um `id` global e estável para **cada arquivo**; use o mesmo `translation_id` nas versões do mesmo artigo. O nome do arquivo deve coincidir com `id`. Cada `slug` é localizado e único no próprio idioma. Evite alterar `id` e `slug` após publicar, pois identificam o item RSS e a URL permanente.
3. Escreva `title` e `description` naturais em cada idioma. Use `language: pt-BR`, `en` ou `es-419` conforme o diretório. `author` identifica a autoria real. Use `tags` como lista não vazia de termos minúsculos ASCII com hífens; elas filtram a listagem, mas não compõem a URL. Não invente tradução ou conteúdo: revise cada versão com o autor.
4. Preencha `published_at` com a data editorial real em `YYYY-MM-DD`, mesmo no rascunho, em que representa uma data planejada. Mantenha `status: draft` durante a revisão. Somente `status: published` gera artefatos públicos. Uma tradução pode permanecer como rascunho; nesse caso, o seletor de idiomas leva ao índice daquele idioma.
5. Para imagens de rascunho, mantenha os arquivos sob `content/articles/`. Ao publicar, coloque apenas as imagens aprovadas sob `/assets/` e referencie caminhos locais absolutos, por exemplo `![Descrição](/assets/images/nome.webp)`. Toda imagem Markdown precisa de texto alternativo. Se usar `cover_image`, preencha também `cover_alt`; a capa local vira imagem social. Evite recursos remotos e HTML incorporado. Blocos de código usam cercas Markdown com identificador de linguagem opcional.

Use `csharp`, `javascript`, `typescript`, `html`, `css`, `sql`, `json`, `yaml`, `xml`, `bash`, `powershell`, `terraform` ou `hcl`, `dockerfile`, `python` e `markdown` para o realce no build. O leitor recebe o código completo, com a indentação da fonte. Uma cerca sem idioma ou com idioma fora da lista é exibida em texto simples e também oferece cópia. [Decisão de apresentação](adr/0044-adotar-fonte-markdown-para-artigos-autorais.md#apresentação-e-realce-de-código)

Os arquivos finais geram `/artigos/<slug>/`, `/en/articles/<slug>/` e `/es/articulos/<slug>/`. Cada versão publicada recebe sua própria canonical. Não use datas ou categorias no caminho.

Na variante PT-BR de um artigo publicado também no LinkedIn, declare o permalink em `original_url` no Markdown. Preserve essa referência e o `translation_id` em futuras edições. O [fluxo Web Push autoral](specs/authorial-web-push.md) usa essa equivalência para evitar campanhas duplicadas e requer publicação, compatibilidade e autorização operacionais.

O build também atualiza os destaques de `/en/` e `/es/`. Cada homepage usa os quatro artigos autorais publicados mais recentes do próprio idioma, com um aviso quando a seleção está vazia. O HTML, o JSON-LD, o sitemap e a revisão PWA acompanham o build. A descoberta de RSS nas três homepages aponta para o feed autoral do idioma (`/artigos/feed.xml`, `/en/articles/feed.xml` ou `/es/articulos/feed.xml`) e para o feed da newsletter Café com código, com rótulos distintos. A homepage em português continua sendo alimentada pela newsletter Café com código.

## Validar e abrir o PR editorial

Consultar [portfolio-seo-sitemap](../.github/skills/portfolio-seo-sitemap/SKILL.md) na geração e [portfolio-seo-audit](../.github/skills/portfolio-seo-audit/SKILL.md) na revisão final. Verificar as rotas e os artefatos realmente afetados, incluindo llms.txt, Agent Readiness e WebMCP quando aplicáveis. Registrar no PR as skills consultadas, URLs e idiomas, links contextuais ou sua não aplicabilidade, evidências e itens não avaliados. Os gates técnicos não substituem a revisão humana da qualidade editorial e não garantem ranking ou visibilidade em IA.

Instale as dependências fixadas em `.github/requirements-editorial.txt` no ambiente local. Para o teste de navegador, instale também a dependência usada pelo workflow de acessibilidade com `npm install --ignore-scripts --no-save --package-lock=false pa11y-ci@4.1.1` e defina `PUPPETEER_EXECUTABLE_PATH` com o caminho absoluto do Chrome ou Chromium local, como faz o workflow. Após criar ou revisar os arquivos, execute na raiz:

```sh
python3 .github/scripts/build-authorial-site.py
python3 .github/scripts/build-authorial-site.py --check
python3 -m unittest discover -s .github/scripts -p 'test_editorial_content.py'
python3 -m unittest discover -s .github/scripts -p 'test_render_authorial_articles.py'
python3 -m unittest discover -s .github/scripts -p 'test_authorial_seo.py'
node .github/scripts/test-authorial-browser.cjs
node --test .github/scripts/test-webmcp.mjs
node .github/scripts/test-pwa.cjs
git diff --check
```

O primeiro comando valida o front matter e o Markdown e atualiza HTML estático, índices, feeds RSS, sitemap, `llms.txt`, catálogo WebMCP e revisão PWA quando aplicável. O segundo acusa artefatos desatualizados. Verifique `git diff -- sitemap.xml`: novas URLs indexáveis devem aparecer; uma revisão real deve atualizar apenas o `<lastmod>` das páginas afetadas. Se a alteração for só em recurso compartilhado e o sincronizador não identificar uma página afetada, siga a regra de `AGENTS.md` para revisão manual e execute novamente `python3 .github/scripts/sync-seo.py` antes do commit. Não ajuste datas artificialmente.

Se houver falha, leia o caminho e campo mostrados pelo validador. Erros comuns são campo ausente ou repetido, string sem aspas JSON, `id` diferente do arquivo, `slug` duplicado, data inválida, imagem ausente, link interno quebrado e artefato derivado desatualizado. Corrija a fonte e gere novamente; não edite HTML, feed, índice ou WebMCP manualmente.

Revise o HTML inicial, as três listagens, links de tradução, canonical, hreflang, JSON-LD, RSS e o diff de assets. Abra um PR da branch editorial para `main`, com artigo, idiomas, URLs, testes e eventuais traduções pendentes descritos. Os checks obrigatórios de Site validation, SEO validation, Accessibility, Lighthouse CI e segurança devem passar, seguidos de revisão e aprovação humana. O fluxo editorial comum usa o classificador **Site Only** quando só há conteúdo e artefatos estáticos; mudanças de lógica, workflows, backend ou infraestrutura seguem o fluxo de escopo completo. A publicação só ocorre após merge e release autorizada; não há distribuição automática no DEV.to ou LinkedIn.

## Atualizar, corrigir ou retirar

Para atualizar um artigo, altere o Markdown da versão afetada e preencha `modified_at` com a data da revisão publicada, igual ou posterior a `published_at`. Execute novamente o build e os testes. Uma correção de tradução deve preservar `translation_id`, `id` e a URL salvo quando houver estratégia explícita de redirecionamento. Verifique que hreflang aponta somente para traduções publicadas.

Para reverter uma publicação, prepare um PR de reversão do commit de conteúdo e artefatos, execute o build e valide sitemap, RSS, busca, WebMCP e PWA. Se a intenção for retirar apenas uma versão, altere `status` para `draft`. Antes de gerar os artefatos, mova as imagens exclusivas dessa versão para `content/articles/` ou remova-as, e ajuste ou remova suas referências no corpo Markdown e nos campos `cover_image` e `cover_alt`. Preserve em `/assets/` imagens ainda usadas por outras versões publicadas. Então execute o build: o gerador remove a página retirada e suas referências públicas. Cópias offline antigas são invalidadas na próxima revisão da PWA ou verificação online, conforme a [política de cache](specs/authorial-infrastructure.md). A reversão também exige aprovação e release; não edite produção diretamente.

## Limites da homologação

Fixtures de teste ficam isoladas e não entram no Pages. A regra de cabeçalhos CSP institucional do Cloudflare ainda exige a [revisão operacional documentada](specs/authorial-infrastructure.md#segurança-e-pendência-operacional-cloudflare) para as novas rotas. Testes locais e de CI não comprovam o cabeçalho efetivo em produção; após o release, valide HTTPS, cabeçalhos, navegação, RSS, sitemap e leitura offline no domínio canônico.
