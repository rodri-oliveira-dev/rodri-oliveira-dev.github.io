# Evolução de SEO, GEO, governança e desempenho

## Base e escopo

A auditoria de 26/12/2026 partiu de `c2bf421`, revisão do [PR #537](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/537). A atualização de `origin/main` confirmou a mesma revisão. A entrega cobre o portfólio Web e PWA em PT-BR, EN e ES-419 e usa três etapas na mesma branch. O escopo preserva os controles de crawlers, Analytics e consentimento, PDFs, redirects legados, CSP e as decisões de infraestrutura e release.

As ADRs 0001, 0021, 0031, 0038, 0044, 0048, 0049 e 0055 e os contratos atuais orientam a mudança. O escopo usa a arquitetura vigente e as decisões registradas, inclusive os estados Proposed. A publicação após o merge exige o processo de release protegido.

## Requisitos e aceite

| Requisito | Área | Aceite e evidência |
| --- | --- | --- |
| RF-01 | Markdown e estudos de caso | Links equivalentes dos trechos sobre Outbox e idempotência aos casos localizados. Links de volta úteis e fundamentados. Dev Containers depende de evidência no projeto relacionado. |
| RF-02 | `llms.txt` e Agent Readiness | Índice autoral `/artigos/` como destino principal, com o canal externo identificado e os digests reproduzíveis. |
| RF-03 | Gerador SEO e RSS | Dois feeds com títulos distintos na home PT-BR e o mesmo contrato de descoberta de EN e ES-419. |
| RF-04 | Identidade JSON-LD | Um `Person.url` canônico e perfis públicos verificáveis. Cada `ProfilePage` mantém sua própria URL. Os testes verificam as projeções. |
| RF-05 | Documentação WebMCP | Quantidades de ferramentas coerentes com os testes de contrato. |
| RF-06 | Smoke de Pages | XML, política de robots, canonical e indexabilidade validados nos recursos existentes, com fixtures positivas e negativas e orçamento explícito. |
| RF-07 | Data de modificação | O gate SEO indica candidatos a revisão a partir do grafo existente. O julgamento de alteração material determina `lastmod`. Testes cobrem dependências compartilhadas e casos incertos. |
| RF-08 | Linha de base de desempenho | Lighthouse com a configuração vigente, três medições por rota, homepages e artigo arquitetural nos três idiomas. Diagnóstico por fases do LCP e controle de CLS. |
| RF-09 | Experimento de desempenho | Manter o menor ajuste com benefício reproduzível e sem regressão relevante. Registrar medidas equivalentes e descartar o ajuste se a evidência for insuficiente. |

NFR-01, NFR-02, NFR-03 e NFR-09 orientam a revisão trilíngue, o HTML semântico, as verificações responsivas e a cobertura de PWA. NFR-04 e NFR-08 exigem geração determinística e correspondência com os critérios desta matriz. NFR-05, NFR-06 e NFR-07 preservam a política de segurança, reutilizam os gates e limitam os custos de validação. Homologação física em Windows, Android, iOS e iPadOS será registrada segundo a disponibilidade de dispositivos.

## Plano de implementação e testes

1. Confirmar o diff da main, preparar a baseline e registrar a configuração da medição.
2. Editar fontes editoriais e contratos de descoberta. Regenerar SEO, sitemap e revisão do PWA. Conferir links, conteúdo, RSS, idiomas, Agent Readiness e WebMCP.
3. Estender as verificações existentes do smoke e de impacto no SEO. Exercitar fixtures, seleção de páginas, limites, e compatibilidade Full e Site Only.
4. Medir o experimento de LCP com a configuração inicial, verificar Web e PWA e registrar o resultado. Rodar os gates existentes no PR.

## Constatações da implementação

- O acervo autoral em português já possuía `/artigos/` e `/artigos/feed.xml`. A home anunciava somente a newsletter. A skill e o índice para agentes passam a apontar primeiro ao acervo autoral. O índice das cinco skills foi regenerado porque o conteúdo da skill mudou.
- O ensaio arquitetural cita Outbox e idempotência junto dos respectivos casos. O artigo de Dev Containers referencia o laboratório na seção de testes, com apoio no [fixture PostgreSQL versionado](https://github.com/rodri-oliveira-dev/dotnet-observability-lab/blob/1e5d6c3fdd097de822ed547c427118432f080b59/tests/Ingestion.Api.Tests/IngestionEndpointTests.cs). A evidência demonstra Testcontainers para o PostgreSQL dos testes.
- `#person` usa a origem canônica e os dois perfis públicos em comum, GitHub e LinkedIn. O sincronizador conserva os campos locais dos currículos e as respectivas URLs de `ProfilePage`.
- O smoke usa o sitemap e a política de robots versionados no checkout da própria release como referências, inclusive durante a recuperação de uma revisão ancestral. A inspeção pública reutiliza as 26 rotas existentes, considera diretivas gerais e de buscadores nas amostras indexáveis e repete respostas SEO desatualizadas dentro do orçamento existente.
- O `lastmod` de recursos compartilhados é uma revisão sem escrita. A seleção usa os dois lados do diff e o grafo de impacto existente. Renderizadores e casos indeterminados produzem revisão integral. Os HTMLs que exibem o tempo estimado de outros artigos também entram no sitemap se o valor apresentado mudar.

## Continuidade da governança editorial

A revisão de SEO e GEO passa a ser requisito de criação de artigos, traduções, novas páginas públicas e revisões materiais, com procedimento no `AGENTS.md` e referências nas skills de SEO técnico, localização e sincronização editorial e no guia de publicação. O aceite exige consulta às skills de estratégia e GEO no planejamento, SEO técnico na geração e auditoria no escopo afetado antes do PR, com evidências registradas. A regra não amplia o escopo dos gates, não exige dados privados nem garante ranking ou citações. Importações externas mantêm seus contratos e não são reescritas. Trata-se de governança interna sem impacto no site publicado ou nas datas do sitemap.

## Linha de base de LCP

Medições em Windows, Chromium do Playwright, Lighthouse CI `0.15.1` com Lighthouse `12.6.1`, mobile simulado e a configuração versionada em `lighthouserc.cjs`. Servidor HTTP em loopback e três medições independentes por rota. A primeira coleta usou os documentos publicados da revisão `c2bf421`, antes das alterações. A comparação isolada mantém o mesmo HTML da etapa editorial e altera somente a prioridade de busca da capa na fixture. Os dados são de laboratório. Core Web Vitals de campo usam LCP de 2,5 s como referência no percentil 75.

| Superfície | PT-BR LCP / CLS | EN LCP / CLS | ES-419 LCP / CLS |
| --- | ---: | ---: | ---: |
| Homepages | 3,133 s / 0,001 | 2,663 s / 0,132 | 2,666 s / 0,132 |
| Artigo arquitetural | 3,800 s / 0,088 | 3,867 s / 0,088 | 3,967 s / 0,088 |

As seis páginas tiveram mediana 1,00 em acessibilidade nessa coleta. O CLS das homepages EN e ES-419 foi observado já na revisão inicial. [Web Vitals](https://web.dev/articles/vitals)

### Experimento com a capa do artigo

| Variante | LCP controle em ms (três amostras) | LCP com `fetchpriority="high"` em ms (três amostras) | Medianas de LCP | CLS controle → candidato |
| --- | --- | --- | --- | --- |
| PT-BR | 3.786, 3.888, 3.872 | 4.143, 4.147, 4.149 | 3,872 → 4,147 s | 0,088 → 0,088 |
| EN | 3.924, 3.862, 3.895 | 4.254, 4.169, 4.239 | 3,895 → 4,239 s | 0,088 → 0,088 |
| ES-419 | 4.184, 4.082, 4.166 | 4.444, 4.443, 4.447 | 4,166 → 4,444 s | 0,043 → 0,088 |

A capa em WebP foi o elemento de LCP. As imagens medem 1671 ou 1672 × 941 px e têm de 108 a 109 kB. Estão no HTML inicial, carregam sem lazy loading e ocupam uma área reservada pelo CSS de proporção `40 / 21`. Nas amostras de controle, a mediana do atraso de renderização foi de 2,487 s a 2,620 s. O waterfall identificou folhas de estilo e o script de contraste no caminho inicial. A amostra PT-BR teve zero requisições de fontes. Adiar o script de contraste ou dividir CSS compartilhado exigiria nova evidência de benefício e verificação da primeira pintura, dos temas e do cache do PWA.

**Decisão RF-09.** A prioridade `high` ficou restrita à fixture e foi descartada. As medianas subiram nas três variantes, com acessibilidade de laboratório em 1,00. O diff entregue preserva o carregamento padrão da capa. Os testes do PWA verificam separadamente o shell, as cópias e a atualização das revisões. A medição de navegação inicial não cobre sessões com cache instalado nem dados de campo.

## Verificação integrada e perfil de release

O sitemap mantém 50 URLs canônicas e atualiza 24 datas de páginas atingidas pela revisão. A geração determinística inclui HTML autoral, índices de busca, projeções WebMCP, manifestos públicos e revisão do Service Worker. A lógica do Service Worker permanece a mesma. O cálculo do tempo de leitura dos estudos também foi regenerado após inserir os links.

Para uma eventual publicação após aprovação do PR, o perfil indicado é **Full**. O classificador trata o workflow de SEO e o smoke compartilhado como superfícies de governança protegidas. A recomendação segue o classificador atual e a autorização do candidato publicado continua pelo processo normal de release.

Homologação ainda necessária em dispositivos físicos Windows, Android, iOS e iPadOS conforme os navegadores suportados. A medição controlada no computador e os testes automatizados de acessibilidade são evidências de regressão e não substituem verificação física, inspeção autorizada do Search Console ou métricas de campo. [Contrato de release](../release-workflows.md)

Referências consultadas em 26/12/2026. [Modern Web Guidance HTML, revisão de 04/11/2026](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html) · [Otimização de LCP](https://web.dev/articles/optimize-lcp) · [Prioridade de fetch](https://web.dev/articles/fetch-priority) · [Sitemaps e lastmod](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) · [Robots meta e X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag) · [ProfilePage](https://developers.google.com/search/docs/appearance/structured-data/profile-page).
