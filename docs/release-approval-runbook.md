# Autorização centralizada de releases

Status: migração preparada em 29/11/2026. O Environment `release-dev` foi criado, mas os Required Reviewers antigos permanecem ativos até o merge do PR que adiciona o gate central. Este documento não autoriza merge, release, Terraform, deploy ou Web Push.

## Baseline sanitizado

| Environment | Required Reviewer em 29/11/2026 | Branch/deployment policy | Variables / secrets | Responsabilidade preservada |
| --- | --- | --- | --- | --- |
| `release-dev` | `rodri-oliveira-dev`; self-review permitido | somente `main` | 0 / 0 | autorização humana, sem Azure OIDC |
| `terraform-dev` | `rodri-oliveira-dev`; self-review permitido | protected branches | 5 / 3 | provisionador do workload e State correspondente |
| `diagnostics-dev` | `rodri-oliveira-dev`; self-review permitido | somente `main` | 3 / 3 | provisionador segregado de Diagnostic Settings e State correspondente |
| `functions-dev` | `rodri-oliveira-dev`; self-review permitido | somente `main` | 3 / 0 | deploy de pacote da Function |
| `web-push-notifications-dev` | `rodri-oliveira-dev`; self-review permitido | somente `main` | 10 / 0 | coordenador Cosmos, sender da Queue, teste manual e switches |
| `github-pages` | nenhum | somente `main` | 0 / 0 | deployment do Pages |

Inventário de consumidores:

- `terraform-dev`: `deploy-pages.yml`, `terraform-validation.yml` e `terraform-state-isolation.yml`;
- `diagnostics-dev`: `terraform-diagnostics-reusable.yml` e `terraform-state-isolation.yml`;
- `functions-dev`: `deploy-pages.yml` e `functions-oidc-validation.yml`;
- `web-push-notifications-dev`: `deploy-pages.yml`, `web-push-post-release.yml` e `web-push-manual-test.yml`;
- `github-pages`: `deploy-pages.yml` e `deploy-site.yml`;
- `release-dev`: `deploy-pages.yml`, `deploy-site.yml`, `terraform-diagnostics.yml`, `reconcile-web-push.yml` e `web-push-manual-test.yml`.

`terraform-validation.yml`, `terraform-state-isolation.yml` e `functions-oidc-validation.yml` não executam Apply, deploy ou envio; preservam restrição à `main`, identidades específicas e operações somente leitura. Diagnostics Apply, releases, reconciliação `enqueue` e teste manual possuem gate próprio. Os reutilizáveis validam evidência real de deployment `release-dev` do mesmo run; input do chamador não é aceito como autorização.

O baseline não encontrou `WEB_PUSH_TEST_SUBSCRIPTION_ID` entre os secrets do Environment nem entre os secrets do repositório. Isso não afeta a reconciliação editorial solicitada, mas mantém o teste manual fail-closed até o operador configurar o destinatário próprio conforme seu runbook; não criar um valor artificial para produzir evidência.

## Finalização coordenada após o merge

Executar em PowerShell 5.1 somente depois de confirmar que a `main` contém o job `release_approval`. Não iniciar uma release entre a remoção do primeiro e do último reviewer redundante.

```powershell
$ErrorActionPreference = 'Stop'
$Repository = 'rodri-oliveira-dev/rodri-oliveira-dev.github.io'
$ApiVersion = 'X-GitHub-Api-Version: 2022-11-28'

$Workflow = gh api "repos/$Repository/contents/.github/workflows/deploy-pages.yml?ref=main" -H $ApiVersion -H 'Accept: application/vnd.github.raw+json'
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível ler o workflow da main.' }
if ($Workflow -notmatch '(?m)^  release_approval:$' -or $Workflow -notmatch '(?m)^    environment: release-dev$') {
    throw 'O gate central ainda não está disponível na main.'
}

$ReleaseEnvironmentJson = gh api "repos/$Repository/environments/release-dev" -H $ApiVersion
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível validar release-dev.' }
$ReleaseEnvironment = $ReleaseEnvironmentJson | ConvertFrom-Json
$Reviewer = $ReleaseEnvironment.protection_rules | Where-Object type -eq 'required_reviewers'
if ($Reviewer.reviewers.reviewer.login -notcontains 'rodri-oliveira-dev' -or $Reviewer.prevent_self_review) {
    throw 'release-dev não possui o reviewer operacional esperado.'
}
$BranchPolicy = $ReleaseEnvironment.deployment_branch_policy
if ($BranchPolicy.protected_branches -or -not $BranchPolicy.custom_branch_policies) {
    throw 'release-dev não usa exclusivamente custom branch policies.'
}
$PoliciesJson = gh api "repos/$Repository/environments/release-dev/deployment-branch-policies" -H $ApiVersion
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível validar as branch policies de release-dev.' }
$Policies = $PoliciesJson | ConvertFrom-Json
if ($Policies.total_count -ne 1 -or $Policies.branch_policies.Count -ne 1 -or $Policies.branch_policies[0].name -ne 'main' -or $Policies.branch_policies[0].type -ne 'branch') {
    throw 'release-dev deve permitir exclusivamente a branch main.'
}

$PoliciesByEnvironment = @{
    'terraform-dev' = @{ protected_branches = $true; custom_branch_policies = $false }
    'diagnostics-dev' = @{ protected_branches = $false; custom_branch_policies = $true }
    'functions-dev' = @{ protected_branches = $false; custom_branch_policies = $true }
    'web-push-notifications-dev' = @{ protected_branches = $false; custom_branch_policies = $true }
}
foreach ($Name in $PoliciesByEnvironment.Keys) {
    $Body = @{
        wait_timer = 0
        prevent_self_review = $false
        reviewers = @()
        deployment_branch_policy = $PoliciesByEnvironment[$Name]
    } | ConvertTo-Json -Depth 5 -Compress
    $Body | gh api --method PUT "repos/$Repository/environments/$Name" -H $ApiVersion --input - --silent
    if ($LASTEXITCODE -ne 0) { throw "Falha ao remover o reviewer redundante de $Name." }
}
```

