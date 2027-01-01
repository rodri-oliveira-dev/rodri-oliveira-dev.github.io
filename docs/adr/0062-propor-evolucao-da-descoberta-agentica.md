# Evoluir a descoberta agêntica estática

## Status

Proposed

## Context

A ADR 0021 adotou ARD v0.91 e duas representações estáticas. ARD 1.0 alinha a descoberta à gramática de AI Catalog. Os leitores já têm acesso a um catálogo do livro Engenharia .NET e a um índice autoral localizados.

## Decision

Priorizar `/.well-known/ai-catalog.json` nas referências de descoberta, mantendo o formato e as entradas equivalentes em `/.well-known/ard.json`. Continuar gerando ambas as representações a partir da mesma configuração. A versão e a revisão das referências estão na [SDD da issue #591](../specs/issue-591-agentic-webmcp-evolution.md).

Acrescentar a skill pública `discover-book` ao índice, aos dois manifestos e ao `llms.txt`. A skill referencia as três landings e identifica o idioma da obra. As ferramentas de navegador do livro consomem os dados do mesmo gerador das páginas e ficam disponíveis nas respectivas rotas.

Estender a busca WebMCP de artigos com o índice autoral já distribuído, sob demanda por idioma. O catálogo publicado continua a validar as URLs e as edições. A revisão do índice é vinculada à do catálogo WebMCP, com busca por metadados quando a revisão esperada estiver indisponível.

Manter dois formatos foi escolhido para preservar o contrato de consumidores legados. Publicar somente o catálogo deixaria esses consumidores sem o manifesto que consultam. Servir o mesmo envelope em ambos simplificaria a comparação dos arquivos, mas mudaria a forma histórica de `ard.json`.

## Consequences

Consumidores atuais descobrem o catálogo preferencial; consumidores legados continuam a resolver o caminho existente. Os testes conferem paridade de entradas e integridade com o índice de skills. O media type recomendado é `application/ai-catalog+json`. A entrega de cabeçalhos depende da hospedagem e deve ser verificada após publicação autorizada.

Um índice editorial estático por idioma atende a busca textual sem incluir o corpus no shell. A consulta assíncrona de WebMCP aproveita o cache de execução do PWA e respeita o cancelamento.
