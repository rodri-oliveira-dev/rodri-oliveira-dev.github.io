# Rastreabilidade do gate LGPD

**Decisão humana de 29/11/2026:** a [ADR 0022](../../adr/0022-consolidar-privacidade-web-push-antes-do-piloto.md) autoriza a abertura pública PT-BR em duas janelas. O piloto individual deixa de ser uma etapa independente; os controles comprováveis antes da ativação ficam na janela 1 e as evidências físicas dependentes de uso real, na janela 2 imediatamente posterior. Nenhum requisito legal é dispensado e nenhuma ativação é executada por este documento.

## Sequenciamento vigente

#151–#165, #155/#156/#167 e a release técnica `46298358048` permanecem evidências concluídas no escopo registrado. #166 está encerrada como `Not planned` e não deve ser reaberta somente para reproduzir um piloto. O roadmap #136 continua aberto até a conclusão da janela 2 e o registro das limitações de cobertura.

## Divergências da arquitetura atual

| Evidência na `main` em 26/11/2026 | Divergência | Destino |
| --- | --- | --- |
| `ConsentVersionPattern` aceita qualquer identificador válido; não há finalidade. | Exigir `1.0.0` exato, `purposeId`, aviso exibido e evidência associada à geração. | #152 |
| Documento possui consentimento e `ttl`, mas não `expiresAtUtc`, status, geração nem capacidades. | Implementar validade absoluta, estados e hashes de duas capacidades. | #152–#153 |
| `TimeToLiveSeconds = null`; `defaultTtl = -1`. | TTL está preparado, mas não remove nada. Deve ser limpeza derivada de `expiresAtUtc`, nunca renovação por `_ts`. | #153 |
| `ListByLocalePageAsync` filtra somente `locale`. | Revogada/expirada pode ser selecionada; filtrar e revalidar atomicamente antes do envio. | #153 e #163 |
| Upsert atual pode substituir consentimento/chaves com ETag e atualiza `UpdatedAtUtc`. | Operação não pode renovar validade nem permitir takeover; renovação deve ser comando explícito. | #152–#153 |
| Sender remove `404`/`410` por endpoint + ETag. | Preservar, acrescentando geração e conflito seguro com renovação. | #153/#163 |
| Deduplicação atual é `HashSet` apenas por página/execução. | Não impede retry/replay; persistir claim por artigo + geração antes de enviar. | #163 |
| Logs do sender usam campanha e contadores, sem endpoint/chaves. | Base boa; revisar exceções, HTTP pipeline, tracing, headers, IP e logs de plataforma. | #154/#165 |
| Log Analytics usa `retentionInDays=30` e `immediatePurgeDataOn30Days=true`. | O workspace controlável foi endurecido, mas tabelas específicas podem manter 90 dias; requisito estrito ainda não está comprovado operacionalmente. | Gate obrigatório em #156, requisito em #165 e condição final em #167 |
| Cosmos em Brazil South, backup LRS 4 h/8 h; demais recursos Azure regionais. | Não elimina plano de controle, suporte, subprocessadores ou provedores push internacionais. | #156/#167 e revisão jurídica |
| Apenas `GET /api/health`; kill switch `true`; fila sem produtor externo. | Mantém o gate seguro. Não remover até gates posteriores e autorização explícita. | #152–#167 |
| Não há budget no Resource Group, identidade de enqueue nem produtor. | Definir budget/alertas e OIDC/RBAC mínimo antes do piloto; nenhum endpoint público de enqueue. | #164–#166 |

## Ajustes de aceite por issue

### #152 — registro e consentimento

- aceitar exclusivamente a versão vigente `1.1.0` e a finalidade `new-articles-pt-br`;
- atribuir UTC no servidor, `expiresAtUtc` absoluto, `consentId` e geração;
- preservar evidência imutável e histórico de texto sem IP/fingerprint;
- gerar capacidade de dispositivo e recuperação independentes, armazenando somente hashes;
- impedir overwrite/takeover de inscrição ativa e não revelar existência;
- não ativar endpoint em produção nem remover kill switch.

### #153 — cancelamento e expiração

- aceitar uma das duas capacidades por canal que não seja URL e comparar em tempo constante;
- revogar atomicamente e tornar inelegível antes da exclusão física;
- implementar `expiresAtUtc` como fonte de verdade e TTL restante recalculado sem prorrogação;
- cobrir corrida envio/revogação/renovação/`404`/`410`, restauração de backup e reinscrição;
- não prometer cancelamento de mensagem entregue ou em trânsito.
- invalidar logicamente `404`/`410` antes do delete físico e deixar falha de delete inelegível;
- exigir `recoveryEpoch` externa ao backup, rotacioná-la após restore e solicitar novo opt-in em vez de reativar inscrição recuperada.

### #154–#156 — antiabuso, aviso e gate

