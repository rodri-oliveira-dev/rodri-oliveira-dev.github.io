# Preparar custódia privada do plano da Route Cloudflare

## Status

Accepted em 11/12/2026, por autorização explícita do proprietário para as alterações preparatórias descritas abaixo. Esta decisão não autoriza token Cloudflare, plano remoto da Route, Apply, Route ou deploy.

## Contexto

O root `infra/terraform/cloudflare-edge` já usa um State segregado na conta Azure existente, com OIDC e um Service Principal exclusivo. A primeira inicialização e o diagnóstico com `activate_route=false` passaram sob o Environment `cloudflare-edge-state-production`. Um futuro plano binário da Route pode conter informações internas e precisa de custódia privada, versionamento, validade e inspeção antes do Apply. A [ADR 0034](0034-aprovar-plano-terraform-binario-antes-do-apply.md) descreve essa política para os roots Azure, mas permanece `Proposed`; a implementação do fluxo Cloudflare ainda exige revisão própria.

O projeto tem um único ambiente produtivo e um único operador. O novo GitHub Environment proposto é um gate administrativo do mesmo ambiente, não um destino de deploy nem um staging. A conta Azure de State já tem versionamento habilitado, Shared Key e acesso público a blobs desabilitados. O contêiner de planos ainda não existe. A política de ciclo de vida da conta já contém uma regra que deve ser preservada.

## Alternativas consideradas

- Guardar o plano no contêiner de State ou em artifacts GitHub: mistura conteúdos sensíveis ou os expõe fora da custódia privada; rejeitado.
- Criar uma segunda Storage Account: acrescenta custo e administração sem necessidade demonstrada; rejeitado nesta fase.
- Reutilizar `edge-worker-production` ou `cloudflare-edge-state-production` para o token e a Route: amplia o acesso dos workflows existentes; rejeitado.
- Criar outra identidade Entra imediatamente: acrescenta FIC e RBAC sem separar ainda o token Cloudflare; pode ser reavaliado na revisão do fluxo Plan/Apply.

## Decisão

Criar `tfplans-cloudflare-edge` como contêiner privado **na conta existente do State**, separado do contêiner `tfstate-cloudflare-edge`. Preservar as regras existentes da management policy e acrescentar uma regra limitada ao prefixo `tfplans-cloudflare-edge/`, com exclusão de blobs correntes e versões após sete dias. O versionamento e o soft delete existentes continuam ativos; a exclusão por ciclo de vida não é instantânea.

Conceder ao Service Principal `app-portfolio-cloudflare-edge-state-prod` somente `Storage Blob Data Contributor` no escopo do novo contêiner, além do papel já existente no contêiner de State. Não conceder papel de dados na conta ou assinatura nem alterar permissões de identidades de runtime, Worker ou publicação.

Criar o GitHub Environment `cloudflare-edge-route-production` restrito à `main`, com Required Reviewer humano (o proprietário), `prevent_self_review=false` e `can_admins_bypass=false`. Adicionar ao aplicativo Entra existente uma credencial federada com issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange` e o subject **imutável** emitido pelo GitHub para esse Environment, incluindo os IDs do proprietário e do repositório. Não criar client secret. O Environment não receberá token Cloudflare nesta etapa.

Antes de qualquer plano binário da Route, revisar e aceitar explicitamente a política operacional pertinente da ADR 0034 ou decisão específica que a substitua; implementar gates de inspeção privada, digest, prazo e aprovação do mesmo binário. Uma única pessoa pode cumprir os atos humanos separados em momentos distintos. O mesmo Service Principal nesta preparação não decide antecipadamente a identidade nem as permissões do futuro Apply.

## Consequências

- O contêiner, versões e transações Azure Storage podem gerar cobrança; a criação e o RBAC receberam autorização específica. Não haverá nova conta Azure nem ambiente operacional permanente.
- A identidade OIDC existente ganha somente acesso de dados ao novo contêiner. O subject adicional só vale para o novo Environment protegido.
- A política de retenção deve ser mesclada sem substituir a regra preexistente; a configuração efetiva e a ausência de acesso público precisam ser verificadas após a escrita.
- Nenhuma ação de Route ou Worker decorre desta preparação. Token Cloudflare, plano remoto, Apply, deploy, mudança de fail mode e homologação exigem autorizações e evidências posteriores.
