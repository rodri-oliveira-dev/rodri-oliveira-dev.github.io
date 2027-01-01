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