- sanitizar logs de aplicação e plataforma, capacidades, headers, exceções, IP e URLs;
- demonstrar retenção de 30 dias por tabela ou registrar exceção jurídica antes da produção;
- publicar apenas a seção candidata claramente identificada e desativada em release autorizada; aprovar aviso aplicável ao piloto antes de coleta, e aviso definitivo antes da abertura pública; manter `sitemap.xml` conforme `AGENTS.md`;
- #156 deve validar contratos/transferências, canal, atendimento manual, incidentes e expiração, sem tratar aprovação da #151 como go-live.

### #157–#161 — navegador e UX

- #158 exibe o texto versionado e o aviso antes da permissão nativa; a reconciliação da #155 atualiza ambos para `1.1.0`, sem consentimento ou resubscribe automático;
- #159 guarda capacidade com menor exposição, oferece exportação segura da recuperação e trata perda/rota manual;
- testes cobrem revogação parcial, armazenamento limpo, dispositivo perdido e renovação após 365 dias;
- #160/#161 não registram screenshots, endpoints ou credenciais.

### #162–#167 — campanha, enqueue, observabilidade e produção

- #162 detecta identidades nos três catálogos publicados, faz seed sem backlog e mantém a distribuição separada e exclusiva para PT-BR;
- #163 persiste baseline, campanha e deduplicação por artigo + inscrição + geração; o claim precede `Sending`, e resultado incerto é terminal sem retry automático;
- #164 usa identidade OIDC segregada com permissão mínima para uma fila e mantém dry-run; nenhuma identidade humana ampla ou endpoint HTTP de enqueue;
- #165 limita retries/fan-out, sanitiza métricas, valida retenção e alerta custo/ingestão sem PII;
- #166 confirma budget e alertas, revisão jurídica, transferências, kill switch e piloto apenas com dispositivos autorizados;
- #167 exige evidência de todos os bloqueios, go/no-go humano e PR separado para eventual status de ADR.

## Rastreabilidade de requisitos

| Requisito aprovado | ADR/doc | Implementação | Gate |
| --- | --- | --- | --- |
| Finalidade PT-BR, sem perfil/cadastro | ADR 0006; consent `1.1.0` | #152, #155, #158, #162 | #156/#167 |
| Consentimento demonstrável e versionado | consent `1.1.0` | #152/#155/#158 | #156 |
| 365 dias e renovação explícita | retenção | #152/#153/#159 | #156 |
| Cancelamento + recuperação | retenção | #152/#153/#159 | #156/#161 |
| Logs 30 dias e sanitização | inventário | #154/#165 | #156/#167 |
| Transferências internacionais | inventário/matriz | revisão jurídica e #155 | #156/#167 |
| Direitos e incidentes | retenção/direitos | #153–#155 | #156/#167 |
| Deduplicação e enqueue mínimo | ADR 0005/0012 | #163/#164 | #167 |
| Budget/alertas | ADR 0009 e risco #150 | #165/#166 | #167 |

**Registro histórico de 01/12/2026:** este inventário conserva marcos do contrato 1.1.0 e do antigo comentário GO. Naquela data, o contrato ativo era 1.2.0; a autorização versionada está na ADR 0025 e em `operational-go.json`. A preparação 1.3.0 da #363, com Cloudflare e Turnstile, exige revisão adicional antes de ativação. Verificações posteriores estão na issue #258. As tabelas abaixo não devem ser lidas como gates atuais quando mencionam o roteiro anterior de comentários.

## Riscos da #150 que permanecem

Deduplicação at-least-once, autorização mínima de enqueue, budget/alertas, transferências internacionais, segredo VAPID temporariamente em memória e endpoints Azure com rede pública não foram resolvidos pelo aceite da #150. A decisão de rede privada tem impacto de custo/complexidade e exige avaliação arquitetural e FinOps separada; este gate não a adota implicitamente.

### Evidência implementada em #164–#165

- pós-release usa deployment Pages + GitHub Release do mesmo SHA e nunca `HEAD` isoladamente;
- reconciliação manual reutiliza esse registro e não reexecuta Terraform, backend ou Pages;
- dry-run permanece sem autenticação Azure; os dois workflows de release usam `enqueue` como padrão de interface, mas bloqueiam antes de mutações sem GO persistente, #155/#156/#167 concluídas e kill switches explícitos; a janela 1 exige comentário humano não editado com `PRE-LAUNCH-VALIDATIONS-CONFIRMED` e evidências vinculadas em `operational-go.json`;
- identidade coordenadora e sender da fila são separadas; o sender recebe somente permissão de adicionar mensagem na fila exata;
- campanhas usam claim/ETag, lease, três tentativas, backoff limitado e no máximo 25 itens por rodada;
- mensagens duplicadas permanecem possíveis entre enqueue e confirmação; a deduplicação persistente do sender limita efeitos, sem promessa de exactly-once;
- resumos e logs usam contagens e classes estáveis, sem identificadores de assinantes, endpoints ou capacidades.

