# 0046 — Propor release de configuração no mesmo SHA

## Status

Proposed

## Context

A release Full 1.15.0 implantou o backend no SHA `6d0e0ad`. Uma tentativa Full para uma mudança exclusivamente de configuração no mesmo SHA falhou ao resolver o pacote de rollback. O resolvedor consulta o último backend comprovadamente implantado e exige que seu SHA seja um ancestral distinto do candidato. Após a falha, os jobs de infraestrutura e publicação foram pulados. [Release 1.15.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49398127656) · [Tentativa bloqueada](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49422231399)

O Git identifica a revisão do código. Alterações administrativas podem mudar a configuração efetiva sem alterar essa revisão. A release Full utiliza a ancestralidade e a identidade do pacote para comprovar a origem do binário de recuperação. Uma execução dedicada à configuração precisa de evidências que identifiquem a configuração aprovada e a comprovadamente aplicada.

## Decision

Propor um fluxo manual dedicado para mudanças de configuração com escopo permitido e verificável. Vincular a aprovação e o registro de execução ao SHA protegido, ao digest da configuração desejada, aos alvos autorizados e à tentativa. Comprovar antes da aprovação que o artefato implantado continua com a mesma identidade verificada e que a operação dispensa novo deploy de código. Registrar a configuração anterior recuperável em custódia privada, seu digest e os testes proporcionais ao escopo. Revalidar essas precondições imediatamente antes da aplicação e registrar o estado efetivo após a operação.

Preservar segregação de credenciais, approval por tentativa, lock de produção, trilha de auditoria e validações pré e pós-operação. Exigir que a recuperação restaure a configuração anterior comprovada e passe por validação posterior. Evidência incompleta, drift, alteração de binário ou log incompleto de uma aplicação parcial bloqueiam o caminho dedicado até reconciliação. Mudanças que exijam novo binário continuam sujeitas aos requisitos do Full.

As alternativas analisadas são manter toda alteração no Full, aceitar o mesmo SHA como candidato de rollback do Full e criar commits artificiais para satisfazer ancestralidade. Usar sempre o Full exige um novo candidato elegível e repete operações de código para um escopo administrativo. Relaxar a ancestralidade deixa sem prova a revisão anterior de recuperação. Commits artificiais criam uma nova identidade Git sem identificar o estado de configuração aprovado ou aplicado.

## Consequences

- Um mesmo SHA poderá identificar o código associado a mais de uma operação de configuração, cada qual com digest e tentativa próprios.
- O fluxo exigirá testes de idempotência, concorrência com Full, drift após aprovação, falha parcial e recuperação. Evidências públicas se limitarão a estados, resultados agregados e referências sanitizadas.
- O [contrato de rollback do backend](../release-workflows.md#rollback-exceções-e-recuperação) do Full continua vigente. A implementação e a homologação da proposta dependem de revisão e aprovação próprias.
