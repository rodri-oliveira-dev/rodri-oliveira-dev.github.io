# Contrato interno da API de inscrições Web Push

Status: implementado e testável localmente nas issues #152–#154; endpoints desabilitados por configuração até os gates humanos posteriores.

Base URL prevista: `https://<function-host>/api`. O host real, endpoints Web Push, chaves e capacidades nunca devem ser copiados para documentação, issues ou logs.

## Registrar — `POST /subscriptions`

Requer `Content-Type: application/json`. Corpo máximo: 8 KiB. Campos desconhecidos, casing alternativo, valores nulos e contratos fora da versão aprovada são rejeitados.

```json
{
  "endpoint": "https://fcm.googleapis.com/fcm/send/example-only",
  "keys": { "p256Dh": "<base64url-p256-public-key>", "auth": "<base64url-16-bytes>" },
  "locale": "pt-BR",
  "purposeId": "new-articles-pt-br",
  "consentVersion": "1.3.0",
  "privacyNoticeVersion": "1.3.0",
  "consentGranted": true,
  "consentMethod": "explicit-button",
  "internationalTransferConsentGranted": true
}
```

`201 Created` devolve `subscriptionId`, `cancellationCapability`, `recoveryCapability` e `expiresAtUtc`. As duas capacidades independentes de 256 bits são devolvidas em claro uma única vez; o servidor conserva somente hashes separados por domínio.

Repetir o mesmo endpoint não substitui chaves, consentimento, validade nem capacidades. A resposta é `202 Accepted`, sem identificador ou segredo. Essa semântica torna o efeito idempotente sem armazenar capacidades reversíveis ou permitir replay da resposta secreta. Uma resposta `201` perdida não autoriza reinscrição não autenticada; o tratamento posterior usa capacidade existente, atendimento manual proporcional ou expiração.

O contraste entre `201` e `202` revela que o endpoint apresentado já possui um registro. O endpoint é um segredo de entrega de alta entropia e nunca é aceito como capacidade de administração, mas essa diferença observável impede afirmar enumeração zero. O cliente não recebe ID, capacidade, validade nem qualquer dado do registro preexistente, e não pode renová-lo ou apropriá-lo.

## Revogar ou recuperar — `DELETE /subscriptions`

Corpo máximo: 512 bytes. O identificador fica no corpo para não entrar na URL de telemetria.

```json
{
  "subscriptionId": "sub_<opaque-value>",
  "capability": "<cancellation-or-recovery-capability>"
}
```

Sucesso, registro ausente, capacidade incorreta, registro já removido e identificador sintaticamente inválido retornam `202 Accepted`. A operação não confirma a existência do registro. Corpo malformado retorna `400`; abuso retorna `429` com `Retry-After`; dependência indisponível ou timeout retorna `503` sem detalhes internos.

## CORS, segurança e erros

- A origem principal configurada permanece `https://rodri-oliveira-dev.github.io`; a origem adicional aprovada é `https://rodrioliveira.com`. A allowlist CORS nativa efetiva contém ambas e é gerada pelas variables `SITE_PUBLIC_ORIGIN` e `SITE_ADDITIONAL_ORIGINS` do Environment `terraform-dev`, com `supportCredentials=false`. O backend valida a mesma lista, sem escrever cabeçalhos CORS. Requisições sem `Origin` continuam permitidas para clientes diretos, mas revogação exige capacidade e inscrição preserva consentimento e controles antiabuso. CORS não é autenticação nem autorização.
- A allowlist de destino aceita somente FCM, Mozilla, Apple e WNS conhecidos, em HTTPS/443, DNS, sem userinfo, fragmento ou redirect.
- Respostas incluem `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` e `Referrer-Policy: no-referrer`.
- Nenhuma resposta reflete endpoint, chave, capacidade, IP, exceção, ETag ou metadado Cosmos.
- O Diagnostic Setting exclui `AppServiceHTTPLogs`/`allLogs` e mantém somente `FunctionAppLogs`, além de `AllMetrics`; `AppServicePlatformLogs` não é oferecida pela Function Flex implantada. A retenção efetiva das tabelas gerenciadas ainda precisa ser comprovada no ambiente.
- Os kill switches `AzureWebJobs.RegisterSubscription.Disabled`, `AzureWebJobs.RevokeSubscription.Disabled` e `AzureWebJobs.ProcessWebPushCampaign.Disabled` permanecem `true`.

## Rate limiting e FinOps

Cada requisição já validada tenta criar o contador da janela ou, quando ele já existe, faz um patch atômico no container Cosmos antes da operação principal. Dezesseis shards determinísticos evitam um documento global quente; cada shard aceita quatro registros ou oito revogações por minuto. O limite é global aproximado, não uma promessa exata por pessoa ou IP. Falha do contador bloqueia a operação.

O controle não persiste IP e não cria serviço Azure. Ataques distribuídos ainda podem consumir RU em tentativas negadas e distribuir chaves entre shards. Escala máxima de duas instâncias, concorrência local, limites de corpo, timeout, validação anterior à persistência, point reads e kill switches formam as demais camadas. Custo real, quotas e retenção de 30 dias precisam ser comprovados na janela pré-abertura e observados novamente após o primeiro uso real.

## Consistência e corridas

Cosmos usa consistência de sessão. Criação condicional e replace/delete com ETag protegem o registro individual; não há transação distribuída com provedores Web Push. O sender filtra por estado/expiração e relê ID + geração imediatamente antes do transporte. Revogação que vencer antes da releitura impede o envio; depois do POST, a mensagem pode estar aceita ou em trânsito e não pode ser recolhida. `404`/`410` excluem somente a geração e ETag observadas. Deduplicação persistente de campanha continua pertencendo à #163 e não foi antecipada.

