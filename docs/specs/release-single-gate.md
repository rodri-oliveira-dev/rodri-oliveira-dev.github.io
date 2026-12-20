# Aprovação consolidada e recuperação de release

## Investigação

| Execução | Evidência e efeito |
| --- | --- |
| [50560382516](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50560382516), tentativa 1 | Três deployments de revisão concluídos. Workload, diagnostics, pacote e smoke do backend e Pages concluíram. O domínio canônico devolveu HTTP 200 com bytes divergentes de `/sw.js` em quatro leituras de 00:52:29 a 00:52:36 UTC. Tag, release e pós-release ficaram pendentes. |
| [50560382516](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50560382516), tentativa 2 | A prova pública concluiu. A tag rejeitou a autorização herdada por causa da tentativa, e a GitHub Release ficou pendente. Os registros de Pages e Functions continuam vinculados aos jobs originais da primeira tentativa. |
| [50562159241](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50562159241) e [50562316970](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50562316970) | Novos despachos do mesmo SHA pararam no preflight. O resolvedor exigia ancestralidade estrita para a implantação ativa. As execuções não geraram artefatos, parecer ou deployment para o candidato. |
| [50374861039](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50374861039) e [50509813490](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50509813490) | A 1.19.0 e a 1.20.0 já tinham sido formalizadas. Falhas posteriores e reruns esbarraram na autorização, respectivamente em IndexNow e Web Push. As recuperações isoladas existentes pressupunham tag e GitHub Release, por isso não cobriam a 1.21.0. |
| [49581754227](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49581754227) e [49587773107](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49587773107) | A continuidade dependia da disponibilidade dos logs de rollback legado. A correção histórica preservou proveniência, mas o acoplamento entre revisão ativa e baseline de rollback continuava presente. |

O commit `263769fd2e3aac5ea578d2435350c2251db93238` e o `/sw.js` do TAR implantado têm 48.887 bytes e SHA-256 `26c93ab417d4a65f9bf740d111c5b891250e5be796eaff2ac45ed9979c79e376`. O arquivo ZIP de Actions tem SHA-256 `154423455199f46e41fbf8410943c3716758b6828063dcbaf24592647ffc3f9d`, conferido ao baixar. O assembler preserva os bytes de origem e valida a revisão PWA antes e depois da cópia. A origem GitHub Pages respondeu com redirecionamento para o domínio canônico. Uma sonda genérica recebeu HTTP 403. O verificador de release, com o próprio User-Agent, confirmou posteriormente os bytes canônicos dos dez arquivos comparados, inclusive o worker e os três PDFs. Os bytes e os cabeçalhos de cache da primeira tentativa não foram registrados. A convergência é compatível com distribuição temporariamente inconsistente, sem identificação da camada responsável.

A API de aprovações retornou histórico vazio após o rerun durante esta investigação. Os três deployments de revisão e seus jobs originais tiveram sucesso, e os logs registram validação dos pareceres antes dos Applies. Os planos binários privados não estavam nos artefatos públicos. A investigação usou os resultados sanitizados das etapas, metadados e artefatos públicos. O State e os planos privados não foram baixados.

## Inventário e fronteiras

