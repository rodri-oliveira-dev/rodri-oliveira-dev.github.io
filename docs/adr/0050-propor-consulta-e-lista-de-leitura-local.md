# ADR 0050 — Propor consulta e lista de leitura local de artigos

## Status

Proposed

## Context

O roadmap #467 amplia a descoberta e a continuidade local sem conta ou infraestrutura. O portal já tem Markdown sanitizado, filtros por URL, revisão SHA-256, cópias explícitas e progresso por revisão. A CSP institucional restringe conexões iniciadas por JavaScript.

## Decision

Propor módulo estático por idioma, derivado da representação sanitizada e limitado ao orçamento de um recurso do cache de execução. Catálogo e módulo compartilham digest do corpus. A listagem HTML é o fallback de metadados e integra o shell, com checagem de revisão e escopo de filtros limitado às três rotas. As cópias de leitura continuam explícitas e verificadas. Favoritos locais são escolhas por ID editorial e idioma. A biblioteca consulta e pode solicitar a persistência da origem por ação explícita após verificar uma cópia.

## Alternativas consideradas

Incorporar o corpus nos HTML elevaria transferência, parse e custo de instalação. Buscar JSON exigiria alterar a política de conexão. Indexação remota acrescentaria infraestrutura e tráfego de consultas. Baixar todos os artigos aumentaria uso de disco e risco de instalação incompleta. Vincular favoritos ao cache ou à revisão perderia uma escolha pessoal ao remover ou atualizar a cópia.

## Consequences

O catálogo é preparado com o shell e a busca básica funciona sem conexão. A consulta integral depende do módulo compatível, disponível online dentro do limite documentado e sujeita ao cache de execução offline. A versão atual do catálogo limita a disponibilidade verificável e os favoritos exibidos. Cache e preferências ainda dependem do navegador e podem ser removidos pelo usuário. A alteração executável do worker exige Full Release e homologação posterior.

## Referências

- [SDD do PR 1](../specs/issue-467-consulta-leitura-offline.md)
- [ADR 0029 sobre integridade](0029-propor-integridade-e-leitura-offline-do-pwa.md)
- [ADR 0044 sobre Markdown](0044-adotar-fonte-markdown-para-artigos-autorais.md)