A release `46298358048` comprovou Terraform, diagnostics, backend, Pages, tag, release, smoke tests e Easy Auth, com Web Push real ainda desabilitado. Continuam pendentes para a janela 1 as verificações atuais de VAPID/runtime, retenção/logs, FinOps, kill switches/rollback e obrigações aplicáveis; para a janela 2, inscrição, cancelamento, recuperação, recadastro, entrega visual, offline/multiaba quando aplicáveis, dispositivos disponíveis, logs e custos reais. Não inferir cobertura física a partir de testes automatizados.

## Evidência de implementação das issues #152–#154

| Critério | Implementação/teste | Estado e limite |
| --- | --- | --- |
| Consentimento `1.1.0`, finalidade PT-BR e evidência | `WebPushSubscriptionValidator`, `SubscriptionDocument` e testes de validação/repositório | Reconciliado e aprovado pelo controlador; uso real continua condicionado à checklist e à release protegida. |
| 365 dias, TTL derivado e inelegibilidade | `CosmosSubscriptionRepository`, query ativa e releitura antes do transporte | Implementado sem usar TTL como autorização. |
| Idempotência e takeover | create condicional, resposta duplicada sem segredos e testes de alteração concorrente | Implementado; renovação autenticada ficará para fluxo futuro e exige novo consentimento. |
| Capacidades e recuperação | duas capacidades CSPRNG de 256 bits, hashes por domínio e comparação constante | Implementado; frontend e atendimento manual permanecem nas issues posteriores. |
| Revogação, falha parcial e `404`/`410` | replace com ETag antes do delete e exclusão condicionada a geração | Implementado; mensagem já em trânsito não é recuperável. |
| SSRF e validação estrita | allowlist compartilhada pelo registro e sender; JSON/corpo limitados | Implementado para provedores documentados. Mudança de provedor exige revisão da allowlist. |
| Rate limiting distribuído | contadores Cosmos shardados, atômicos, temporários e fail-closed; testes concorrentes do algoritmo create + incremento condicional | Implementado sem serviço novo; limite é aproximado e tentativa negada ainda consome RU. |
| CORS, timeout e erros | origem exata, preflight, deadline, headers seguros e respostas genéricas | Implementado; CORS não é autenticação. |
| Sanitização e retenção | logs fixos sem exception/request; ID fora da URL; diagnóstico sem `allLogs`/HTTP; `immediatePurgeDataOn30Days=true`; comandos de leitura preparados | Aplicação/IaC implementadas. Retenção total/interativa e tabelas gerenciadas exigem prova Azure em #156/#165/#167. |
| Kill switch | três app settings `Disabled=true` e asserção Terraform | Preservado; nenhuma inscrição pública, deploy ou envio foi habilitado. |
| Detecção editorial e seed | leitor dos três catálogos, identidade origem+idioma+URL, baseline histórica e testes de reorder/edição/reaparecimento | Implementado; a evidência autenticada do deployment e o enqueue pertencem à #164. |
| Campanha e deduplicação | creates condicionais, ETags, cutoff de audiência e estado por inscrição/geração em partição de campanha | Implementado em store controlado; RU, throttling e reconciliação operacional permanecem na #165. |
| Teste manual | ID opaco em Secret protegido, OIDC/app role, três kill switches, campanha de 24 h e vínculo a uma geração | Restrito à inscrição do controlador e a autorização administrativa separada; não amplia o consentimento editorial nem permite fallback para visitantes. |
| Resultado incerto | transição durável `Claimed` → `Sending`; timeout/falha pós-transporte termina em `OutcomeUnknown` sem reenvio automático | Implementado como at-most-once sob incerteza; não garante entrega nem exactly-once do provedor. |

## Separação entre decisão, evidência e bloqueio

| Categoria | Estado verificável |
| --- | --- |
| Decisões humanas aprovadas | Finalidade PT-BR; contrato `1.1.0`; abertura pública condicionada; 365 dias sem renovação implícita; logs por 30 dias; capacidades; ausência de cadastro/publicidade/perfil; canal existente; riscos de fornecedores e transferências registrados sem declaração de conformidade. |
| Evidências técnicas disponíveis | Contratos e testes locais; hashes de capacidades; criação condicional; expiração absoluta; invalidação fail-closed; recovery epoch; kill switches; IaC de retenção/categorias; runbooks e comandos somente leitura. |
| Validações operacionais pendentes | Janela 1: VAPID/runtime, retenção/categorias/logs, FinOps, kill switches/rollback e obrigações aplicáveis. Janela 2: iPhone/PWA, inscrição, cancelamento, recuperação, recadastro, entrega visual, offline/multiaba quando aplicáveis, dispositivos disponíveis, logs e custos reais. |
| Riscos jurídicos registrados | Papéis, contratos, subprocessadores, países/mecanismos de transferência e prazos adicionais não foram comprovados. A autorização do controlador não equivale a parecer ou conformidade jurídica. |
> **Sequência vigente em 29/11/2026:** #166 permanece histórica e encerrada. A release protegida exige a janela 1; o encerramento definitivo do roadmap #136 exige a janela 2, limitações de cobertura, primeira entrega visual e ausência de critério de desativação não mitigado.
