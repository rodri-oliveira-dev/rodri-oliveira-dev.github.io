# Revisão privada do plano Terraform de release

Esta preparação da [ADR 0034](adr/0034-aprovar-plano-terraform-binario-antes-do-apply.md) está **Proposed**. O PR de código não cria contêiner, identidade, RBAC ou Environment. Até a intervenção administrativa aprovada, Plan/Apply falham fechado. Planos binários e texto integral podem conter segredos e não pertencem a PR, issue, artifact, log ou checkout.

## Custódia proposta e menor privilégio

A conta StorageV2 **existente do workload** já declara versionamento de blobs, autenticação sem Shared Key e acesso público desabilitado. Reutilizá-la evita outra conta e seu custo/monitoramento. É necessário um contêiner privado **novo e exclusivo**: o contêiner de pacotes é acessível por identidades de deploy/runtime, e o contêiner do State tem permissões e retenção distintas. Antes de criar o contêiner, confirmar a configuração efetiva por leitura e revisar se as políticas de rede permitem runner hospedado e revisão autorizada. Não usar `function-releases` nem `tfstate` para guardar planos.

| Principal/Environment | Permissão necessária | Escopo |
| --- | --- | --- |
| Planejamento workload / `terraform-plan-dev` | leitura ARM do workload; acesso de dados ao State para lock; `Storage Blob Data Contributor` | somente recursos lidos, contêiner de State e novo contêiner de planos |
| Planejamento diagnostics / `diagnostics-plan-dev` | leitura ARM de diagnostics; acesso de dados ao State para lock; `Storage Blob Data Contributor` | somente recursos lidos e contêineres correspondentes |
| Apply workload / `terraform-dev` e Apply diagnostics / `diagnostics-dev` | papéis de provisionamento existentes; `Storage Blob Data Reader` adicional | somente novo contêiner de planos |
| Revisor humano | `Storage Blob Data Reader`, sem Apply | somente novo contêiner de planos |

Os subjects federados dos dois planificadores devem apontar exclusivamente aos Environments de Plan, nunca aos de Apply. Os Environments `terraform-workload-review-dev` e `terraform-diagnostics-review-dev` devem exigir Required Reviewer humano distinto do aprovador de `release-dev`, impedir self-review e bypass administrativo e restringir a `main`. O job de Apply verifica aprovação humana e deployment da **tentativa atual**; uma configuração sem aprovação produz falha antes do Apply. Uma mesma pessoa que aprovou `release-dev` não pode aprovar o plano. Revisar esta política no GitHub antes da primeira execução.

## Comandos administrativos propostos — não executar sem autorização específica

Preencher os placeholders somente em sessão administrativa privada. Os comandos abaixo **não foram executados** neste PR. O operador deve verificar State, RBAC, custos e políticas de retenção antes de criar ou atribuir qualquer recurso.

```powershell
$storageAccount = '<WORKLOAD_STORAGE_ACCOUNT>'
$container = 'terraform-release-plans'
$account = az storage account show --name $storageAccount --query '{id:id,allowBlobPublicAccess:allowBlobPublicAccess,allowSharedKeyAccess:allowSharedKeyAccess}' -o json | ConvertFrom-Json
$blob = az storage account blob-service-properties show --account-name $storageAccount --query '{versioning:isVersioningEnabled,softDelete:deleteRetentionPolicy}' -o json | ConvertFrom-Json
if ($account.allowBlobPublicAccess -ne $false -or $account.allowSharedKeyAccess -ne $false -or $blob.versioning -ne $true) { throw 'Storage prerequisites not met.' }

# Após autorização administrativa de criação:
az storage container create --account-name $storageAccount --name $container --auth-mode login --public-access off --fail-on-exist
$containerScope = "$($account.id)/blobServices/default/containers/$container"

# Após revisão dos object IDs e dos quatro escopos, repetir por identidade adequada:
az role assignment create --assignee-object-id '<PLAN_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Contributor' --scope $containerScope
az role assignment create --assignee-object-id '<APPLY_PRINCIPAL_OBJECT_ID>' --assignee-principal-type ServicePrincipal --role 'Storage Blob Data Reader' --scope $containerScope
az role assignment create --assignee-object-id '<REVIEWER_OBJECT_ID>' --assignee-principal-type User --role 'Storage Blob Data Reader' --scope $containerScope

# Leitura de validação, sem copiar resultados brutos para canais públicos:
az storage container show --account-name $storageAccount --name $container --auth-mode login --query '{publicAccess:properties.publicAccess}' -o json
az role assignment list --scope $containerScope --query '[].{role:roleDefinitionName,principal:principalId}' -o json
gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-workload-review-dev
gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-diagnostics-review-dev
```

