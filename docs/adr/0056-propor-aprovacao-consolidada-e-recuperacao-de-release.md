# 0056 — Propor aprovação consolidada e recuperação de release

## Status

Proposed

## Context

Na 1.21.0, Terraform, Functions e GitHub Pages concluíram na primeira tentativa. O domínio canônico ainda servia outro conteúdo para `/sw.js`. Na segunda tentativa a leitura passou, mas o job de tag rejeitou a autorização herdada. Os dois despachos seguintes falharam ao interpretar o pacote candidato já implantado como se precisasse ser o pacote ancestral de rollback. A release ficou sem tag apesar dos efeitos em produção. A 1.19.0 e a 1.20.0 já haviam mostrado a mesma limitação de reexecução em fases pós-release.

O Full normal solicitava uma aprovação antes dos planos, outra para workload e outra para diagnostics, cujo plano só era produzido após o Apply de workload. Site Only e Editorial Only remontavam o artefato depois da aprovação. A ADR 0034 protege os bytes dos planos e a ADR 0054 descreve recuperação de efeitos pós-release após uma publicação formal.

## Decision

Fixar SHA, versão, escopo, modos e evidências antes da aprovação. No Full convencional, preparar ambos os planos Terraform sob as identidades de leitura existentes, o pacote Functions e o artefato Pages antes de `release-dev`. Usar a mesma aprovação humana para disparar os jobs segregados de Apply, deploy e publicação. Conservar planos binários privados versionados e aplicar somente os bytes planejados, mediante validação de contexto, estado, configuração, validade e digest. O procedimento avulso de diagnostics conserva seu gate próprio. A janela excepcional de migração das Function Keys preserva as provas e aprovações exigidas pela ADR 0043.

Reconhecer o pacote ativo com o SHA candidato mediante proveniência, pacote íntegro, smoke anterior e disposição comprovada da migração. Na retomada sem Pages publicado, revisar a infraestrutura e verificar o backend existente. A baseline de rollback continua sendo ancestral distinto quando houver substituição de pacote. Para Pages já publicado, usar o deployment original, os bytes do arquivo de build, os side effects registrados e uma prova pública atual para autorizar somente tag e GitHub Release. Web Push e IndexNow podem ser retomados em despachos independentes, com uma aprovação por operação e sem redeploy.

Quando o job Pages termina com falha ou cancelamento, a recuperação usa o status de sucesso ainda ativo, ligado ao job original e gravado durante sua etapa de deploy. O ID do status integra o escopo aprovado. A publicação normal e o finalizador de recuperação gravam recibos vinculados à execução no próprio pedido de criação da GitHub Release. A retomada valida autor, versão, tag, SHA e janela do publicador. Para uma publicação histórica sem recibo, o sucesso confirmado da etapa que publicou é necessário.

Manter `gh run rerun` restrito à validação sem efeitos. O histórico de aprovações do GitHub é vinculado ao run e o deployment de aprovação deve pertencer à primeira tentativa. Um novo despacho recalcula o escopo; se houve publicação, a recuperação vincula SHA e versão do run anterior ao run atual. Um log ausente, mudança de deployment, artefato expirado, estado Terraform inconclusivo ou IndexNow potencialmente aceito bloqueiam automaticamente a retomada correspondente.

Depois do bloqueio da 1.21.1 antes do Apply, vincular o State persistido e a observação do provedor ao manifesto privado de cada root. O binário revisado fornece a observação original. Após a aprovação, um plano temporário de refresh compara a leitura atual com essa observação. Workload e diagnostics usam o mesmo contrato, inclusive diagnostics avulso com sua autorização própria. A equivalência permite seguir com drift já revisado. Estado que mudou, leitura divergente ou evidência incompleta bloqueiam o Apply. [Especificação SDD](../specs/release-single-gate.md#observação-da-infraestrutura-no-full)

Foram considerados o reuso do parecer de outra tentativa, o expurgo de cache após falhas e o rollback automático de toda a infraestrutura. As três alternativas têm efeitos cuja autorização, extensão ou reversão o pipeline não consegue comprovar. [Mapa, simulações e operação](../specs/release-single-gate.md)

## Consequences

A proposta de homologação de borda do livro antecede a distribuição do artefato Pages. A evidência vincula a revisão da política CSP e o gate verifica os cabeçalhos públicos aplicáveis. A aprovação consolidada de release continua responsável por autorizar a operação. [ADR 0060](0060-propor-snapshot-editorial-engenharia-dotnet.md) · [Runbook de borda](../security/cloudflare-final-runbook.md#homologação-das-páginas-do-livro-antes-do-pages)

O mantenedor precisa examinar os dois planos privados antes do único clique da release Full convencional. O GitHub e o Azure continuam produzindo registros separados. Não há atomicidade entre fornecedores. Uma interrupção ainda pode exigir reconciliação manual quando uma ação começou, a qualificação da evidência expirou ou a publicação foi substituída. A preparação em paralelo pressupõe os alvos já existentes da raiz diagnostics, em linha com a baseline do ambiente único. Bootstrap e mudanças de alvos que dependam de um Apply anterior exigem operação separada e plano próprio.

A disponibilidade dos logs, jobs e artefatos originais limita a recuperação, inclusive para execuções históricas. A prova pública usa bytes canônicos e diferencia erro transitório de inconsistência persistente sem inferir a camada que serviu a resposta. A ativação da decisão depende de revisão humana da arquitetura e dos Environments existentes.

A comparação depende do formato interno de snapshots do Terraform 1.17.2 e dos dados que os providers retornam. Uma atualização da CLI exige confirmar o formato e repetir as provas isoladas. O lock do backend protege o State durante cada operação. Escritas externas ainda podem ocorrer no intervalo entre a observação e o Apply. A custódia, o lock de release e a rejeição do plano obsoleto reduzem o intervalo de risco e preservam a separação das identidades.
