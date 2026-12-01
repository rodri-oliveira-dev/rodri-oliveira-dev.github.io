# Auditoria da autorização operacional persistente do Web Push

**Registro histórico da política anterior, superado pela decisão direta do proprietário em 01/12/2026.** A ADR 0025 e `operational-go.json` registram a nova autorização versionada. Os comentários GO e as evidências adicionais solicitadas abaixo não são mais gates internos. As leituras técnicas e suas limitações permanecem válidas no instante em que foram feitas; esta auditoria não atesta conformidade jurídica nem testes físicos não realizados.

## Decisão humana e execução anterior

| Registro | O que demonstra | Limite |
| --- | --- | --- |
| [#155, comentário do proprietário](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/155#issuecomment-7254005737) e [PR #235](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/235) | Decisão do controlador sobre o aviso e o contrato `1.1.0`; a issue está fechada como `completed`. | O comentário não relata verificações operacionais. O arquivo de evidência citado nele não existe mais na `main`; consultar o PR histórico e confirmar que o aviso publicado ainda corresponde à decisão. |
| [#156, comentário de 29/11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/156#issuecomment-7254006128) | Registra que o fechamento da issue não dispensava a checklist. A issue está fechada como `completed`. | Declara expressamente que consultas reais de retenção, dispositivos, custos e segurança não foram executadas naquele PR. Não serve como prova de conclusão dessas verificações. O [comentário anterior](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/156#issuecomment-7207454681) também exige prova futura. |
| [#167, comentário de 29/11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/167#issuecomment-7254006489) | GO de produto condicionado, sem declaração de conformidade jurídica; a issue está fechada como `completed`. | Não é o GO operacional exigido pelo script: não contém `PRE-LAUNCH-VALIDATIONS-CONFIRMED` nem links para as três evidências. O [comentário anterior](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/167#issuecomment-7207455366) também é uma condição futura. |
| [#156, evidência parcial de 01/12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/156#issuecomment-7311961216) e [#167, revisão parcial de 01/12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/167#issuecomment-7311964625) | Comentários novos do proprietário, com links exatos, autoria e timestamps de criação/atualização iguais, registram as leituras técnicas e seus limites. | Ambos declaram expressamente que não concluem o gate nem constituem GO operacional. Não devem ser usados como únicas provas para `PRE-LAUNCH-VALIDATIONS-CONFIRMED`. |
| [Release 1.8.5, execução 46499523545](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46499523545) | O job [Authorize public Web Push activation](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46499523545/job/142133565675) passou com `ENABLE-PUBLIC-WEB-PUSH`, `PRE-LAUNCH-VALIDATIONS-CONFIRMED`, `enqueue` e `ENQUEUE`. A API registra aprovação do proprietário em `release-dev`. Terraform, diagnostics, backend, Pages, tag/release e jobs de enqueue tiveram sucesso. | Confirma a declaração e o resultado da execução anterior, não expõe as consultas ou pareceres que deram suporte à declaração. Não comprova por si só retenção efetiva, obrigações jurídicas, entrega no dispositivo nem estado atual da Azure. |
| [Release técnica 46298358048](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46298358048) | Terraform, diagnostics, backend, Pages, tag/release, smoke e Easy Auth tiveram sucesso. | Web Push real ainda estava desabilitado; não demonstra abertura pública. |

O contrato de `.github/scripts/web-push-authorization.py` exige um comentário **não editado** do proprietário em cada uma das issues #155, #156 e #167, mais um comentário GO **distinto e não editado** na #167. O GO deve conter `GO`, `PRE-LAUNCH-VALIDATIONS-CONFIRMED` e as três URLs exatas em ordem no JSON. O script confere autor, URL, edição e fechamento `completed`; a revisão humana do conteúdo continua necessária. O comentário atual da #155 pode ser usado como referência documental se o proprietário reconfirmar sua correspondência com o aviso vigente. Os comentários atuais da #156 e da #167 não fornecem a comprovação operacional necessária.

## Pré-requisitos adicionais auditados

- Em 01/12/2026, a revisão foi repetida para a `main` em `b717a8842ba3d2209f539f3059367c0cc9df2193`: `site-release.py` aceitou todos os workflows obrigatórios e sete execuções correspondentes estavam aprovadas; `backend-rollback.py` selecionou novamente a execução `46499523545`, com pacote íntegro e não expirado. Pages continua configurado para GitHub Actions. O preflight da próxima release repetirá as consultas para o SHA efetivo.
- Na revisão `dce78196c004f41251f7ad5504ec0493178aab36`, `main` corresponde ao SHA, Pages usa GitHub Actions e todos os workflows exigidos por `site-release.py` tinham execução `success` na `main`. Uma revisão nova precisa repetir essa conferência no próprio preflight.
- As quatro variables de repositório estavam explícitas: `WEB_PUSH_PUBLIC_ENABLED=true`, `WEB_PUSH_REAL_PROCESSING_ENABLED=true`, `WEB_PUSH_SENDER_ENABLED=true` e `MANUAL_WEB_PUSH_TEST_ENABLED=false`. Nenhuma foi alterada nesta auditoria.
- A seleção somente leitura de `backend-rollback.py` para o SHA acima retornou a execução `46499523545`, o ancestral `b0565130a07539b0bd2f30d64a7658ba67676dcf` e o SHA-256 `f0d6bbe434b0930d571f1d7c57fdfeabc6e3d374719f3347a80ce57287af3f88`. O deployment `functions-dev` mais recente tinha status `success`, job de deploy e smoke aprovados, e o artefato verificado não estava expirado (expiração informada pela API: 28/02/2027). O preflight deve selecionar novamente o deployment efetivo; alterações externas na Azure não são detectadas por esse registro.
- O Environment `release-dev` tem Required Reviewer, mas a API ainda informa `can_admins_bypass=true`. Antes de afirmar aprovação humana obrigatória em toda execução, o proprietário precisa desabilitar o bypass administrativo e conferir a política efetiva. A aprovação da execução 46499523545 está registrada, sem comentário explicativo.
- A [matriz de rastreabilidade](roadmap-traceability.md) e o [inventário de tratamento](processing-inventory.md) registram lacunas de retenção/logs, VAPID/runtime, custos, fornecedores e transferências. O sucesso do workflow antigo não preenche automaticamente essas lacunas. O proprietário deve conferir resultados atuais, documentar limites e obter a avaliação aplicável antes de atestar a janela 1. Evidências que dependem de uso real pertencem à janela 2 da [ADR 0022](../../adr/0022-consolidar-privacidade-web-push-antes-do-piloto.md).

### Leituras somente leitura de 01/12/2026

Consultas autenticadas com Azure CLI e leitura HTTP pública, sem alterar recursos nem divulgar identificadores, segredos, linhas de log ou dados do State:

- O workspace Log Analytics em Brazil South retornou retenção geral de 30 dias, `immediatePurgeDataOn30Days=true`, cap diário de 0,1 GB e SKU `PerGB2018`. A API listou 14 definições de tabela com retenção interativa e total de 90 dias, incluindo `Usage`, `AzureActivity` e tabelas `App*`. Uma consulta agregada de 30 dias encontrou 167 registros em `Usage` e nenhum nas demais tabelas de 90 dias consultadas. O conteúdo e a aplicabilidade da política de 30 dias a essas exceções ainda exigem avaliação.
- A [documentação da Microsoft sobre retenção](https://learn.microsoft.com/azure/azure-monitor/logs/data-retention-configure#log-tables-with-90-day-default-retention) confirma 90 dias por padrão para `Usage` e `AzureActivity` e para tabelas de Application Insights. A [referência de `Usage`](https://learn.microsoft.com/azure/azure-monitor/reference/tables/usage) descreve agregados horários de consumo por tabela, sem coluna de endpoint ou capacidade de inscrito. A consulta de recursos não encontrou componente Application Insights nesta assinatura. Isso reduz o risco identificado, mas não decide se o agregado `Usage` se enquadra na política aprovada de 30 dias nem substitui revisão do conteúdo real.
- Diagnósticos ativos: Key Vault e Cosmos DB com grupo `audit`, Function com `FunctionAppLogs`, um Queue Service com `StorageRead`, `StorageWrite` e `StorageDelete`. O outro Queue Service consultado não retornou Diagnostic Setting. A consulta não inspecionou linhas de log nem comprovou sua sanitização.
- Os três app settings de desligamento de inscrição, cancelamento e processamento retornaram `false`. `/api/health` retornou `healthy`; `/api/web-push/config` retornou habilitação pública e chave VAPID pública com formato esperado. Essas leituras não provam acesso à chave privada nem entrega a dispositivo.
- O verificador somente leitura `verify-runtime-iam.py` confirmou quatro atribuições diretas da identidade de runtime para Blob, Queue, Key Vault e container Cosmos. Isso não valida todas as identidades OIDC do pós-release.
- Um budget mensal da assinatura retornou notificações nos limiares de 25%, 50%, 80% e 100%. `Usage` registrou ingestão recente em seis tipos de tabela. O custo real, o escopo suficiente dos alertas e a avaliação financeira continuam pendentes.
- O artefato de pós-release da execução 46499523545 registrou zero campanhas elegíveis e zero IDs enfileirados; os jobs de enqueue concluídos não demonstram entrega visual.
- O backend publicado respondeu `204` ao preflight CORS de `POST` e `DELETE` em `/api/web-push/subscriptions`, sem `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` ou `Access-Control-Allow-Headers`. Isso impede a inscrição pelo navegador na origem do portfólio. A correção presente na `main` exige novo deploy do backend para ser testada. O workflow de teste manual está desativado (`WEB_PUSH_MANUAL_TEST_ENABLED=false` no Environment e `MANUAL_WEB_PUSH_TEST_ENABLED=false` no repositório) e não havia secret de inscrição de teste no Environment consultado; ele não implanta a correção.

### Complemento técnico de 01/12/2026, após os comentários parciais

Consultas adicionais somente leitura produziram agregados, sem divulgar valores de segredo, identificadores de inscritos, IPs ou linhas de log:

- `FunctionAppLogs`, `StorageQueueLogs` e `AzureDiagnostics` retornaram retenção interativa e total de 30 dias. `Usage` e `AzureActivity` retornaram 90 dias; somente `Usage` apresentou dados nos últimos 30 dias (175 registros no instante da consulta). O esquema observado de `Usage` contém campos de consumo e identificação de recurso, sem campo específico de endpoint ou capacidade de inscrito. A classificação dessa exceção perante a política aprovada de 30 dias permanece pendente de decisão humana.
- O Key Vault registrou 22 operações `SecretGet` bem-sucedidas nos últimos 30 dias pelo client ID da identidade de runtime: 11 para `vapid-public-key` e 11 para `vapid-private-key`. Isso comprova leituras anteriores dos dois segredos pela identidade configurada, sem ler seus valores e sem demonstrar envio a dispositivo.
- Busca agregada em 16.352 registros `FunctionAppLogs` dos últimos sete dias não encontrou `p256dh`, `vapid-private-key`, `Bearer ` ou endpoints conhecidos de provedores push. Houve 2.812 ocorrências de `Authorization:`; a palavra seguinte tinha no máximo oito caracteres, sem formato JWT. Os 12.825 registros `StorageQueueLogs` do mesmo intervalo tinham `CallerIpAddress`, `Uri` e `ObjectKey` preenchidos. Busca por padrões não substitui inspeção controlada de logs nem atesta sanitização integral.
- As identidades do coordenador e do enqueue tinham uma credencial federada cada, restrita ao Environment `web-push-notifications-dev`, com emissor e audiência esperados. A identidade de enqueue possuía exatamente `Storage Queue Data Message Sender` no escopo da fila de campanhas. O coordenador possuía uma atribuição Cosmos SQL no container de inscrições, associada à role customizada `Portfolio campaign coordinator` com as seis DataActions declaradas no Terraform. Essas leituras não garantem a obtenção futura de tokens nem o resultado de uma execução real.
- A [API Cost Management Query](https://learn.microsoft.com/en-us/rest/api/cost-management/query/usage?view=rest-cost-management-2025-03-01) retornou `ActualCost` de **BRL 0,0314756141355** para o grupo de recursos do workload entre 01/11/2026 e 01/12/2026 UTC. O workspace pertence a esse grupo. É custo observado, sujeito a atraso e ajustes de faturamento; não prevê o custo da abertura. O responsável ainda precisa avaliar se o budget e seus alertas são adequados.

Essas observações reduzem as lacunas técnicas documentadas, mas não autorizam marcar `operational-go.json` como verdadeiro. Revisão humana dos resultados e das obrigações aplicáveis continua necessária, sobretudo para as exceções de retenção de 90 dias.

## Comentários a preparar pelo proprietário

Publicar somente após conferir provas reais e remover os campos entre colchetes. Não incluir identificadores de inscritos, endpoints, capacidades, chaves, IPs ou dados do State. Comentários não devem ser editados depois de publicados; se houver correção, publicar outro comentário e referenciar a versão válida.

### Evidência na #156

> Revisei a janela pré-abertura para a configuração pública vigente. Evidências sanitizadas: [links para resultados reais de retenção por workspace/tabela/categoria, logs e exceções]; [VAPID/runtime, identidades/RBAC/OIDC, antiabuso, fila e kill switches]; [custos, alertas, rollback e testes pertinentes]. Registrei as limitações e a avaliação das obrigações aplicáveis em [links]. As verificações que dependem de uso real permanecem na janela 2: [limites e plano]. Confirmo apenas os itens efetivamente verificados, sem declaração genérica de conformidade jurídica.

### Evidência separada na #167

> Revisei a decisão do aviso/consentimento `1.1.0` da #155 e as provas operacionais da #156: [URLs exatas dos comentários e demais registros]. A execução 46499523545 confirma a abertura anterior e as quatro confirmações de preflight, mas não substitui as provas detalhadas. Reavaliei [obrigações aplicáveis e resultado], [riscos residuais] e [plano da janela 2]. Esta é a evidência da revisão final; o GO operacional será publicado em comentário separado.

### GO operacional separado na #167

> GO operacional para a janela 1. PRE-LAUNCH-VALIDATIONS-CONFIRMED. Revisei as evidências abaixo, os limites registrados e o estado atual antes de manter a abertura pública. Esta confirmação não atesta os testes físicos da janela 2 nem constitui declaração genérica de conformidade jurídica. Evidências: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/155#issuecomment-7254005737 ; [URL do novo comentário #156] ; [URL do novo comentário de evidência #167].

Se a decisão da #155 tiver mudado, o proprietário deve publicar nova evidência nessa issue e substituir a primeira URL no GO e no JSON. O GO só deve ser publicado depois dos três comentários de evidência. Em seguida, preencher `operational-go.json` com `authorized: true`, `issue: 167`, `go_comment_id` e `evidence` com as três URLs, executar o script com `GITHUB_REPOSITORY` definido e revisar o PR antes de qualquer release.

Depois de salvar cada texto revisado em um arquivo local, o proprietário pode publicar os comentários nesta ordem:

```powershell
gh issue comment 156 --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --body-file .\156-evidencia.md
gh issue comment 167 --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --body-file .\167-evidencia.md
gh issue comment 167 --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --body-file .\167-go.md
```

O terceiro arquivo deve conter as URLs exatas retornadas pelos dois primeiros comandos. Antes de publicar o GO, conferir que os comentários de evidência permanecem não editados e que o estado do Environment foi revisado. Para conferir o bypass administrativo sem modificá-lo:

```powershell
gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/release-dev --jq .can_admins_bypass
```
