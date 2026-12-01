# ADR 0012: Coordenar releases manuais do monorepo

## Status

Accepted

### Atualização de 01/12/2026 — autorização interna versionada

O proprietário decidiu publicar o Web Push com os riscos residuais descritos na ADR 0025. O comentário GO separado e a consulta ao estado das issues #155/#156/#167 deixaram de ser gates de governança interna. O preflight e o pós-release verificam a decisão versionada em `operational-go.json` e na ADR 0025. Permanecem a aprovação do Environment por execução, validação do SHA e dos quality gates, manifesto Terraform sem deleções/substituições, OIDC/RBAC segregados, kill switches, rollback íntegro, smoke, Pages antes do enqueue e tag/release imutáveis. A decisão versionada não executa operações por si só.

### Proposta posterior de harmonização

A [ADR 0025](0025-harmonizar-releases-e-autorizacao-operacional.md), ainda `Proposed`, registra a substituição dos inputs transitórios por estado operacional e evidências persistentes, seleção automática do rollback e Web Push no Site Only. A decisão aceita aqui sobre um único gate humano em `release-dev`, plano efêmero no job protegido, segregação de identidades e bloqueio de publicação automática permanece vigente. Esta referência não aceita automaticamente a nova decisão.

### Atualização de 29/11/2026 — autorização humana centralizada

Decisão aprovada explicitamente pelo proprietário e operador do portfólio em 29/11/2026: cada execução normal de `Release and Deploy` passa a exigir exatamente uma aprovação humana, depois do preflight e antes da primeira operação mutável. O Environment exclusivo `release-dev` possui Required Reviewer, aceita a aprovação do próprio proprietário, restringe deployments à `main` e não contém identidade, variável, secret ou permissão OIDC da Azure. O job `release_approval` registra SHA, run, tentativa, evento, referência e escopo sanitizado; rejeição, cancelamento ou falha impedem todos os dependentes.

Os Environments `terraform-dev`, `diagnostics-dev`, `functions-dev`, `web-push-notifications-dev` e `github-pages` continuam separados e responsáveis pelas identidades, variáveis, secrets, subjects OIDC e restrições de branch. Depois que o novo gate estiver versionado na `main`, Required Reviewers redundantes devem ser removidos dos quatro primeiros, sem alterar seus demais atributos. Workflows independentes mutáveis recebem seu próprio job no mesmo `release-dev`; workflows reutilizáveis de Diagnostics e Web Push verificam pela API de Deployments um gate bem-sucedido do GitHub Actions para o mesmo run e SHA da execução, em vez de confiar em input booleano. Dry-runs, planos e probes somente leitura não adquirem autorização humana desnecessária.

A centralização é proporcional a um portfólio pessoal sem equipe operacional segregada: reduz esperas repetidas sem unir identidades ou ampliar RBAC. Permanecem como controles compensatórios a revisão imutável, branch protection, concorrência exclusiva, confirmações exatas, allowlists, bloqueio destrutivo, kill switches, privacidade, idempotência, smoke tests e aplicação do arquivo de plano efêmero validado no mesmo job. Os planos de workload e Diagnostics continuam sendo produzidos depois da aprovação porque antecipá-los exigiria expor credenciais de State antes do gate ou transportar um plano sensível entre jobs; essa mudança seria desproporcional. O resumo prévio informa essa limitação e os riscos, e deletes/replacements permanecem bloqueados sem autorização explícita.

Alternativas rejeitadas: manter uma aprovação por identidade, pelo atrito sem segregação humana real; concentrar credenciais no `release-dev`, por violar privilégio mínimo e subjects imutáveis; e simular aprovação por API/PAT, por eliminar o controle humano. Rollback operacional restaura temporariamente os Required Reviewers originais antes de desabilitar o gate central, sem alterar IAM ou State. A decisão não cria serviço Azure, recurso Terraform ou custo fixo novo; permanecem apenas minutos de Actions e o consumo variável já existente quando uma release é efetivamente autorizada.

