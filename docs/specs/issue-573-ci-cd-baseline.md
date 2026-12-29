# #573 — Baseline de GitHub Actions

[Contrato do roadmap #572](issue-572-ci-cd-performance.md) · [Issue #573](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/573)

## Inventário e ambiente

O checkout base contém 41 arquivos de workflow. Os quatro fluxos diretamente estudados e seus pontos de comparação são:

| Workflow | Eventos no SHA base | Unidade de execução a controlar |
| --- | --- | --- |
| Lighthouse CI | PR, cron diário, manual integral ou incremental editorial | Plano, lotes, coleta, asserts, consolidação. Preservar as medições de cada URL no mesmo lote e os relatórios por tentativa. |
| PWA cross-browser | PR e push com filtros, manual | Um job por engine, instalação, preparação/servidor e suítes específicas. O contrato também inclui relatórios e capturas Chromium. |
| Accessibility | PR, push na main, manual | Um check, modos full, incremental e sem impacto demonstrado. A reutilização editorial de evidência conserva passos e validações adicionais. |
| Terraform validation | PR, push na main, manual | Check sem credenciais e operações protegidas em jobs separados. Formatação, providers, lockfiles, módulos e validação local. |

Ambiente usado para a medição e testes locais em 29/12/2026 UTC: Windows PowerShell 5.1, GitHub CLI 2.94.0, Python 3.14.5, Node 24.24.0, npm 11.21.3, .NET SDK 10.0.405, Actionlint 1.7.12, Docker 29.9.2 no Rancher Desktop e WSL2. O Actionlint foi executado pelo binário 1.7.12 já disponível no diretório temporário. Terraform local 1.17.2 acusou protocolo OTLP inválido na inicialização. Desativar os três exportadores OTEL apenas no processo permitiu consultar a versão. A validação de Terraform continua na #577, com a versão fixada pelo repositório.

## Reprodução

```powershell
python -B .github/scripts/measure-workflows.py --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --start 2026-12-22T00:00:00Z --end 2026-12-29T00:00:00Z --sample-per-stratum 5
```

A seleção de runs usa janelas UTC diárias, divide novamente acima de 1.000 resultados e verifica a contagem e unicidade das páginas de até 100 entradas. A amostragem seleciona até cinco runs concluídos por arquivo de workflow, evento e conclusão final, ordenados por um hash estável do ID. Assim, um evento com predomínio de sucesso inclui também cancelamentos e falhas quando presentes. `--sample-per-stratum 0` mede todos os runs concluídos. Os filtros opcionais `--workflow`, `--sha` e `--event` restringem comparações futuras. Cada run selecionado inclui as listas de jobs de todas as tentativas registradas. A ferramenta usa a autenticação existente do `gh` e faz apenas GETs seriais. Ao falhar após os retries, encerra a coleta com erro em vez de emitir um relatório parcial. [API de runs](https://docs.github.com/en/rest/actions/workflow-runs) · [API de jobs por tentativa](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) · [Retry e limites](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api)

- Wall-clock do run é `updated_at − created_at` para o estado terminal, sujeito a filas, aprovações e intervalos entre reruns. Por tentativa, mede `updated_at − run_started_at`. Espera inicial usa `run_started_at − created_at` somente quando há tentativa única. A espera de job usa seus próprios marcos de criação e início quando disponíveis. A API consultada não separa espera por runner, dependências, concorrência e aprovação.
- Runner é a soma de `completed_at − started_at` dos jobs. Em reruns parciais, a ferramenta conta uma vez cada job reapresentado com o mesmo ID ou com nome, resultado e intervalo de execução comprovadamente iguais. O JSON informa quantos registros reapresentados foram descartados por workflow e evento. Job skipped contribui zero. Timestamp ausente ou fora de ordem resulta em dado ausente. O P50 usa a mediana e o P95 usa posição de ordem `ceil(0,95 × n)`. Os steps incluem apenas durações observáveis e mantêm seus resultados. Runners paralelos são somados no consumo, enquanto a duração do run captura a janela de calendário.
- A projeção por estrato multiplica a média de runner da amostra pelo número de runs com aquela conclusão no evento. Um estrato com job de duração desconhecida fica fora da projeção, com cobertura explícita. Os percentis amostrais de jobs, steps e runner por run são descritivos, sem reponderação. Sem modo/cache observável, os eventos históricos orientam hipóteses. Mudanças nos dados históricos após a coleta, inclusive reruns, podem alterar a reprodução.
- O JSON inclui apenas métricas agregadas, nomes reconhecidos no checkout e labels genéricas. Nomes antigos ou dinâmicos sem correspondência e labels privadas são agrupados. A coleta omite logs, entradas de dispatch, tokens, nomes de pessoas, branches, detalhes de runners e IDs de job. Duração de runner não é faturamento.

## Resultado de 29/12/2026 às 16:47 UTC

As 245 requisições cobriram **1.806 runs concluídos**, com 1.516 sucessos, 129 falhas, 122 cancelamentos e 39 skips. Os runs reportam 1.833 tentativas. A amostra contém **217 runs**, 220 tentativas e 1.260 registros de job, incluindo skips. A soma observada de runner na amostra foi de 1.017,6 min. A soma de wall-clock terminal no censo foi de 69,6 h, com intervalos entre reruns. Os registros históricos da #572 tinham 1.805 runs, 1.796 concluídos, 63,4 h e estimativa de 5.935 min de runner. Os snapshots foram coletados em momentos diferentes, com outra amostra e ponderação.

A coleta repetida durante a revisão do PR #579 manteve a janela e os runs da coleta das 15:14 UTC. A correção de reruns parciais excluiu seis jobs reapresentados em PRs de `site-validation.yml`, equivalentes a 239 s na amostra e 33,2 min na projeção. Os resultados dos três maiores e do Terraform permaneceram iguais.

| Workflow | Runs | Amostra | Jobs na amostra | Runner projetado (min) | Runs sem projeção |
| --- | ---: | ---: | ---: | ---: | ---: |
| lighthouse.yml | 126 | 16 | 124 | 2.040,5 | 35 |
| pwa.yml | 98 | 22 | 66 | 1.253,8 | 0 |
| accessibility.yml | 152 | 22 | 22 | 989,9 | 0 |
| deploy-pages.yml | 165 | 26 | 623 | 496,0 | 6 |
| site-validation.yml | 151 | 20 | 102 | 442,8 | 11 |
| terraform-validation.yml | 151 | 10 | 60 | 228,3 | 0 |
| editorial-publication.yml | 208 | 16 | 64 | 81,3 | 0 |
| actions-security.yml | 151 | 13 | 13 | 67,1 | 0 |
| edge-worker.yml | 52 | 23 | 69 | 55,0 | 2 |
| adr-guard.yml | 151 | 11 | 11 | 34,2 | 0 |
| secret-scanning-logs.yml | 218 | 10 | 10 | 32,6 | 0 |
| Histórico ou dinâmico | 21 | 5 | 5 | 23,0 | 0 |
| seo-validation.yml | 151 | 12 | 12 | 22,4 | 0 |
| owasp-zap.yml | 2 | 2 | 10 | 8,7 | 0 |
| deploy-site.yml | 2 | 2 | 32 | 6,0 | 0 |
| recover-release.yml | 3 | 3 | 23 | 3,6 | 0 |
| reconcile-web-push.yml | 1 | 1 | 9 | 2,4 | 0 |
| sync-book.yml | 1 | 1 | 2 | 0,6 | 0 |
| external-link-health.yml | 1 | 1 | 1 | 0,2 | 0 |
| tag-retention.yml | 1 | 1 | 2 | 0,2 | 0 |

Do total de 5.788,5 min projetados, 5.765,5 min correspondem a workflows identificados no checkout. A projeção cobre 1.752 dos 1.806 runs concluídos. Os três maiores continuam na ordem Lighthouse, PWA e Accessibility, com **4.284,3 min combinados** no universo projetado, cerca de 74,3% do total identificado. Deploy Pages e Site validation trocaram de posição em relação à estimativa inicial. A amostra de PRs cancelados do Lighthouse incluiu jobs sem duração completa. Os 35 cancelamentos desse estrato são contados nos desfechos e na duração de calendário, mas ficam fora da projeção de runner. O valor combinado serve de referência parcial para a meta, com essa mesma restrição na comparação.

| Workflow e evento | Runs / amostra | Cancelados / falhas / skips | Wall P50/P95 (s) | Runner por run P50/P95 (s) | Runner projetado (min) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lighthouse PR | 118 / 10 | 35/0/0 | 398/493 | 1.272/1.337 | 1.788,7 |
| Lighthouse schedule | 7 / 5 | 0/0/0 | 643/672 | 1.882/1.921 | 220,0 |
| Lighthouse manual | 1 / 1 | 0/0/0 | 648/648 | 1.912/1.912 | 31,9 |
| PWA PR | 78 / 15 | 29/7/0 | 288,5/1.468 | 709/1.889 | 981,6 |
| PWA push | 19 / 6 | 0/1/0 | 324/3.680 | 779,5/954 | 257,9 |
| PWA manual | 1 / 1 | 0/0/0 | 321/321 | 856/856 | 14,3 |
| Accessibility PR | 118 / 15 | 33/5/0 | 486/581 | 349/569 | 710,2 |
| Accessibility push | 33 / 6 | 1/0/0 | 530/597 | 488,5/561 | 271,9 |
| Accessibility manual | 1 / 1 | 0/0/0 | 478/478 | 470/470 | 7,8 |
| Terraform PR | 118 / 5 | 0/0/0 | 107,5/128 | 88/95 | 175,0 |
| Terraform push | 33 / 5 | 0/0/0 | 116/130 | 97/100 | 53,2 |

O P50/P95 de espera inicial observável foi 0/0 s nesses estratos. A espera por job Lighthouse ficou em 7/293 s em PR e 8/319 s no cron, incluindo espera entre ondas. Em PR, ela foi 3/4 s no PWA, 7/14 s em Accessibility e 6/8 s em Terraform. O relatório JSON detalha os denominadores, percentis por tentativa, agregados de jobs/steps, distribuição de runners e waits. A amostra observou PWA em `ubuntu-24.04` e os outros três em `ubuntu-26.04`.

| Workflow | Jobs com maior ocupação e steps dominantes nas amostras |
| --- | --- |
| Lighthouse | Em PR, lotes 1–4 acumularam 2.369–2.409 s cada. No cron, lotes 1–6 acumularam 1.435–1.517 s cada. Em PR, coleta acumulou 9.171 s, instalação 361 s e checkout 112 s. No cron, coleta acumulou 8.565 s, instalação 298 s e upload 91 s. |
| PWA | Em PR, WebKit acumulou 4.432 s, Firefox 3.181 s e Chromium 2.394 s. Instalação acumulou 3.382 s, leitura offline 2.187 s e navegação instalada 1.216 s. Em push, leitura (1.367 s) e instalação (1.304 s) ficaram próximas. |
| Accessibility | Em PR, o único job acumulou 4.792 s. Layout e teclado somaram 2.396 s e Pa11y 1.254 s. Em push, o job acumulou 2.792 s, com layout e teclado em 1.463 s e Pa11y em 659 s. |
| Terraform | O job obrigatório acumulou 445 s em PR e 484 s em push. Verificação de providers assinados consumiu 261 s em PR e 270 s em push. Init e validate sem backend consumiram 126 s em PR e 130 s em push. Os cinco jobs protegidos ou de rejeição apareceram como skipped em cada run amostrado. |

Para contraste experimental, o cron fornece referência integral Lighthouse. A única execução manual observada tem perfil temporal semelhante ao cron, com amostra insuficiente para inferir equivalência. Eventos PR/push misturam alterações de escopos diferentes. Comparações de lote, cache ou validação proporcional exigem comprovação do conjunto de URLs, browsers, cenários ou roots em cada par.

## Testes do checkpoint

- `python -B -m unittest discover -s .github/scripts -p test_measure_workflows.py` passou em nove casos.
- Actionlint 1.7.12 passou no checkout integral.
- `python -B -m unittest discover -s .github/scripts -p test_information_disclosure.py`, `python -B .github/scripts/check-information-disclosure.py` e `git diff --check` passaram.
- O diff de `sitemap.xml` está vazio. A etapa acrescenta uma ferramenta diagnóstica e documentação interna.
