# #378 — Reconhecer recuperação isolada de Web Push

## Estado atual

No [incidente de dezembro](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/378), Full concluiu Pages, smoke, tag, GitHub Release e IndexNow. O build isolado de Web Push falhou. O despacho de recuperação reconciliou campanhas, mas roteador e baseline continuaram rejeitando a publicação. A regularização exigiu outra Full. O precedente [#367](../release-workflows.md#recuperação-isolada-indexnow-367) prova recuperação isolada de IndexNow.

## Decisão proposta

O workflow manual `reconcile-web-push.yml` mantém a reconciliação operacional existente. Para comprovar uma recuperação de release, o operador informa modo `enqueue`, run original, SHA e tag publicados. O workflow prova a publicação efetiva e exibe o plano antes da aprovação `release-dev`. O processamento continua no workflow reutilizável, com build isolado e identidades já segregadas. A recuperação vinculada compila o orquestrador da revisão imutável do workflow para poder conferir pendências ao final, inclusive quando a revisão publicada é anterior a essa verificação. Catálogos e evidência pública continuam vinculados à revisão publicada.

O mesmo predicado de recuperação atende o roteador e o resolvedor Full. Exige release manual na main do repositório, inventário fechado por perfil, Pages/smoke/tag/release e gates do perfil bem-sucedidos, IndexNow concluído e uma única falha na cadeia Web Push seguida apenas de skips dependentes. A etapa de verificação do agregador precisa ter falhado. A Full admite o inventário histórico sem os três gates de migração de chaves ou o inventário atual com os três bem-sucedidos ou os três ignorados em conjunto. Para rerun parcial com prova completa, a origem conserva os IDs dos jobs executados na primeira tentativa e a prova v2 vincula também a tentativa mais recente. Uma nova aprovação em despacho independente continua obrigatória. O preflight e o gate anterior ao acesso à nuvem exigem a revisão do workflow na ponta da main. O comprovante final exige o mesmo marcador aprovado e a publicação ainda efetiva, inclusive se a main avançar depois do processamento. [Contrato entre tentativas](release-operational-resilience.md)

### Evidência v1

- O registro é o job final de uma recuperação manual protegida, na primeira tentativa, com o nome versionado, o run original, a tag e o SHA-256 de um documento canônico. O digest vincula repositório, workflow original, SHA publicado, run/tentativa originais, run/tentativa/revisão da recuperação, modo, deployment/status Pages e GitHub Release. O documento só contém metadados de correlação e é reconstruído pelos leitores.
- A conclusão exige inventário exato, aprovação e etapas bem-sucedidas de autorização central, switches, build verificado e reconciliação. Enqueue seguido de persistência exige envio sem falhas e consulta sem pendências duráveis no escopo autorizado. Quando o livro está pausado, a [SDD #561](issue-561-web-push-book-editions.md) admite concluir a reconciliação dos artigos, inclusive com zero enqueues se só houver campanhas pendentes do livro. O resumo registra essas campanhas como pendentes de retomada. A alternativa global exige validação explícita de no-work para ambas as finalidades e ambos os jobs de efeitos ignorados. Claim ativo, backoff, truncamento em lote ou falha em consulta no escopo deixam evidência insuficiente. Prova de enqueue não implica entrega ao dispositivo.
- O deployment precisa estar ligado ao job Pages original, a release ao commit da tag e ao intervalo do job que a publicou. A recuperação precisa ter começado depois da falha e terminado enquanto essa era a publicação efetiva. Uma publicação posterior ao comprovante ainda permite reutilizar a Full como baseline histórica. O roteador avalia sempre a última publicação efetiva. O avanço da main, por si só, não substitui a publicação.
- Retenção segue o histórico de jobs e steps do Actions e os registros duráveis de deployment/release. Os artefatos operacionais intermediários preservam retenção curta e não são consultados pelos validadores históricos. Prova ausente, inconsistência de digest, inventário truncado ou API inconclusiva bloqueiam. O registro não inclui IDs de inscrição ou campanha, payloads, tokens ou respostas Azure.

### Progressão entre tentativas (#483)

Na 1.20.0, o histórico válido passa da falha de evidência pública para a falha de autorização. A primeira tentativa ancora Pages e a GitHub Release. Cada tentativa posterior prova sua própria falha e o avanço cronológico pelos jobs dependentes. Jobs herdados preservam a execução e podem ter outros IDs na API. Jobs efetivamente reexecutados devem ter IDs inéditos e tempos da tentativa correspondente. Os campos e o digest dos comprovantes v1 e v2 continuam compatíveis. Uma nova autorização usa o despacho de recuperação em vez de reutilizar a tentativa da publicação. [Contrato entre tentativas](release-operational-resilience.md)

## Alternativas e riscos

Inferir conclusão pelo status geral do workflow perderia modo, publicação de origem e execução efetiva. Um marcador em tag, GitHub Release ou storage adicional acrescentaria escrita privilegiada ou dependência. Um artefato independente duplicaria a prova e transformaria expiração em perda programada da baseline. O job versionado aproveita a identidade da tentativa e usa as etapas protegidas e os registros do GitHub como evidência.

O lock de produção, a deduplicação por campanha, o ETag, o lease, a aprovação por tentativa e os kill switches permanecem. Um lote limitado pode exigir outra operação autorizada conforme o estado durável. Sem prova, o operador investiga e volta a solicitar recuperação vinculada quando a publicação ainda estiver efetiva. Falhas mistas seguem o runbook existente. Um revert revisado retira o reconhecimento sem alterar os registros de Actions/Pages, tag ou release.

## Matriz de aceite

| Estado | Resultado esperado |
| --- | --- |
| Full, Site Only ou Editorial Only com falha isolada e enqueue concluído ou no-work comprovado | Publicação completa e baseline Full histórica utilizável, quando aplicável |
| Dry-run, reconciliação sem vínculo, pendência, autorização ausente, rerun da própria recuperação, prova ambígua ou incompleta | Bloquear reconhecimento |
| Run, SHA, tag, deployment ou tempo divergente | Bloquear reconhecimento |
| IndexNow, backend, infraestrutura, build de site, Pages, smoke ou metadados com falha | Bloquear reconhecimento de Web Push e preservar recuperação IndexNow existente |
| Main avançada sem mudança na publicação efetiva | Aceitar recuperação comprovada e reavaliar o próximo diff |
| Sem delta editorial, delta elegível ou alteração protegida após recuperação | No-op, roteamento habitual sujeito a gates, ou Full manual, respectivamente |

Verificação com fixtures e mocks API, testes de contratos dos workflows, regressões da baseline e do roteador, lint e checks do PR. A homologação operacional exige autorização separada.