| Fluxo e entradas | Dependências, permissões e efeitos |
| --- | --- |
| `deploy-pages.yml`, `site-release.py`, `release-config.py`, `release-authorization.py` | PR/push e `validation_only` validam. Dispatch Full valida o SHA, gates e versão. As identidades de plan consultam Azure e colocam os planos em custódia privada. Após autorização, as identidades de Apply, Functions e Pages continuam em Environments próprios. Tags e releases usam jobs com `contents: write`. |
| `terraform-diagnostics-reusable.yml`, `run-diagnostics-terraform.sh`, `terraform-release-plan.py`, `terraform-plan-custody.py`, `review-terraform-plan.ps1` | Workload e diagnostics usam roots, locks, State, identidades OIDC e funções ARM distintos. Aprovação Full usa o mesmo run para os dois planos. Diagnostics standalone mantém o gate de revisão existente. Alteração de linha/serial, configuração, validade ou digest invalida o Apply. A publicação das Functions depende do Apply e da verificação ARM de diagnostics. |
| `backend-rollback.py`, `function-release.py`, `gateway-rollback-policy.py`, `backend-rollback-diagnostics.yml` | O pacote Functions é verificado pelo manifest e digest. Evidência liga deployment, run, job, tentativa e identidade Actions. Rollback automático do pacote requer ancestral distinto e compatibilidade com gateway autenticado. A revisão atual, candidata, de rollback e a última release formal são referências independentes. O diagnóstico avulso é somente leitura. |
| `deploy-site.yml`, `deploy-editorial.yml`, `editorial-publication.yml` | Site Only é elegível por diff acumulado e baseline Full. Editorial Only tem escopo mais restrito e cache exato dos PDFs. O reconciliador editorial pode solicitar os fluxos elegíveis e não concede autorização. Build, cache e assembler são anteriores à aprovação. |
| `assemble-site.py`, `pwa_revision.py`, `site-only-smoke.py`, `web-push-release.py`, `release_http.py` | O Pages recebe o artefato allowlisted. O SHA do ZIP, o TAR, o conteúdo versionado e os hashes dos PDFs gerados ligam o build à prova do domínio canônico. A verificação repete leituras elegíveis até sete vezes em até 100 segundos por arquivo, com backoff e jitter. CSP, TLS, redirecionamento indevido e divergência persistente bloqueiam. |
| `web-push-post-release.yml`, `reconcile-web-push.yml`, `indexnow.yml`, `recover-indexnow.yml`, `recover-release.yml` | A release torna-se formal após a verificação pública. A reconciliação Web Push conserva as chaves de campanha, claims, leases e gates de privacidade e envio. IndexNow só submete URLs confirmadas e interrompe quando um POST anterior pode ter sido aceito. A retomada de metadados tem `contents: write` apenas no job que finaliza tag/release. |
| Workflows administrativos de Cloudflare, OIDC, IAM e janela de diagnóstico | Cloudflare Worker, Route e State têm escopos independentes e seus Environments protegidos. A release normal consome os contratos existentes. Mudanças de nomes internos das Functions exigem prova Azure das chaves, prova Cloudflare de secrets e versão atendendo 100% e confirmação humana controlada, na mesma tentativa. O teste manual e janelas de diagnóstico mantêm autorizações próprias. |

O lock comum `production-release` serializa os fluxos operacionais participantes. O GitHub pode substituir um despacho pendente. Um escritor externo ao lock e uma falha entre a aceitação do fornecedor e a persistência do recibo continuam possíveis. Nenhum ajuste de Environment, IAM, OIDC, Cloudflare ou proteção da main integra este PR. Antes de ativar, conferir reviewers humanos, branch `main` e bypass desabilitado em `release-dev`, bem como as identidades segregadas dos demais Environments. Conservar as proteções da manutenção avulsa e das operações de Edge. [Regras de revisão do GitHub](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments)

Para Azure Functions, a evidência identifica o pacote entregue pelo Actions e o smoke comprova a saúde e a proteção da origem. Uma implantação diretamente no Azure pode mudar o binário sem atualizar os registros do GitHub. Em caso de mudança fora do lock, reconciliar a implantação no Azure antes de despachar uma retomada que reutilize o backend.

## Fluxo e estados

```mermaid
flowchart TD
    A[Dispatch e SHA fixo] --> B[Validated: gates e versão]
    B --> P[Planned: builds, planos e evidências]
    P --> C[AwaitingApproval: resumo consolidado]
    C -->|release-dev| D[Authorized]
    D --> E[InfrastructureApplied ou verificada, se Full]
    E --> F[BackendDeployed ou comprovado, se Full]
    F --> G[SiteDeployed]
    G --> H[PublicVerificationPending]
    H --> I[PublicVerified]
    I --> J[ReleasePublished]
    J --> K[PostReleasePending]
    K --> L[Completed]
    H -->|orçamento esgotado| R[Novo despacho de recuperação]
    R -->|prova ativa e nova aprovação| I
    E -->|efeito incerto| M[RecoveryRequired]
    F -->|falha de backend| N[Rollback de pacote verificado ou RecoveryRequired]
    C -->|rejeição| O[Interrompida antes dos efeitos]
    K -->|falha isolada| Q[Retomada do componente]
```

