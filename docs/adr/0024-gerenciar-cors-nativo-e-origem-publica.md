# Gerenciar CORS nativo da Function e parametrizar a origem pública

## Status

Proposed

## Context

A release 46499523545 expôs uma falha funcional: o preflight de `POST` e `DELETE /api/subscriptions` retornou `204` sem `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` ou `Access-Control-Allow-Headers`. A configuração CORS nativa estava vazia; o backend escrevia CORS em suas respostas, mas o preflight era interceptado pelo host antes de chegar a ele. Duas funções declaravam `OPTIONS` para a mesma rota. A origem estava fixa tanto em Terraform quanto no backend, o que dificultaria a migração planejada em #202.

## Decision

Usar o CORS nativo de Azure Functions como única camada responsável pelos cabeçalhos e pelo preflight. Declarar `cors.allowedOrigins` e `cors.supportCredentials=false` no filho `Microsoft.Web/sites/config@2024-11-01` `web` já gerido por AzAPI para TLS. O mesmo `azapi_update_resource` evita escritas concorrentes no filho. Ler de volta `config/web` após o apply e testar preflights reais antes do build do Pages. A confirmação de persistência no Flex e do comportamento HTTP depende de release autorizada.

O Environment `terraform-dev` fornece `SITE_PUBLIC_ORIGIN` e a lista JSON `SITE_ADDITIONAL_ORIGINS`. Terraform valida origens HTTPS exatas, normaliza caixa, ordena as adicionais e remove duplicatas. A lista resultante alimenta o CORS nativo e o app setting `Notifications__AllowedOriginsJson`. A aplicação valida a configuração na inicialização e continua rejeitando chamadas com `Origin` não autorizado, sem emitir cabeçalhos CORS. Sem `Origin`, preserva o contrato de chamadas diretas; revogação ainda exige capacidade e os demais controles permanecem. `OPTIONS` não invoca lógica de negócio. CORS não autentica, autoriza ou contém abuso.

Para a transição da issue #202, a validação de Terraform e do runtime restringe as duas variables de origem aos hosts exatos `rodri-oliveira-dev.github.io` e `rodrioliveira.com`; o segundo só entra na lista efetiva quando o Environment for alterado em uma janela aprovada. URLs de clique de campanhas têm uma política separada: ambos os hosts podem ser lidos e validados, enquanto o produtor continua criando links para o legado antes do cutover. A identidade da campanha não incorpora esse link e campanhas persistidas não são reescritas. Esta preparação não muda as variables, o VAPID Subject, as chaves nem o comportamento das chamadas sem `Origin`.

Alternativas avaliadas: manter o preflight no código da Function, que não recebe o preflight interceptado pelo host e repetiria cabeçalhos; criar middleware ASP.NET para CORS, que acrescentaria outra camada concorrente; configurar a allowlist manualmente no portal, que criaria drift e perderia o gate declarativo.

## Consequences

Uma alteração de configuração CORS no filho existente e do app setting da Function é esperada; não há novo recurso, IAM, State, identidade ou custo fixo. `prevent_destroy` e o bloqueio de delete/replacement da release permanecem. A ausência de variável obrigatória impede o plano; configuração inválida impede o plano ou a inicialização; divergência no GET ARM ou no smoke impede a publicação posterior do site. O rollback do pacote da Function não reverte Terraform, portanto uma reversão de CORS requer novo plano protegido.

Durante a transição de #202, as duas origens somente serão autorizadas por alteração explícita do Environment. Permissões Web Push, inscrições, armazenamento local e Service Workers pertencem à origem do navegador; nenhuma transferência de inscrições ou capacidades é presumida. O VAPID Subject é uma identidade de contato do remetente e não a allowlist CORS; permanece no domínio atual nesta entrega, sem rotação de chaves. DNS, canonical, CSP, PWA e URLs de notificação são decisões posteriores da #202.

Esta proposta não altera o status das ADRs 0009, 0012, 0016 ou 0020 e não autoriza apply ou deploy.

## Revisão da consolidação operacional — 04/12/2026

O alvo passa a ser origem primária `https://rodrioliveira.com` sem origens adicionais. A allowlist dual efetiva permanece até homologação e aprovação do Plan; os validadores Terraform e runtime ainda aceitam os dois hosts exatos para rollback e compatibilidade, sem fallback automático. A origem principal também determina o destino das novas campanhas e o VAPID Subject de contato. A troca esperada é in-place em CORS nativo e app settings, sujeita a inspeção do plano binário. Esta revisão não altera o status Proposed nem autoriza Apply.
