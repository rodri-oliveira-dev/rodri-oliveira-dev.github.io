# SDD — Modernização do WebMCP

Base de implementação: `origin/main` em `737c40d`. Decisão proposta na [ADR 0049](../adr/0049-propor-evolucao-compativel-do-webmcp.md).

| Requisito | Critério de aceite |
| --- | --- |
| Contrato aditivo | As sete ferramentas gerais preservam nomes, argumentos, limites, IDs e campos de resposta. A oitava, `getArticleDetails`, aceita o ID estável da edição publicado por `searchArticles`. As quatro consultas de serviços preservam o contrato v1. `generateContactDraft` tem contrato próprio e usa o mesmo escopo de páginas. |
| Descoberta e validação | Títulos e descrições seguem a página nos três idiomas. Todo resultado geral satisfaz o `outputSchema`, incluindo erros localizados. Entradas inválidas continuam retornando erros estruturados. |
| Registro e ciclo de vida | A integração usa `document.modelContext` em contexto seguro. O sinalizador de prontidão aguarda os registros gerais e de serviços quando disponível. Falhas individuais são isoladas. Um registro por nome e ciclo. `pagehide` cancela o registro e `pageshow.persisted` o restaura. |
| Currículo e estudos de caso | `getResume` inclui experiência, formação e competências do HTML público, além dos links atuais. `getProjectDetails` agrega contexto, desafios, decisões e resultados selecionados no estudo correspondente. `searchProjects` preserva sua forma compacta. |
| Catálogo autoral | Busca AND por termos em título, descrição e tags, com normalização de acentos. O filtro de tag aceita o ID estável e o rótulo localizado. A listagem preserva idioma, ordem, limite e total antes do corte. O detalhe retorna metadados da edição publicada exata. |
| Segurança e regressão | Os extratos usam somente fontes públicas selecionadas. Rascunhos e metadados internos não aparecem nas respostas. A integração é estática e somente leitura. Testar WebMCP, SEO, i18n, conteúdo autoral, PWA e navegação no navegador. |

## Revisão do PR #466

- O worker verifica os módulos WebMCP contra os hashes da revisão ativa antes de responder. Em uma publicação parcial, a navegação controlada usa módulos desse mesmo shell. O registro das ferramentas gerais e de serviços prossegue durante o carregamento dos extratos. Currículo e projetos respondem com os campos originais durante a espera ou em caso de falha e passam a incluir os extratos quando o módulo conclui. A busca permanece disponível com o catálogo anterior, e a consulta por ID só é anunciada quando as datas publicadas estão presentes.
- O seletor incremental de auditorias verifica o módulo autoral pelo manifesto offline e pelos metadados localizados do HTML gerado. O formato legado continua válido para snapshots anteriores. Alterações não explicadas pelos artefatos acionam a auditoria integral.
- O sitemap acompanha também as três rotas indexáveis sem WebMCP que usam o worker modificado.

## Contratos e ambiguidades

- `getArticleDetails` retorna a edição identificada por `articleId`. Com `language` explícito, o ID deve pertencer ao idioma solicitado. Sem o parâmetro, o ID determina o idioma do conteúdo. Os erros seguem o idioma preferido ou o da página.
- Os catálogos Markdown usam a descrição como resumo editorial nos cartões. O detalhe reutiliza esse conteúdo no campo `summary`.
- O registro de ferramentas e a execução usam sinais de aborto independentes. O cancelamento nativo é propagado como aborto. Erros de domínio são objetos JSON com `language`, `error.code` e `error.message`.
- Homologar `outputSchema` a partir do Chrome 159 e `waitForToolsUntil()` quando um Chrome compatível expuser o método. Registrar a versão, a capacidade observada e o tipo de evidência. A prova local com flag usa contexto seguro e tem escopo diferente da verificação do Origin Trial na origem publicada.

Referências consultadas em 17/12/2026. [Atualizações da API de 14/12/2026](https://developer.chrome.com/docs/ai/webmcp/updates) · [API imperativa](https://developer.chrome.com/docs/ai/webmcp/imperative-api) · [Modern Web Guidance de 11/12/2026](https://developer.chrome.com/docs/modern-web-guidance/guides/webmcp/agentic-javascript-tools) · [Rascunho comunitário de 16/12/2026](https://webmachinelearning.github.io/webmcp/)
