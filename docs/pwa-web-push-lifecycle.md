# Ciclo de vida Web Push no navegador

Status: implementação pública preparada nas issues #158, #159 e #247, sob configuração remota fail-closed e os gates da ADR 0022.

## Limite operacional

`assets/js/web-push-config.mjs` mantém `enabled: false` como base fail-closed e contém apenas o endpoint público, o consentimento aprovado `1.2.0` e a URL do aviso. O aviso usa a origem da página apenas quando ela é um dos dois hosts exatos revisados; outras origens recaem no aviso legado. Na página `/notificacoes/`, o bootstrap consulta o contrato público mínimo. Somente uma resposta válida com `enabled: true` e chave VAPID válida libera o ciclo; falha de comunicação, resposta inválida ou `enabled: false` não consulta `Notification`, `PushManager`, Service Worker ou IndexedDB, não solicita permissão e não mostra ativação. As homes PT-BR, EN e ES expõem apenas links para gerenciamento e não carregam os módulos Web Push.

O consentimento `1.2.0` é a versão pública aprovada e permanece sincronizado entre frontend, backend, fixtures, aviso e testes. A configuração remota e os kill switches continuam sendo fontes de autorização operacional; nenhuma decisão da interface os substitui. Instalação, permissão e inscrição não atravessam origens: uma nova inscrição exige escolha voluntária no novo endereço, enquanto cancelamento e recuperação da antiga continuam associados ao legado. A [matriz de homologação](pwa-origin-transition-runbook.md) separa simulação de testes reais autorizados.

## Responsabilidades

- `web-push-lifecycle.mjs`: estados, transições, concorrência local e ordenação de ativação, revogação, limpeza e recuperação.
- `web-push-platform.mjs`: detecção por capacidades/contexto, integração com as APIs do navegador, transporte HTTP e persistência mínima em IndexedDB.
- `web-push-view.mjs`: apresentação acessível, mensagens e ações explícitas.
- `web-push.mjs`: composição dos módulos, gate público e reavaliação em restauração por bfcache.

O registro local contém somente `subscriptionId`, expiração, estado de revogação e, até o `202` remoto, a capacidade de cancelamento. Endpoint, chaves da `PushSubscription` e capacidade de recuperação não são persistidos. A capacidade de recuperação é disponibilizada uma vez para exportação explícita em arquivo local e depois removida da memória da página.

Quando a inscrição está ativa, `/notificacoes/` também permite copiar somente o `subscriptionId` opaco para designação operacional descrita na ADR 0023. A Clipboard API é progressiva e possui fallback de seleção manual. O identificador não é credencial, não autoriza envio/cancelamento e a interface nunca mostra endpoint, chaves ou capacidades.

## Invariantes do ciclo

1. Inicialização e bfcache nunca solicitam permissão, criam inscrição ou renovam consentimento.
2. Ativação exige consentimento afirmativo e gesto no botão antes de `requestPermission()`.
3. Um `202` de registro não é repetido nem apropriado; o estado exige recuperação.
4. Cancelamento envia ID e capacidade somente no corpo de `DELETE /subscriptions`, sem credenciais, cache, redirect ou referrer.
5. `unsubscribe()` ocorre depois do `202` remoto. Até essa resposta, a capacidade é preservada e a falha usa backoff limitado.
6. Depois do `202`, a capacidade é removida; se a limpeza local falhar, permanece apenas estado mínimo para nova tentativa.
7. Expiração, perda de APIs, permissão negada ou desaparecimento da inscrição nunca causam reinscrição automática e não removem a opção de revogação remota quando há capacidade.
8. A recuperação manual permanece disponível mesmo sem registro ou inscrição local. ID e capacidade são removidos dos campos imediatamente após cada tentativa; se a revogação não for confirmada, a interface exige nova inserção em vez de reter a capacidade no DOM.

Não existe atomicidade entre navegador e backend. A interface diferencia pendência remota de limpeza local para não afirmar um cancelamento ainda não confirmado.

## Rastreabilidade

| Issue | Critério | Evidência isolada |
| --- | --- | --- |
| #158/#247 | UI PT-BR acessível e progressiva | Página semântica em `/notificacoes/`, estados anunciados por `output` com região viva atômica, foco visível, contraste forçado e leiaute responsivo; homes EN/ES possuem apenas acesso localizado e deixam explícito que o conteúdo notificado é em português. |
| #158 | Permissão somente após opt-in explícito | Checkbox desmarcado, botão condicionado ao aceite e teste `activation requires affirmative consent...`. |
| #158 | Capacidades, iOS e falhas recuperáveis | `detectWebPushCapabilities`, estado `install-required`, estados de indisponibilidade/recusa/erro e testes sintéticos. |
| #158 | Consentimento versionado, VAPID e API preparados | Configuração tipada pelo contrato `1.1.0`, conversão VAPID e cliente `POST`; chave obtida somente da configuração pública validada. |
| #159 | Opt-out seguro e idempotente | `202` remoto antes de `unsubscribe`, retries limitados e testes de resposta perdida/`503`. |
| #159 | Falhas parciais e preservação de capacidade | Estados `cancel-pending-remote` e `cancel-pending-local`; testes confirmam preservação até `202` e remoção posterior. |
| #159 | Expiração, perda de capacidade, concorrência e bfcache | Estados centralizados, mutex por página, rechecagem em `pageshow` e testes sem renovação/reinscrição. |
| #159 | Recuperação independente | Importação de ID + capacidade de recuperação no corpo, inclusive sem estado local; limpeza imediata dos campos, exportação local explícita e rota manual sem usar endpoint como autenticação. |
| #158/#159 | Sem segredos, endpoints ou telemetria | Ausência de logs, IndexedDB minimizado e testes do transporte/artefatos públicos; a chave VAPID privada nunca integra o cliente. |

## Validação física pendente para a UX da #247

As suítes automatizadas cobrem estados, teclado, árvore de acessibilidade, reflow e os viewports 320, 360, 390, 768, 1024 e 1440 px. Após publicação autorizada, ainda é necessário validar em dispositivos reais: instalação e ativação no Safari/iOS; ativação e cancelamento em Android e desktop compatíveis; permissão bloqueada; inscrição expirada; recuperação; operação offline; concorrência multiaba; temas normal e alto contraste; `prefers-reduced-motion`; VoiceOver/Safari e NVDA com navegador compatível. Registrar apenas combinações realmente executadas, sem endpoints, chaves, credenciais ou identificadores de inscritos.

Os testes não demonstram integração real com provedores ou dispositivos. Pela decisão humana de 29/11/2026, essa evidência pertence à janela imediatamente posterior à abertura pública e deve registrar somente os dispositivos efetivamente testados; #166 permanece encerrada como histórico, não como piloto obrigatório.

