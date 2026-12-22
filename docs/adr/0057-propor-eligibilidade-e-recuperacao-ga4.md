# ADR 0057 · Propor elegibilidade por capacidade e recuperação segura do GA4

## Status

Proposed

## Context

A [ADR 0053](0053-propor-ga4-com-consentimento-basico.md) adotou consentimento básico e limitou o piloto ao Chrome 159 em Windows x64. Identidade do navegador e arquitetura não verificam a capacidade de interceptar os transportes da tag. A mesma sonda de contenção pode aprovar uma aba fora do piloto ou recusar um motor que encaminha `keepalive` diretamente à rede.

O Worker retornava o mesmo erro de rede para negativa da borda, perda de comunicação com o documento e falhas do coletor. Um único aviso desativava o destino até nova navegação. O [runbook](../privacy/analytics/runbook.md#diagnóstico-de-indisponibilidade-e-homologação-da-revisão) traz a reprodução e os limites da evidência.

## Decision

Remover User-Agent e Client Hints do caminho do Analytics. Exigir a interceptação observável da sonda `keepalive` pelo controlador atual e o novo contrato local de diagnóstico, preservando a política do PWA instalado. A borda continua sendo consultada antes de cada envio. O documento confirma o consentimento vigente, inclusive ao ser restaurado do BFCache ou receber um Worker novo.

Suspender a tag em falhas transitórias e permitir novas sondas limitadas sem contato com o Google. Retomar somente eventos futuros após nova autorização. Negativa confirmada e revogação bloqueiam a retomada automática. Manter CORS, exclusão de credenciais, bloqueio de redirecionamentos, destinos restritos e `Response.error()` para entregas que o Worker não puder confirmar.

As alternativas de ampliar a lista de navegadores e aumentar os timeouts preservariam a causa do bloqueio persistente. Aceitar resposta opaca ou simular HTTP 204 impediria verificar a resposta real. Os limites originais continuam no [contrato](../specs/ga4-consent.md).

## Consequences

O consentimento passa a aparecer em abas de navegadores modernos. A coleta depende da contenção comprovada e pode permanecer indisponível em motores que não a oferecem. A revisão não introduz armazenamento de eventos, novo destino, ambiente adicional ou mudança de CSP ou Cloudflare.

Os códigos sanitizados distinguem os estágios da falha. Rejeições de rede indistinguíveis de CORS, extensões ou proteção antirrastreamento continuam genéricas. O site preserva um único `page_view` por documento. A entrega real e o comportamento interno da tag estão sujeitos à homologação autorizada.