Para identidades OIDC novas, registrar o object ID do aplicativo e criar cada credencial federada com subject `repo:rodri-oliveira-dev/rodri-oliveira-dev.github.io:environment:<ENVIRONMENT_PLAN>`, issuer `https://token.actions.githubusercontent.com` e audience `api://AzureADTokenExchange`. Revisar o JSON em sessão privada e executar `az ad app federated-credential create --id '<APP_OBJECT_ID>' --parameters '<ARQUIVO_JSON_PRIVADO>'` somente sob autorização administrativa. Environments de Plan e revisão devem ser criados/configurados pela API ou UI administrativa do GitHub, com branch `main`, Required Reviewer, bloqueio de self-review e bypass. Registrar os IDs das credenciais e atribuições para rollback; não registrar valores de State ou de planos. Esses passos são separados deste PR porque os object IDs, principals e política de reviewers dependem da administração efetiva.

Configurar `TF_PLAN_STORAGE_ACCOUNT` e `TF_PLAN_STORAGE_CONTAINER` nos quatro Environments de Plan/Apply; configurar `AZURE_TERRAFORM_PLAN_CLIENT_ID` e `AZURE_DIAGNOSTICS_PLAN_CLIENT_ID` somente nos respectivos Environments de Plan. Copiar, com revisão dupla, as variables Terraform relevantes dos Environments de Apply para os de Plan. O hash de configuração do workflow bloqueia divergência. Criar credenciais federadas e papéis ARM mínimos por procedimento IAM separado; não reutilizar o subject de Apply. A permissão de dados no State necessária ao lock do Plan permanece um risco residual e deve ficar restrita ao contêiner de State. As permissões de Apply do workload/diagnostics não são ampliadas além da leitura do plano.

