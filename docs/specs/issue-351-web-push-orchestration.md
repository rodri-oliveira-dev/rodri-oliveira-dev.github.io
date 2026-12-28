# #351 — Build único e reconciliação proporcional de Web Push

Etapa 07 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345). Base da feature `7fa0dc4646c8f5cf8f0f9f7c48e64f42cdcc9a52`, [SDD #346](issue-346-editorial-deployment-optimization.md) e [ADR 0038 Proposed](../adr/0038-propor-publicacao-editorial-incremental.md). Preservar [ADR 0025 Accepted](../adr/0025-harmonizar-releases-e-autorizacao-operacional.md), consentimento 1.2.0 e autorização vigente. Esta entrega não concede GO nem realiza envio.

## Contrato

- `dry-run`: apenas validação de evidência Pages/release, sem build, OIDC, Azure ou escrita de estado operacional. RSS EN/ES continua dry-run no roteamento existente; não confundir ausência de artigo PT-BR novo com ausência de trabalho pendente. Falha de gate enqueue não se converte silenciosamente em dry-run.
- `enqueue`: publicação efetiva e SHA exato, aprovação centralizada, GO versionado, três kill switches explícitos e valores iguais aos do caller. Preservar Environment web-push-notifications-dev e identidades separadas: coordenador Cosmos (prepare/complete) e sender de IDs da fila (enqueue), sem adicionar RBAC, subscription, Azure CLI no build ou alterar concorrência.
- Build único após evidence/real_processing_gate em job sem OIDC, sem Environment Azure, com contents read. O orquestrador é compilado da revisão imutável do workflow. Os jobs que leem catálogos e verificam evidência mantêm o checkout publicado por SHA. Usar restore locked e publish Release framework-dependent sem apphost ou restore adicional. O artefato contém a DLL e suas dependências.
- Manifesto v1 com SHA-256 e tamanho de cada arquivo regular, SDK 10, revisão publicada, revisão do workflow, repo, run, attempt, OS e arquitetura. Exigir DLLs de orquestração e referência Functions, deps e runtimeconfig não vazios. Rejeitar symlinks, extras, arquivos ausentes ou alterados, contexto divergente e digest do manifesto diferente do output do produtor. Artifact da mesma execução/attempt, retenção um dia; sem cache global. Setup dos consumidores somente se runtimes .NET/ASP.NET 10 não estiverem presentes. Executar a DLL verificada, sem restore/build. Upload/download pode adicionar custo; medir no CI.
- Antes de cada Azure login verificar binário, gates de autorização, flags e evidência da publicação (inclusive tag exata quando fornecida); comparar evidência regenerada byte a byte com a original. Preparação só inicia depois do build, evitando consumir lease durante compilação. Repetir verificações por job, não transportar tokens. Manter a ordem e segregação de jobs.
- `prepare` permanece obrigatório em enqueue, inclusive revisão repetida ou sem novo artigo: processar baseline/idempotência e candidatos pendentes com os limites atuais. Só emitir `NoWork=true` se zero elegíveis, zero candidatos e consulta Cosmos comprovar ausência de qualquer campanha não terminal (inclusive claim ativo, retry futuro e estado legado). Consulta de existência usa TOP 1 e percorre páginas até encontrar resultado ou esgotar iterator; falha não equivale a vazio. Interfaces não implementadas retornam conservadoramente que existe trabalho.
- Validar `prepare-summary.json` e igualdade com manifesto de claims, limites e contadores. Apenas prova explícita true sem contradição omite enqueue e complete; manifesto vazio sem prova, claim ativo, retry diferido ou publicação antiga com versão anterior do orquestrador mantém caminho original. Persistir summary/manifest e motivo no run; não usar contagem de artigos no Git como substituto da baseline Cosmos. Nenhuma modificação das condições de criação, consentimento, delivery ou identidade de campanha. Não considerar jobs omitidos uma entrega de notificação.
- Em caso de artefato expirado ou tentativa divergente, fail closed, usar execução completa autorizada de recuperação já existente. Não reaproveitar artifact de outro run/attempt em rerun parcial. Claims e outcomes seguem estado durável, lease, ETag, retries/backoff e idempotência existentes; recuperação não altera tags/release nem redeploy. Não prometer exactly-once no transporte.
- Mudanças são protegidas pelo classificador Site Only (backend, workflow e web-push tooling). Não ativar antes de Full aprovada; não alterar os perfis/roteamento nesta etapa.

## Matriz de execução

A [#378](issue-378-web-push-recovery.md) exige prova de ausência de pendências ao concluir um lote de recuperação vinculada. A [#561](issue-561-web-push-book-editions.md) estende a fonte imutável do build aos demais modos de enqueue para cobrir pendências de livro mesmo após rollback de Pages. A revisão publicada continua sendo a fonte dos catálogos.

| Caso | Build | Prepare | Enqueue/complete |
|---|---:|---:|---:|
| dry-run | 0 | 0 | 0 |
| enqueue com campanha | 1 | 1 | 1 cada, mesma DLL |
| enqueue sem artigo novo, com pendências | 1 | 1 | caminho anterior |
| enqueue com zero trabalho comprovado | 1 | 1 | 0 |
| sem autorização, flags divergentes, prova inválida | bloqueado antes do efeito correspondente | | |

Anterior: três dotnet run implícitos em jobs distintos. Novo: um restore/publish no cenário enqueue (dois builds redundantes a menos por estrutura, não benchmark). Baseline #346: run 48109460022 prepare/enqueue/complete 56/61/48 s, run 48151422886 59/73/62 s (duração por job, não custo faturado). Comparar ao menos três execuções offline/CI equivalentes com tempo de build, transferência, verificação e runtime; medir zero trabalho/pendências sem cloud real. Não afirmar economia líquida antes da medição.

## Validação

```bash
python3 -m unittest discover -s .github/scripts -p 'test_web_push_build.py'
python3 -m unittest discover -s .github/scripts -p 'test_web_push_release.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_workflow_authorization.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_authorization.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_policy.py'
python3 -m unittest discover -s .github/scripts -p 'test_web_push_privacy_contract.py'
dotnet restore backend/notifications-functions/Notifications.Functions.slnx --locked-mode
dotnet test backend/notifications-functions/tests/Notifications.Functions.Tests/Notifications.Functions.Tests.csproj --configuration Release --no-restore
dotnet restore backend/notifications-functions/src/Notifications.Orchestration/Notifications.Orchestration.csproj --locked-mode -p:UseAppHost=false
dotnet publish backend/notifications-functions/src/Notifications.Orchestration/Notifications.Orchestration.csproj --configuration Release --no-restore --no-self-contained -p:UseAppHost=false --output /tmp/web-push-build/payload
git diff --check
actionlint
zizmor .github/workflows
```

Fixtures de manifesto e mocks API são offline; testes C# usam InMemoryCampaignDocumentStore, sem Azure/Queue real. Verificar compilação e payload real .NET 10, execução isolada com doubles, comportamento de ausência de pendências/claim/backoff e falha de consulta, contrato de CI, artifacts e tempo no CI não produtivo #355/#356. Não executar comandos prepare/enqueue/complete com credenciais reais em homologação. Rollback somente por revert revisado ou recuperação existente autorizada.
