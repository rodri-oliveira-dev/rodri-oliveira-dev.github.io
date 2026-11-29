# Checklist de abertura pública do Web Push

Esta é a validação operacional proporcional para a expectativa inferior a 100 inscritos. A decisão humana de 29/11/2026 aprovou uma abertura em duas janelas e dispensou o piloto individual como etapa independente. O fechamento de #155, #156 e #167 registra decisões e riscos aceitos, mas não substitui evidência operacional nem constitui declaração de conformidade jurídica.

## Janela 1 — pré-abertura

Somente depois de concluir todos os itens bloqueantes desta janela pode ser informada a confirmação exata `PRE-LAUNCH-VALIDATIONS-CONFIRMED`. Ela não afirma que testes físicos dependentes da ativação já ocorreram.

1. Confirmar na `main`, para o SHA candidato, os gates Site validation, SEO validation, Accessibility, Lighthouse CI, GitHub Actions security, ADR Guard, Terraform validation e Release and Deploy CI.
2. Confirmar proteção da `main`, aprovação humana única no `release-dev`, Environments de identidade segregados, OIDC segregado, Managed Identity/RBAC mínimo, allowlist Terraform, ausência de exclusões/substituições não autorizadas e as quatro variáveis Entra já configuradas em `terraform-dev`.
3. Confirmar Easy Auth implantado e o endpoint administrativo rejeitando acesso não autenticado. Validar audience, issuer, caller object ID e app role sem registrar tokens ou identificadores desnecessários.
4. Confirmar o par VAPID válido e acessível pelo runtime por evidência segura, sem revelar chave privada, State ou conteúdo do Key Vault.
5. Confirmar aviso e consentimento `1.1.0`, finalidade exclusiva `new-articles-pt-br`, ação afirmativa, validade de 365 dias, cancelamento, recuperação, direitos e canal de contato.
6. Executar as consultas somente leitura de [`operational-retention-validation.md`](operational-retention-validation.md). Confirmar retenção, categorias efetivas e logs sanitizados; registrar somente propriedades, contagens e custo agregado.
7. Confirmar antiabuso, deduplicação, limites, poison queue sem payload sensível, expiração/revogação inelegíveis e a baseline editorial. Na primeira reconciliação, a ausência de baseline deve apenas registrar todos os artigos já publicados; nenhum artigo histórico pode criar campanha.
8. Confirmar budget, alertas, cap de ingestão e consumo atual compatíveis com o porte do portfólio. Budget não é teto rígido.
9. Confirmar kill switches, rollback do backend, pacote da execução `46298358048` ainda disponível, procedimento de desativação e recuperação fail-closed. Usar `backend_rollback_run_id=46298358048` somente enquanto a execução continuar válida, bem-sucedida, ancestral do SHA candidato e com artifact íntegro disponível.
10. Revisar as obrigações jurídicas aplicáveis e as lacunas registradas de papéis, fornecedores, subprocessadores, países, contratos e transferências. Prosseguir é decisão de risco do controlador, não parecer jurídico nem prova de conformidade.

### Release autorizada

Na UI do workflow **Release and Deploy**, selecionar `main` e informar:

- `terraform_confirmation`: `APPLY`;
- `diagnostics_confirmation`: `APPLY-DIAGNOSTICS`;
- `enable_public_web_push`: `true`;
- `enable_manual_web_push_test`: `true`;
- `manual_web_push_test_confirmation`: `ENABLE-MANUAL-WEB-PUSH-TEST`;
- `public_web_push_confirmation`: `ENABLE-PUBLIC-WEB-PUSH`;
- `prelaunch_validation_confirmation`: `PRE-LAUNCH-VALIDATIONS-CONFIRMED`;
- `web_push_mode`: `enqueue`;
- `web_push_confirmation`: `ENQUEUE`;
- `allow_destructive_terraform_changes`: `false`;
- `allow_first_backend_deploy`: `false`;
- `backend_rollback_run_id`: `46298358048`, se ainda válido.

