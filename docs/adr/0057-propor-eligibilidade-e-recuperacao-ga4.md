# ADR 0057 · Propor elegibilidade por capacidade e recuperação segura do GA4

## Status

Accepted

Em 22/12/2026, o mantenedor aprovou expressamente no contexto do PR #504 a elegibilidade por capacidades comprovadas, sem filtros de navegador, versão, sistema operacional, arquitetura ou Client Hints. O PWA instalado permanece fora da coleta até homologação específica. A aprovação arquitetural preserva a revisão do PR, os gates de publicação e a autorização operacional protegida para ativar a coleta.

A [ADR 0058](0058-propor-ga4-em-pwa-instalado.md) registra a proposta de ampliação sob autorização adicional na borda.

## Context

A [ADR 0053](0053-propor-ga4-com-consentimento-basico.md) adotou consentimento básico e limitou o piloto ao Chrome 159 em Windows x64. Identidade do navegador e arquitetura não verificam a capacidade de interceptar os transportes da tag. A mesma sonda de contenção pode aprovar uma aba fora do piloto ou recusar um motor que encaminha `keepalive` diretamente à rede.

O Worker retornava o mesmo erro de rede para negativa da borda, perda de comunicação com o documento e falhas do coletor. Um único aviso desativava o destino até nova navegação. O [runbook](../privacy/analytics/runbook.md#diagnóstico-de-indisponibilidade-e-homologação-da-revisão) traz a reprodução e os limites da evidência.

## Decision

Remover User-Agent e Client Hints do caminho do Analytics. Exigir a interceptação observável da sonda `keepalive` pelo controlador atual e o novo contrato local de diagnóstico, preservando a política do PWA instalado. A borda continua sendo consultada antes de cada envio. O documento confirma o consentimento vigente, inclusive ao ser restaurado do BFCache ou receber um Worker novo.

Suspender a tag em falhas transitórias e permitir novas sondas limitadas sem contato com o Google. Associar cada transporte ao ciclo do documento capturado pelo Worker antes de qualquer espera. A pausa invalida esse ciclo. A retomada emite outro ciclo após nova autorização e libera somente eventos futuros. O Worker cancela consultas e transportes pendentes ao receber a invalidação. Requisições já recebidas pelo Google seguem seus processos de retenção e exclusão. Negativa confirmada e revogação bloqueiam a retomada automática. Manter CORS, exclusão de credenciais, bloqueio de redirecionamentos, destinos restritos e `Response.error()` para entregas que o Worker não puder confirmar.

As alternativas de ampliar a lista de navegadores e aumentar os timeouts preservariam a causa do bloqueio persistente. Aceitar resposta opaca ou simular HTTP 204 impediria verificar a resposta real. Os limites originais continuam no [contrato](../specs/ga4-consent.md).

## Consequences

O consentimento passa a aparecer em abas de navegadores modernos. A coleta depende da contenção comprovada e pode permanecer indisponível em motores que não a oferecem. A revisão não introduz armazenamento de eventos, novo destino, ambiente adicional ou mudança de CSP ou Cloudflare.

Os códigos sanitizados distinguem os estágios da falha. Rejeições de rede indistinguíveis de CORS, extensões ou proteção antirrastreamento continuam genéricas. O site preserva um único `page_view` por documento. A entrega real e o comportamento interno da tag estão sujeitos à homologação autorizada.


## Implementação da reautorização após retirada

A retirada desabilita o destino, invalida o ciclo do documento e remove os cookies. Preservar o bloqueio terminal nesse documento evita depender do descarte dos estados privados da tag carregada. Após nova autorização explícita e persistida, o módulo pode recarregar o mesmo endereço canônico, sem intervenção manual. O documento novo valida novamente a contenção keepalive e a autorização da borda antes de configurar outra tag. Outros documentos aposentados mantêm o bloqueio mesmo quando compartilham a preferência.

A reinicialização em memória evitaria a navegação, mas exigiria prova de que a tag consegue isolar filas, callbacks, cookies e configuração de ciclos anteriores. A API pública adotada não oferece esse descarte verificável. A recarga tem custo de navegação e fecha o painel de preferências. A restrição para PWA instalado permanece em vigor; a [SDD](../specs/ga4-consent.md#reautorização-após-a-retirada) define as evidências pendentes para a aprovação da ampliação.

## Implementação da elegibilidade por âncoras públicas

O HTML da própria página declara os destinos de navegação revisados. A captura de entrada reutiliza os links públicos, os títulos usados na navegação do currículo e os sumários gerados. Destinos sem link local usam um atributo explícito no elemento. Um manifesto global duplicaria o inventário e exigiria sincronização com o shell. A mera presença de um identificador também incluiria alvos internos de controles e rótulos. A [especificação](../specs/ga4-consent.md#contrato-de-âncoras-públicas) descreve as fontes de autorização, a compatibilidade entre revisões e o contrato para diretivas nativas de texto. Os eventos usam a canônica e a coleta permanece condicionada ao opt-in e à contenção verificada.