| Ocorrência | Estado e resposta |
| --- | --- |
| Validação ou build falha, candidato avança, aprovação rejeitada | `RecoverableFailure` ou `AwaitingApproval`. Corrigir e despachar de novo. |
| Estado, configuração, plano, artefato ou escopo mudam após aprovação | Interromper antes de executar a ação divergente. Se já houve efeito, obter a prova do passo anterior e reconciliar antes de novo dispatch. |
| Workload aplicado, diagnostics pendente | Reconciliar os efeitos da tentativa interrompida. O próximo despacho captura os dois States e prepara os dois planos. Uma raiz com plano e State sem mudanças verificadas segue sem Apply. A aprovação anterior expira com a tentativa. |
| Deploy do backend falhou ou foi cancelado | `RecoveryRequired`. Aceitar rollback automático apenas se o pacote ancestral autenticado e o smoke de volta forem comprovados. Falha ou evidência incompleta requer diagnóstico e autorização de progresso corretivo. |
| Backend já publicado, Pages pendente | Novo Full no mesmo SHA pode reutilizar o pacote ativo provado, em conjunto com a verificação da infraestrutura e do backend. |
| Backend e Pages publicados, bytes canônicos ainda divergentes | `PublicVerificationPending`. Aguardar os retries limitados. Despachar recuperação quando a publicação efetiva estiver íntegra. Divergência permanente requer correção da origem/distribuição e bloqueia metadados. |
| Status de Pages persistido, job termina com falha ou cancelamento | Recuperar metadados se o último status de sucesso tiver vínculo com a etapa de deploy original, dentro da janela do job. Validar o artefato original e os bytes públicos. |
| Tag criada, release pendente | Preservar a tag e recuperar a GitHub Release para o mesmo SHA. Tag divergente ou draft incompatível requer intervenção. |
| GitHub Release persistida, job publicador termina com falha ou cancelamento | Recuperar o pós-release pelo recibo gravado na criação. Para release histórica sem recibo, exigir sucesso confirmado da etapa de publicação dentro da janela original. |
| Release publicada, pós-processamento incompleto | Isolar Web Push ou IndexNow. Se a submissão IndexNow está inconclusiva, confirmar com o fornecedor. É possível repetir a reconciliação Web Push sem perder deduplicação. |
| Aprovação de outra tentativa, reexecução parcial ou execução concorrente | Usar novo dispatch. O lock comum e a prova recalculada limitam replay e troca silenciosa de escopo. Verificar o ID do despacho que permaneceu na fila. |

Full é obrigatório para alterações em infraestrutura, backend, contratos Web Push, código protegido de automação ou escopo desconhecido que exija revisão. Site Only cobre conteúdo, navegação, CSS, SEO e revisões geradas de `sw.js` que não alteram seu código executável. Mudança do worker executável conserva a classificação protegida, pois o worker também recebe eventos Web Push e controla cache e navegação. Editorial Only exige a classificação estrita e a presença dos PDFs por fingerprint. A classificação existente orienta a escolha e nenhum Full é despachado automaticamente.

## Observação da infraestrutura no Full

