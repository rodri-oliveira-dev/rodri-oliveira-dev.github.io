# 0051 — Propor prova de recuperação isolada de Web Push

## Status

Proposed

## Context

A [#378](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/378) registra uma Full que publicou Pages, tag e release e concluiu IndexNow, mas falhou no orquestrador Web Push. A recuperação isolada executou com sucesso. O roteador e a baseline Full continuaram tratando a publicação como incompleta. O fluxo de aprovação e as autorizações vigentes seguem a [ADR 0025](0025-harmonizar-releases-e-autorizacao-operacional.md).

## Decision

Propõe-se reconhecer recuperação vinculada à publicação efetiva em Full, Site Only e Editorial Only. Um registro versionado na tentativa do workflow associa o run original, a publicação, a autorização de recuperação e a conclusão comprovada em modo enqueue. O mesmo predicado informa roteamento e baseline. A classificação de alterações protegidas, a segregação de identidades e o lock de produção seguem vigentes. [Contrato e matriz de estados](../specs/issue-378-web-push-recovery.md)

Uma nova Full para regularizar a baseline repetiria etapas de publicação e infraestrutura. Inferir sucesso pelo estado geral do workflow perderia o vínculo com a tentativa e o modo. Um comprovante em armazenamento externo ou na release acrescentaria permissões de escrita. A proposta usa a evidência de jobs e steps do Actions, a aprovação por tentativa e os identificadores duráveis da publicação.

## Consequences

A [ADR 0054](0054-propor-recuperacao-isolada-entre-tentativas.md) detalha a extensão da prova para retries parciais. O recibo v2 inclui a tentativa mais recente da origem e conserva o vínculo com o job Pages que publicou.

O reconhecimento lógico preserva o resultado histórico de falha. A recuperação vinculada pode usar a revisão protegida do orquestrador para verificar pendências de uma publicação anterior. Inventário inconclusivo, prova indisponível, falhas mistas, dry-run e trabalho pendente bloqueiam a regularização. O comprovante não concede autorização para outra release e a consulta dos validadores permanece somente leitura. Homologação produtiva e aceitação desta decisão dependem de autorização humana.
