# Preparar cliques Web Push durante a transição de origem

## Status

Proposed

## Context

A issue #202 prevê a coexistência do domínio legado e de rodrioliveira.com. O backend passou a validar URLs de clique dos dois hosts na Etapa 03, mas o produtor de campanhas ainda emite o legado. O Service Worker anterior aceita apenas URLs da própria origem; uma inscrição legada que receba payload com o host novo pode descartar a notificação. Inscrições e instalações pertencem à origem, e o backend não registra a origem da inscrição.

A ADR 0029 Accepted governa integridade do shell, caches e atualização assistida. A ADR 0024 continua Proposed e governa CORS do backend, que não concede autorização de clique. A publicação do worker no legado, o envio real e o cutover exigem aprovações distintas.

## Decision

Propor que o worker atualizado aceite como entrada apenas HTTPS nos hosts exatos legado e novo, sem porta explícita, credenciais, query, fragmento ou caminho fora da raiz e dos estudos de caso permitidos. Depois de validar a URL original, o worker usa o caminho aprovado na sua própria origem para exibir e abrir a notificação. O clique revalida o destino. Não há navegação arbitrária para outra origem.

O produtor de campanhas continua emitindo URLs legadas enquanto houver instalações antigas que possam não atualizar. A política nova do worker não prova que todas as instalações receberam o código. A troca do produtor para URLs novas depende de decisão posterior, testes em dispositivos e redirecionamentos funcionais. As chaves VAPID, campanhas persistidas, inscrições e contratos do backend permanecem intactos.

Alternativas consideradas:

- Abrir diretamente a origem recebida: cria dependência de navegação entre origens em Clients.openWindow e pode falhar em navegadores ou instalações PWA.
- Segmentar envios pelo domínio da inscrição: SubscriptionDocument não guarda esse domínio; inferi-lo de outros identificadores seria inseguro e invasivo.
- Reescrever campanhas persistidas ou excluir inscrições antigas: alteraria consentimento e histórico sem necessidade nem autorização.
- Transferir instalação, armazenamento ou permissão automaticamente: os domínios são sites distintos e essas capacidades continuam vinculadas à origem.

## Consequences

O worker atualizado pode exibir os quatro pares de origem do worker e host do payload em testes controlados, mantendo o clique na origem do worker. Instalações legadas desatualizadas continuam aceitando apenas destinos legados, de modo que o produtor legado é um controle necessário durante a coexistência. Duas inscrições voluntárias da mesma pessoa podem gerar dois avisos para uma campanha; a deduplicação existente é por inscrição e geração, não por pessoa. Não será criada correlação cross-origin nem exclusão automática.

O plano de publicação preparatória do worker legado, a matriz manual iOS/Android/desktop, os critérios de retirada e o rollback estão no runbook PWA da issue #202. Esta ADR permanece Proposed até aceite arquitetural explícito; merge ou ADR Guard não a aceitam automaticamente. A ADR 0024 conserva seu status Proposed.

## Revisão da consolidação operacional — 04/12/2026

Com o novo domínio operacional, o produtor passa a derivar a URL de novas campanhas da origem primária validada do backend. Enquanto a configuração efetiva mantiver o legado como primário, envios reais continuam com destino legado; a inversão para o canônico exige homologação e release aprovada. IDs, deduplicação e campanhas persistidas não mudam. O teste manual usa o canônico como padrão e preserva o legado apenas como destino explícito de compatibilidade. O proprietário aceitou privadamente o risco de perda de compatibilidade para inscrições sob seu controle. Como o documento persistido não contém origem, o runbook exige verificação privada da ausência de terceiros antes da retirada antecipada. O status permanece Proposed.

## Disposição operacional — 06/12/2026

A release 47592340195 registrou falha na preparação pós-release do Web Push; o PR #319 integrou a correção para a origem canônica e documentou a reconciliação idempotente sem redeploy. O mantenedor autorizou expressamente o encerramento do item de homologação Web Push e recuperação pós-release como pendência da #311. Não se declara nova execução bem-sucedida de reconciliação ou envio real sem evidência, nem transferência de inscrições legadas. Permanecem os controles de idempotência, consentimento, origem, rollback e autorização operacional. Esta disposição não altera o status Proposed desta ADR.
