# #578 — Homologação integrada de desempenho da CI/CD

[Roadmap #572](issue-572-ci-cd-performance.md) · [Baseline da semana de 22–28/12/2026 UTC](issue-573-ci-cd-baseline.md)

## Revisões e rastreabilidade

Branch `perf/ci-cd-workflow-optimization`, baseada na `main` em `27f3a5e5e418f226dd4b765f6979000bd7ec6f33`. A verificação desta etapa encontrou a mesma ponta de `main`, sem PR concorrente aberto ou branch remota dos roadmaps #530 e #540. A proteção estrita manteve os sete checks existentes. As alterações são internas, com diff vazio para páginas, assets públicos, `sw.js`, `sitemap.xml` e os workflows de publicação, recuperação e release.

| Requisito e issue | Checkpoint remoto | Contrato validado |
| --- | --- | --- |
| RF-01 · #573 | [8f01304](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/573#issuecomment-8190428706) | [Baseline e medição](issue-573-ci-cd-baseline.md). REST somente leitura, paginação completa, amostragem ponderada, tentativas e limites explícitos. |
| RF-02 · #574 | [64aad17](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/574#issuecomment-8190664975) | [Lighthouse](issue-574-lighthouse-performance.md). Plano vazio para manutenção comprovada. Inventário, contagens, budgets, fallback, relatórios e vínculo por tentativa. |
| RF-03 · #575 | [8212ae8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/575#issuecomment-8191283672) | [PWA](issue-575-pwa-cross-browser-performance.md). Chromium headless shell, Firefox e WebKit, cenários e capturas preservados. A rede isolada local impediu parte do WebKit; os runs hospedados passaram integralmente. |
| RF-04 · #576 | [7f9b3e6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/576#issuecomment-8191876770) | [Accessibility](issue-576-accessibility-performance.md). Processo reaproveitado e contextos isolados, com as mesmas URLs, larguras, asserções e evidências. |
| RF-05 · #577 | [4fbbb62](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/577#issuecomment-8192265679) | [Terraform](issue-577-terraform-performance.md). Cache efêmero por job com seleção conservadora. Formatação, locks assinados, plataforma, validações e testes preservados. |
| RF-06 · #578 | Branch e PR único no registro da issue | Homologação, comparação, rollback e acompanhamento. |

## Comparativo

Na janela histórica, a ferramenta encontrou 1.806 runs concluídos, com 122 cancelamentos, 129 falhas e 39 skips. A amostra de 217 runs e 1.260 registros de job projetou 4.284,3 min combinados para os três maiores, com lacunas explicitadas por evento. Os P50/P95 do censo de wall-clock e da amostra de runner por evento continuam no relatório anterior. Os pares hospedados abaixo tiveram tentativa única, sucesso de todas as verificações pertinentes e fila inicial observada de 0 s. Não há amostra pós-alteração de volume equivalente para tendência de cancelamentos, falhas ou P95 hospedado.

| Escopo equivalente | Antes | Depois | Leitura da evidência |
| --- | --- | --- | --- |
| Lighthouse, quatro PRs de manutenção em 29/12 | 106 medições por PR e 89,2 min de runner nos lotes observados | Replay, zero medições e check explícito por PR | Trabalho evitado no replay com custo histórico. A amostra é posterior à janela semanal e exclui os custos residuais do plano e da consolidação. |
| Lighthouse, mudanças globais/incertas e auditoria integral | 106 medições nos controles PR e 159 no inventário completo em full | Mesmas contagens e critérios por evento | Replays e testes de integridade. Ganho na coleta integral não foi medido. |
| PWA, despacho integral, três browsers | 747 s de runner, 279 s wall. Chromium instalou em 21 s | 740 s de runner, 285 s wall. Chromium instalou em 17 s | Um par hospedado. No download frio local, P50/P95 de 44,11/45,95 s para 17,23/21,37 s. |
| Accessibility, despacho integral, 65 URLs | 584 s de runner, 594 s wall. Responsivo em 303 s | 481 s de runner, 489 s wall. Responsivo em 239 s | Um par hospedado com 326 verificações responsivas iguais. No recorte local, P50/P95 de 68,202/81,366 s para 42,732/44,496 s. |
| Terraform, init/validate em dois roots | 4 downloads por teste. P50/P95 de 73,18/81,94 s | 2 downloads por teste. P50/P95 de 61,25/67,13 s | Três pares Windows. Cinco roots e 27 testes com mocks passaram. O controle integral hospedado valida locks e fallback. Terraform fica fora da soma dos três maiores. |

Nos dois pares hospedados comparáveis de PWA e Accessibility, o recorte somado passou de 1.331 para 1.221 s de runner. Essa diferença de 110 s (8,3%) abrange dois fluxos manuais. Parte da variação ocorreu em passos sem mudança. As evidências Lighthouse, PWA e Accessibility não compartilham uma população antes/depois adequada para uma redução combinada dos três. A meta de 25–30% equivaleria a cerca de 1.071–1.285 min na parcela projetada da semana. Os ganhos isolados justificam as mudanças mantidas. A meta combinada permanece **sem comprovação**. A coleta mede ocupação. Runners padrão em repositório público têm condições de cobrança próprias e a iniciativa não apurou fatura ou economia monetária. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

## Validação integrada

| Superfície | Evidência |
| --- | --- |
| Python e contratos de release | 790 testes passaram em container Debian Bookworm offline, com Python 3.14.5, Node 24.24.0 e dependências de conteúdo fixadas. Inclui provas editoriais e de recuperação com fixtures, Terraform, SEO e medição. |
| Seleção e testes Node | 246 passaram em Node 24.24.0. Inclui Lighthouse, Pa11y, seletor de acessibilidade, contratos PWA, analytics, headers, WebMCP, serviços e idiomas. |
| Actions e ADR | Actionlint 1.7.12 no Windows e na imagem da CI, zizmor 1.30.1 offline com os limiares do workflow e scanner de classificação passaram. [ADR Guard 1.12.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52564280404) aprovou os registros no SHA `4fbbb62`. |
| Lighthouse integral | [Run 52564269052](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52564269052), despacho full em `4fbbb62`, tentativa 1. Os sete lotes e o check consolidado passaram. O plano verificado declara 53 URLs × 3 medições e os artefatos correspondem à mesma tentativa. |
| PWA, acessibilidade e Terraform | Foram conferidos os runs hospedados candidatos das etapas #575–#577 e seus insumos na branch integrada. O workflow PWA e seus scripts e fixtures mantêm os bytes de `7353316`. A auditoria de acessibilidade usa o script e o workflow de `6ea875a`. O gate Terraform usa o workflow e o seletor de `cad0d05`, com o teste de modo de arquivo corrigido nesta etapa. As evidências hospedadas anteriores mantêm os SHAs originais e os checks de PR dependem da abertura do PR. |
| SEO e artefatos publicados | `sync-seo.py` em checkout isolado não gerou diff. `git diff --check` e a comparação com a main confirmaram ausência de alteração em sitemap, páginas, assets e Service Worker. |

A descoberta ampla no Windows encontrou incompatibilidades das fixtures de Bash, checkout e symlink. Em Linux, o teste novo de modo de arquivo também expôs uma falha da fixture, pois o bit executável mudava no índice sem corresponder ao arquivo de trabalho. O teste foi corrigido para alterar os dois e preservar a evidência no merge sintético. O seletor do Terraform permaneceu igual. Depois da correção passaram os 790 testes Linux e os 7 testes Windows da seleção Terraform. O PowerShell, Git, Docker e as ferramentas fixadas foram executados nos ambientes descritos em cada etapa.

A revisão do PR #579 identificou que reruns parciais podem reapresentar um job já executado com outro ID. A ferramenta passou a reconhecer esses registros pelo intervalo original e a excluir a duplicação de runner, job e step. O teste de regressão cobre reapresentação com ID igual e diferente, além de um job efetivamente reexecutado. A suíte Linux passou com 791 casos após o ajuste.

## Manutenção e rollback

- A lista Lighthouse é nominal. Caminhos novos precisam de prova de independência do Pages e das entradas de auditoria nos dois snapshots. Diante de escopo incerto, usar o fallback integral. O revert de `64aad17` restaura o seletor e seus testes juntos, preservando thresholds, artefatos e marcador protegido.
- Quando um cenário PWA passar a exigir o Chrome completo, restaurar a instalação Chromium anterior para esse workflow e verificar os três engines. Os contratos de origem permanecem no check Chromium. Os artefatos existentes permitem comparar as execuções.
- Se surgir regressão no compartilhamento do processo do responsivo, reverter somente o teste responsivo e executar as mesmas verificações completas. Conferir igualdade de rótulos e contagens, erros de contexto e diagnósticos axe.
- Para regressão na inicialização Terraform, reverter em conjunto o seletor, suas fixtures e o bloco de cache no workflow, ou usar a validação integral manual. Manter a verificação assinada de cada lockfile. O cache deste workflow é descartável e a reversão não requer operação de State.
- Após eventual merge autorizado, coletar sete dias UTC com a mesma amostragem estratificada da #573. Distinguir PR sem impacto, PR incremental, escopo global e execuções agendadas/manuais. Vincular dados aos SHAs, tentativas e versão do runner. Comparar P50/P95, tempos por passo, ocupação somada, falhas, cancelamentos e cobertura. Atribuir redução à mudança só com insumos equivalentes e investigar regressão material ou aumento de flakiness antes de declarar o resultado.

## Ajustes complementares após o merge do PR #579

O quality gate Site validation passa a executar os testes unitários offline da medição de workflows e do ciclo de vida do contexto Chromium. O gate Terraform fmt and validate executa as fixtures do seletor de inicialização no passo existente de testes de fingerprint e comparação, mantendo a reutilização editorial comprovada e o caminho integral em caso de incerteza. Nenhum novo job, dependência ou operação remota foi introduzido.

O teste responsivo preserva a falha primária de navegação/medição caso o fechamento do contexto também falhe; uma falha isolada de fechamento continua sendo tratada como erro. A recriação do processo e as três tentativas permanecem. Os caminhos do helper e de suas fixtures exigem auditoria integral de acessibilidade quando alterados. O rollback do teste responsivo deve restaurar juntos o script, o helper, a suíte unitária, sua integração ao Site validation e as entradas correspondentes no seletor.

A validação hospedada pertence aos checks do PR complementar. Não se infere novo ganho de performance destes ajustes de confiabilidade; a comparação de sete dias permanece necessária. Nenhum conteúdo publicado ou sitemap é alterado.

Validação local isolada do complemento: 10 testes da ferramenta de medição, 7 do seletor Terraform e 4 do contexto Chromium passaram (21 no total), além da sintaxe Node dos scripts afetados, parse YAML de ambos os workflows e diff check dos arquivos materializados. Actionlint, zizmor, suíte integral de seleção e auditoria em Chromium real não foram executados nesse recorte; permanecem sujeitos aos gates hospedados e à homologação do PR.
