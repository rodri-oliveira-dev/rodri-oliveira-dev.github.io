# ADR 0063 · Propor contagem pública de downloads do livro

## Status

Proposed

## Context

A issue #593 pede um total de downloads oficiais por PDF e EPUB e atualização diária de baixo custo. A [ADR 0060](0060-propor-snapshot-editorial-engenharia-dotnet.md) já prevê coleta diária do livro e PR de revisão. A [ADR 0061](0061-propor-web-push-para-edicoes-do-livro.md) vincula notificações às edições oficiais. A coleta precisa preservar essa distinção e a exibição offline do livro.

## Decision

Propor um snapshot específico para contagens agregadas, coletado da mesma listagem pública de Releases que o catálogo e incorporado ao HTML das três páginas durante a geração. A observação alterada segue pela proposta existente em `editorial/sync-book`. O escopo de uma atualização exclusivamente métrica permite o snapshot de downloads, as páginas do livro, o sitemap e a revisão gerada do Service Worker. Um erro preserva o último snapshot válido. A data da observação permanece separada da edição e de seus eventos.

Quando o número exibido mudar, atualizar o `lastmod` dessas páginas conforme AGENTS.md. Se somente o detalhamento do snapshot mudar e o total exibido continuar igual, preservar `lastmod` e a revisão do shell. O RSS e a fonte de campanhas Web Push continuam exclusivamente editoriais.

A proposta preserva os fluxos protegidos de release. Incorporar métricas a uma publicação já autorizada aproveita os gates e o custo do lote existente, com a cadência de publicação desse lote. Despachar o Site Only separadamente exigiria revisão humana em `release-dev`, diff acumulado elegível desde a Full e execução das etapas vigentes, inclusive IndexNow. A cadência diária dedicada ou um modo sem IndexNow exigiriam uma decisão e homologação próprias. Uma Full diária acrescentaria etapas de infraestrutura e backend sem benefício para o contador. Uma consulta no navegador exigiria rede e dependência da API para a leitura.

## Consequences

A coleta pode ser diária e o site publicado pode continuar mostrando o último número aprovado até a próxima publicação. O primeiro rollout compartilhado inclui código protegido de automação e depende da publicação autorizada cabível. Em uma baseline compatível, os diffs futuros de contagem podem ser elegíveis ao Site Only quando o guard confirmar todo o intervalo e a revisão gerada do worker. A [SDD #593](../specs/issue-593-book-downloads.md) registra testes, custo estimado e rollback.