**Custo estimado:** não há nova conta; a cobrança incremental depende de bytes retidos, versões e transações. Para uma hipótese de 10 MiB por plano, dois planos por release, quatro releases por mês e retenção de sete dias, a ocupação média adicional é cerca de 0,018 GiB-mês, mais dezenas de operações de leitura/escrita. Multiplicar pelas tarifas vigentes da região e da assinatura antes da autorização; tamanho e frequência reais podem diferir. Versionamento também cobra bytes de versões anteriores. Estabelecer política de descarte específica do contêiner depois da janela de auditoria, sem afetar State ou pacotes. Referências consultadas em 03/12/2026: [versionamento e cobrança](https://learn.microsoft.com/en-us/azure/storage/blobs/versioning-overview), [modelo de custos](https://learn.microsoft.com/en-us/azure/storage/common/storage-plan-manage-costs), [CLI de contêiner](https://learn.microsoft.com/en-us/cli/azure/storage/container?view=azure-cli-latest), [RBAC via CLI](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-cli).

## Recuperar e conferir o plano antes de aprovar

1. Abrir o resumo do job `Plan workload infrastructure` ou `Reconcile diagnostic settings / Plan diagnostic settings`. Copiar run, tentativa, SHA da release, SHA-256 do binário e do manifesto e as duas versões dos blobs. Confirmar que o SHA da `main`, root e validade correspondem à operação aprovada em `release-dev`.
2. No seu Windows, autenticar-se no Azure com identidade que tenha **somente leitura** do contêiner. Atualizar o checkout local com `git fetch origin main` para disponibilizar o commit aprovado; essa leitura não publica nem altera a `main`. Escolher diretório privado **novo, fora de qualquer checkout Git**. Executar o script abaixo com os digests copiados do resumo; nenhum arquivo de plano é enviado ao GitHub.

```powershell
pwsh -File .github/scripts/review-terraform-plan.ps1 `
  -Scope workload `
  -RunId '<RUN_ID>' -Attempt '<RUN_ATTEMPT>' -ExpectedSha '<RELEASE_SHA>' `
  -StorageAccount '<WORKLOAD_STORAGE_ACCOUNT>' -Container 'terraform-release-plans' `
  -ExpectedPlanSha256 '<SHA256_DO_BINARIO>' `
  -ExpectedManifestSha256 '<SHA256_DO_MANIFESTO>' `
  -ExpectedManifestVersion '<VERSAO_DO_MANIFESTO>' `
  -Destination "$env:USERPROFILE\PrivateTerraformReview\run-<RUN_ID>-workload"
```

3. Ler `plan-review.txt` no diretório privado e verificar recursos, ações e valores. O script baixa a versão exata do manifesto informada no resumo, compara o SHA-256 dos dois arquivos, baixa a versão exata do plano indicada no manifesto e confirma SHA, run/tentativa, versão Terraform e prazo. Ele extrai a configuração do commit aprovado para o diretório privado e executa `terraform init -backend=false -lockfile=readonly` para preparar os providers antes de renderizar o plano; a inicialização não acessa o State, mas pode baixar providers do registro. Comparar também a versão do plano com o resumo. Usar `-Scope diagnostics` para o segundo plano, depois do workload. Se a renderização local falhar por plataforma/provider, usar ambiente privado compatível com Terraform 1.17.2; **não aprovar apenas pelo manifesto sem valores**.
4. Aprovar somente o Environment correspondente àquele run/tentativa enquanto o plano estiver válido. Rejeitar plano com delete/replacement, drift não explicado, SHA ou digest divergente. O processo que inicia o Apply repete digest, aprovação, State/configuração e prazo **depois** do download e imediatamente antes de chamar Terraform; exige pelo menos cinco minutos de validade remanescente e falha imediatamente se o lock estiver ocupado. Mudança concorrente falha fechado. Remover a cópia privada conforme a retenção aprovada.

## Interrupção, validação e rollback

Antes da primeira execução, validar: contêiner privado/versionado, identidades e RBAC por escopo, subjects federados separados, Environments protegidos e variáveis iguais, expiração, leitura pelo revisor, negativa de acesso por identidades não autorizadas, negativa de Apply sem aprovação e ausência de plano em artifacts/logs. Como a configuração externa não integra este PR, sua revisão e autorização são gates administrativos obrigatórios.

Se qualquer verificação falhar **antes do Apply**, rejeitar o Environment, cancelar a execução e iniciar novo Plan após correção autorizada. Não usar `terraform plan` novamente dentro do job de Apply. Depois do Apply, rollback exige outro plano revisado, ARM GET e smoke, sem edição manual do State. Revogar papéis e remover contêiner somente por mudança administrativa separada e após a retenção; a remoção de uma versão específica pode estar sujeita a soft delete. A questão #202 permanece aberta até o cutover e validação completos.

Com autorização administrativa específica e após preservar as evidências de auditoria exigidas, o rollback da **configuração nova desta preparação** pode usar os IDs registrados. Conferir duas vezes que os IDs pertencem exclusivamente à preparação E07; nunca excluir os Environments de Apply existentes nem o contêiner de State.

```powershell
az role assignment delete --ids '<E07_ROLE_ASSIGNMENT_ID>'
az ad app federated-credential delete --id '<E07_APP_OBJECT_ID>' --federated-credential-id '<E07_CREDENTIAL_ID>'
gh api -X DELETE repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-workload-review-dev
gh api -X DELETE repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/terraform-diagnostics-review-dev
az storage container delete --account-name '<WORKLOAD_STORAGE_ACCOUNT>' --name terraform-release-plans --auth-mode login
```

Validar depois, em sessão privada, que as atribuições/credenciais E07 não existem, que os Environments novos foram removidos e que `tfstate`, `function-releases`, `terraform-dev` e `diagnostics-dev` continuam íntegros. Os comandos são exemplos para avaliação; **não foram executados**.
