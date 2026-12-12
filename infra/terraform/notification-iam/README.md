# IAM declarativo do pós-release Web Push

Este root isolado propõe duas identidades OIDC sem segredo para o Environment protegido `web-push-notifications-dev`, além da identidade separada da janela administrativa descrita abaixo:

- `campaign_coordinator`: função Cosmos customizada somente no container `notifications/subscriptions`, com metadata, query/change feed e create/read/replace de itens, sem delete, necessária para baseline, campanhas, claims e reconciliação;
- `queue_sender`: `Storage Queue Data Message Sender` somente em `web-push-campaigns`, cujo único `DataAction` é adicionar mensagem.

Ambas usam o subject imutável do repositório e do Environment. A release normal não referencia este State nem aplica este root. Nenhum workflow deste repositório executa `plan` autenticado, `apply` ou `import` para ele. Criação das aplicações, credenciais federadas, atribuições e variáveis do Environment exige revisão e autorização humana posteriores; as issues #155 e #156 abertas e os switches `WEB_PUSH_REAL_PROCESSING_ENABLED` e `WEB_PUSH_SENDER_ENABLED` mantêm o fluxo real bloqueado.

Os jobs `prepare` e `complete` autenticam o Campaign Coordinator no tenant e usam `DefaultAzureCredential` para obter tokens do data plane do Cosmos DB; `enqueue` faz o mesmo com o Queue Sender para Azure Queue Storage. Como essas identidades não possuem função ARM nem acesso à assinatura, `azure/login` deve omitir `subscription-id` e usar `allow-no-subscriptions: true`. O contexto criado pela Azure CLI continua disponível para `AzureCliCredential`, integrante da cadeia do `DefaultAzureCredential`; Cosmos e Queue autorizam a operação com seus RBACs de dados específicos. Workflows de Terraform, Diagnostics e deploy da Function mantêm `subscription-id` porque operam no management plane.

Referências: [Azure Login sem subscription](https://github.com/Azure/login#login-without-subscription), [DefaultAzureCredential](https://learn.microsoft.com/dotnet/api/azure.identity.defaultazurecredential), [Cosmos DB com Microsoft Entra ID](https://learn.microsoft.com/azure/cosmos-db/nosql/how-to-connect-role-based-access-control) e [QueueClient com DefaultAzureCredential](https://learn.microsoft.com/azure/storage/queues/storage-dotnet-how-to-use-queues).

O root reutiliza o Entra ID, Cosmos DB, Storage Account, fila e container já previstos. Aplicar as identidades e atribuições não adiciona serviço de runtime nem custo direto conhecido, mas propagação de RBAC, consumo de RU, transações de fila, execução de Functions e ingestão de logs continuam mensuráveis. Validar o plano efetivo e os custos na fase operacional; configuração declarativa não comprova permissões, retenção nem custo reais.

# Janela administrativa #399

Este root também modela uma identidade Entra federada distinta para `web-push-diagnostic-window.yml`. O subject usa o Environment existente `terraform-dev`; o job anterior requer autorização central no `release-dev`. A custom role contém apenas leitura da Function, leitura/listagem de configuração e escrita de configuração, atribuída exclusivamente à Function App. `config/list/action` permite ler valores sensíveis: o script consulta em memória, emite somente estado sanitizado e nunca grava a resposta. O client ID não secreto deve ser configurado como `AZURE_WEB_PUSH_WINDOW_CLIENT_ID` em `terraform-dev` apenas depois de Apply, revisão IAM e autorização operacional específicos. Esta documentação não autoriza o Apply nem a alteração de App Settings.
