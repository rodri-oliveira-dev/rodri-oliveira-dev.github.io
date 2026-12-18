# SDD #354 — Roteamento de publicação editorial

Implementação na branch do roadmap [#345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345), dependências #347, #349, #350 e #353. ADR 0038 Proposed; refinamento da ADR 0026, sem alterar seu status. Nenhuma autorização operacional implícita.

## Invariantes

- A importação unificada DEV/Hashnode e LinkedIn continuam sinalizando o reconciliador após merge. PR fechado same-repo em main apenas sinaliza dispatch do reconciliador; não executa scripts de PR com permissão de release. Cron horário continua recuperando eventos perdidos. Somente schedule ou workflow_dispatch da main protegida executa prepare/probe/request, com checkout imutável github.sha e HEAD remoto idêntico.
- A prova da #350 usa diff acumulado desde a última publicação Pages confirmada e release correspondente, ancestralidade, baseline Full e proveniência. O reconciliador também exige PR editorial same-repo no intervalo (exclui o próprio commit base), nove gates no SHA, inventários completos e nenhuma tag existente no candidato. Se main avançar, não despachar a revisão antiga; o próximo sinal avalia o novo SHA e diff acumulado.
- Três jobs lógicos: prepare (classificação, espera dos gates, plano); probe (somente candidato editorial, contents read, mesma classe de runner, ação de PDFs em cache-only + probe-only, sem geração, escrita de cache, OIDC ou credencial de dispatch); request (reexecuta avaliação e compara plano, verifica novamente concorrência e HEAD imediatamente antes de um único POST). O relay não tem checkout nem poderes de deploy. Todos compartilham lock do reconciliador; Full/Site/Editorial compartilham lock de produção independente.
- A sondagem de cache reaproveita o fingerprint exato e a validação semântica da #344. Schedule protegido exato pode restaurar somente em probe-only; PR não pode restaurar. Miss/artefato inválido retorna valid=false e permite Site Only; erro no job ou output ausente bloqueia. Cache pode mudar entre probe e build: Editorial Only revalida e bloqueia antes de Pages se necessário. Não há fallback automático após falha de release; explicit retry_sha com aprovação independente. Full e Site Only mantêm geração de PDFs em miss.
- Web Push: catálogo newsletter alterado => enqueue, sujeito ao GO, switches, consentimento e reconciliação durável; DEV/Hashnode sem newsletter => dry-run. Não deduzir envio pela branch/idioma presumido. Nenhuma campanha criada pelo roteador.
- Dispatch apenas dos dois workflows permitidos: bump=patch, expected_sha imutável, modo Web Push derivado; receberá gate release-dev normal. Full requerido é diagnóstico, nunca deploy automático. Dispatch de Full para validação CI permanece exclusivamente validation_only=true (não deploy).
- GitHub REST [workflow dispatch, versão 2026-03-10](https://docs.github.com/en/rest/actions/workflows?apiVersion=2026-03-10#create-a-workflow-dispatch-event) devolve workflow_run_id; não fazer POST novamente se houver erro/timeout/resposta ambígua. Resumo registra intenção, motivo, base, SHA, perfil e ID; step Record accepted release request permite bloquear repetição mesmo antes da visibilidade do run. Histórico completo paginado (até 1.000), falha/cancelamento/receipt aceito ou ausente bloqueia retry automático. No-op comprovado não apaga solicitação ambígua anterior.
- Inventory consulta estados ativos nos três perfis para qualquer SHA (incluindo espera de aprovação); Full validation_only concluído excluído apenas por prova de jobs da tentativa exata. Em caso de Full CI ainda ativo e indistinguível de produção, aguardar reconciliação posterior. Ausência de inventário completo, publicação superseded ou metadata parcial bloqueiam. Revalidar antes de dispatch e no preflight de destino. O lock do reconciliador impede dispatchs concorrentes entre seus jobs, mas não há transação atômica entre a API de consulta e um dispatch manual externo. O lock de produção, SHA esperado, baselines, tag/release e autorização no destino protegem a mutação; GitHub pode substituir um run pendente (não FIFO), cron reavalia o estado real. Não prometer exactly-once de criação de runs.
- Autorização central rejeita o reconciliador como fonte de autorização; Editorial Only continua exigindo aprovação exata por run/attempt/SHA. A execução manual dos três perfis não é alterada. Não usar aprovação anterior como permissão para reexecutar efeitos.

## Matriz de roteamento

| Estado | Solicitação |
|---|---|
| Editorial puro PT com cache íntegro | Editorial Only / enqueue |
| Editorial puro EN, ES ou lote RSS com cache íntegro | Editorial Only / dry-run |
| Editorial elegível, cache miss/inválido | Site Only / modo derivado |
| Mudança mista de site elegível e merge editorial | Site Only / modo derivado |
| Protegida | Full requerido, sem dispatch |
| Desconhecida, prova inválida ou SHA divergente | bloquear |
| Sem delta editorial ou PR comprovado | no-op |
| Publicação e pós-release completos no SHA | no-op |
| Release ativa em qualquer SHA/perfil | aguardar |
| Falha comprovada antes do dispatch ou antes de Pages, com recibos aceitos correlacionados | retry_sha exato explícito; reclassificar e reprovar |
| Reconciliador concorrente cancelado na primeira tentativa, inventário completo de jobs vazio | ignorar como não despachado; registrar run ID; não exigir retry_sha; preservar demais evidências (#371) |
| Dispatch incerto, recibo ausente/expirado ou sem correspondência, rerun ambíguo | bloquear mesmo com retry_sha; reconciliação operacional |
| Pages/smoke/tag/release parciais | bloquear, operador reconcilia, não republicar automaticamente |
| Falha isolada de IndexNow comprovada em Full, Site Only ou Editorial Only | manual-recovery; `recover-indexnow.yml` (#367) com aprovação independente; `retry_sha` não seleciona #353 |
| Falha isolada de Web Push comprovada em Full, Site Only ou Editorial Only | manual-recovery até prova de enqueue vinculada pelo `reconcile-web-push.yml` (#378). Após a prova, avaliar diff, gates e perfil pelo fluxo habitual |
| Demais falhas pós-release Editorial Only elegíveis, main ainda publicada | retry_sha explícito => operation=recover-post-release e recovery_run_id original; nova aprovação, sem redeploy |
| Pós-release anterior incompleto, main avançou ou perfil legado | bloquear novas solicitações automáticas até resolução operacional |

## Recuperação e operação

workflow_dispatch de editorial-publication sem retry_sha é o mesmo sinal utilizado pelos importadores, não um retry explícito. Execução anterior do mesmo SHA, repositório e workflow de main, concluída `cancelled` na primeira tentativa e com inventário completo de jobs da tentativa vazio, é ignorada por não ter executado nenhum job (#371). Não usar duração, ausência de logs ou ausência apenas do job Request como prova. Erro de API, inventário incompleto, rerun, outros estados ou jobs sem prova positiva do despacho ignorado permanecem fail-closed. Ignorar um cancelamento não elimina exigência de retry nem incerteza de outra tentativa. Em falha antes de Pages, operador verifica fila, efeitos, SHA e logs; se não houve mutação, usa retry_sha igual à HEAD atual. Se o step de despacho foi comprovadamente ignorado em job falho, usar retry_sha exato mesmo sem execução de release. Se iniciou, somente recibo aceito e correlacionado por perfil e ID nos logs do job com uma execução comprovadamente pré-Pages libera retry exato. Recibo incerto, logs indisponíveis ou rerun ambíguo bloqueiam mesmo com retry_sha; verificar Actions e reconciliar operacionalmente, sem repetir o POST. Se release já publicada, examinar resultado de todos os jobs de publicação. Para falha isolada de IndexNow comprovada, o reconciliador retorna `manual-recovery` e bloqueia inclusive `retry_sha` exato; usar `recover-indexnow.yml` com nova aprovação, conforme [runbook #367](../release-workflows.md#recuperação-isolada-indexnow-367). Para as demais falhas pós-release Editorial Only elegíveis, se a main não mudou, o reconciliador usa recovery definido em #353, validando novamente publicação, baseline, histórico e gates. Retry não retargeta tag.

Exceto a recuperação isolada de IndexNow descrita acima, se a main avançou ou uma release Full/Site Only legada teve pós-release incompleto, não tentar recuperação Editorial Only com outro SHA. Operador deve examinar evidência e recuperar Web Push pelo workflow existente de recuperação aprovado (preservando campanhas/estado durável), e tratar IndexNow/pós-release em operação autorizada; se necessário, concluir uma nova release manual elegível (IndexNow full e enqueue autorizado quando houver pendências PT-BR). Não usar RSS dry-run como prova de reconciliação das campanhas anteriores. Somente a próxima publicação completa ou recuperação comprovada libera automaticamente o roteamento. Se Pages mudou sem tag/release, investigar/reconciliar metadata imutável antes de qualquer publicação. Não alterar/recriar tags existentes. Caso de intervenção não automatizado por decisão fail-closed.

## Testes e aceite

Executar:
```bash
python3 -B -m unittest discover -s .github/scripts -p 'test_editorial_routing.py'
python3 -B -m unittest discover -s .github/scripts -p 'test_editorial_publication.py'
python3 -B -m unittest discover -s .github/scripts -p 'test_release_policy.py'
python3 -B -m unittest discover -s .github/scripts -p 'test_release_authorization.py'
python3 -B -m unittest discover -s .github/scripts -p 'test_release_workflow_authorization.py'
python3 -B -m unittest discover -s .github/scripts -p 'test_resume_pdf_cache.py'
python3 -B -m unittest discover -s .github/scripts -p 'test_editorial_deploy_workflow.py'
git diff --check
actionlint
zizmor .github/workflows
```
Fixtures/mocks sem dispatch real; confirmar API de workflow runs, metadados de tentativa, cache nativo e replays #350 em CI controlada #355. Medir custo da dupla avaliação e sondagem antes de declarar redução de latência. Após integração, Full aprovada necessária para a nova baseline; PR único reservado à #356.
