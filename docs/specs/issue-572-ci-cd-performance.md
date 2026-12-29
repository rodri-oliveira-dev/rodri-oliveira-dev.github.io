# #572 — Desempenho e consumo do CI/CD

## Escopo e dependências

SDD do [roadmap #572](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/572). Branch única `perf/ci-cd-workflow-optimization`, criada na #573 a partir da `main` em `27f3a5e5e418f226dd4b765f6979000bd7ec6f33`. A release pública mais recente observada era `1.22.3`; release e ponta da main são referências distintas.

| Requisito | Etapa | Contrato e verificação |
| --- | --- | --- |
| RF-01 | #573 | Inventário histórico, ferramenta somente leitura, baseline reproduzível e fixtures de API, tentativas, paralelismo e resultados incompletos. |
| RF-02 | #574 | `Lighthouse quality`, plano por dependência, lotes, budgets, duas medições por URL em PR e três em full. Cobertura vinculada ao SHA e à tentativa. |
| RF-03 | #575 | `PWA cross-browser` nos três engines. Preservar SW, 404, instalação, idiomas, biblioteca, leitura, consentimento e cenários offline. |
| RF-04 | #576 | `WCAG 2 AA accessibility`, objetivo WCAG 2.2 AA, cenários e seletor conservador. Preservar contratos de evidência editorial. |
| RF-05 | #577 | `Terraform fmt and validate`, roots e fornecedores fixados, fallback integral e segregação das operações autenticadas. |
| RF-06 | #578 | Matriz integrada, comparativo, rollback, monitoramento e PR único após o sexto push verificado. |

A proteção da main exige revisão, atualização da branch e os checks ADR Guard, WCAG 2 AA accessibility, zizmor security audit, Lighthouse quality, SEO metadata consistency, Site validation e Terraform fmt and validate. Preservar nomes, permissões, pinning, cobertura, thresholds, contratos de fallback e provas das releases Full, Site Only, Editorial Only e recuperação. Nenhuma operação produtiva faz parte do benchmark.

Os roadmaps #530 (publicação agendada) e #540 (desempenho do produto Web/PWA) estavam abertos. Suas branches prescritas e PRs concorrentes abertos não foram encontrados na consulta inicial. Revalidar antes de cada alteração. Preservar as ADRs [0010](../adr/0010-tratar-acessibilidade-como-requisito-transversal.md), [0029](../adr/0029-propor-integridade-e-leitura-offline-do-pwa.md) e [0038](../adr/0038-propor-publicacao-editorial-incremental.md) e os contratos de [automação](../../.github/AUTOMATION.md) e [release](../release-workflows.md). A medição somente leitura desta etapa usa a arquitetura existente.

## Protocolo de comparação

1. Fixar revisão de controle e candidato, versão do runner/OS, tooling, diff, evento, modo e conjunto efetivo de entradas. Registrar SHAs, resultados, arquivos ou cenários previstos e executados, número de medições e artefatos verificáveis. Mudança de conteúdo, ferramenta ou runner exige novo controle equivalente.
2. Medir PRs sem impacto, incremental e global/incerto onde houver seletor. Usar push para PWA, Accessibility e Terraform, e schedule/manual full para Lighthouse. Separar o manual incremental editorial do manual full; se a modalidade histórica for indeterminada, não usá-la como par controlado. Cobrir cancelamentos e falhas separadamente. Não despachar release ou operações autenticadas.
3. Em cada estrato de interesse, medir pelo menos três pares intercalados com os mesmos insumos, carga e condições de cache. Em ganho dependente de cache, medir miss e hit separadamente e demonstrar reprodução íntegra no miss. Fixtures locais podem demonstrar equivalência e estimar gargalos, com indicação do ambiente. Uma amostra histórica ou um diagnóstico local não mede por si só o ganho em runners hospedados.
4. Reportar segundos de wall-clock, P50/P95 por run e tentativa, fila inicial e espera de jobs quando observáveis, soma de segundos de runner, jobs/steps, cancelamentos, falhas e skips. Em amostra menor que 20, P95 é descritivo. Reportar regime, tamanho e dispersão. Não somar percentis ou latências de jobs concorrentes para obter wall-clock.
5. Antes de manter um candidato, exigir cobertura equivalente, testes positivos e negativos, diagnóstico preservado e melhoria mediana de pelo menos 5% no indicador alvo, fora da dispersão observada do controle. Investigar piora mediana de 5% ou mais no indicador complementar e qualquer regressão material de cauda, falha ou cobertura. Repetir diante de ruído, e registrar hipótese inconclusiva ou rejeitada quando não houver benefício sustentado.
6. Para a meta exploratória de 25–30% nos três maiores ofensores, comparar somas de runner ponderadas pelo mesmo volume de eventos/escopos da baseline. Separar redução medida, projeção e lacunas. Os minutos estimam ocupação computacional. Cobrança depende de dados financeiros e fica fora da medição.

## Baseline e checkpoints

A janela histórica usa criação de run em `[2026-12-22T00:00:00Z, 2026-12-29T00:00:00Z)`. A coleta e seu resultado são descritos no relatório da #573. Dados públicos agregados seguem a [política de classificação](../information-classification.md).

Ao encerrar cada etapa, registrar testes, Actionlint, medidas e limitações, fazer commit e push regular, conferir SHA remoto e atualizar a issue e o roadmap. A etapa seguinte depende dessa verificação. Manter issues abertas até aceite. Se houver bloqueio crítico, interromper, manter falha visível e registrar o motivo.

## Rollback e acompanhamento

Antes do PR, remover um candidato reprovado por ajuste rastreável na mesma branch. Após eventual merge autorizado, usar revert revisado ou restauração do seletor para full conforme o workflow, mantendo checks e cobertura. Conferir depois do merge uma semana UTC comparável de métricas por evento e escopo, com revisão do P95, cobertura, cancelamentos, falhas e cache antes de atribuir ganho. As etapas não operam deploy, state, ambientes ou proteção de branch.