`404`/`410` primeiro substituem condicionalmente a geração por estado inelegível e TTL curto. A exclusão física vem depois; sua falha não reativa o registro. Uma alteração concorrente de ETag ou geração faz a invalidação falhar sem apagar a versão nova.

## Cancelamento no navegador e no backend — contrato para #159

A ordem padrão futura é **revogar no backend e somente depois chamar `PushSubscription.unsubscribe()`**. Enquanto a revogação remota não tiver resposta `202`, o cliente preserva ID e capacidade em armazenamento local, não cria nova inscrição e repete com backoff limitado. O frontend não está implementado neste trabalho.

| Cenário | Estado e retry exigidos em #159 |
| --- | --- |
| Backend `202`; `unsubscribe()` retorna `true` | Remover capacidade e estado local; cancelamento concluído. |
| Backend `202`; `unsubscribe()` falha/retorna `false` | Backend já impede novos envios. Preservar estado mínimo até repetir a limpeza local; não reinscrever. |
| Backend falha; `unsubscribe()` ainda não chamado | Preservar inscrição e capacidade; repetir backend. Esta é a consequência da ordenação padrão. |
| Backend falha; inscrição local já desapareceu ou foi cancelada | Preservar a capacidade separadamente e repetir a revogação remota. Até sucesso, o backend pode tentar entrega; `404/410` também a invalidam. |
| Ambas falham | Preservar capacidade e estado de pendência, apresentar erro acessível e repetir sem criar outra inscrição. |
| Dispositivo perdido | Usar a capacidade de recuperação, se conservada; caso contrário, canal manual proporcional e expiração absoluta. |
| Capacidade local perdida | Não usar endpoint como autenticação. Tentar recuperação independente; sem ambas as capacidades, não há revogação automática segura. |
| Solicitação repetida ou resposta `202` perdida | Repetir o mesmo DELETE: resultado continua `202`, inclusive após exclusão. Só limpar a capacidade quando o cliente observar a resposta. |
| Resposta `201` de registro perdida | Não repetir para tomar o registro. Cancelar localmente, usar capacidade que tenha sido preservada antes da perda quando disponível, ou seguir atendimento/expiração. |
| Backend indisponível | Não chamar `unsubscribe()` na sequência normal; conservar capacidade e repetir com backoff/jitter e limite. |

Não há atomicidade entre navegador, Cosmos DB e provedor. A consistência de sessão oferece leitura das próprias escritas dentro da sessão do SDK, mas não recolhe requisição Web Push já aceita nem coordena dispositivos ou serviços externos.

## Compatibilidade de destino autoral

O JSON de configuração continua com `enabled` e, quando disponível, `vapidPublicKey`. A resposta same-origin pode incluir o header `X-Web-Push-Authorial-Click: 1` quando a capacidade está autorizada no backend e o gateway a encaminha. Um registro humano pode incluir `authorialClickVersion: 1` após consultar o Service Worker ativo. A ausência do campo mantém a inscrição legada, com a mesma finalidade, expiração e revogação. Consulte o [runbook de Web Push autoral](../../specs/authorial-web-push.md) para as condições de uso e reversão.

## Preferências de artigos e edições do livro

`GET /web-push/config` conserva o JSON. `X-Web-Push-Book-Preferences: 1` anuncia a gestão por finalidade. `X-Web-Push-Book-Click: 1` só aparece com o suporte de gestão e a configuração de livros habilitada. O navegador confirma a capacidade no Service Worker ativo da origem canônica.

O `POST /subscriptions` aceita um objeto opcional `bookConsent` após a escolha afirmativa. Seus campos são `purposeId: "new-book-editions-pt-br"`, `consentVersion: "1.0.0"`, `privacyNoticeVersion: "1.4.0"`, `internationalTransferConsentGranted: true` e `clickVersion: 1`. Para cadastrar somente o livro, os campos de finalidade e versões no nível superior usam os mesmos valores do objeto. No cadastro de artigos, a interface compatível registra a finalidade de artigos, consentimento `1.3.0` e aviso `1.4.0`. Os clientes antigos mantêm seus pares históricos. Turnstile, autorização do gateway e resposta de criação permanecem obrigatórios.

`PATCH /subscriptions` usa JSON de até 512 bytes com `subscriptionId`, `capability` de cancelamento local e uma `action`. As ações são `read`, `enableBook`, `disableBook`, `enableArticles` e `disableArticles`. `enableBook` exige `bookConsent` e a flag habilitada. `enableArticles` exige `articleConsentVersion: "1.3.0"`. A mesma Function, chave, identidade Entra e limites de revogação protegem a atualização. A capacidade local, emitida após Turnstile no cadastro, autentica a gestão do endpoint existente. O PATCH não registra endpoint novo, não aceita a credencial de recuperação e não carrega Turnstile novamente. Autorização válida retorna `200` com os booleanos `articles` e `book`. Credencial incorreta, registro ausente e expiração retornam `202` sem corpo. O `DELETE` continua sendo o cancelamento global idempotente.

Ausência de `bookConsent` no armazenamento equivale a opt-out. A escolha de artigos continua migrável e o cancelamento de artigos move o documento para um tipo ignorado pela consulta do sender anterior. O estado ativo permite que o cancelamento global antigo revogue o mesmo registro. Alterações não estendem a validade nem substituem chaves. A [SDD #561](../../specs/issue-561-web-push-book-editions.md) delimita a janela de entrega, a fronteira da revogação e as regras de compatibilidade.
