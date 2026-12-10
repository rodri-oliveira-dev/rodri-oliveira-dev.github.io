# Propor gateway de borda para a API pública de Web Push

## Status

Proposed

## Context

O portfólio permanece no GitHub Pages (ADR 0001), enquanto o cliente Web Push chama diretamente uma Azure Function Flex Consumption. Os gatilhos públicos de inscrição e revogação usam `AuthorizationLevel.Anonymous`; CORS restringe navegadores, mas não autentica clientes HTTP. Uma rota na Cloudflare protege somente o domínio canônico: a origem `azurewebsites.net` continua acessível e clientes PWA instalados podem conservar módulos e URLs antigos. O consumo da Azure, inclusive Cosmos DB, pode continuar após a inclusão do Worker. A recuperação da #374 foi comprovada pelo run 48408166559, sem envio novo; a #311 ainda depende de conferência administrativa de regras, ordem e quota.

Esta proposta corresponde à etapa #358 do roadmap #357. A [especificação](../specs/issue-358-cloudflare-edge-api-gateway-baseline.md) contém inventário, contratos, ameaças, rollout e gates. A decisão não ativa rotas, credenciais, autenticação ou serviços.

## Decision

Propor uma Worker Route **`https://rodrioliveira.com/api/*`**, configurada em modo **fail closed**, com `workers.dev` desabilitado. O Worker aceitará somente as combinações exatas `GET /api/web-push/config`, `POST /api/subscriptions` e `DELETE /api/subscriptions`; recusará métodos, caminhos normalizados de forma ambígua, query strings e demais rotas sem encaminhar à Azure. A rota ampla contém futuros caminhos `/api/` em um único ponto de negação explícita e evita que um erro de prefixo em várias rotas deixe um caminho não previsto sob o Pages. Não incluir `/api/health` nem `/api/web-push/test` na allowlist pública.

Para a origem Azure, preferir autenticação de serviço com Microsoft Entra: identidade de aplicação exclusiva do gateway, audiência e tenant exatos, credencial de cliente guardada como secret do Worker e rotação documentada. O Worker obterá token por client credentials e o enviará no header `Authorization`; a Function deverá validar a identidade e autorização da aplicação, não somente a presença do token. O app inteiro não pode passar diretamente para `requireAuthentication=true` enquanto health, testes administrativos e clientes antigos não forem reconciliados. A autenticação deve ser aplicada às rotas públicas de modo verificável, com teste negativo por rota e pelo hostname direto, antes de mudar o frontend. Não usar CORS, `Origin`, `Referer`, IP da Cloudflare, Turnstile ou chave de Function como única prova de origem. Se o desenho Entra por caminho não puder ser comprovado na Flex e no fluxo administrativo existente, reavaliar um HMAC de serviço com escopo, timestamp, hash de corpo e proteção contra replay em ADR revisada, antes de implementar; não abrir a origem anônima como fallback.

Manter a validação de consentimento, capacidades, limite de corpo, rate limiting Cosmos, concorrência, kill switches, OIDC de CI e isolamento administrativo existentes. Na borda, adicionar limites aproximados por rota, validação de corpo e Turnstile para registro em etapa posterior; a revogação deve continuar disponível a quem possua capacidade, sem desafio obrigatório que possa impedir o exercício de direitos. `GET` de configuração não exige desafio. O Worker não deve registrar endpoint de push, chaves, capacidades, token Turnstile, `Authorization`, IP bruto ou payload. Respostas da API terão `Cache-Control: no-store` e erros genéricos.

Alternativas: (1) continuar acesso direto e apenas reforçar CORS não protege contra clientes HTTP nem contém custo; (2) chave de Function em header melhora o segredo de acesso, mas é credencial compartilhada sem identidade de aplicação e não basta como único controle; (3) apenas WAF/Transform Rules na borda deixa `azurewebsites.net` fora da proteção; (4) Durable Objects para limite global estrito acrescentariam custo e operação antes de medir necessidade; (5) plano pago não é requisito. A opção de duas rotas estreitas reduziria capturas futuras, mas os padrões com `*` também capturam sufixos inesperados; a allowlist exata é obrigatória em qualquer alternativa.

## Consequences