Os dois recursos podem ser habilitados na mesma release, mas permanecem independentes: a Action administrativa ainda exige destinatário próprio no Secret, três switches, confirmação por execução, OIDC/app role e aprovação no `release-dev`. Conferir o SHA, o resumo sanitizado e as entradas da release antes da aprovação única. O plano é gerado depois dessa aprovação e aplicado pelo mesmo job, sob os controles automáticos fail-closed da ADR 0012. Não usar bootstrap na abertura pública.

## Janela 2 — imediatamente após a abertura

O controlador deve executar e registrar, sem expor dados de inscrição:

1. instalação e abertura do PWA no iPhone disponível;
2. leitura do aviso, consentimento voluntário, permissão nativa e inscrição real;
3. cancelamento, recuperação e recadastro, confirmando mudança de geração/identificador quando aplicável;
4. cópia somente do identificador opaco da inscrição ativa e configuração do Secret `WEB_PUSH_TEST_SUBSCRIPTION_ID` no Environment protegido;
5. primeira execução da Action **Web Push - Manual Test** exclusivamente para o dispositivo do controlador e confirmação visual do recebimento;
6. comportamento offline e concorrência multiaba, quando aplicáveis ao navegador/dispositivo;
7. compatibilidade nos demais dispositivos efetivamente disponíveis, sem declarar iOS, Android, desktop, acessibilidade real ou comportamento do provedor como testado sem evidência;
8. observação de logs sanitizados, filas, RU, Function, ingestão e custos gerados pelo uso real.

Não há cadastro especial, usuário administrativo no site ou inscrição de terceiro. A baseline inicial impede notificações históricas; a ausência de inscritos antes da abertura não é erro e campanhas antigas não podem ser sintetizadas.

## Critérios objetivos de desativação

Desabilitar novas inscrições e envios se ocorrer qualquer um destes eventos:

- exposição ou registro de endpoint, chave, capacidade, token ou outro dado sensível;
- bypass de consentimento, Easy Auth, audience/issuer/app role, allowlist de origem ou aprovação do Environment;
- no teste manual, envio a destinatário diferente da inscrição do controlador designada pelo Secret protegido;
- no fluxo editorial, criação de campanha para artigo histórico, EN/ES, inexistente ou já deduplicado;
- cancelamento, expiração, recuperação ou `recoveryEpoch` que não torne a inscrição imediatamente inelegível;
- repetição não controlada, concorrência que gere envio indevido ou resultado incerto repetido automaticamente;
- logs/retention fora do contrato, poison queue com payload sensível, alerta/cap/budget inoperante ou custo incompatível com a expectativa;
- falha relevante e reproduzível de inscrição, cancelamento, recuperação, recebimento ou rollback sem mitigação segura.

Para risco restrito ao diagnóstico, definir `WEB_PUSH_MANUAL_TEST_ENABLED=false`. Para risco de envio, definir também `WEB_PUSH_SENDER_ENABLED=false`; para suspender todo processamento real, definir `WEB_PUSH_REAL_PROCESSING_ENABLED=false` e desabilitar o processamento na Function pelo procedimento autorizado. Para qualquer critério acima, definir também `AzureWebJobs.register-subscription.Disabled=true` pelo procedimento autorizado, bloqueando novas inscrições. Uma notificação já aceita pelo provedor não pode ser recolhida. Mudanças de configuração, IAM ou nova release exigem suas autorizações próprias.

## Bloqueios

Não prosseguir na janela 1 com qualquer item bloqueante inconclusivo. Na janela 2, diante de um critério de desativação, interromper o escopo afetado, preservar evidência sanitizada e usar kill switch/rollback autorizado. Não reinterpretar `PRE-LAUNCH-VALIDATIONS-CONFIRMED` como evidência dos testes posteriores.
