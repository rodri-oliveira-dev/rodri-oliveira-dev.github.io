# Checklist de abertura pública do Web Push

Esta é a validação operacional proporcional para até 100 inscritos. O fechamento de #155, #156 e #167 registra a decisão de produto e o aceite de riscos; não substitui estas verificações. Não informar `VALIDATIONS-CONFIRMED` se algum item bloqueante falhar.

## Antes da release

1. Confirmar na `main` os gates Site validation, SEO validation, Accessibility, Lighthouse CI, GitHub Actions security, ADR Guard, Terraform validation e Release and Deploy CI.
2. Executar as consultas somente leitura de [`operational-retention-validation.md`](operational-retention-validation.md). Registrar apenas propriedades, categorias, tabelas, divergências e custo agregado, sem linhas de log, IDs completos, endpoints ou chaves.
3. Confirmar OIDC, Managed Identity/RBAC mínimo, VAPID sem exposição, budget/alertas, cap de ingestão e Environments protegidos. Revisar o plano: as três criações de identidade esperadas pertencem à operação separada; o root `notification-iam` não é aplicado pela release.
4. Nos dispositivos disponíveis, validar opt-in afirmativo, cancelamento, expiração/novo consentimento, recuperação, offline e concorrência multiaba em iOS instalado, Android e desktop. Registrar limitações de plataforma; não usar dispositivo de visitante no Manual Test.
5. Confirmar logs sanitizados, poison queue sem payload sensível, revogação/expiração inelegíveis, deduplicação, limites, resposta a incidente e recuperação fail-closed. Um restore real não é exigido se criar recurso/custo; nesse caso, manter o procedimento testado e exigir novo opt-in após recuperação, sem reativar dados restaurados.
6. Revisar as lacunas registradas de fornecedores e transferências. Prosseguir é uma aceitação de risco do controlador, não declaração de conformidade jurídica.

## Release autorizada

Na UI do workflow **Release and Deploy**, selecionar `main` e informar:

- `terraform_confirmation`: `APPLY`;
- `diagnostics_confirmation`: `APPLY-DIAGNOSTICS`;
- `enable_public_web_push`: `true`;
- `public_web_push_confirmation`: `ENABLE-PUBLIC-WEB-PUSH`;
- `operational_validation_confirmation`: `VALIDATIONS-CONFIRMED`;
- `web_push_mode`: `enqueue`;
- `web_push_confirmation`: `ENQUEUE`;
- `allow_destructive_terraform_changes`: `false`.

Usar `allow_first_backend_deploy=true` apenas se não existir pacote anterior; caso contrário, informar um `backend_rollback_run_id` válido. Aprovar os Environments somente depois de conferir o plano e a identidade do SHA. Não usar bootstrap na abertura pública.

## Bloqueios

Não prosseguir com retenção/categoria incompatível, logs sensíveis, plano com exclusão/substituição inesperada, identidade ou VAPID inválidos, alerta/cap ausente, gate obrigatório sem sucesso, aviso diferente de `1.1.0`, falha de cancelamento ou ausência de rollback seguro. Corrigir e repetir a validação; não contornar o workflow.

## Decisão de sequenciamento pendente

Existe uma dependência circular que o workflow não deve resolver silenciosamente: inscrição real no iPhone exige `enable_public_web_push=true`, mas a etapa 4 desta checklist pede validar inscrição, cancelamento e recuperação em dispositivo físico antes dessa ativação. O teste manual também depende de uma inscrição já criada. Issues fechadas e testes com mocks não removem essa lacuna.

Antes da primeira abertura, o controlador precisa aprovar explicitamente uma destas políticas em mudança separada:

1. ativação pública em duas janelas, considerando `VALIDATIONS-CONFIRMED` somente para controles verificáveis antes da abertura, seguida imediatamente por cadastro/cancelamento/recadastro do dispositivo do controlador e possibilidade de desligamento por nova release se a validação falhar; ou
2. um modo declarativo de cadastro exclusivo do controlador, com autorização e UX próprias, que não abra inscrições públicas nem processamento editorial.

Até essa decisão, a release técnica pode implantar Easy Auth e manter `enable_public_web_push=false`, `enable_manual_web_push_test=false`, `web_push_mode=dry-run` e todos os switches reais desligados. Não informar `VALIDATIONS-CONFIRMED` como se os testes físicos já tivessem ocorrido.