A rota canônica permite same-origin e um ponto de validação sem migrar dados ou abandonar GitHub Pages. Exige nova credencial de serviço e alterações coordenadas na Function, cliente, CSP, Terraform e CI nas issues #359–#364; nenhum desses itens é entregue por esta ADR. O limite gratuito diário de Workers e os limites por localização não representam teto global de custo Azure. Esgotamento de quota com fail closed interrompe o gateway, e o fallback correto é recuperação operacional ou rollback autenticado, nunca liberar automaticamente a Function anônima. Clientes antigos com URL absoluta da Azure podem falhar após fechar essa origem; o período de transição e a decisão sobre sua incompatibilidade requerem evidência de navegador/PWA e aprovação de cutover. O hostname direto do Pages continua servindo o site e não passa pela Worker Route; seu Web Push antigo deve ser tratado na mesma matriz de compatibilidade. A #311 mantém suas pendências próprias e nenhuma configuração da borda é alterada nesta etapa.

### Revisão de implementação declarativa — #359

O [root Terraform](../../infra/terraform/cloudflare-edge/README.md) possui apenas a rota canônica, desativada por padrão; o [Wrangler](../../edge/cloudflare-worker/README.md) é dono do script e dos bindings, sem rotas. O widget Turnstile Managed será criado manualmente: o recurso Terraform correspondente expõe a chave secreta como atributo sensível do State, incompatível com a minimização desta entrega. A API Token de publicação automatizada terá papel **Individual Worker Editor** no Worker existente de seu ambiente, sem permissão de rota. A criação inicial do Worker e a ativação da rota exigem credenciais operacionais distintas e aprovação posterior. Esta divisão de ownership não altera o status `Proposed`, o contrato de segurança ou o requisito de fechar o bypass Azure antes do cutover.

### Revisão de autenticação da origem — #361

A [implementação e o procedimento](../specs/issue-361-cloudflare-azure-origin-authentication.md) combinam token de aplicação Entra com app role exclusivo, principal validado pela Function e chave individual por função como barreira adicional do host. A chave não substitui a identidade de aplicação. Easy Auth permanece com autenticação global opcional por causa de health e testes administrativos; as três operações públicas exigem validação no handler e `AuthorizationLevel.Function`. O hostname Azure direto e a remoção de cabeçalhos forjados precisam de prova em Azure isolado antes do cutover. Clientes legados diretos exigem transição explícita. Esta revisão não altera o status `Proposed` nem autoriza deploy.

### Revisão de limites e desafio — #362

Os [controles de abuso](../specs/issue-362-edge-abuse-protection.md) aplicam bindings distintos a leitura, inscrição e cancelamento; Siteverify é obrigatório somente na inscrição, com hostname, action, idade e replay verificados. Cancelamento não recebe desafio visual. Limites locais aproximados, quota diária Free, NAT e propagação eventual do replay permanecem riscos explícitos. A revisão preserva `Proposed` e não ativa Route, widget ou credenciais.

### Revisão de CI/CD e observabilidade — #364

O [pipeline e runbook](../specs/issue-364-edge-ci-observability.md) separam validação de publicação manual do script por ambiente, sem conceder permissão de Route ou Azure ao job. Política versionada inicialmente desabilitada, SHA exato da `main` e GitHub Environment com revisão humana são necessários antes de receber o token restrito ao Worker existente. Eventos estruturados com dimensões fechadas e amostragem substituem a ausência de logs de aplicação; logs automáticos de invocação seguem desabilitados. Quotas do plano Free, privacidade, alertas manuais e rollback permanecem responsabilidades operacionais. Esta revisão não altera o status `Proposed` nem autoriza cutover.

### Consolidação e reconciliação com a main — #365

A main incorporou o inventário #311 de dez regras ativas antes do PR do gateway. O candidato de seis classes CSP requer uma regra exclusiva para `/notificacoes/`; a regra atual da classe Azure cobriria essa rota e bloquearia Turnstile. O [runbook consolidado](../security/cloudflare-final-runbook.md) propõe realocar a rota e combinar `Permissions-Policy` com a regra global de expressão idêntica para respeitar a quota Free, preservando os valores de todos os headers. A mudança é somente declarativa, depende de inspeção administrativa e aprovação específica e não altera o estado `Proposed`. Se a consolidação não puder ser comprovada, interromper a ativação da rota.
