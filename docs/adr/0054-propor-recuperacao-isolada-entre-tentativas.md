# 0054 — Propor recuperação isolada entre tentativas de release

## Status

Proposed

## Context

Na Full 1.19.0, Pages, backend, smoke, tag e GitHub Release concluíram. IndexNow falhou no checkout. O rerun herdou jobs concluídos e falhou na verificação de aprovação humana antes de submeter URLs. A API atribuiu outros IDs de job aos registros herdados, enquanto Pages manteve o vínculo com o job original. O contrato de recuperação rejeitava todo run com mais de uma tentativa. [Execução pública](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50374861039)

## Decision

Usar inventários completos por tentativa com os IDs do primeiro grupo de jobs efetivamente executados. Exigir que tentativas posteriores preservem os resultados e a execução das etapas fora do componente que falhou. Provar Pages pelo deployment do job original e a GitHub Release pela tag e pelo intervalo em que foi publicada. Se a publicação mudou, se uma etapa foi repetida fora do escopo ou se o histórico é inconclusivo, interromper.

Exigir um novo despacho e uma aprovação de escopo em `release-dev` para efetuar a recuperação. A API registra pareceres por run. A execução da recuperação usa a primeira tentativa de um novo run, a identidade exata do job de autorização e a comparação entre o plano apresentado e a prova recalculada. Manter o lock de produção e recuperar apenas o componente afetado.

Repetir automaticamente leituras transitórias e submissões IndexNow recusadas por limite de frequência, com orçamento fixo. Uma resposta perdida ou inconclusiva após um POST bloqueia o reenvio. Usar registros existentes de Actions, Pages e release, sem introduzir uma escrita em metadados de release ou outra dependência. [Contrato e matriz de verificação](../specs/release-operational-resilience.md)

Na Full 1.20.0, a leitura de evidência Web Push falhou primeiro. O rerun concluiu a leitura e parou no gate de autorização. A prova passa a identificar a falha de cada tentativa e admite avanço ordenado nessa cadeia. Jobs herdados conservam horários e steps, com a exceção dos horários de jobs ignorados. Jobs que avançam precisam pertencer à tentativa em que foram executados. Preservar o formato dos recibos e o vínculo com Pages e release da primeira tentativa. [Incidente #483](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/483)

Executar a prova pública após Pages e antes da tag, usando a revisão selecionada como referência. Reutilizar o mesmo verificador no Web Push. Repetir somente a leitura com evidência recuperável dentro do orçamento e interromper se os bytes seguirem divergentes. Foram consideradas a invalidação global de cache e a repetição do deploy. As duas opções alterariam produção sem demonstrar correção dos bytes efetivamente servidos.

Consideraram-se um rerun da Full, a aprovação inferida de um job verde e a leitura apenas do inventário mais recente. Essas opções arriscam repetir mutações, aceitar autorização de outra tentativa ou associar a publicação a um job que nunca executou.

## Consequences

O histórico precisa permanecer consultável. A recuperação prova até dez tentativas e exige intervenção quando ultrapassa esse limite, quando uma chamada de efeito termina sem comprovante ou quando faltam etapas. Enqueue Web Push conserva deduplicação, lease e verificação de pendências duráveis. A correção da automação passa pelos gates existentes e pode exigir Full para uma futura publicação, conforme a classificação de caminhos. A operação produtiva requer autorização separada. [Autorização operacional](0025-harmonizar-releases-e-autorizacao-operacional.md) · [Prova Web Push](0051-propor-prova-de-recuperacao-isolada-web-push.md)
