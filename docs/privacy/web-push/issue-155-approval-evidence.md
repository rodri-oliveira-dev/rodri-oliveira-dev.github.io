# Evidências para aprovação humana da issue #155

Data da consolidação: 29/11/2026. Base revisada: `main` em `a5984a93`, após o PR #234.

Este parecer prepara a decisão humana sobre a [issue #155](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/155). Ele não é parecer jurídico, não declara conformidade, não fecha issues e não autoriza Terraform Apply, alteração de State/IAM/RBAC, deploy, switches, inscrição ou envio.

## Resultado técnico

| Critério | Resultado | Evidência versionada |
| --- | --- | --- |
| Controlador, canal e direitos | Preparado | O aviso `1.1.0` identifica Rodrigo de Oliveira, mantém o canal público existente, enumera direitos e orienta a não enviar credenciais. |
| Finalidade e ação afirmativa | Preparado | Finalidade exclusiva `new-articles-pt-br`, controle desmarcado, gesto anterior à permissão nativa e ausência de renovação automática. |
| Dados e capacidades | Preparado | Endpoint/chaves, consentimento, expiração, estado e metadados mínimos são descritos; capacidades não entram em URL, e-mail ou logs. |
| Retenção, expiração e exclusão | Preparado com gate operacional | Inelegibilidade é imediata; exclusão física, backup 4 h/8 h, logs declarados em 30 dias e retenções de terceiros são distinguidos. A efetividade por tabela/categoria permanece em #156. |
| Cancelamento e recuperação | Preparado | Cancelamento local/remoto, credencial de recuperação, atendimento proporcional e limite após perda das credenciais permanecem acessíveis. |
| Manual Test | Reconciliado | Operação separada, somente para dispositivo do controlador, com Secret de Environment, autorização por execução, OIDC, app role, três kill switches e ausência de fallback editorial. |
| Versão | Reconciliado | Frontend, backend, fixture, contrato e testes usam `1.1.0`; `1.0.0` permanece histórico e nunca foi usado em inscrição real. |
| Idiomas | Deliberadamente PT-BR | EN/ES continuam sem Web Push conforme ADR 0007; não há consentimento ou aviso equivalente a sincronizar nessas páginas. |
| Estado operacional | Preservado | Web Push público e Manual Test continuam desabilitados; nenhuma operação Azure ou release faz parte desta entrega. |

## Fornecedores e transferências — evidência pública e limite probatório

| Fornecedor/fluxo | Evidência oficial verificável | O que não se pode concluir |
| --- | --- | --- |
| Microsoft Azure | [Brazil South é pareada de forma assimétrica com South Central US](https://learn.microsoft.com/azure/reliability/regions-paired); o [DPA vigente](https://www.microsoft.com/licensing/docs/view/Microsoft-Products-and-Services-Data-Protection-Addendum-DPA) está publicado. | O pareamento não prova replicação de cada serviço. A publicação do DPA não prova sua incorporação ao contrato real nem um mecanismo válido sob a LGPD. |
| GitHub Pages/Actions | A [Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement), a [lista de subprocessadores](https://docs.github.com/en/site-policy/privacy-policies/github-subprocessors) e o [DPA](https://github.com/customer-terms/github-data-protection-agreement) são públicos. | O DPA e a lista declaram escopo contratual específico; não foi comprovado que se aplicam à conta e ao uso deste portfólio. Países, retenção e papel por fluxo ainda precisam de validação. |
| Google/FCM | A [documentação de privacidade do Firebase](https://firebase.google.com/support/privacy) descreve FCM como serviço global, Firebase Installation IDs e exclusão de sistemas ativos/backups em até 180 dias após chamada aplicável. | Não foi comprovado que todos esses identificadores/prazos se aplicam ao endpoint Web Push concreto nem qual contrato e mecanismo brasileiro regem o fluxo. |
| Mozilla Push | A [FAQ oficial](https://support.mozilla.org/kb/push-notifications-firefox) descreve mensagem cifrada, UAID/identificadores aleatórios e retenção de IP por 90 dias. | Países, subprocessadores, papel e mecanismo de transferência não foram comprovados. |
| Apple Web Push/APNs | A [política geral](https://www.apple.com/legal/privacy/en-ww/) e termos públicos da Apple existem. | Termos efetivamente aplicáveis ao Web Push deste site, retenção, países e mecanismo não foram identificados com segurança. |
| Microsoft WNS | A [visão geral oficial](https://learn.microsoft.com/windows/apps/develop/notifications/push-notifications/wns-overview) descreve canal, armazenamento temporário e recomenda não incluir dados sensíveis. | Não foi comprovado que o DPA Azure cobre WNS, nem países, retenção completa, papel ou mecanismo aplicável. |
| Microsoft Outlook | O endereço já é público e funciona como canal proposto. | Termos da conta, retenção dos atendimentos, acesso e mecanismo de transferência ainda precisam de decisão e validação. |

## Decisão humana registrada em 29/11/2026

O controlador aprovou o aviso e o consentimento `1.1.0`, confirmou que o Manual Test permanece restrito ao próprio dispositivo e autorizou a abertura pública condicionada. Mudança material futura exige `1.2.0` ou versão posterior. A decisão aceita prosseguir com as lacunas jurídicas claramente registradas, sem convertê-las em evidência contratual ou declaração de conformidade.

O merge pode encerrar #155, #156 e #167 como gates de decisão. A operação continua bloqueada pela [checklist de abertura pública](public-launch-checklist.md), pela confirmação pré-abertura vigente `PRE-LAUNCH-VALIDATIONS-CONFIRMED`, pelos Environments protegidos e pelas demais confirmações fail-closed. A confirmação anterior `VALIDATIONS-CONFIRMED` foi substituída porque não distinguia evidências físicas posteriores. Apply, IAM, deploy, switches e envio não são efeitos do fechamento.

## Evidências operacionais exigidas na release

- usar a versão exata `1.1.0` nas consultas e provas de criação/revogação;
- comprovar retenção interativa e total por workspace, tabela e categoria, inclusive exceções gerenciadas;
- validar no ambiente que logs, poison queue e summaries não contêm endpoint, chaves, capacidades ou ID protegido;
- demonstrar cancelamento, expiração, recuperação, deduplicação, antiabuso, custo, alertas e restore/reconciliação fail-closed;
- executar a matriz física e multiaba transferida da #166;
- confirmar novamente OIDC, app role, RBAC mínimo, Environment e três kill switches sem habilitar operação pública como efeito da validação.

## Evidências de decisão e risco

- anexar a decisão humana sobre `1.1.0` e a revisão jurídica, com escopo e ressalvas;
- anexar os resultados operacionais da #156 sem dados pessoais ou secrets;
- confirmar termos efetivamente aplicáveis a cada fornecedor, países/subprocessadores e mecanismo do art. 33 escolhido;
- revisar o plano da primeira release completa e registrar GO/NO-GO explícito;
- manter qualquer Apply, deploy, mudança de switch e envio fora do efeito automático do fechamento das issues.

## Estado recomendado

**#155, #156 e #167: aptas a encerramento no merge, com GO operacional condicionado.** A orquestração não permite ativação somente pelo fechamento: exige issues concluídas, checklist atestada, confirmações exatas, switches e aprovações protegidas. O registro original antecede a release técnica `46298358048`; a decisão posterior separa a evidência restante entre janela 1 e janela 2 e exige `PRE-LAUNCH-VALIDATIONS-CONFIRMED` somente para a primeira.
