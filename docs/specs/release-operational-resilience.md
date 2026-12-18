# SDD — Resiliência operacional de releases

## Fluxos e autorização

| Fluxo | Evidência e autorização antes dos efeitos | Retomada |
| --- | --- | --- |
| Full | SHA protegido, gates do candidato, aprovação `release-dev`, aprovação dos planos exatos de workload e diagnósticos. Full estabelece a baseline. Gates de migração de chaves são obrigatórios quando ativados | Reconciliar efeitos de infraestrutura e backend antes de decidir sobre novo despacho. Após publicação completa, recuperar somente a etapa independente que falhou |
| Site Only | Baseline Full e diff acumulado elegível, gates do candidato, nova aprovação. Build de PDFs, Pages, smoke, tag e release | Exigir prova positiva antes de repetir pré-publicação. Usar recuperação isolada para falha exclusiva de pós-processamento |
| Editorial Only | SHA exato, baseline e diff editorial, nove gates, cache exato dos PDFs e nova aprovação. O reconciliador solicita o workflow e o destino autoriza | Recuperações isoladas têm precedência. O fluxo geral para casos elegíveis exige prova de que IndexNow ainda pode ser enviado, inclusive no histórico posterior |
| IndexNow | Publicação efetiva, histórico compatível, confirmação do escopo full e nova aprovação sobre o digest do plano | A revisão protegida do workflow pode ser posterior ao SHA publicado. Sitemap, feed e ownership são do SHA publicado. Editorial também inclui remoções do sitemap anterior |
| Web Push | Dry-run somente leitura. Enqueue exige aprovação, prova recalculada para recuperação vinculada, gates de privacidade e switches, build imutável e identidades segregadas | Reconciliar claims e pendências duráveis. Registrar enqueue drenado ou no-work comprovado, sem inferir entrega ao dispositivo |

O lock de produção permanece compartilhado. GitHub pode substituir um despacho pendente. O operador confirma qual run detém a fila antes de despachar e acompanha o ID efetivamente aceito. Um parecer registrado por run e um job de outra tentativa não servem como autorização para a recuperação.

## Critérios da prova

- Partir da primeira tentativa, com inventário fechado por perfil. Os jobs Pages e GitHub Release precisam pertencer à publicação comprovada. Relacionar Pages ao ID do job original e a release à tag, SHA e intervalo da etapa que a criou. A Full também exige deploy e smoke do backend. Os três gates de migração da Full ficam todos concluídos ou todos ignorados quando presentes. Preservar o contrato dos inventários históricos.
- Ler cada tentativa posterior, até dez, e validar identidade e ordem temporal. Os registros de jobs herdados podem ter IDs novos. Conservar os IDs originais quando os horários e steps dos jobs concluídos coincidirem. Jobs dispensados devem continuar ignorados. Aceitar somente a falha isolada e seu agregador. A execução de uma etapa fora do escopo, inventário truncado ou tentativa faltante exige investigação. A prova IndexNow também exige que cada tentativa tenha ignorado o step de envio ou registrado explicitamente que a submissão não foi aceita.
- Autorizar o novo run na primeira tentativa e exigir o job exato de aprovação do workflow, o parecer humano e o deployment de aprovação correlacionado. O plano autorizado vincula repositório, origem, tentativa, SHA publicado, revisão e tentativa da recuperação, prova de publicação e escopo. Ações de escrita dependem da mesma prova recalculada. As dependências do workflow identificam o job que apresentou o plano.
- Preservar recibos históricos da primeira tentativa. Novos recibos IndexNow identificam a tentativa mais recente da origem. Web Push usa prova v2 para origem com várias tentativas. Duplicidade ou estado inconclusivo bloqueiam reconhecimento ou reenvio. A baseline Full e o roteador leem o mesmo contrato.

## Matriz operacional e de teste

| Cenário | Resposta operacional | Verificação automatizada |
| --- | --- | --- |
| Checkout transitório, seguido de rerun parcial | Preservar a tentativa em que Pages foi publicado. Despachar recuperação nova se nenhum envio ocorreu | Fixture com IDs diferentes para jobs herdados, checkout falho e falha de autorização antes da submissão |
| HTTP 408, 429, 500, 502, 503 ou 504 em leitura | Backoff limitado. Ao esgotar o orçamento, interromper e repetir o diagnóstico depois | Mock HTTP para GitHub e ownership em todos os status |
| Limite de taxa durante submissão IndexNow | Repetir o mesmo payload após a espera permitida e revalidar publicação | Mock 429, orçamento esgotado e payload determinístico |
| 408, 5xx ou conexão perdida depois de iniciar POST | Verificar aceitação com o fornecedor. Bloquear reenvio enquanto a resposta estiver incerta | Mock de erro HTTP e de servidor que recebe antes de a conexão cair. Verificação de tentativas de recuperação anteriores |
| 403 ou conteúdo de ownership inválido | Corrigir configuração ou permissões. Para recuperação, exigir novo despacho e aprovação | Sem retry automático, sem POST durante falha de ownership |
| Parecer ausente, job de outra tentativa ou escopo trocado | Interromper. Obter nova aprovação no fluxo correto | Mocks de aprovação ausente, tentativas, SHA e nome do job incompatíveis |
| Pages publicado, IndexNow indisponível | Recuperar exclusivamente IndexNow se a não submissão estiver comprovada | Validação do job Pages originário, da tag e do plano, com assertions de ausência de permissões e passos de redeploy |
| Release criada, Web Push pendente | Recuperar Web Push. Se houver lease ativo, aguardar e consultar novamente sob nova autorização quando necessário | Fixtures de enqueue/no-work, recibo v2, claim concorrente, deduplicação e resultado incerto em testes .NET |
| Recuperações concorrentes | Aguardar o lock. Após adquirir, revalidar histórico e interromper se já houve envio ou se um recibo é inconclusivo | Contrato do lock comum, run mais novo já concluído antes do run atual e despacho pendente |
| SHA publicado diferente da main atual | Recuperar com código protegido atual se o SHA publicado for ancestral e ainda efetivo | Fixtures com SHAs diferentes e verificação de ancestralidade |
| Histórico contraditório, publicação superada, falha mista ou efeitos parciais | Interromper e investigar o componente efetivamente pendente. Limitar a recuperação geral Editorial aos casos com prova suficiente | Fixtures com job posterior modificado, prova incompleta, release divergente e passagem por roteador/baseline |

As simulações exercitam contratos e efeitos via mocks. A validação não altera Pages, Terraform, Azure, tags, releases nem envia notificações. Não há transação distribuída entre Actions e o fornecedor. Se cair a conexão entre aceitação e gravação da prova, pode ser necessário obter confirmação do fornecedor ou deixar a submissão sem confirmação. [Runbook 1.19.0](../release-workflows.md#recuperar-exclusivamente-o-indexnow-da-release-1190)
