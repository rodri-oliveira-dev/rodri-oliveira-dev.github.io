# Root Terraform da rota Cloudflare (#359)

Este root é **independente** do workload Azure e gerencia somente `cloudflare_workers_route.web_push_api`. O valor padrão `activate_route=false` planeja **zero recursos**. O script e os bindings pertencem ao [Wrangler](../../../edge/cloudflare-worker/README.md); Turnstile Managed e seus secrets pertencem ao bootstrap manual, porque o recurso Terraform de widget expõe `secret` no State. Nenhum arquivo deste root altera DNS, proxy, TLS, HSTS, CSP, cache, WAF ou Transform Rules existentes. A [ADR 0040](../../../docs/adr/0040-propor-gateway-edge-para-web-push.md) foi aceita em 10/12/2026; a rota e o cutover ainda exigem aprovações operacionais próprias.

## Ownership e ativação futura

| Recurso | Dono único | Estado nesta issue |
| --- | --- | --- |
| Worker script, versão, bindings e `workers.dev`/preview | Wrangler | Configuração e entrypoint de negação, sem deploy |
| Rota `https://rodrioliveira.com/api/*` | Este root Terraform | `count=0` por padrão; não aplicada |
| Widget Turnstile Managed e secret | Operador no painel Cloudflare | Não criado; secret fora de Terraform/State |
| Regras de resposta, WAF, DNS, TLS e cache atuais | Painel/runbook #311 | Fora deste root; nenhuma reconciliação automática |

A ativação da rota exige aprovação operacional posterior, `activation_reference` apontando ao comentário de aprovação, zone exata, `free_quota_verified=true`, `edge_rules_reconciled=true` e Worker seguro já publicado. Esses booleanos são afirmações do operador, **não** consultas automáticas; sem evidência privada, mantê-los falsos. A validação de formato não verifica o conteúdo do comentário nem substitui a aprovação humana. `prevent_destroy` impede que um plano de rollback elimine a rota por engano; qualquer retirada exige revisão de código e aprovação próprias. Se já existir uma rota que capture `/api/*`, não criar duplicata nem importar State nesta issue: reconciliar ownership e conflito em plano privado revisado antes de qualquer alteração.

O backend Azure existente guarda State com OIDC. Em operação futura, usar container/key **exclusivos** para este root, credencial OIDC separada e plano binário privado conforme ADR 0034. Uma sessão local `az login` não fornece automaticamente a assertion OIDC exigida pelo backend. O [workflow protegido](../../../.github/workflows/cloudflare-edge-state-oidc.yml) valida a federação da identidade dedicada; `state_read=true` consulta a existência do contêiner e `backend_init=true` exige blob ausente antes de `terraform init` e confere o State vazio criado depois. Cada modo exige confirmação distinta e autorização prévia para transações; a inicialização escreve State e pode gerar cobrança. Nenhum modo executa plan/apply ou acessa a Cloudflare. O fluxo operacional de State e plano ainda depende da [revisão da #359](../../../docs/specs/issue-359-cloudflare-edge-infrastructure.md) e de autorizações próprias. `backend.hcl.example` contém apenas placeholders. `terraform init -backend=false` e `terraform test` abaixo são locais, sem credenciais Cloudflare/Azure; não executar `plan` contra State real nesta etapa. Não adicionar `CLOUDFLARE_API_TOKEN`, variáveis reais, plano ou State ao Git.

O [workflow de baseline](../../../.github/workflows/cloudflare-edge-baseline-plan.yml) é um diagnóstico manual separado: com o State vazio já inicializado, usa `activate_route=false`, `-refresh=false` e `-detailed-exitcode` para exigir zero mudanças em recursos. A criação das duas saídas declaradas é a única diferença permitida. Não recebe token Cloudflare, não salva plano binário e não prepara Apply. A [execução protegida de 11/12/2026](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48822796484) passou nesse escopo, sem comprovar autenticação Cloudflare para uma futura Route. O acesso ao State e o lock podem gerar transações cobradas; cada novo despacho depende de autorização específica.

O [workflow de Plan da Route](../../../.github/workflows/cloudflare-edge-route-plan.yml) prepara um binário privado somente após aprovação explícita da Route e inventário de zona vazio; a [ADR 0042](../../../docs/adr/0042-vincular-plano-binario-da-route-cloudflare-ao-apply.md) permanece `Proposed`. O estágio Apply do mesmo binário ainda não está implementado. Não disparar esse Plan antes de revisar a custódia, a inspeção privada e o Apply correspondente, nem antes de autorização específica para transações Azure Storage.

```text
terraform -chdir=infra/terraform/cloudflare-edge fmt -check -recursive
terraform -chdir=infra/terraform/cloudflare-edge init -backend=false -input=false
terraform -chdir=infra/terraform/cloudflare-edge validate
terraform -chdir=infra/terraform/cloudflare-edge test
```

## Pré-ativação que permanece manual

1. Confirmar no painel a zone canônica, plano Free, quota de Workers Routes, rotas concorrentes, script de destino e o filtro/ordem/quota da #311. A contagem publicada de Transform Rules Free é dez ativas; a proposta da #311 ocupa até nove, mas o painel é a prova. O provider `cloudflare_workers_route` **não expõe fail mode**: registrar o valor anterior, definir manualmente **fail closed** na Route logo após criação autorizada e conferir novamente o estado no painel. O comportamento 1027 pode ser ensaiado em ambiente isolado; não esgotar a quota produtiva para testá-lo. A Azure já deve rejeitar chamadas diretas não autorizadas antes dessa janela; não depender do modo inicial da rota para fechar o bypass. Não substituir regra de CSP/CORS ou refazer a configuração de DNS/TLS.
2. Obter aprovação de cutover e confirmar testes do gateway, autenticação Azure e clientes antigos. Sem isso, deixar `activate_route=false`.
3. O operador, em ambiente privado, prepara State segregado e um **token de ativação** temporário com `Zone > Workers Routes > Read/Write` limitado à zone e `Individual Worker > Editor` no Worker já existente. A [documentação da rota](https://registry.terraform.io/providers/cloudflare/cloudflare/5.19.1/docs/resources/workers_route) lista Routes Read/Write; a [documentação de autorização](https://developers.cloudflare.com/workers/authorization/workers/) exige também Editor do Worker para mudar a ligação. Confirmar permissões efetivas antes do plano. Não reutilizar o token de publicação de script para ativar rota.
4. Planejar e revisar em armazenamento privado, com estado efetivo e ações exatas visíveis. Se o plano tocar qualquer recurso além da rota, parar. Aplicação, importação de State e qualquer mudança de produção dependem de autorização separada; este documento não as executa.

Fontes: [Workers Routes](https://developers.cloudflare.com/workers/configuration/routing/routes/), [limites e fail mode](https://developers.cloudflare.com/workers/platform/limits/), [provider Cloudflare v5](https://registry.terraform.io/providers/cloudflare/cloudflare/5.19.1/docs/resources/workers_route), [Transform Rules Free](https://developers.cloudflare.com/rules/transform/) e [Turnstile Terraform e secret](https://registry.terraform.io/providers/cloudflare/cloudflare/5.19.1/docs/resources/turnstile_widget/). Consultadas em 09/12/2026.