### Atualização de 29/11/2026 — duas janelas e atestação pré-abertura

O fechamento de #155/#156/#167 deixa de representar, isoladamente, evidência operacional. A primeira abertura pública exige `PRE-LAUNCH-VALIDATIONS-CONFIRMED` no Environment protegido somente para os controles comprováveis antes da ativação, além das confirmações de ativação/enqueue, kill switches e aprovações existentes. Instalação, consentimento/inscrição real, cancelamento, recuperação, recadastro, entrega visual, offline, multiaba, compatibilidade física, logs e custos do uso real formam uma segunda janela imediatamente posterior e não são afirmados por esse input.

A mesma release pode receber `enable_public_web_push=true` e `enable_manual_web_push_test=true`, preservando as confirmações independentes. A Action administrativa continua inutilizável sem o Secret do dispositivo do controlador, os três switches, OIDC/app role e aprovação por execução. Pushes e merges da `main` continuam executando somente CI. A baseline editorial sem estado anterior registra o catálogo já publicado e não cria campanhas históricas.

### Primeira ativação pública do Web Push (refinamento aprovado em 28/11/2026)

Preservar os dois workflows. A primeira publicação que altera Terraform, backend e frontend deve usar `Release and Deploy` e manter a ordem efetiva Terraform → Diagnostic Settings → Backend → Frontend → Tag → Release → Pós-release. `Release and Deploy (Site Only)` continua permitido apenas para publicações posteriores comprovadamente restritas ao site; seus classificadores devem bloquear IaC, backend e contratos protegidos de Web Push.

A ativação pública exige, no preflight do fluxo completo, `enable_public_web_push=true`, confirmação exata `ENABLE-PUBLIC-WEB-PUSH`, pós-release em `enqueue`, confirmação `ENQUEUE` e fechamento de #155, #156 e #167. O Environment do pós-release preserva seus switches independentes e aprovação. Essa combinação liga configuração pública, inscrição, cancelamento e processamento no mesmo plano; qualquer ausência falha antes do Apply. A autorização registrada não executa release, Apply, deploy ou envio por si só.

## Context

O portfólio era publicado a cada push na main, em paralelo com as validações, enquanto a tag era criada após os gates de um único PR. O deploy nativo por branch também pode competir com o artefato que inclui os currículos em PDF. A frequência de integração não representa necessariamente a frequência de entrega desejada.

Com o backend Web Push em Azure Functions e a infraestrutura Terraform (ADR 0009), a release envolve componentes com dependências e permissões diferentes. Publicar o frontend antes dos recursos ou contratos de backend pode expor funcionalidades indisponíveis. Mudanças editoriais, por sua vez, não justificam provisionamentos ou releases independentes a cada merge.

## Decision

Adotar Continuous Delivery. PRs e pushes na main mantêm CI e quality gates automáticos, sem efeitos de implantação. O workflow orquestrador completo, Release and Deploy, iniciado por workflow_dispatch na main, define o incremento SemVer e fixa o SHA da revisão. O acionamento manual não substitui aprovação de Environments nem autorização de custos. Excepcionalmente, no primeiro provisionamento, o mesmo workflow oferece um modo de fundação sem criação da Function, publicação ou tag, para permitir a atribuição separada de IAM e configuração de VAPID antes da release completa. O modo normal preserva a ordem de jobs; a segunda execução usa a revisão então aprovada e revalida o plano.

Entre o preflight e o Terraform, um único job `release_approval` no Environment `release-dev` concentra a autorização humana da execução e da revisão. Os jobs posteriores mantêm seus Environments de identidade, mas dependem direta ou transitivamente desse gate e não repetem Required Reviewers. O manifesto do plano Terraform continua fail-closed e o arquivo efêmero validado é aplicado no mesmo job.

A ordem de dependência dos jobs será:

1. Preflight: verificar origem GitHub Actions do Pages, revisão confiável, gates obrigatórios (inclusive os condicionais exigidos pelo impacto), versão e registro da última implantação.
2. Terraform: planejar e aplicar somente o root do workload em um único job protegido, com locking. A aprovação do Environment autoriza o job a gerar o manifesto fail-closed e aplicar exatamente o arquivo de plano efêmero validado; não existe segundo deployment do mesmo Environment entre plan e apply. O bootstrap do backend remoto de State, identity-reconciliation e runtime-iam ficam fora do apply de release; o modo de fundação inicial aplica somente os recursos previstos no root do workload. Bloquear destruições e substituições críticas sem autorização específica.
3. Backend: implantar pacote compilado e testado para o mesmo SHA, usando outputs não sensíveis da infraestrutura; verificar health e compatibilidade.
4. Frontend build: gerar e validar PDFs PT/EN/ES e montar artefato por allowlist de conteúdo público; excluir infraestrutura, backend, State, planos, configurações e arquivos internos.
5. Frontend deploy: publicar exclusivamente por GitHub Actions no Pages e verificar a revisão efetiva, rotas e PDFs.
6. Create tag: criar tag SemVer anotada para o SHA efetivamente implantado, sem mover ou sobrescrever tags.
7. Create release: criar GitHub Release e changelog desde a última release publicada, reutilizando a tag validada.
8. Post-deployment: IndexNow e, futuramente, Web Push conforme ADR 0005; falha de distribuição não desfaz a publicação.

Jobs de implantação devem declarar dependências explícitas por needs; falha ou ausência de pré-requisito obrigatório impede as etapas seguintes. Terraform e backend podem registrar no-op comprovado para mudanças sem impacto, nunca considerar componente obrigatório ausente, falha ou skip inesperado como sucesso. A integração do workload foi concluída na issue #148. O modo de fundação inicial não publica frontend, backend ou metadados de release; a execução completa depende do gate #142 e das autorizações e verificações da issue #149. A ativação de inscrições e envio permanece sujeita aos gates posteriores, incluindo #150.

A concorrência de releases manuais deve ser exclusiva entre operações que alteram o mesmo ambiente, sem cancelar deploy em andamento. A concorrência de CI usa grupos próprios por Pull Request ou referência e pode cancelar somente a execução anterior do mesmo contexto; CI nunca compartilha nem substitui a fila de release. Revalidar a ordem de publicação e o SHA registrado antes de operações mutáveis e reexecuções; não implantar revisão antiga sobre uma mais recente. Um merge posterior não altera a revisão em implantação nem impede finalizar metadados da revisão já publicada, desde que as evidências confirmem que não foi superada.

Usar OIDC com identidades distintas para infraestrutura, backend e enqueue, Environments protegidos e RBAC mínimo; permissões GitHub por job, Actions pinadas e checkout sem credenciais persistidas. Planos, State e segredos não devem aparecer em logs ou artefatos públicos. O frontend e as prévias de PR não recebem credenciais Azure.

Alternativas consideradas:

- Deploy a cada merge com aprovação por Environment: preserva aprovação, mas cria execuções mesmo sem intenção de release e não coordena componentes.
- Workflows independentes: permitem cadências distintas, mas exigem coordenação manual ou mecanismo adicional de consistência. Workflows reutilizáveis continuam adequados como implementação de jobs, sem gatilhos independentes de implantação.
- Pipeline única manual: oferece sequência auditável, SHA e versão comuns, aprovações por responsabilidade e agrupamento de vários PRs. O custo de coordenação é aceitável para a escala do portfólio.

A [ADR 0018](0018-segregar-diagnostic-settings.md) complementa o fluxo: os Diagnostic Settings são operados em root separado, com verificação da fundação antes do plano/apply completo e verificação dos quatro settings antes do deploy do backend. A fundação não implica observabilidade pronta. A release completa chama o workflow reutilizável de diagnostics após aplicar o workload, com confirmação adicional `APPLY-DIAGNOSTICS` e um único job protegido de plan/apply na identidade dedicada. O acionamento manual de diagnóstico e as operações Terraform autenticadas compartilham a fila de release, sem adquirir a mesma fila dentro do workflow reutilizável.

