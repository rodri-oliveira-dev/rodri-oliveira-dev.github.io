# Revisão privada do plano Terraform de release

No Full convencional, abra os dois planos binários privados, confronte os digests dos resumos com o escopo consolidado e aprove uma vez em `release-dev`. O Environment de revisão de diagnostics continua aplicável ao workflow avulso. As etapas abaixo que mencionam os gates separados de workload e diagnostics registram o procedimento histórico. [Fluxo convencional e recuperação](specs/release-single-gate.md)

Esta preparação da [ADR 0034](adr/0034-aprovar-plano-terraform-binario-antes-do-apply.md) está **Proposed**. O PR de código não cria contêiner, identidade, RBAC ou Environment. Até a intervenção administrativa aprovada, Plan/Apply falham fechado. Planos binários e texto integral podem conter segredos e não pertencem a PR, issue, artifact, log ou checkout.

## Custódia proposta e menor privilégio

A conta StorageV2 **existente do State** já tem versionamento e soft delete de sete dias, Shared Key e acesso público desabilitados na leitura efetiva de 03/12/2026. Reutilizá-la evita outra conta. A conta do workload é **inadequada**: a identidade da Function tem `Storage Blob Data Contributor` no escopo dessa conta e poderia ler o novo contêiner por herança. O State exige um contêiner privado **novo e exclusivo** para planos, separado de `tfstate` e `tfstate-diagnostics`. Antes de criá-lo, repetir a leitura de configuração e RBAC, confirmar que nenhuma identidade de runtime/publicação herda acesso à conta de State e revisar a rede para runner hospedado e revisor autorizado. O código rejeita conta diferente da do backend e contêiner diferente de `terraform-release-plans`.

| Principal/Environment | Permissão necessária | Escopo |
| --- | --- | --- |
| Planejamento workload / `terraform-plan-dev` | leitura ARM do workload e da configuração da conta de State; `Storage Blob Data Contributor` | RG/recursos lidos; contêiner `tfstate` para lock e novo contêiner de planos |
| Planejamento diagnostics / `diagnostics-plan-dev` | leitura ARM de diagnostics e da configuração da conta de State; `Storage Blob Data Contributor` | RG/recursos lidos; contêiner `tfstate-diagnostics` para lock e novo contêiner de planos |
| Apply workload / `terraform-dev` e Apply diagnostics / `diagnostics-dev` | papéis existentes de State/provisionamento; leitura do plano | contêiner de planos, sem nova concessão no escopo da conta |
| Proprietário durante inspeção local | `Storage Blob Data Reader` | somente contêiner de planos; usar sessão de leitura |