Depois, repetir o inventário sanitizado e confirmar: `release-dev` conserva um Required Reviewer; os quatro Environments de identidade não conservam Required Reviewers; policies, branch patterns, nomes de variables e contagem de secrets permanecem iguais ao baseline. Nunca imprimir valores de variables ou secrets.

## Rollback do gate

Se a validação do gate central falhar na `main`, não executar release. Restaurar os reviewers antigos antes de alterar ou remover `release-dev`, usando o mesmo mapa de policies e este corpo em cada Environment:

```powershell
$ErrorActionPreference = 'Stop'
$Repository = 'rodri-oliveira-dev/rodri-oliveira-dev.github.io'
$ApiVersion = 'X-GitHub-Api-Version: 2022-11-28'
$PoliciesByEnvironment = @{
    'terraform-dev' = @{ protected_branches = $true; custom_branch_policies = $false }
    'diagnostics-dev' = @{ protected_branches = $false; custom_branch_policies = $true }
    'functions-dev' = @{ protected_branches = $false; custom_branch_policies = $true }
    'web-push-notifications-dev' = @{ protected_branches = $false; custom_branch_policies = $true }
}

$Owner = gh api user --jq '.id'
if ($LASTEXITCODE -ne 0 -or -not $Owner) { throw 'Não foi possível resolver o reviewer proprietário.' }
foreach ($Name in $PoliciesByEnvironment.Keys) {
    $Body = @{
        wait_timer = 0
        prevent_self_review = $false
        reviewers = @(@{ type = 'User'; id = [int64]$Owner })
        deployment_branch_policy = $PoliciesByEnvironment[$Name]
    } | ConvertTo-Json -Depth 5 -Compress
    $Body | gh api --method PUT "repos/$Repository/environments/$Name" -H $ApiVersion --input - --silent
    if ($LASTEXITCODE -ne 0) { throw "Falha ao restaurar o reviewer de $Name." }
}

foreach ($Name in $PoliciesByEnvironment.Keys) {
    $EnvironmentJson = gh api "repos/$Repository/environments/$Name" -H $ApiVersion
    if ($LASTEXITCODE -ne 0) { throw "Falha ao verificar o reviewer restaurado de $Name." }
    $Environment = $EnvironmentJson | ConvertFrom-Json
    $RequiredReviewers = $Environment.protection_rules | Where-Object type -eq 'required_reviewers'
    if ($RequiredReviewers.reviewers.reviewer.id -notcontains [int64]$Owner) {
        throw "O reviewer não foi restaurado em $Name; não altere release-dev."
    }
}
```

Somente depois de todos os quatro reviewers serem confirmados pode-se avaliar uma alteração separada em `release-dev`. O bloco acima não altera `release-dev`. O rollback não altera subjects OIDC, service principals, RBAC, State, recursos Azure, branch protection, variables ou secrets.

## Recuperação da release `01302cd1a3bd98c1567043748dbd95f99a4bc9f7`

Depois do merge, da finalização dos Environments e dos checks verdes, executar apenas a reconciliação independente:

```powershell
gh workflow run reconcile-web-push.yml --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --ref main -f mode=enqueue -f confirmation=ENQUEUE
```

Aprovar uma vez o job em `release-dev`. O job `resolve` deve registrar `01302cd1a3bd98c1567043748dbd95f99a4bc9f7` como a última publicação efetiva antes de qualquer acesso Azure. Se resolver outro SHA, cancelar e investigar. O fluxo revalida Pages e GitHub Release, preserva claims/deduplicação duráveis, usa Campaign Coordinator para Cosmos e Queue Sender para adicionar apenas IDs à fila. Não repete Terraform, Diagnostics, backend, Pages, tag ou GitHub Release e não cria notificação artificial para teste.

Reexecutar somente jobs falhos mantém a autorização do mesmo run/SHA. Uma nova execução ou rerun completo exige nova aprovação; se mais de um deployment `release-dev` bem-sucedido ficar associado ao mesmo run, a verificação falha fechada e deve ser iniciada uma nova execução.
