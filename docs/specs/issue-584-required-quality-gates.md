# #584 — Quality gates obrigatórios

## Baseline e escopo

Especificação de implementação para a branch `feat/required-quality-gates`, baseada na `main` `a548a009e0198ff66bf6e6c73f53e88644e0255e`. A leitura da API confirmou sete checks da proteção clássica, vinculados ao GitHub Actions (15368), e cinco contextos no ruleset ativo da `main`, com atualização estrita. Nenhum ruleset transitório Sonar apareceu na consulta. O check reutilizável `SonarQube Cloud / SonarQube Cloud Quality Gate` foi observado na revisão de referência e será preservado. A configuração Sonar está habilitada e o secret dedicado existe.

O escopo é CI, automação editorial e preflight de release. O contrato de publicação, as aprovações existentes e o conteúdo indexável permanecem como definidos pelo repositório. A ativação é administrativa e posterior à homologação. Referências: [issue #584](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/584), [roadmap #572](issue-572-ci-cd-performance.md), [automação](../../.github/AUTOMATION.md) e [releases](../release-workflows.md). As issues #530, #540 e #581 estavam abertas no inventário inicial.

## Confiança e critérios por requisito

| Requisito | Contrato | Evidência de aceite |
| --- | --- | --- |
| RF-01 | `SonarQube required validation` exige sucesso dos testes, cobertura da mesma revisão, scanner e Quality Gate calculado pelo SonarCloud. O checkout da revisão candidata será explícito. Forks e Dependabot ficam fora do caminho com token. | Reprovar falha, skip, cancelamento, SHA ou evidência incorretos. Preservar a análise do PR interno e da `main`. Exercitar o fallback editorial sem elevação de privilégio. |
| RF-02 | `PWA Quality Gate` em todo PR para `main`. A validação integral mantém Chromium, Firefox, WebKit e os contratos atuais. | Demonstrar impacto, ausência comprovada, diff incompleto, despacho integral e rejeição de matriz parcial. Preservar os recortes e otimizações de #572. |
| RF-03 | `Cloudflare Edge Quality Gate` em todo PR para `main`. Em impacto, exigir os contratos atuais de Worker, origem e Terraform isolado. | Demonstrar execução integral, ausência comprovada e fallback para incerteza. Verificar isolamento de secret, OIDC, State e publicação. |
| RF-04 | Alinhar os 12 checks em automação editorial, validações pós-merge e preflight, com evidência de workflow por revisão e tentativa. | Exercitar seleção de runs, falha de push, gate ausente, concorrência editorial e perfis existentes. Entregar JSON candidato, procedimento administrativo e rollback. |

A [ADR 0013](../adr/0013-sonarqube-cloud-no-ci.md) orienta a integração Sonar. A proteção contra execução com secrets usa a origem do PR e a identidade do autor. Uma contribuição de fork ou Dependabot requer revisão dos arquivos e promoção para uma nova branch interna com novo PR de autoria humana autorizada. A revisão promovida precisa da própria análise. O fallback editorial por despacho exige comprovar PR interno aberto, origem automatizada e revisão exata, com diff limitado aos artefatos gerados permitidos. Uma prova indisponível bloqueia o gate.

PWA e Edge usam Git com revisões imutáveis. A ausência de impacto exige uma classificação positiva de todos os caminhos. Mudanças desconhecidas e prova incompleta executam a validação integral ou falham explicitamente. A consolidação avalia dependências mesmo após falha. Aplicam-se as ADRs [0029](../adr/0029-propor-integridade-e-leitura-offline-do-pwa.md) e [0040](../adr/0040-propor-gateway-edge-para-web-push.md).

A seleção pós-merge preserva as [validações proporcionais #349](issue-349-proportional-editorial-gates.md), a [elegibilidade #350](issue-350-editorial-release-eligibility.md) e o Lighthouse incremental por revisão da [ADR 0038](../adr/0038-propor-publicacao-editorial-incremental.md). A [ADR 0012](../adr/0012-controlar-publicacao-por-release-manual.md) e os perfis existentes continuam a reger a autorização. A comprovação técnica é pré-requisito da ativação.

## Requisitos não funcionais e homologação

- Preservar cobertura, thresholds, engines, pinning, permissões mínimas e segregação de produção. Usar `portfolio-ci-automation` e aplicar a [classificação de informação](../information-classification.md) às evidências públicas.
- Executar Actionlint, zizmor, suites de seletores, consolidação, release e editorial. Registrar falhas, limitações e conclusão hospedada por SHA quando disponível.
- Versionar a configuração candidata dos 12 contextos, todos de origem GitHub Actions. Confirmar nomes efetivos na API antes de ativar. Preservar a regra anterior e a proteção clássica durante a transição e documentar rollback.
- Consolidar as quatro etapas em um único PR. Solicitar Codex e CodeRabbitAI como revisores auxiliares.

## Checkpoints

| Etapa | Estado | Evidência |
| --- | --- | --- |
| SDD | Inventário concluído | Consulta somente leitura à proteção, aos rulesets e aos checks da baseline. |
| RF-01 | Implementado | `test_sonar*.py` (7), `test_editorial_validation.py`, Actionlint 1.7.12, zizmor 1.30.1 offline no limiar de CI, classificação e `git diff --check`. Os fixtures cobrem tarefa, revisão, tentativa, cancelamento, erro de API, origem editorial e arquivos fora de escopo. A análise hospedada, os eventos reais de forks/Dependabot e os dois caminhos editoriais ainda exigem comprovação. |
| RF-02 | Implementado | Seletor com Git local, pais do merge sintético ou intervalo de push e validação integral no despacho ou em caso de incerteza. Os 4 testes de seleção/consolidação, 11 testes de revisão PWA, 163 testes Node, Actionlint e zizmor offline passaram. A matriz exige os três engines e steps de contrato da tentativa, com SHA e identidade obtidos pela API. Matriz hospedada e execução Windows isolada fazem parte da homologação. |
| RF-03 | Implementado | O seletor compartilhado cobre Worker, lockfiles, infraestrutura, origem e contratos. O gate comprova os steps da tentativa antes de qualquer autorização de publicação. Passaram 5 testes de impacto e 5 de isolamento/autorização, 211 testes .NET, formatação e validação Terraform e 6 cenários com provider simulado, Actionlint e zizmor offline. A auditoria inicial bloqueou `minimatch` 11.0.12. O lockfile aproveita o recorte de dependências de desenvolvimento do [PR #583](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/583), com `minimatch` 11.0.31, para corrigir o [advisory](https://github.com/advisories/GHSA-p9q2-3w37-w9wr). O mesmo comando de auditoria retornou zero achados com o lockfile corrigido. A suíte isolada com o lockfile anterior passou 33 testes e dry-run. A instalação limpa e a repetição com o novo lockfile serão registradas na homologação. |
| RF-04 | Implementado | Inventário comum dos 12 contextos, com prova por workflow e tentativa. A automação editorial com token dedicado espera o evento de PR. O fallback espera os IDs despachados e confere os Check Runs do GitHub Actions. O merge recebe o SHA como precondição. Os perfis de publicação usam a mesma prova da `main`, com precedência de push e marcador Lighthouse para cobertura integral ou proporcional. Passaram os testes de contrato dos checks, monitor editorial, publicação editorial, Editorial Only, release, baseline Lighthouse, impacto, SEO, Sonar e isolamento Edge. |

## Ativação administrativa e rollback

O [JSON candidato](../../.github/rulesets/main-required-quality-gates.json) está desabilitado para importação. O mantenedor pode ativá-lo após o merge, a comprovação dos checks e o aceite da homologação. A configuração acrescenta os contextos de Sonar, PWA, Edge, backend e PDF à união dos sete gates existentes. Todos os 12 ficam associados ao GitHub Actions (`15368`), com branch atualizada, resolução de conversas, proteção contra exclusão e force push e lista de bypass vazia.

1. Exporte privadamente a configuração vigente da `main` e registre os rulesets ativos e os checks clássicos. Mantenha a proteção clássica e o ruleset anterior ativos durante a transição.
2. Confira os 12 nomes e a origem em um PR interno executado com a configuração integrada. Para inspeção somente leitura, use `gh api --paginate 'repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commits/<SHA>/check-runs?filter=all&per_page=100' --jq '.check_runs[] | {name, conclusion, app: .app.id, head_sha}'`. Confirme os jobs das tentativas correspondentes e a evidência de `main` usada pelos preflights. Um `success` do workflow sem o job exigido é insuficiente.
3. Confirme os cenários de risco sem operações produtivas. Confira um PR documental com os dois no-ops, um PR de impacto com as suites completas, os caminhos editoriais com token dedicado e despacho e a rejeição de Sonar sem análise. Teste fork/Dependabot em PRs controlados, preservando o isolamento de credenciais. A ausência de comprovação mantém a ativação pendente.
4. Em **Settings → Rulesets → New ruleset → Import a ruleset**, importe o JSON candidato e revise escopo, nomes, origem dos checks, atualização estrita, resolução de conversas, métodos de merge e ausência de bypass. Após o aceite, altere o status do candidato para **Active** e confira as regras efetivas e o bloqueio observado em PRs seguros. [Documentação do GitHub sobre importação e edição](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository#importing-a-ruleset)
5. Depois de comprovar a transição, o mantenedor pode retirar somente uma eventual exigência transitória do contexto `SonarQube Cloud / SonarQube Cloud Quality Gate` já substituída. Confirme a lista efetiva após a mudança. Codex, CodeRabbitAI e jobs de operações produtivas continuam fora do JSON candidato.

Para rollback administrativo, marque o novo ruleset como **Disabled** e confira a aplicação das proteções anteriores. Restaure a exigência transitória a partir do inventário privado se ela já tiver sido retirada. Corrija/reverta a implementação por PR e refaça os cenários de homologação antes de reativar. Para uma falha de workflow, preserve a evidência do SHA e da tentativa e reexecute a validação apropriada. O rollback dos checks é independente de publicação de Pages, Azure ou Cloudflare.

## Homologação integrada

- Há uma única branch e um PR de implementação. A evidência hospedada dos checks é registrada no PR com o SHA e os links dos runs. PRs adicionais de verificação e provas pós-merge ficam para a ativação pelo mantenedor.
- O RF-03 foi reexecutado com instalação limpa do lockfile corrigido. A auditoria passou sem achados. Lint, TypeScript, build isolado, os 33 testes do Worker e o dry-run passaram.
- No checkout integral passaram Actionlint 1.7.12, zizmor 1.30.1 em modo offline no limiar de CI, classificação de informação, sincronização SEO, 38 testes SEO, contratos Node de idiomas, serviços e WebMCP e `git diff --check`. O workflow hospedado executa o zizmor com auditorias online.
- A reprodução local da matriz PWA em Windows ficou inconclusiva. O servidor compartilhado da tentativa local não reproduziu o PID isolado dos runners e houve falhas de temporização e apresentação em cenários de navegador. Os contratos unitários passaram. A evidência de integração da matriz usa os três runners hospedados.
- A alteração cobre workflows, evidências internas de release e dependências de desenvolvimento do Worker. Nenhum recurso indexável foi alterado e a revisão de `sitemap.xml` permaneceu sem diff.
