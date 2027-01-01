# Issue #593 — Downloads oficiais de Engenharia .NET

O indicador informa a quem visita a página do livro quantos downloads o GitHub contabilizou nos arquivos PDF e EPUB das edições oficiais em PT-BR. São downloads dos assets públicos, incluindo repetições, e a interface é localizada em PT-BR, EN e ES-419.

## RF-01 — Origem e critérios de aceitação

O coletor compartilha a paginação de Releases com a sincronização do catálogo. A lista contempla edições estáveis `livro-*` e a validação cruza os dois assets com o catálogo editorial verificado, por nome, URL, estado, tamanho e digest. O coletor contabiliza apenas `engenharia-dotnet.pdf` e `engenharia-dotnet.epub`. Checksums, assinaturas, arquivos-fonte, drafts e pré-releases ficam fora da soma. IDs repetidos ou deslocados entre edições e formatos invalidam a observação.

O snapshot independente `assets/data/engenharia-dotnet-downloads.v1.json` registra a versão do schema, a observação UTC, PDF, EPUB, total e o inventário de IDs e contagens por edição. As contagens usam inteiros não negativos representáveis com exatidão em JSON/JavaScript. Um número igual preserva os bytes e o instante aprovado. Sem observação inicial completa, o snapshot fica ausente. Falhas de consulta, inventário incompleto e quedas no mesmo ID preservam o snapshot aprovado. Uma substituição comprovada por novo ID com os metadados do catálogo conta apenas o novo asset. Uma retirada confirmada editorialmente deixa de contribuir para a soma. Esses dois casos podem reduzir o total. Zero é aceito quando o inventário verificado o sustenta.

A coleta exclusivamente métrica compara os metadados já verificados, sem baixar os arquivos do livro e incrementar o próprio contador. Novas edições, notas alteradas e demais candidatos editoriais preservam as verificações do catálogo. O seed foi observado na API pública em 2027-01-01 às 13h20m48s UTC, com 878 PDF e 615 EPUB em duas edições. [API do GitHub Releases](https://docs.github.com/pt/rest/releases/releases)

## RF-02 — Apresentação e fallback

As três páginas usam o mesmo snapshot para gerar uma linha de texto cujo ícone é decorativo. O total fica após os dados da edição vigente e antes dos cards PDF e EPUB. A integração WebMCP permanece logo abaixo dos cards. O rótulo identifica o total de downloads de todas as edições e o número usa o agrupamento local. A data da observação fica no snapshot e o indicador apresenta a última contagem incorporada na publicação.

As páginas entregam o total no HTML inicial. Sem snapshot, a linha fica ausente. O app shell já armazena as três páginas e a revisão do cache reflete seu novo conteúdo. A página pode mostrar a contagem armazenada offline. A abertura dos arquivos hospedados no GitHub continua exigindo conexão. [Chrome Modern Web Guidance, HTML, 2026-11-04](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html) · [Acessibilidade, 2026-10-21](https://developer.chrome.com/docs/modern-web-guidance/guides/accessibility/accessibility/)

O sincronizador SEO manteve `lastmod` em 2027-01-01 nas três URLs, pois elas já tinham sido atualizadas nessa data UTC. As datas editoriais e o RSS do livro permanecem iguais.

## RF-03 — Coleta diária e publicação protegida

Às 08h23 UTC, `sync-book.yml` prepara no diretório temporário um candidato editorial, um candidato de downloads ou ambos. A etapa de escrita usa a mesma revisão de base, o mesmo token e o mesmo PR de automação em `editorial/sync-book`. Sem candidato, o job de escrita fica de fora. Uma proposta existente com o mesmo conteúdo e a mesma base é mantida quando só o instante da observação ou o dia técnico do sitemap varia.

Um diff só de métricas pode alterar o JSON, o HTML das três páginas, os `lastmod` pertinentes e a revisão gerada do cache. O feed e o catálogo editorial ficam fora desse diff. A política de publicação editorial automática continua restrita às origens já aprovadas.

A cadência diária pública depende de decisão do mantenedor. O Site Only atual exige aprovação em `release-dev`, um diff acumulado elegível desde a Full e submissão ao IndexNow. O job diário prepara o PR de coleta. A publicação poderá incorporar o contador em um lote autorizado, com revisão vigente e etapas correspondentes. Uma publicação diária dedicada ou uma mudança de IndexNow exige análise e homologação de governança próprias. [ADR 0063](../adr/0063-propor-contagem-publica-de-downloads-do-livro.md)
