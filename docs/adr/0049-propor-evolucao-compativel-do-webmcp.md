# 0049 — Propor evolução compatível do WebMCP

## Status

Proposed

## Context

O portfólio expõe ferramentas de leitura por `document.modelContext`. O Chrome adicionou schemas de saída e sinalização de prontidão em versões distintas. Os estudos de caso, o currículo e o catálogo autoral já oferecem conteúdo público localizado. A projeção estática permite enriquecer as respostas sob a CSP atual e atender consultas durante a navegação offline. [ADR 0047](0047-propor-origin-trial-webmcp-no-html.md) · [ADR 0048](0048-concentrar-descoberta-editorial-em-artigos-autorais.md)

## Decision

Propor a evolução aditiva em `document.modelContext`, com detecção de `waitForToolsUntil()` e registro por ciclo da página. Extrair os dados de fontes públicas versionadas durante o build. Selecionar trechos nos estudos de caso e campos no currículo. Reaproveitar os metadados e rótulos do pipeline autoral publicado. Manter os contratos de serviços v1.

Nas páginas de serviços, gerar localmente um rascunho de contato com dados voluntários e o catálogo público. Versionar o contrato do rascunho separadamente. Manter o texto dentro da chamada e da resposta, com validação de entrada e a anotação de conteúdo não confiável. A revisão e o envio ficam a cargo da pessoa. Automatizar o envio exigiria outra decisão sobre consentimento, entrega e tratamento de dados. [Contrato do rascunho](../webmcp-services-contract.md#rascunho-de-contato)

Um catálogo escrito à mão exigiria manutenção editorial duplicada. Buscar e interpretar páginas em tempo de execução introduziria dependência de rede e exigiria rever CSP e cache. A avaliação de `window.toolManager` fica condicionada à disponibilidade e à homologação da nova interface.

Para requisições de módulos WebMCP controladas pelo PWA, manter a rede como primeira tentativa e comparar cada resposta com o hash do shell ativo. Se a rede servir bytes de outra revisão, usar somente a cópia verificada desse mesmo shell. A regra se aplica ao grafo WebMCP, cujo código e dados precisam ser compatíveis durante uma publicação ou reversão. O worker mantém a política de atualização assistida e a navegação descritas na [ADR 0029](0029-propor-integridade-e-leitura-offline-do-pwa.md).

## Consequences

- A resposta cresce somente nas operações de detalhe e currículo. A busca de projetos continua retornando os campos de resumo.
- Mudanças nas fontes públicas projetadas exigem regeneração determinística e revisão do cache. Uma marcação explícita delimita os extratos dos estudos de caso.
- A API funciona de forma progressiva. As capacidades de descoberta dependem da versão do navegador. A validação distingue simulação, execução nativa local e Origin Trial em produção.
- O módulo de extratos carrega em paralelo ao registro. Currículo e projetos respondem com os campos originais enquanto o carregamento está pendente ou se falhar. As consultas seguintes incluem os extratos assim que chegam, com os mesmos registros. A consulta por ID só é anunciada quando o catálogo publicado contém as datas necessárias.
- A aceitação desta decisão depende de revisão humana. [Especificação de implementação](../specs/webmcp-modernization.md)
