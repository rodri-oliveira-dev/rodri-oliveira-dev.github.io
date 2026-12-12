# Governar a janela administrativa de Web Push

## Status

Proposed

## Context

O teste manual #399, relacionado ao roadmap #357, recebeu HTTP 401 porque `Notifications__ManualTestEnabled=false`. A release normal declara esse valor como falso e a variável de Environment que permite executar o workflow de envio não altera a Function App. Uma tentativa autorizada de mudar App Settings falhou ao encontrar `AzureWebJobs.register-subscription.Disabled`, incompatível com a desabilitação de funções em Linux. A plataforma pode reiniciar a Function App ao mudar configurações. Function Keys individuais estão vinculadas aos identificadores internos de cada operação.

## Decision

Renomear somente `register-subscription` e `revoke-subscription` para `RegisterSubscription` e `RevokeSubscription`. Manter as rotas HTTP e a autorização Entra/Function Key. Os três kill switches continuam como App Settings independentes; um manifesto versionado gera seus nomes Terraform e testes conferem o assembly compilado.

Terraform mantém a janela fechada por padrão. Uma operação administrativa separada consulta, abre por até 30 minutos e encerra os App Settings via Azure CLI, usando identidade federada própria no Environment `terraform-dev` e role ARM atribuída à Function App, após aprovação central no `release-dev`. A role permite leitura/listagem e escrita de App Settings; Azure RBAC não restringe escrita por chave, portanto a revisão do script e do escopo é controle essencial. A identidade de envio continua sem ARM. O backend verifica flag e expiração UTC em todas as etapas do teste; o emissor consulta o estado por rota administrativa autenticada antes de enviar. Fechamento e consulta final são obrigatórios. Expiração limita falhas parciais; o fechamento operacional reconcilia o drift.

## Alternatives

- Habilitar pelo Full/Terraform: acopla diagnóstico à publicação e permite abertura inadvertida; rejeitado.
- Conceder ARM à identidade de envio para consulta: mistura responsabilidades; rejeitado.
- Usar host/master key ou liberar rota no Worker: amplia acesso e ameaça; rejeitado.
- Criar serviço de agenda, slot ou ambiente permanente: complexidade e custo sem necessidade. Flex não oferece slots para este fluxo.
- Alterar só a flag via CLI sem prazo: deixa risco de endpoint aberto após cancelamento; rejeitado.

## Consequences

Há uma identidade e role novas, sem serviço Azure adicional. O root `notification-iam` e os App Settings exigem operações futuras separadas e aprovadas; esta ADR não as autoriza. A migração das Function Keys e secrets do Worker depende de gates humanos e pode exigir roll-forward. A expiração não substitui a verificação de fechamento. A homologação física continua pendente.
