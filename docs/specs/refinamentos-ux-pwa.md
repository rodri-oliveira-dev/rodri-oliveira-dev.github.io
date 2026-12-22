# Refinamentos de UX e navegação do PWA

## Base e aceite

A implementação parte da `main` após os PRs #503 e #504. A navegação principal expõe os seis destinos institucionais na ordem existente. As homepages conservam a navegação de artigos e os CTAs principais, incluem a newsletter oficial do LinkedIn ao lado do índice e preservam o download dos três currículos.

A interface de RSS está em `/artigos/rss/`, `/en/articles/rss/` e `/es/articulos/rss/`. Cada versão oferece o endereço do feed autoral correspondente e o feed Café com código em português. A área de transferência é acionada pelo botão. O campo selecionável permite cópia manual quando o navegador recusa a operação ou a API está indisponível. O XML abre a partir de um link explícito. O retorno de currículo e RSS usa o histórico quando a origem anterior é interna. O link HTML aponta para a home ou o índice de artigos no idioma atual nos demais casos.

## Inventário

| Classificação | Recursos | Destino |
| --- | --- | --- |
| Exclusivos | `publicacoes/index.html`, `assets/js/editorial-search.js`, seletores da listagem externa em `assets/css/editorial.css`, captura e testes da busca descontinuada | Removidos. A busca autoral permanece coberta pelos testes de artigos e do PWA. |
| Compartilhados | Catálogos LinkedIn, DEV Community e Hashnode, importadores, geradores, RSS, CSS de estudos de caso, imagens, ícones, fontes, PDFs, livro Engenharia .NET, conteúdo Markdown e WebMCP | Preservados. O renderizador externo continua produzindo os destaques da newsletter e disponibilizando a validação de URLs ao fluxo editorial. O CSS editorial permanece nos estudos de caso e no precache de suas cópias offline. |
| Gerados ou indiretos | HTML autoral, manifesto e índices de leitura local, sitemap, `llms.txt`, hashes de conteúdo, política e revisão do shell, validações, regras de impacto e elegibilidade editorial | Regenerados ou ajustados ao HTML que continua publicado. Os quatro XMLs e as datas e URLs dos artigos permanecem idênticos. |
| Uso externo a confirmar | Regras e monitoramento da Cloudflare e backlinks, além das observações versionadas de CSP e CORS | Preservados até reconciliação autorizada. As observações históricas continuam descrevendo as regras implantadas. |

## URLs e migração

O Pages serve seu documento 404 para `/publicacoes/`, pois o acervo externo cumulativo e o índice autoral têm conteúdo distinto. As páginas EN e ES já eram redirecionamentos HTML imediatos e permanecem como artefatos de compatibilidade. O PWA redireciona essas duas rotas para os índices locais com HTTP 301, inclusive offline. As três URLs legadas ficam fora do sitemap, da navegação e do precache. As interfaces HTML de RSS usam `noindex,follow` e entram no shell offline e no inventário Pa11y.

A ativação troca os caches de shell e runtime pertencentes às revisões antigas. Ela mantém o cache de downloads e preserva as cópias verificadas em que o HTML difere apenas pela antiga âncora de Publicações e pela compatibilidade de CSP já existente. A resposta offline omite a âncora. O conteúdo armazenado permanece disponível para rollback. A migração usa o ciclo de atualização do PWA existente e preserva as preferências, a biblioteca de leitura, o armazenamento de notificações e as inscrições Web Push.

## Validação e publicação

Os testes de contrato verificam menus, redirects, instalação e atualização do shell, a retirada da âncora em cópias antigas, a preservação dos bytes armazenados e a integridade dos recursos publicados. A matriz PWA cobre teclado, foco, estado ativo, retorno, cópia, fallback e acesso ao RSS sem rede. A auditoria Pa11y inclui as três páginas utilitárias.

A homologação física deve cobrir Safari instalado no iOS, Chrome instalado no Android e Edge ou Chrome instalado no Windows. Em cada ambiente, verificar atualização a partir da versão anterior, inicialização direta, navegação interna, download, clipboard e preservação de preferências, leitura e notificações. Após autorização de publicação, verificar 404 e redirects no domínio canônico e avaliar na Cloudflare a migração dos redirects HTML EN e ES para 301 de borda.

O perfil Full é necessário porque o diff muda a lógica do Service Worker. A validação de PR gera apenas o candidato de Pages.

Referências de implementação consultadas. [Modern Web Guidance HTML, revisão de 04/11/2026](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html) · [Leiaute CSS, revisão de 10/11/2026](https://developer.chrome.com/docs/modern-web-guidance/guides/css/css-layout) · [Clipboard API](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/writeText) · [404 no GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-custom-404-page-for-your-github-pages-site)
