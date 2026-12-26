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

Referências consultadas em 26/12/2026. [Modern Web Guidance HTML](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html) · [Otimização de LCP](https://web.dev/articles/optimize-lcp) · [Sitemaps e lastmod](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) · [Robots meta e X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag) · [ProfilePage](https://developers.google.com/search/docs/appearance/structured-data/profile-page).
