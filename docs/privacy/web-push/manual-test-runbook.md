# Runbook — teste manual de Web Push

Este procedimento diagnostica um único dispositivo designado sem publicar artigo, executar Terraform, fazer deploy, criar tag ou release. Ele não comprova exibição visual: `ProviderAccepted` significa apenas aceitação pelo provedor Web Push.

O procedimento somente pode usar dispositivo e inscrição pertencentes ao próprio controlador. O consentimento editorial de um visitante não autoriza diagnóstico; é proibido copiar, consultar ou designar o ID de terceiro. A confirmação `SEND-TEST-PUSH` e a aprovação do Environment registram uma autorização administrativa separada para aquela execução.

## Preparação única

1. Confirmar a release pública autorizada e a janela pré-abertura. Easy Auth e app role já foram implantados e validados pela release técnica `46298358048`; a próxima release pode habilitar simultaneamente o endpoint e as inscrições. Este runbook não autoriza Apply, IAM ou deploy.
2. No Environment `release-dev`, exigir o reviewer operacional e manter branch permitida `main`. O Environment `web-push-notifications-dev` continua isolando o Secret, os switches e a identidade OIDC, sem repetir o gate humano.
3. Configurar as variáveis não secretas `AZURE_WEB_PUSH_MANUAL_TEST_CLIENT_ID`, `WEB_PUSH_MANUAL_TEST_API_URL`, `WEB_PUSH_MANUAL_TEST_RESOURCE` e `WEB_PUSH_MANUAL_TEST_AUDIENCE` com os outputs aprovados. `RESOURCE` é o Application ID URI usado para solicitar o token; `AUDIENCE` é o client ID que Easy Auth e o backend validam no token v2. Preservar `AZURE_TENANT_ID`; o login deste fluxo não seleciona subscription nem exige acesso ARM.
4. Manter `WEB_PUSH_MANUAL_TEST_ENABLED=false` até a abertura autorizada e até existir uma inscrição ativa do próprio controlador. Os switches `WEB_PUSH_REAL_PROCESSING_ENABLED` e `WEB_PUSH_SENDER_ENABLED` continuam obrigatórios.
5. Não duplicar o destinatário em App Settings, Terraform State ou Cosmos. O único local administrativo é o Secret `WEB_PUSH_TEST_SUBSCRIPTION_ID` do Environment.

## Cadastrar um iPhone

1. No Safari, abra `https://rodri-oliveira-dev.github.io/`, use **Compartilhar → Adicionar à Tela de Início** e abra o portfólio pelo novo ícone.
2. Em um dispositivo do próprio controlador, na seção **Notificações em português**, leia o aviso, marque o consentimento editorial e toque em **Ativar notificações**. Aceite a permissão do iOS. Android e desktop compatíveis seguem o mesmo controle; instalação não é sempre obrigatória fora do iOS. A futura execução de diagnóstico exige autorização administrativa adicional no workflow.
3. Quando o estado for **Notificações ativadas**, toque em **Copiar identificador da inscrição**. Se a Clipboard API falhar, selecione o campo exibido e copie manualmente.
4. Confirme que o valor começa com `sub_`. Ele não é senha e não deve ser acompanhado por endpoint, chaves ou credenciais.
5. Em **Settings → Environments → web-push-notifications-dev**, crie/atualize o Secret `WEB_PUSH_TEST_SUBSCRIPTION_ID`. Não coloque o valor em Variable, issue, log ou comentário.

## Executar

1. Depois de um deploy autorizado e dos gates operacionais, habilite explicitamente os três switches protegidos. O switch independente permite desabilitar apenas testes manuais.
2. Em **Actions → Web Push - Manual Test → Run workflow**, selecione `main`.
3. Informe título (até 80 caracteres), mensagem (até 160), URL HTTPS do próprio portfólio e confirmação exata `SEND-TEST-PUSH`.
4. Aprove o job único no Environment `release-dev`. A Action valida a evidência desse deployment, autentica por OIDC, envia uma solicitação e consulta o status por no máximo 52 segundos de espera acumulada.
5. Leia o Job Summary. `Accepted`, `Enqueued` e `Processing` são estados intermediários; `ProviderAccepted` não prova exibição. Confirme visualmente no dispositivo e registre a evidência fora de logs que contenham dados pessoais.

## Troca, cancelamento e recuperação

- Para trocar o dispositivo, ative normalmente a nova inscrição, copie seu ID e substitua somente o Secret do Environment. Não há deploy ou Apply.
- Depois de cancelamento, expiração, recuperação ou nova inscrição, copie o novo ID. Campanhas antigas permanecem presas à geração anterior e falham fechadas.
- Nunca use consulta ao Cosmos como etapa operacional normal e nunca selecione todos os inscritos como fallback.

## Diagnóstico e emergência

- `401/403`: conferir Easy Auth, audience/issuer, object ID, app role, subject do Environment e aprovação OIDC.
- `400`: conferir limites, allowlist, confirmação e ID protegido. O backend não revela qual validação do destinatário falhou.
- `PermanentFailure`: a inscrição pode estar cancelada, expirada, recriada, em recovery epoch diferente ou rejeitada pelo provedor.
- `OutcomeUnknown`: não repetir automaticamente; verifique o dispositivo e inicie uma nova execução apenas como nova decisão operacional.
- Para interromper novas execuções pela Action, defina `WEB_PUSH_MANUAL_TEST_ENABLED=false` no Environment; se o risco envolver qualquer envio, desabilite também `WEB_PUSH_SENDER_ENABLED` no GitHub.
- Para interromper o processamento já aceito, uma mudança operacional autorizada deve definir `Notifications__ManualTestEnabled=false` na Function. Esse controle do backend é distinto dos switches do GitHub e exige o procedimento aprovado de configuração/deploy; este runbook não autoriza realizá-lo diretamente.
- Uma mensagem que já chegou ao provedor Web Push não pode ser retirada. Depois do corte, trate campanhas em `TransportStarted` como resultado incerto e verifique o dispositivo antes de qualquer nova execução. Revogar o app role/federação exige mudança IAM autorizada.

Campanhas administrativas recebem TTL de 24 horas; a exclusão física pelo Cosmos é assíncrona e cópias anteriores podem permanecer no backup periódico declarado por até oito horas. O payload expira em uma hora. O consumo marginal usa somente Functions, Cosmos, Queue, Key Vault e observabilidade existentes, sem polling contínuo.
