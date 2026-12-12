# Isolar o teste manual de Web Push do fluxo editorial

## Status

Proposed

## Context

O diagnóstico de entrega real não deve depender da publicação de artigos, de uma release ou de uma execução Terraform. O fluxo editorial trabalha com toda a audiência elegível e tem finalidade limitada a novos artigos em português. Um teste administrativo precisa ter exatamente um dispositivo, rastreabilidade própria e nenhuma possibilidade de fallback para inscritos públicos.

O identificador opaco `sub_...` já é devolvido ao navegador e armazenado localmente. Ele é pseudonimizado, não é uma credencial e não concede capacidade de envio ou cancelamento. Criar outra inscrição duplicaria consentimento, endpoint e material criptográfico sem melhorar o isolamento.

O consentimento editorial de visitantes não abrange mensagens administrativas. A finalidade de diagnóstico somente é pertinente ao dispositivo do próprio controlador, sob sua autorização operacional separada; reutilizar o registro técnico não autoriza selecionar outro titular.

## Decision

Reutilizar a inscrição existente exclusivamente quando o operador designar, em Secret de um Environment protegido, o identificador de um dispositivo sob seu controle. A interface PT-BR permite copiar somente o identificador da inscrição local ativa; nunca expõe endpoint, chaves, capacidades ou dados de terceiros. A designação administrativa não altera a elegibilidade editorial e o identificador isolado não autoriza envios.

Cada execução exige decisão afirmativa do controlador no workflow e aprovação do Environment. A versão pública `1.1.0` informa esse limite, mas o consentimento dos visitantes permanece exclusivamente editorial. É proibido designar inscrição de terceiro, usar o teste para conteúdo editorial, ampliar audiência ou tratar a aceitação editorial como autorização de diagnóstico.

O endpoint `POST /api/web-push/test` exige token Entra v2 validado pelo Easy Auth, client ID da API como audience, issuer v2 específico, object ID exato do chamador federado e app role `WebPush.ManualTest.Send`. A Action usa OIDC e Environment protegido, solicita o token pelo Application ID URI compatível com o tenant e não requer acesso ARM. `WEB_PUSH_MANUAL_TEST_ENABLED`, `WEB_PUSH_REAL_PROCESSING_ENABLED` e `WEB_PUSH_SENDER_ENABLED` precisam estar habilitados; o novo switch permanece `false` por padrão.

Cada solicitação cria no container Cosmos existente uma campanha `manual-push-test` com TTL de 24 horas, vinculada ao ID e à geração validados. O payload vence em uma hora e nunca excede 24 horas. A fila existente recebe somente o ID determinístico da campanha. O consumidor compartilhado fica ativo quando o lançamento público ou o teste manual estiver habilitado, mas rejeita explicitamente trabalho editorial enquanto `PublicLaunchEnabled=false`. O sender relê a inscrição imediatamente antes do transporte; cancelamento, expiração, recovery epoch ou nova geração encerram o teste. Não há consulta da audiência nem fallback editorial.

Uma reexecução da mesma tentativa do workflow usa a mesma chave idempotente; uma nova execução recebe nova identidade. O rate limit durável existente limita a aceitação administrativa, e a concorrência do workflow é serial. A tag `manual-test-pt-br` do Service Worker impede substituição de uma notificação editorial.

O status administrativo distingue aceitação, enqueue, processamento, aceitação pelo provedor, falha permanente e resultado incerto. Aceitação pelo provedor não comprova exibição visual.

## Consequences

Atualização proposta em 12/12/2026 pela [ADR 0043](0043-governar-janela-administrativa-web-push.md): a janela administrativa deixa de ser habilitada pela mesma release das inscrições públicas. O Terraform mantém a flag falsa e a abertura/encerramento são operações excepcionais separadas, aprovadas e temporárias. Os controles de destinatário, identidade e finalidade abaixo permanecem aplicáveis. O texto histórico sobre ativação na mesma release não descreve o procedimento atual.

Nenhum serviço Azure, capacidade provisionada, Always Ready ou retenção adicional é criado. O custo marginal é uma execução curta de Functions, poucas operações Cosmos/fila, uma leitura de chaves no Key Vault e telemetria sanitizada.

Na abertura aprovada em 29/11/2026, o endpoint pode ser habilitado na mesma release das inscrições públicas. Isso não cria destinatário nem autoriza envio: `WEB_PUSH_TEST_SUBSCRIPTION_ID` somente pode ser configurado depois da inscrição real do controlador na janela pós-abertura, e a Action continua bloqueada sem o Secret, os três switches, `SEND-TEST-PUSH`, OIDC/app role e aprovação do Environment. Não existe piloto separado nem mecanismo especial de inscrição.

A primeira ativação depende de Apply e deploy humanos posteriores, criação/aprovação das identidades modeladas, configuração do Environment e gates #155, #156 e #167. Esta ADR não aprova essas operações. O mecanismo é restrito ao dispositivo do operador; ampliar testes para dispositivos de visitantes exigiria nova decisão e base de finalidade/consentimento.
