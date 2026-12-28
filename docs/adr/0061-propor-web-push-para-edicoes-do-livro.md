# ADR 0061 · Propor Web Push para edições de Engenharia .NET

## Status

Proposed

## Context

A [issue #561](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/561) trata de uma finalidade nova. As ADRs [0022](0022-consolidar-privacidade-web-push-antes-do-piloto.md), [0025](0025-harmonizar-releases-e-autorizacao-operacional.md) e [0060](0060-propor-snapshot-editorial-engenharia-dotnet.md) definem, respectivamente, consentimento, autorização de publicação e identidade da edição. O consentimento de artigos não cobre o livro.

## Decision

Propor o reaproveitamento do pós-release, dos registros Cosmos, da fila e do gateway. Usar o SHA da tag oficial do livro como identidade, com namespace de campanha próprio, e comparar o snapshot do SHA autorizado com os bytes publicados. Registrar o histórico na primeira observação. Uma autorização de retomada tem limite UTC explícito para novas campanhas e conserva o trabalho já elegível enquanto válido.

Compilar o orquestrador da revisão imutável do workflow em todo enqueue. O leitor consegue conferir pendências de livro após rollback de Pages. A revisão publicada fornece os catálogos e mantém o vínculo com a prova de publicação.

Manter consentimentos separados na inscrição do navegador e exigir confirmação do Service Worker ativo para livros. Reusar a credencial de cancelamento para gerenciar preferências e manter o cancelamento global explícito. Sem artigos ativos, o registro usa um tipo fora da consulta legada de entrega e conserva o estado aceito pelo cancelamento global anterior. O histórico de livro tem seu próprio documento de baseline no container existente. A [especificação #561](../specs/issue-561-web-push-book-editions.md) detalha condições, retenção, recuperação e homologação.

Consideramos usar o RSS do livro, compartilhar o consentimento de artigos ou manter outra fila. O RSS inclui eventos de capítulos, o consentimento existente tem finalidade delimitada e outra fila acrescentaria recursos e autorização operacional. O snapshot publicado já contém a evidência necessária e a infraestrutura existente oferece deduplicação e recuperação.

## Consequences

O livro acrescenta uma leitura do catálogo publicado e uma verificação condicional da assinatura antes do transporte. O custo depende da atividade e será medido na homologação. Uma campanha lógica tem identidade única. O provedor pode aceitar uma notificação antes de uma revogação e a entrega visual depende do dispositivo. A habilitação da finalidade, a janela de homologação e qualquer operação real exigem decisão humana separada.
