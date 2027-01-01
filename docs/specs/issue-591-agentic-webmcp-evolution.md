# SDD #591 — Descoberta agêntica e WebMCP

[Issue #591](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/591) · Baseline `0ba887a07a9fc0386584799ccad523ad91b8cbdd`

O trabalho atende leitores e agentes de navegador em português do Brasil, inglês e espanhol latino-americano. As três páginas do livro apontam para a edição de Engenharia .NET em português do Brasil. A busca autoral respeita o idioma dos artigos publicados. As fontes de verdade são o snapshot do livro, o Markdown autoral publicado e as skills públicas versionadas.

| Requisito | Contrato e verificação |
| --- | --- |
| RF-01 | Comparar os envelopes com os schemas fixados, preferir AI Catalog no índice e preservar as entradas legadas, digests e geração determinística. |
| RF-02 | Gerar a projeção WebMCP a partir do catálogo do livro e carregá-la apenas nas três rotas canônicas. Validar paridade, schemas, limites, cancelamento e cache. |
| RF-03 | Publicar a skill `discover-book` e validar as referências canônicas, a integridade e a inclusão no artefato. |
| RF-04 | Revisar consumidores de `Tool` nativo, testar a transição `window` → `source` e verificar o ciclo de vida. Registrar evidência nativa por versão e capacidade. |
| RF-05 | Reusar o índice autoral público para consultar o texto no idioma da página. Preservar os resultados por metadados e a disponibilidade quando o índice estiver ausente. |
| RF-06 | Auditar os três idiomas, CSP, SEO, soma de revisão do PWA, assembly e regressões. Registrar testes e pendências para revisão. |

Cada requisito segue na mesma branch com teste, commit e push antes do próximo. A entrega consiste em um único PR. O site permanece estático e os workflows protegidos governam a publicação.

## RF-01 — Diferenças verificadas

O JSON Schema `ArdManifest` aceita os dois documentos da baseline. `entries` é obrigatório, `specVersion` é recomendado e `host` é opcional. A gramática do AI Catalog exige `specVersion` e `entries`, admite `host.displayName` e permite extensões como `capabilities` e `representativeQueries`. O catálogo já tem essa forma. A entrada ARD deve ter identificador, tipo e exatamente um de `url` ou `data`. O `@context` explícito do caminho legado permanece; o consumidor ARD aplica o contexto base às entradas do catálogo. As URNs existentes se encaixam na gramática de dois segmentos após o publicador, com `skill` como nome e o identificador local como segmento final.

O catálogo é o primeiro link de descoberta no `llms.txt`. O caminho legado conserva o envelope e as entradas, inclusive para consumidores que esperam somente `entries`. O índice Agent Skills continua a fornecer os digests dos artefatos. A especificação introduz `trustManifests` para declarações de contribuintes. Os documentos deste site publicam referências estáticas.

- [ARD 1.0, schema JSON Draft 2020-12, revisão fixada](https://github.com/ards-project/ard-spec/blob/9335e2d8f62d0da8e3f9dadadaee815c2b51b4e3/spec/schemas/ard-entry.schema.json)
- [Gramática CDDL do AI Catalog fixada pela mesma revisão ARD](https://github.com/ards-project/ard-spec/blob/9335e2d8f62d0da8e3f9dadadaee815c2b51b4e3/spec/schemas/ai-catalog.cddl)
- [Revisão original do AI Catalog referenciada pelo ARD](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#cddl-schema)

## RF-02 — Projeção do livro

O coletor lê os percursos publicados no guia oficial fixado pelo mesmo commit do catálogo e confere cada referência contra o caminho e ID do capítulo publicado. O snapshot continua aceitando catálogos anteriores sem `studyPaths`. A prova inicial encontrou cinco percursos. O gerador das três páginas emite os dados para consumo local, com IDs e ordem do catálogo, título oficial, tema, links, metadados da edição selecionada e arquivos verificados na coleta editorial. O snapshot atual oferece títulos e temas dos capítulos. As descrições ficam restritas àquelas presentes na fonte, como a descrição localizada do livro.

O registrador carrega a ferramenta do livro somente quando a rota corresponde ao documento gerado. A descoberta usa o mesmo ciclo de vida WebMCP do site. A revisão do shell inclui o módulo, para leitura offline, além das páginas e do snapshot que já integram a distribuição estática. As três URLs indexáveis do livro receberam novo `lastmod`.

## RF-03 — Agent Skill do livro

`discover-book` usa as landings em PT-BR, EN e ES-419 e explicita que a obra permanece em PT-BR. O gerador aproveita os links da própria skill na seção existente de Engenharia .NET do `llms.txt`. O índice calcula o digest da skill, e ambos os manifestos anunciam o mesmo identificador e as mesmas três consultas representativas.

## RF-04 — WebMCP nativo

O site fornece os dicionários de registro pela API imperativa. O consumidor de teste lê os atributos do `Tool` nativo e preserva o objeto retornado para `executeTool()`. `source` identifica a janela, com fallback para `window` em builds anteriores. O teste registra presença de schema de saída e do método de prontidão.

Em 2027-01-01, o Chrome for Testing Headless Shell 160.0.8195.19 com `WebMCP,WebMCPTesting` habilitados descobriu e executou ferramentas nativas nas três homepages, nas três páginas de serviços e nas três páginas do livro. Os conjuntos tinham 8, 13 e 13 nomes únicos, respectivamente. As nove rotas expuseram `Tool.source`, `outputSchema` e `waitForToolsUntil()`. A volta pelo histórico retornou 13 ferramentas no livro, com `pageshow.persisted` falso. O Chrome 159.0.8154.59 executou as mesmas verificações usando `window` e restaurou as 13 ferramentas no retorno por bfcache. As simulações cobrem cancelamento e registro sem duplicação. O Origin Trial sem flags na origem publicada permanece para homologação após uma publicação autorizada.

Referências consultadas em 2027-01-01 UTC. [Guia WebMCP](https://developer.chrome.com/docs/modern-web-guidance/guides/webmcp/webmcp) · [Agentic JavaScript Tools, revisão de 2026-12-11](https://developer.chrome.com/docs/modern-web-guidance/guides/webmcp/agentic-javascript-tools) · [WebMCP API updates, revisão de 2026-12-14](https://developer.chrome.com/docs/ai/webmcp/updates)

## RF-05 — Texto dos artigos

O registrador oferece busca no título, descrição, tags e texto do índice autoral existente. Consultas com texto carregam o módulo de busca do idioma solicitado e aceitam apenas a revisão emitida pelo gerador junto ao catálogo WebMCP. Os resultados por metadados mantêm a precedência e a ordem anterior. Complementos por texto seguem na ordem do catálogo. O limite e o formato da resposta permanecem compatíveis. Uma consulta sem texto ou com índice ausente resolve pelo catálogo de metadados.

Os índices pesavam de 69 a 82 KB na revisão da issue e continuam fora do precache. O PWA pode usar o cache de execução quando o índice já está disponível. O estado `published` permanece a fronteira editorial, inclusive para a evolução de agendamento da #530. A busca filtra o catálogo publicado antes de consultar trechos. O seletor de impacto do Lighthouse confere a revisão do índice contra o catálogo HTML e preserva a cobertura proporcional.

## RF-06 — Matriz de evidências

| Superfície | Evidência local | Resultado e cobertura |
| --- | --- | --- |
| Descoberta | Schema `ArdManifest` fixado, verificação determinística, 16 testes de Agent Readiness e assembly real do Pages | Ambos os catálogos, URLs e consultas equivalentes, digest da skill, Poppy e inclusão de `discover-book`. O assembly local confirmou a exclusão de skills internas. Dois testes unitários de symlinks foram pulados no Windows. |
| Livro e serviços | 33 testes Python do livro, suítes WebMCP e de serviços, gerador e RSS em modo `--check` | Páginas, URLs canônicas, JSON-LD, capítulos, cinco percursos, edição, links PDF/EPUB e erros localizados. As descrições disponíveis e os títulos originais seguem o catálogo validado. |
| WebMCP em navegador | Chrome 160.0.8195.19 e Chrome 159.0.8154.59 em preview local, com flags | Nove rotas em cada versão, execução nativa, 8/13/13 ferramentas e busca por termos exclusivos do corpo nos três idiomas. O ensaio do RF-04 observou bfcache real no Chrome 159. Um ensaio posterior no Chrome for Testing completo 160.0.8195.19 também observou `pageshow.persisted` e restaurou as 13 ferramentas do livro. |
| PWA e CSP | 11 testes da revisão, suítes do Service Worker e contratos locais de CSP, assembly com verificação do shell | Chrome 160 offline consultou texto em inglês pelo índice já visitado, voltou a metadados para o índice espanhol ainda ausente e executou a ferramenta do livro em espanhol. A fixture usou loopback e a revisão do candidato. |
| Catálogo e SEO | Suítes editoriais, testes do seletor Lighthouse, teste de descoberta autoral em nove larguras, 38 testes SEO e geradores em modo `--check` | Markdown, catálogo, HTML, RSS, `llms.txt`, metadados, alternates e sitemap coerentes. O sitemap manteve as 53 URLs e atualizou as 51 páginas com WebMCP para `2027-01-01` UTC. As duas URLs restantes preservaram as datas anteriores. |
| Interface e acessibilidade | 24 verificações de layout e teclado nas três landings do livro. Chromium 158 em 320, 360, 390, 768, 1024 e 1440 px. Firefox 159 e WebKit 27.2 em 390 e 1440 px | Claro, escuro e alto contraste, com cabeçalho, título, landmark principal e dois links de download. As três páginas funcionaram sem WebMCP e sem JavaScript. WebKit usou a preparação HTTP de loopback da CI e confirmou igualdade de geometria com a baseline em 18 combinações. |
| Regressão | 209 casos Node em WebMCP, serviços, PWA, política de borda e seletor Lighthouse, testes de i18n e cliente autoral, 12 suítes Python, `git diff --check` | Passaram os casos executados. Os resultados dos checks hospedados pertencem ao PR. |

O escopo público cobre o livro, a descoberta por agentes e a busca de artigos. O texto e os links das landings mantêm a seleção de formato e a leitura de capítulos nos três idiomas. O `llms.txt` aponta para a skill `discover-book`, que direciona o leitor às páginas canônicas do livro.

Skills aplicadas na revisão: `portfolio-webmcp`, `portfolio-agent-readiness`, `portfolio-geo-visibility`, `portfolio-seo-content-strategy`, `portfolio-seo-sitemap`, `portfolio-seo-audit`, `portfolio-editorial-ux`, `portfolio-design-governance`, `portfolio-accessibility`, `portfolio-localization` e `portfolio-ci-automation`.

A primeira execução de CSpell identificou os slugs de área repetidos no JSON embutido do livro. O módulo agora recupera o mesmo ID do caminho de capítulo validado pelo catálogo. A revisão do shell acompanha os novos bytes das três páginas. A validação de paridade confere cada ID devolvido contra o snapshot. O CSpell local verificou os 50 arquivos do gate sem apontamentos, e a nova execução nativa no Chrome 160 completo confirmou novamente o bfcache.

### Pendências de publicação

- Verificar `GET`, `HEAD`, CORS e media types na origem publicada e repetir o teste do Origin Trial com flags padrão após publicação autorizada.
- A instalação em dispositivos físicos permanece para homologação. A matriz local usa desktop e emulação de largura.
- Dados de Search Console, citações por agentes e demanda de busca ficaram fora da avaliação. O aceite da ADR 0062 cabe ao mantenedor.

## Complemento do PR #594 — Indicador na página do livro

O indicador atende leitores que querem saber o que um agente compatível pode consultar. Ele fica imediatamente abaixo dos downloads em `/livros/engenharia-dotnet/`, `/en/books/engenharia-dotnet/` e `/es/libros/engenharia-dotnet/`. O gerador emite um `details` inicialmente fechado, com título, subtítulo experimental, ícone decorativo e cinco capacidades localizadas. A lista acompanha o shell do PWA e funciona offline e sem JavaScript. O link leva ao guia técnico publicado no idioma da página. O acesso direto ao guia depende da disponibilidade da documentação na navegação.

O estilo reaproveita o disclosure do livro, o foco global e os tokens de cor, espaçamento e tipografia. As preferências do navegador e os modos claro, escuro e de alto contraste continuam a determinar a apresentação. [Modern Web Guidance sobre HTML, revisão 2026-11-04](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html#5-disclosures-details-and-summary) · [Acessibilidade, revisão 2026-10-21](https://developer.chrome.com/docs/modern-web-guidance/guides/accessibility/accessibility/)

| Evidência | Escopo e resultado |
| --- | --- |
| Layout e interação | 162 combinações com Chromium 158, Firefox 159 e WebKit 27.2, três idiomas, claro/escuro/alto contraste e larguras de 320, 360, 390, 768, 1024 e 1440 px. Foco visível, acionamento pelo teclado, alvo com pelo menos 44 CSS px e ausência de overflow horizontal. O WebKit usou o ajuste HTTP de loopback da fixture da CI. |
| Sem JavaScript e offline | O disclosure abriu com Enter e fechou com Espaço nas três páginas em cada motor sem JavaScript. No Chromium, as três páginas ainda não visitadas abriram pelo Service Worker com o navegador offline, com o conteúdo do indicador disponível. O assembly confirmou o guia de cada idioma no artefato. |
| Regressão | 119 testes Node de WebMCP, serviços, PWA e política de borda, além de i18n, serviços, livro, sincronização SEO, revisão PWA, assembly, Agent Readiness, CSpell e validação HTML. O Chrome 160 executou as ferramentas nas nove rotas do smoke test e restaurou 13 ferramentas no retorno do livro via bfcache. Dois testes de symlink do assembly foram pulados no Windows. |
| SEO e segurança | Apenas as três páginas canônicas usam `book.css`. A CSP do HTML permaneceu igual e o shell foi regenerado. O sincronizador confirmou o `lastmod` UTC de `2027-01-01`, já presente nas três URLs pelas mudanças anteriores do mesmo dia. Canonical, alternates, JSON-LD, RSS e os contratos de descoberta seguiram válidos. |
| Revisão CodeRabbit | Os guias em inglês e espanhol restringem `language` às ferramentas gerais e de serviços, com paridade em português. As cinco ferramentas do livro rejeitam esse campo com `INVALID_INPUT`, verificado em cada idioma. O SDD explicita o sentido do link entre `llms.txt` e `discover-book`. |

A verificação local usou navegadores desktop e larguras emuladas. A instalação em dispositivos físicos e a homologação da origem publicada seguem conforme as pendências acima.

### Recuperação da busca autoral

A nova revisão do CodeRabbit identificou que duas falhas ao importar o índice deixavam a busca restrita a metadados até a página ser recarregada. Agora uma consulta textual pode tentar novamente quando o navegador estiver online e tiverem decorrido cinco segundos desde a última falha. Cada idioma compartilha uma importação em andamento, e o fragmento da nova tentativa mantém a mesma URL HTTP do índice. A busca por metadados continua disponível durante a indisponibilidade.

O teste de regressão cobre duas falhas, o intervalo mínimo, a condição offline, consultas concorrentes e a recuperação pelo corpo do artigo. O Chrome 160 confirmou a recuperação na mesma página após duas falhas simuladas na rede local. Os 67 testes de WebMCP, serviços e seleção Lighthouse e os 81 testes de PWA e política de borda passaram. A revisão do shell foi regenerada. O sitemap já registra a data UTC da alteração nas 51 páginas que carregam WebMCP.
