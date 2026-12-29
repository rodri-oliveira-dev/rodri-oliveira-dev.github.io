# #575 — Instalação e contratos do PWA cross-browser

[Roadmap #572](issue-572-ci-cd-performance.md) · [Baseline #573](issue-573-ci-cd-baseline.md) · [ADR 0029](../adr/0029-propor-integridade-e-leitura-offline-do-pwa.md)

## Decisão e invariantes

O PWA executa a validação de revisão e os testes unitários de origem em Chromium uma vez por tentativa integral. Essas verificações usam o mesmo código nos três jobs e independem de browser instalado. Uma falha continua reprovando o workflow. A preparação das fixtures e o servidor permanecem locais a cada job. A matriz conserva Chromium, Firefox e WebKit, com seus cenários e capturas existentes.

O job Chromium instala só o headless shell já usado por seus lançamentos padrão e conserva as dependências nativas com `--with-deps`. A suíte usa Playwright 1.65.0. Os caminhos de Chrome de desktop e de coleta real de analytics são modos separados, ausentes deste workflow. Firefox e WebKit mantêm instalação e cobertura. O workflow mantém o comportamento normal de reinstalação em ambiente frio.

Os logs de instalação dos runs abaixo registraram 9 pacotes nativos novos no Chromium, 40 no Firefox e 181 no WebKit. Preservar atualização e instalação de pacotes é necessário nesses runners. Restaurar um cache de browser continuaria exigindo as dependências nativas e introduziria restauração de binários executáveis. O teste de cache quente local mede a instalação sobre os mesmos arquivos, sem inferir ganho de cache remoto. `playwright` fixa `playwright-core` em 1.65.0. Mantém-se a instalação sem scripts e sem novo cache compartilhado. [Instalação e cache em CI](https://playwright.dev/docs/ci#caching-browsers) · [Opções da CLI](https://playwright.dev/docs/test-cli#install-options)

Os gatilhos existentes abrangem alterações de HTML/assets, shell, manifest, scripts de teste, política de headers e workflow. Um diff interno fora desses caminhos mantém a decisão anterior do filtro. Nenhum seletor adicional decide quais engines ou cenários executar com base no diff. Mudanças globais ou desconhecidas que correspondam ao gatilho executam a matriz. O despacho manual permite cobertura integral de qualquer revisão elegível da branch.

## Tempos isolados no histórico

Os três exemplos são runs bem-sucedidos na tentativa 1. Os valores entre parênteses são segundos de Chromium, Firefox e WebKit, nessa ordem.

| Run | Evento | Wall (s) | Runner total (s) | Contratos | Instalação | Fixture | Offline/reconexão | Navegação instalada | Leitura | Consentimento |
| --- | --- | ---: | ---: | --- | --- | --- | --- | --- | --- | --- |
| [52534483102](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52534483102) | push | 312 | 814 | 5, 6, 8 | 34, 34, 41 | 1, 1, 1 | 13, 17, 17 | 31, 36, 42 | 58, 70, 88 | 24, 42, 48 |
| [52506493915](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52506493915) | PR | 319 | 892 | 8, 7, 8 | 32, 22, 37 | 1, 1, 1 | 14, 21, 16 | 39, 44, 38 | 77, 91, 85 | 34, 51, 47 |
| [52410027183](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52410027183) | push | 295 | 792 | 6, 5, 7 | 23, 20, 35 | 0, 1, 1 | 13, 18, 16 | 41, 37, 37 | 67, 78, 87 | 31, 40, 51 |

O wall desses controles tem P50/P95 de 312/319 s e o total de runner tem 814/892 s. Os contratos redundantes custaram 12–15 s combinados e o download e extração de Chrome para Testing completo tomou 3,7–4,5 s na etapa Chromium. A remoção dos dois blocos projeta cerca de 16–20 s por matriz fria, aproximadamente 2% do total de runner desses controles. Essa estimativa usa tempos hospedados do controle. A #573 mantém a distribuição mais ampla de eventos, cancelamentos, falhas, filas e P50/P95 por engine. Não se infere um novo wall ou P95 hospedado dessa projeção.

## Instalação comparada em três pares

Mesmo host, Linux Ubuntu 24.04 em container Playwright 1.65.0 Noble, digest `sha256:9beb546099e11f52d62e505537914870e01a67e0e6b00ae41da4775324e73dbe`, Node 24.24.0 e Playwright 1.65.0. A comparação mediu a instalação dos binários com `PLAYWRIGHT_BROWSERS_PATH` privado por condição, primeiro vazio e em seguida populado. As dependências do sistema já estavam na imagem e ficaram fora desse cronômetro. Alternou-se a ordem de execução por par.

| Par | Frio controle / candidato (s) | Quente controle / candidato (s) |
| --- | ---: | ---: |
| 1 | 44,11 / 21,37 | 2,18 / 1,88 |
| 2 | 45,95 / 16,79 | 2,23 / 1,72 |
| 3 | 42,56 / 17,23 | 1,93 / 2,23 |

P50/P95 no frio passou de 44,11/45,95 s para 17,23/21,37 s. O P50 de download e extração neste ambiente diminuiu 60,9%, muito além da dispersão observada do controle. Não houve ganho quente sustentado. A instalação local ocupou 698 MiB no controle e 287 MiB no candidato, com a mesma revisão de headless shell e FFmpeg. Os 411 MiB correspondem a bytes extraídos. O ganho percentual do download local não se aplica ao tempo total dos runners hospedados.

## Um par hospedado com o mesmo conteúdo

Controle [52555104511](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52555104511) em `64aad17` e candidato [52556041368](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52556041368) em `7353316`. Ambos rodaram por despacho manual na branch de trabalho, com Ubuntu 24.04, Node 24, Playwright 1.65.0 e tentativa 1. O único arquivo que mudou entre as revisões foi o YAML do PWA. Ambos concluíram com sucesso nos três engines, preservando as três famílias de capturas.

| Indicador (s) | Controle | Candidato |
| --- | ---: | ---: |
| Wall-clock | 279 | 285 |
| Soma de runner | 747 | 740 |
| Job Chromium / Firefox / WebKit | 221 / 274 / 252 | 223 / 238 / 279 |
| Contratos de origem, soma | 16 | 6 |
| Instalação Chromium / Firefox / WebKit | 21 / 23 / 64 | 17 / 19 / 54 |
| Leitura Chromium / Firefox / WebKit | 56 / 75 / 61 | 61 / 69 / 78 |

A fila inicial observável foi de 0 s em ambos. O log confirmou a ausência do Chrome completo no candidato e a presença do mesmo headless shell. O par mediu 7 s a menos de runner (0,9%) e 6 s a mais de wall (2,2%). Mudanças de tempo em WebKit e Firefox foram maiores que a economia do download Chromium e variaram em direções opostas. O experimento sustenta a economia no componente de instalação e a eliminação determinística das repetições dos contratos. Um par hospedado não estabelece P50/P95 novo nem redução integral estável. A meta do roadmap usa os dados separados de projeção e medição.

## Validação

- `pwa_revision.py`, 11 testes Python e 163 testes Node das suítes de PWA, Web Push simulado, analytics unitário e política de headers passaram. A preparação inicial do container local não incluía um índice Git completo. A repetição com índice reconstruído passou no teste de integridade de checkout e nos contratos do job Chromium.
- A matriz local usou Node 24.24.0, Playwright 1.65.0 e fixture de loopback. No Chromium, com somente headless shell e FFmpeg, passaram todas as etapas, inclusive 6 capturas de 404, 37 de navegação e 72 de leitura. Analytics teve 27 testes aprovados e os 4 skips de modos autorizados já existentes. Os 7 testes de contenção passaram. A prova de paridade dos três engines está nos runs hospedados.
- Os cenários locais de Firefox passaram, incluindo os 27 testes de analytics, os 4 skips esperados e os 7 testes de contenção.
- O WebKit local executou os cenários iniciais de instalação, 404, navegação e notificações, mas o teste de miniaturas online falhou em duas tentativas. O diagnóstico independente confirmou que o WebKit na rede interna do Docker iniciava com `navigator.onLine === false`, e as miniaturas são montadas apenas quando o navegador está online. A repetição usou o checkout normalizado. Mantiveram-se a verificação e o código do site.
- Actionlint 1.7.12, zizmor 1.30.1 offline sobre `pwa.yml`, scanner de classificação e `git diff --check` passaram. O diff entre as revisões hospedadas está limitado a `pwa.yml`; o sitemap ficou sem diff.
