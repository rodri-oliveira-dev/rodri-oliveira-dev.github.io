# ADR 0058 · Propor GA4 em PWA instalado com autorização independente

## Status

Proposed

## Context

As [ADRs 0053](0053-propor-ga4-com-consentimento-basico.md) e [0057](0057-propor-eligibilidade-e-recuperacao-ga4.md) estabeleceram o Consent Mode básico e a contenção por Service Worker. O [PR #511](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/511) corrigiu entradas por âncoras públicas e aquisição tardia do controlador. O modo instalado seguiu fora da coleta e a condição de elegibilidade também ocultava os botões de consentimento. O comportamento de `keepalive`, a suspensão do aplicativo e o compartilhamento de armazenamento variam entre ambientes.

## Decision

Oferecer as preferências no navegador, no PWA e nos fallbacks offline com armazenamento local disponível. A escolha e sua validade permanecem na chave existente. Janelas que compartilham o armazenamento observam a mesma decisão. O modo de exibição indica `visit_context` e seleciona a autorização aplicável. Nenhuma decisão consulta User-Agent ou Client Hints.

Exigir a mesma sonda `keepalive` interceptada pelo controlador ativo. No contexto instalado a sonda negocia o protocolo 4. O Worker vincula o contexto ao ciclo efêmero e, antes da carga da tag e de cada transporte, exige a permissão geral e a permissão adicional para PWA no mesmo endpoint da Cloudflare. Ausência, valor inesperado e Worker antigo bloqueiam a coleta. Abas convencionais mantêm o protocolo 3 e a autorização geral. As duas modalidades exigem consentimento vigente em cada transporte.

Suspender o ciclo do PWA ao ocultar ou sair do documento. Retomar após nova sonda em primeiro plano. Manter os limites de URL e destino, CSP, Trusted Types, cancelamento, validade fixa, revogação e emissão única de `page_view` por documento. Documentos abertos offline podem alterar a escolha e permanecem fora da medição durante essa abertura.

Uma flag no JavaScript exigiria nova publicação para desligar PWAs, inclusive para lidar com shells em cache. Usar apenas o controle geral tornaria inseparáveis a implantação do código e a autorização da coleta instalada quando a borda já permite a coleta em abas. Consultar os mesmos controles de borda com uma autorização adicional permite reverter a ampliação sem interromper abas convencionais.

## Consequences

A permissão adicional fica ausente ou em negativa até decisão explícita do mantenedor, homologação física e autorização operacional. O deploy do site requer **Full** pela mudança na lógica de `sw.js`. O código da borda tem publicação própria protegida no Worker existente. Nenhum ambiente permanente ou destino adicional é necessário. A autorização geral continua capaz de interromper toda a coleta.

Dispositivos que encaminhem a sonda diretamente à rede ou percam o controle efetivo ficam sem coleta e mantêm acesso às preferências. Instalações com armazenamento separado conservam preferências próprias. Os testes por motor e os cenários simulados não comprovam instalação física ou entrega da tag em cada plataforma. O [runbook](../privacy/analytics/runbook.md#homologação-e-ativação-do-pwa-instalado) define evidências, ativação e rollback.
