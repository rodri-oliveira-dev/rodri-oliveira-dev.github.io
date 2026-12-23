# SDD de reconciliação da governança do portfólio e PWA

RF10–RF14. Base f900734 e release 1.21.6, de 23/12/2026 UTC. A entrega é documental. O guia do PWA integra o artefato público do Pages. Antes de publicá-lo, o rollback consiste em reverter o PR. Depois de publicado, reverter o PR e publicar novamente pelo fluxo protegido, com Site Only elegível pelo diff isolado de 1.21.6. A matriz e a SDD permanecem no repositório.

## Launcher Android, decisões e Navigation Preload

O [roteiro de instalação](../pwa.md#quando-a-instalação-não-aparece-no-chrome-android) registra a observação física e descreve uma verificação reversível. A relação interna com o bug do Chromium é indeterminada. Para repetir, registrar se o menu oferece instalação antes e depois da troca, comparar com outro PWA, restaurar o launcher e comprovar o modo da janela. Nenhum script ou aviso é necessário.

A [matriz das 57 ADRs](reconciliacao-adr-2026-12.md) mantém os status e relaciona os encaminhamentos individuais. Navigation Preload permanece desativado por decisão definitiva do mantenedor. Em 23/12/2026, o [PR #507](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/507) permanecia aberto. Ele é o único PR que modifica a ADR 0029 para registrar a decisão. O código, a estratégia network-first e a verificação de integridade permanecem como na main.

## Lighthouse e Content-Signal

A dependência declarada pelo [LHCI 0.15.1](https://unpkg.com/@lhci/cli@0.15.1/package.json) é Lighthouse 12.6.1. [Lighthouse 13.0.2 inclui o suporte](https://github.com/GoogleChrome/lighthouse/releases/tag/v13.0.2). O ensaio de loopback via CLI não conseguiu coletar robots.txt com nenhum dos dois executores neste ambiente. Para verificar especificamente a compatibilidade do parser, o audit oficial de cada pacote foi executado com o artefato RobotsTxt preenchido pelo arquivo versionado e HTTP 200. O audit ficou explícito nas duas execuções. A fixture de controle negativo troca Content-Signal por Content-Signall.

| Lighthouse | robots.txt versionado | Controle negativo |
| --- | --- | --- |
| 12.6.1 | 0, diretiva desconhecida na linha 3 | 0, diretiva desconhecida na linha 3 |
| 13.0.2 | 1, sem erros | 0, diretiva desconhecida na linha 3 |

A versão usada na CI mantém a exclusão existente e o gate dedicado de Agent Readiness. Após uma proposta focada de atualização do executor, confirmar a coleta end-to-end local em Chromium e na CI, executar a matriz de SEO com thresholds inalterados e restaurar o audit. O experimento não exige remover a diretiva nem desabilitar outros audits.

## Sincronização dos findings do SonarQube

O [workflow manual](../../.github/workflows/sonar-quality-issues.yml) exige main e habilitação do scanner e da sincronização. A execução manual permite confirmar a conclusão da análise atual no SonarQube antes da escrita. Um cron semanal poderia reduzir o intervalo até triagem, mas também abriria ou fecharia issues com uma fotografia defasada se a análise ainda estivesse em fila. O workflow reserva até 15 minutos por execução. Com 52 execuções semanais por ano, o teto teórico seria 780 minutos de runner por ano, antes de considerar reruns. Cada execução pagina achados e issues. O Web API tem limites variáveis e responde com HTTP 429 quando aplicados. [SonarQube Cloud Web API](https://docs.sonarsource.com/sonarqube-cloud/appendices/web-api)

O [sincronizador](../../.github/scripts/sonar-quality-sync.cjs) associa achados por marcadores estáveis, preserva issues não gerenciadas, reabre quando o achado volta e só encerra issues gerenciadas quando a consulta está completa. Mantém a contenção de permissões do workflow, com leitura de conteúdo, escrita de issues só no job e SONAR_TOKEN restrito aos steps que o usam. Há risco residual se o conjunto inteiro corresponder à análise anterior da main.

Para justificar automação, medir primeiro o atraso de triagem e a frequência das execuções manuais. Se houver benefício, preferir gatilho vinculado a uma análise bem-sucedida com SHA verificável, ou cron somente com verificação equivalente de frescor. Confirmar o SHA da análise concluída e o HEAD antes de consultar e antes de escrever. Se a análise estiver em fila, falhar, estiver desatualizada, incompleta, limitada ou se o SHA mudar, sair sem mutação. Validar idempotência, duplicidade, fechamento e reabertura usando fixtures, publicar métricas sanitizadas e levar a mudança ao mantenedor antes de habilitar agendamento. O [runbook](../sonarcloud-integration.md) permanece como referência operacional.