Refinamento operacional aprovado em 27/11/2026: workload e diagnostics deixaram de usar dois deployments protegidos sequenciais para plan e apply. Cada identidade continua segregada em seu próprio Environment, mas recebe uma única aprovação por execução. O plano é gerado depois dessa aprovação, validado por manifesto sem valores e aplicado pelo mesmo job. Essa escolha reduz intervenções humanas repetitivas, mas transfere a revisão do plano de uma pausa manual entre jobs para controles automáticos fail-closed; por isso SHA imutável, allowlists, bloqueio destrutivo, locking e aplicação do arquivo exato permanecem obrigatórios.

### Publicação independente do site (refinamento aprovado em 28/11/2026)

Manter integralmente o workflow `Release and Deploy` e adicionar `Release and Deploy (Site Only)`, manual e restrito à main. O segundo reutiliza a semântica de versão/tag/release e os quality gates existentes, mas inicia na etapa de geração de PDFs e build público após preflight próprio. Preserva o Environment github-pages, a fila exclusiva de produção e a conferência do SHA. Não possui etapas Terraform, Azure Functions ou credenciais Azure. IndexNow é executado após a release; Web Push limita-se à evidência dry-run sem autenticação Azure. Processamento real continua sujeito ao workflow de reconciliação existente e suas autorizações.

A última execução manual do workflow completo deve estar concluída com sucesso, incluindo workload, diagnostics, pacote, deploy e smoke do backend. A revisão de referência deve ser ancestral da main selecionada. Uma allowlist conservadora de diferenças de árvore permite somente mudanças de site e automação/documentação correspondente; backend, IaC, contratos de integração Web Push protegidos e caminhos desconhecidos bloqueiam o fluxo e exigem Release and Deploy. O baseline e os gates são revalidados imediatamente antes do deploy, inclusive em reexecuções. Tag e release só são criadas após confirmação do deployment Pages bem-sucedido para o SHA, sem aceitar publicação superada. A análise por caminhos não substitui revisão de compatibilidade semântica; não constitui verificação independente de drift na Azure.

A duplicação do trecho de orquestração do site é aceita para preservar o workflow completo sem alterações; revisar ambos quando o processo de publicação mudar. A nova opção não autoriza nenhuma implantação por si só.

## Consequences

O acionamento editorial automático do Site Only após merge confirmado é proposto na [ADR 0026](0026-reconciliar-publicacao-editorial-com-site-only.md). Essa proposta preserva a aprovação humana em `release-dev`, os gates e a proibição de deploy por push; não altera retroativamente a decisão registrada aqui.

A main pode ficar à frente da produção por decisão operacional. A publicação requer ação humana e validações bem-sucedidas. Pages deve usar GitHub Actions, não publicação por branch.

A pipeline não é uma transação distribuída. Um apply bem-sucedido não é revertido automaticamente por falha de backend; backend e frontend devem preservar compatibilidade durante a janela de implantação. Recuperação usa registro do SHA, versão, pacote e resultados por componente. Reexecutar somente estágios necessários quando seguro, sem repetir alterações destrutivas, recriar tags ou reimplantar revisões superadas. Rollback de infraestrutura exige revisão de plano e State, nunca destroy automático. A redução para uma aprovação por identidade significa que o revisor aprova a execução limitada pelos validadores, não um plano já materializado; qualquer ampliação das allowlists ou do input destrutivo continua exigindo revisão explícita.

O PR #185 iniciou a transição para publicação manual; o [PR #188](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/188) integrou a implementação das issues #143 a #148, com CI aprovada. A execução autenticada, o primeiro provisionamento, a configuração de IAM/VAPID e os smoke tests reais permanecem na issue #149. A aceitação formal desta ADR segue a revisão e o merge deste PR de documentação. A aprovação desta decisão não autoriza provisionamento, ativação de inscrições ou envio real. A hospedagem permanece conforme ADR 0001; privacidade e publicação confirmada permanecem válidas.