Na tentativa 1 do [Full da 1.21.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50618263308), os dois planos, o gate `release-dev` e a restauração privada do workload passaram. O passo seguinte emitiu `INFRA_DRIFT` e encerrou antes de executar Terraform Apply. Diagnostics Apply, Functions, Pages e publicação da release foram ignorados. O detector adicionado pelo [PR #488](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/488) emitia essa mensagem sempre que o refresh-only retornava `2`, sem comparação com o plano revisado. O código `2` significa diff bem-sucedido. Nesse modo o Terraform compara o State persistido com o resultado do refresh, que pode refletir drift de recurso ou mudanças nos outputs. O log antigo descartava as observações. Ele comprova a condição que bloqueou o run, mas não permite localizar a divergência Azure nem datá-la. [Referência de `terraform plan`](https://developer.hashicorp.com/terraform/cli/commands/plan) · [Implementação 1.17.2](https://github.com/hashicorp/terraform/blob/v1.17.2/internal/terraform/context_plan.go)

O manifesto e o binário privados de workload foram recuperados pelas versões exatas e conferidos contra os digests da execução. O plano original estava completo, com zero registros de `resource_drift`, zero ações efetivas em recursos e zero mudanças em outputs. Os snapshots internos também coincidiam para recursos gerenciados e fontes de dados. Isso confirma a ausência de drift conhecido nesses dados do plano aprovado. A sonda posterior foi descartada. A causa concreta de seu código `2` permanece indeterminada entre uma mudança posterior, recomputação específica do refresh-only e diferença de leitura do provider. Em novas execuções, o diagnóstico informa se o Terraform reportou drift de recurso, se os outputs mudaram no refresh e se a observação divergiu para recursos gerenciados ou dados.

A reprodução local usou Terraform 1.17.2, o provider `hashicorp/local` 2.5.3 e um State sintético de `local_file`, em diretório temporário. O arquivo externo foi alterado antes do plano. O plano normal e a sonda refresh-only retornaram `2`, tinham o mesmo lineage e serial e observaram o mesmo recurso ausente segundo o provider. O detector anterior rejeitou a sonda. A comparação atual aceita a observação conhecida. Quando o arquivo muda entre o plano e a sonda, a comparação diverge com o mesmo serial. Nenhum Apply é necessário para reproduzir o caso.

### Contrato de custódia e verificação

1. Cada root captura lineage, serial, hash do State lido e hash da configuração imediatamente antes do plano. O hash ordena os resultados de checks por conteúdo, pois o Terraform serializa essas coleções a partir de mapas. Na selagem, os dois insumos são comparados novamente e o lineage/serial do snapshot embutido deve coincidir com o State lido. Um plano incompleto ou com erro é rejeitado antes da custódia. O manifesto privado versão 2 inclui os fingerprints das observações de recursos gerenciados e dados, a classificação de plano vazio e o prazo contado a partir do timestamp do plano. [Serialização do State v4](https://github.com/hashicorp/terraform/blob/v1.17.2/internal/states/statefile/version4.go)
2. Terraform 1.17.2 grava `tfstate` no binário com o snapshot observado do qual partiria o Apply e `tfstate-prev` com o snapshot anterior ao refresh, após o tratamento do Terraform. O comparador inclui valores, instâncias, identidades e metadados opacos do provider. Canonicaliza coleções de recursos e instâncias e conserva a ordem nas listas de atributos. Desconsidera dependências do grafo, `create_before_destroy` e marcações de sensibilidade na comparação entre modos, pois o Terraform pode atualizá-los durante o planejamento normal. A integridade do State persistido e do binário continua a cobrir esses metadados. Os outputs pertencem ao plano ou podem ser recalculados pelo modo refresh-only; a comparação da infraestrutura usa os recursos e dados observados. A classificação de plano vazio também verifica diferenças nos snapshots, incluindo outputs. [Formato do plano](https://github.com/hashicorp/terraform/blob/v1.17.2/internal/plans/planfile/writer.go) · [Snapshots no backend local](https://github.com/hashicorp/terraform/blob/v1.17.2/internal/backend/local/backend_plan.go)
3. O `release-dev` mantém uma aprovação humana após a preparação dos dois planos e dos demais artefatos. O Apply verifica repositório, SHA, run, tentativa, root, versões dos blobs, digests, prazo, configuração e State. O plano temporário de refresh usa a identidade do próprio job, lock de State e `-refresh-only -detailed-exitcode`. Códigos `0` e `2` precisam de evidência completa e observações equivalentes. Um valor novo, reversão de drift já conhecido, leitura desfavorável por diferença de identidade/provider ou mutação do State bloqueiam. A sonda é removida ao terminar. Os mesmos controles se aplicam ao diagnostics avulso, cujo gate de revisão continua independente.
4. Após a sonda, validar novamente State, configuração, SHA local/remoto, digest do binário e validade. O Apply recebe somente o binário aprovado. Um plano com alteração exclusivamente de State é executado com os mesmos controles. Um plano efetivamente vazio pode dispensar Apply após a verificação. Saídas da sonda se limitam a códigos, categoria de diagnóstico e tipo de observação. Hashes das observações, State, valores e mensagens brutas ficam fora dos logs e artefatos públicos.

### Limites e critérios de aceitação

- A sonda compara o que os providers conseguem observar. Divergência pode indicar alteração externa, resultado instável de leitura ou diferença de visibilidade entre identidades. A categoria `managed` ou `data` aponta a classe para comparação privada. A operação fica bloqueada até obter evidência consistente. A independência dos roots permite que workload conclua antes de um bloqueio em diagnostics. Nesse caso o próximo Full reavalia ambos com planos e aprovação novos.
- O Terraform mantém o lock em cada operação e rejeita um binário com lineage ou serial obsoletos. Evitar escritores externos durante a janela reduz o risco entre a sonda e a aquisição do lock do Apply. Alterações revertidas entre leituras ou propriedades que o provider não lê estão fora da observação. [Verificação de lineage e serial](https://github.com/hashicorp/terraform/blob/v1.17.2/internal/backend/local/backend_local.go)
- As regressões devem aceitar código `2` com a mesma observação, bloquear código `0` quando um drift conhecido foi revertido e bloquear código `2` para alterações posteriores mesmo com serial idêntico. Cobrir falha de leitura e lock, planos vazios, com efeito no State ou na infraestrutura, digest divergente, expiração, identidade de root, avanço da main, recuperação parcial e aprovação por tentativa. O teste da CLI fixada deve ser repetido ao atualizar Terraform ou providers.

## Comandos operacionais

```powershell
gh workflow run deploy-pages.yml --ref main -f bump=patch -f web_push_mode=dry-run -f indexnow_mode=submit
gh workflow run deploy-site.yml --ref main -f bump=patch -f web_push_mode=dry-run -f indexnow_mode=submit
gh run view <RUN_ID>
```

O [run de recuperação](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50617863651) já formalizou a tag e a GitHub Release 1.21.0. Na data do incidente, Pages ainda apontava para esse mesmo SHA e a tentativa 1.21.1 não criou tag. A recuperação de metadados não executou o pós-release. Os comandos seguintes preservam o contexto histórico. Para qualquer etapa pendente, confirmar publicação ativa, recibos e validade do artefato original antes de nova autorização. Se uma publicação mais nova substituir a 1.21.0, uma recuperação vinculada ao deployment anterior deve bloquear.

```powershell
$sha = '263769fd2e3aac5ea578d2435350c2251db93238'
gh workflow run recover-release.yml --ref main -f operation=metadata -f original_run=50560382516 -f published_sha=$sha -f version=1.21.0
gh workflow run recover-release.yml --ref main -f operation=web-push -f web_push_mode=dry-run -f original_run=50560382516 -f published_sha=$sha -f version=1.21.0
gh workflow run recover-release.yml --ref main -f operation=indexnow -f original_run=50560382516 -f published_sha=$sha -f version=1.21.0
```

Cada retomada pós-release tem uma aprovação própria. O publicador normal e o finalizador de recuperação escrevem o recibo sanitizado no mesmo pedido que cria a GitHub Release. A prova vincula a release, seu autor e a tag ao run e à janela do job. Uma execução histórica sem recibo e sem confirmação de sucesso da etapa de publicação exige reconciliação humana. Os dois workflows de recuperação consultam o mesmo histórico de submissões IndexNow. Uma submissão concluída ou com aceitação incerta bloqueia outra tentativa, mesmo quando a retomada anterior usou o outro workflow. Para Editorial Only, o IndexNow reaproveita a base existente e as remoções do sitemap. Trocar `dry-run` por `enqueue` autoriza envio, exige os gates existentes e confirma drenagem ou ausência comprovada de trabalho. A recuperação de metadados reaproveita os efeitos provados e conserva o histórico. Ela não se torna automaticamente a baseline Full usada pelo roteador editorial. A próxima publicação elegível após uma mudança protegida na automação continua sendo Full.

## Validação e limites

As regressões usam as três execuções como referência e exercitam separação entre pacote ativo e rollback, digests de arquivos reais em TAR/ZIP em memória, idempotência de metadados, prova de deployment, replay de aprovação e aceitação incerta de IndexNow. Os testes de custódia, autorização de GitHub, Web Push, IndexNow e roteamento mantêm seus contratos para execuções históricas. A investigação de leitura também executou o resolvedor contra o histórico e os artefatos da 1.21.0. O resultado validou a prova durável antes das sondas canônicas. Os testes não substituem uma primeira execução protegida após a revisão das regras administrativas e das permissões Azure efetivas.