Os subjects federados dos dois planificadores devem apontar exclusivamente aos Environments de Plan, nunca aos de Apply. `release-dev` e os dois Environments de revisão de plano exigem Required Reviewer e aprovações **separadas**; o proprietário pode aprovar todos e pode ter iniciado o workflow, portanto `prevent_self_review=false`. Configurar `can_admins_bypass=false` e restringir à `main` em cada gate. O job de Apply verifica registro humano, deployment e job da **tentativa atual**; ausência de aprovação bloqueia. As identidades OIDC de Plan e Apply continuam distintas. A configuração do `release-dev` foi lida com Required Reviewer, `prevent_self_review=false` e `can_admins_bypass=false` em 03/12/2026; os Environments novos ainda não existem. Ver [proteções de Environments do GitHub](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

## Comandos administrativos propostos — não executar sem autorização específica

Preencher os placeholders somente em sessão administrativa privada. Os comandos abaixo **não foram executados** neste PR. O operador deve verificar State, RBAC, custos e políticas de retenção antes de criar ou atribuir qualquer recurso.

```powershell
$storageAccount = '<STATE_STORAGE_ACCOUNT_FROM_BACKEND>'
$container = 'terraform-release-plans'
$account = az storage account show --name $storageAccount --query '{id:id,allowBlobPublicAccess:allowBlobPublicAccess,allowSharedKeyAccess:allowSharedKeyAccess}' -o json | ConvertFrom-Json
$blob = az storage account blob-service-properties show --account-name $storageAccount --query '{versioning:isVersioningEnabled,softDelete:deleteRetentionPolicy}' -o json | ConvertFrom-Json
if ($account.allowBlobPublicAccess -ne $false -or $account.allowSharedKeyAccess -ne $false -or $blob.versioning -ne $true) { throw 'Storage prerequisites not met.' }
az role assignment list --scope $account.id --include-inherited --query '[].{role:roleDefinitionName,scope:scope,principal:principalId}' -o json
az storage account management-policy show --account-name $storageAccount --resource-group '<STATE_RESOURCE_GROUP>' -o json

# Após autorização administrativa de criação:
az storage container create --account-name $storageAccount --name $container --auth-mode login --public-access off --fail-on-exist
$containerScope = "$($account.id)/blobServices/default/containers/$container"
$workloadStateScope = "$($account.id)/blobServices/default/containers/tfstate"
$diagnosticsStateScope = "$($account.id)/blobServices/default/containers/tfstate-diagnostics"

# Após revisão dos object IDs e escopos, conceder Reader ARM da conta às identidades de Plan/Apply que ainda não a possuem:
az role assignment create --assignee-object-id '<PLAN_OR_APPLY_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role Reader --scope $account.id
# Conceder os papéis de dados estritamente necessários; repetir a leitura para cada identidade de Apply que precise dela:
az role assignment create --assignee-object-id '<WORKLOAD_PLAN_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Contributor' --scope $containerScope
az role assignment create --assignee-object-id '<DIAGNOSTICS_PLAN_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Contributor' --scope $containerScope
az role assignment create --assignee-object-id '<WORKLOAD_PLAN_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Contributor' --scope $workloadStateScope
az role assignment create --assignee-object-id '<DIAGNOSTICS_PLAN_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Contributor' --scope $diagnosticsStateScope
az role assignment create --assignee-object-id '<APPLY_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Reader' --scope $containerScope
az role assignment create --assignee-object-id '<REVIEWER_OBJECT_ID>' --assignee-principal-type User --role 'Storage Blob Data Reader' --scope $containerScope

# Leitura de validação, sem copiar resultados brutos para canais públicos:
az storage container show --account-name $storageAccount --name $container --auth-mode login --query '{publicAccess:properties.publicAccess}' -o json
az role assignment list --scope $containerScope --include-inherited --query '[].{role:roleDefinitionName,principal:principalId,scope:scope}' -o json
az storage account management-policy show --account-name $storageAccount --resource-group '<STATE_RESOURCE_GROUP>' --query 'policy.rules[?name==`expire-terraform-release-plans`]' -o json
gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-workload-review-dev
gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-diagnostics-review-dev
```

Para identidades OIDC novas, registrar o object ID do aplicativo e criar cada credencial federada com subject `repo:rodri-oliveira-dev/rodri-oliveira-dev.github.io:environment:<ENVIRONMENT_PLAN>`, issuer `https://token.actions.githubusercontent.com` e audience `api://AzureADTokenExchange`. Revisar o JSON em sessão privada e executar `az ad app federated-credential create --id '<APP_OBJECT_ID>' --parameters '<ARQUIVO_JSON_PRIVADO>'` somente sob autorização administrativa. Environments de Plan e revisão devem ser criados/configurados pela API ou UI administrativa do GitHub, com branch `main`, Required Reviewer humano, `prevent_self_review=false` para o proprietário único e `can_admins_bypass=false`. Registrar os IDs das credenciais e atribuições para rollback; não registrar valores de State ou de planos. Esses passos são separados deste PR porque os object IDs, principals e a política de reviewers dependem da administração efetiva.

Configurar `TF_PLAN_STORAGE_ACCOUNT` com a **conta de State indicada em `backend.hcl.example`** e `TF_PLAN_STORAGE_CONTAINER=terraform-release-plans` nos quatro Environments de Plan/Apply; configurar `AZURE_TERRAFORM_PLAN_CLIENT_ID` e `AZURE_DIAGNOSTICS_PLAN_CLIENT_ID` somente nos respectivos Environments de Plan. Copiar e conferir as variables Terraform relevantes dos Environments de Apply para os de Plan. O hash de configuração do workflow bloqueia divergência. Criar credenciais federadas e papéis ARM mínimos por procedimento IAM separado; não reutilizar o subject de Apply. Cada identidade que chama a custódia precisa de leitura ARM da conta de State, propriedades do Blob Service e management policy; a concessão de `Reader` no escopo da conta, se ainda ausente, não fornece acesso de dados. A permissão de dados no State necessária ao lock do Plan permanece um risco residual e deve ficar restrita aos contêineres próprios. Conceder ao Apply somente leitura adicional do contêiner de planos quando a identidade já não a herdar; não criar novos papéis amplos de dados no escopo da conta.

**Retenção:** versionamento e soft delete de sete dias estão efetivos na conta de State, mas o contêiner de planos e sua regra de ciclo de vida **ainda não existem**. Antes do primeiro Plan, aprovar uma regra limitada a `terraform-release-plans/` para excluir blobs correntes e versões anteriores após sete dias. Revisar a política existente e mesclar a regra sem afetar State ou outros contêineres. O JSON abaixo é um modelo para o arquivo privado de política a ser aplicado por administração; não foi executado. Soft delete retém os objetos por mais sete dias após a exclusão e o processamento do ciclo de vida não é instantâneo. O código exige que a regra habilitada esteja presente com prefixo exclusivo e prazo de sete dias; ausência da policy bloqueia Plan e Apply.

```json
{
  "rules": [{
    "enabled": true,
    "name": "expire-terraform-release-plans",
    "type": "Lifecycle",
    "definition": {
      "actions": {
        "baseBlob": {"delete": {"daysAfterModificationGreaterThan": 7}},
        "version": {"delete": {"daysAfterCreationGreaterThan": 7}}
      },
      "filters": {"blobTypes": ["blockBlob"], "prefixMatch": ["terraform-release-plans/"]}
    }
  }]
}
```

Após autorização, aplicar **o documento completo revisado**, preservando regras preexistentes, com `az storage account management-policy create --account-name '<STATE_STORAGE_ACCOUNT>' --resource-group '<STATE_RESOURCE_GROUP>' --policy '@<ARQUIVO_JSON_PRIVADO>'`; reler a política e testar em blob sintético privado, sem tocar o State. Guardar a policy anterior em local privado para rollback; ao retirar a regra E07, restaurar o documento completo anterior, nunca excluir regras de State ou outros contêineres. **Custo estimado:** não há nova conta; para 10 MiB por plano, dois planos por release, quatro releases por mês e sete dias de retenção ativa, a ocupação média adicional é cerca de 0,018 GiB-mês, mais transações. O soft delete e versões podem elevar a ocupação acima desse piso. Multiplicar pelas tarifas vigentes da região e assinatura antes de autorizar. Referências consultadas em 03/12/2026: [versionamento](https://learn.microsoft.com/en-us/azure/storage/blobs/versioning-overview), [exclusão por ciclo de vida](https://learn.microsoft.com/azure/storage/blobs/lifecycle-management-policy-delete), [custos](https://learn.microsoft.com/en-us/azure/storage/common/storage-plan-manage-costs), [CLI de contêiner](https://learn.microsoft.com/en-us/cli/azure/storage/container?view=azure-cli-latest), [RBAC](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-cli).

## Recuperar e conferir o plano antes de aprovar

1. Abrir o resumo do job `Plan workload infrastructure` ou `Reconcile diagnostic settings / Plan diagnostic settings`. Copiar run, tentativa, SHA da release, SHA-256 do binário e do manifesto e as duas versões dos blobs. Confirmar que o SHA da `main`, root e validade correspondem à operação aprovada em `release-dev`.
2. No seu Windows, autenticar-se no Azure com identidade que tenha **somente leitura** do contêiner. Atualizar o checkout local com `git fetch origin main` para disponibilizar o commit aprovado; essa leitura não publica nem altera a `main`. Escolher diretório privado **novo, fora de qualquer checkout Git**. Executar o script abaixo com os digests copiados do resumo; nenhum arquivo de plano é enviado ao GitHub.

```powershell
pwsh -File .github/scripts/review-terraform-plan.ps1 `
  -Scope workload `
  -RunId '<RUN_ID>' -Attempt '<RUN_ATTEMPT>' -ExpectedSha '<RELEASE_SHA>' `
  -StorageAccount '<STATE_STORAGE_ACCOUNT>' -Container 'terraform-release-plans' `
  -ExpectedPlanSha256 '<SHA256_DO_BINARIO>' `
  -ExpectedManifestSha256 '<SHA256_DO_MANIFESTO>' `
  -ExpectedManifestVersion '<VERSAO_DO_MANIFESTO>' `
  -Destination "$env:USERPROFILE\PrivateTerraformReview\run-<RUN_ID>-workload"
```

3. Ler `plan-review.txt` e `plan-review.json` no diretório privado. Verificar `resource_drift`, `prior_state`, `resource_changes` e `output_changes`. O script confere as versões dos blobs, digests, contexto, formato do manifesto e validade. Extrai o código do commit aprovado e usa `terraform init -backend=false -lockfile=readonly` para preparar os providers, com possível download do registro e sem ler o backend. Usar `-Scope diagnostics` para revisar o segundo root. Se a renderização falhar, usar ambiente privado compatível com Terraform 1.17.2 antes de aprovar. Remover as cópias privadas conforme a retenção aprovada.
4. No Full convencional, aprovar uma vez em `release-dev` após a inspeção dos dois planos. O procedimento avulso de diagnostics preserva seu Environment de revisão. Rejeitar delete/replacement, drift sem explicação, SHA ou digest divergente. Antes de Apply, o job compara a observação atual com a vinculada ao binário e repete as verificações de State, configuração, SHA local/remoto, digest e prazo. Restam pelo menos cinco minutos da validade de duas horas a partir do plano. Lock ocupado bloqueia a operação.

## Interrupção, validação e rollback

Antes da primeira execução, validar: contêiner privado/versionado, identidades e RBAC por escopo, subjects federados separados, Environments protegidos e variáveis iguais, expiração, leitura pelo revisor, negativa de acesso por identidades não autorizadas, negativa de Apply sem aprovação e ausência de plano em artifacts/logs. Como a configuração externa não integra este PR, sua revisão e autorização são gates administrativos obrigatórios.

Durante a janela operacional, não iniciar outras releases nem Terraform manual/externo. A release completa, Site Only, diagnostics standalone e Terraform autenticado compartilham o grupo `production-release`, mas leituras GitHub/Azure não são atômicas e operações externas não entram nessa fila. Reconsultar a `main` e o State antes de cada Apply; se uma fonte mudar ou a fila for disputada, cancelar e gerar outro plano. Não substituir esse controle por aprovação antiga.

`INFRA_STATE_CHANGED` indica mudança do State persistido. `INFRA_DRIFT` indica diferença na observação `managed` ou `data`, que pode resultar de mudança externa ou de diferença de leitura no provider. `INFRA_PREFLIGHT` indica falha da consulta, com categoria sanitizada quando disponível. `INFRA_INTEGRITY` indica evidência ausente, incompleta ou incompatível. Verificar primeiro se alguma etapa de Apply chegou a iniciar. Se houve efeito, seguir a reconciliação de publicação parcial. Examinar diferenças em sessão privada, com a identidade e a versão Terraform do root, e corrigir a causa antes de despachar planos novos para nova aprovação. Uma sonda refresh-only é temporária e nunca é candidata a Apply. Um código `2` com a mesma observação aprovada pode avançar. [Contrato e limites](specs/release-single-gate.md#observação-da-infraestrutura-no-full)

Depois do Apply, rollback exige outro plano revisado, ARM GET e smoke, sem edição manual do State. Revogar papéis e remover contêiner somente por mudança administrativa separada e após a retenção. A remoção de uma versão específica pode estar sujeita a soft delete. A questão #202 permanece aberta até o cutover e validação completos.

Com autorização administrativa específica e após preservar as evidências de auditoria exigidas, o rollback da **configuração nova desta preparação** pode usar os IDs registrados. Conferir duas vezes que os IDs pertencem exclusivamente à preparação E07; nunca excluir os Environments de Apply existentes nem o contêiner de State.

```powershell
az role assignment delete --ids '<E07_ROLE_ASSIGNMENT_ID>'
az ad app federated-credential delete --id '<E07_APP_OBJECT_ID>' --federated-credential-id '<E07_CREDENTIAL_ID>'
gh api -X DELETE repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-workload-review-dev
gh api -X DELETE repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-diagnostics-review-dev
az storage container delete --account-name '<STATE_STORAGE_ACCOUNT>' --name terraform-release-plans --auth-mode login
az storage account management-policy create --account-name '<STATE_STORAGE_ACCOUNT>' --resource-group '<STATE_RESOURCE_GROUP>' --policy '@<POLITICA_ANTERIOR_COMPLETA_JSON>'
```

O último comando só se aplica se já existia policy anterior. Se a conta não tinha policy, remover apenas a policy criada para E07 com `az storage account management-policy delete --account-name '<STATE_STORAGE_ACCOUNT>' --resource-group '<STATE_RESOURCE_GROUP>'` após conferir que ela ainda contém exclusivamente a regra E07. Validar depois, em sessão privada, que as atribuições/credenciais E07 não existem, que os Environments novos foram removidos e que `tfstate`, `function-releases`, `terraform-dev` e `diagnostics-dev` continuam íntegros. Os comandos são exemplos para avaliação; **não foram executados**.
