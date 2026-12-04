# Preparar políticas de segurança por classe de recurso

## Status

Proposed

## Context

A migração da issue #202 mantém o GitHub Pages como origem e prevê Cloudflare Free como proxy do novo domínio. O Pages entrega CSP de algumas páginas por `<meta>`, enquanto cabeçalhos como `frame-ancestors` dependem de resposta HTTP. Currículos, páginas offline, Service Worker, WebMCP e a integração Azure têm necessidades diferentes. A triagem DAST da issue #269 ainda não comprova a causa de cada alerta histórico.

O relatório pré-cutover aprovou preparar CSP, CORS e cache por classe e registrou uma regra de cabeçalhos de resposta desabilitada. Sua ativação, assim como deploy e cutover, exige autorização operacional distinta. A origem direta do Pages não passa pela Cloudflare.

## Decision

Propor uma política versionada em `.github/security-edge-policy.json`, desabilitada, com host exato, cabeçalhos básicos e candidatos de CSP Report-Only por classe de HTML. Os candidatos preservam cada diretiva da meta existente e acrescentam `frame-ancestors 'none'` somente no header. Os currículos recebem candidato mais completo em Report-Only para validação funcional antes de qualquer enforcement. A regra de CORS para HTML é apenas uma candidata após mapear consumidores; respostas de recursos legíveis por máquina não são removidas por uma regra global. Cache conserva Standard e Respect Existing Headers. HSTS fica para depois da estabilização.

Testes de contrato impedem host ampliado, ativação prematura, diretivas CSP duplicadas ou adicionais fora das aprovadas por classe, rota sem classificação e HSTS antecipado. Comparam as diretivas da meta e os valores adicionais exatos do candidato. A fixture de navegador injeta os cabeçalhos candidatos localmente, sem alterar o site publicado. As ações efetivas da Cloudflare, a coleta pública de relatos CSP e o DAST estrito continuam sujeitos aos gates E07/E08.

Alternativas consideradas:

- Aplicar uma única CSP HTTP a todos os recursos: pode bloquear currículos, offline, WebMCP ou o worker e não respeita as políticas meta atuais.
- Remover `Access-Control-Allow-Origin` globalmente: pode quebrar consumidores de JSON, Markdown e outros recursos públicos.
- Tratar a política versionada como configuração automática da Cloudflare: introduziria operação e credenciais fora do escopo desta etapa.
- Ligar HSTS no mesmo pacote de headers: reduziria a capacidade de rollback antes da estabilização de TLS e redirects.

## Consequences

A política e os testes deixam a proposta revisável, sem afirmar que os controles já protegem a origem publicada. A Cloudflare Free possui limite de regras e não oferece regex para Transform Rules; a expressão final, ordem e quota da conta precisam ser validadas no painel antes da ativação. A origem GitHub Pages direta continuará com cabeçalhos próprios. Alertas dependentes da borda só poderão receber disposição definitiva depois de testes reais, DAST estrito e aprovação humana. Esta ADR permanece Proposed até aceite arquitetural explícito.

## Revisão operacional — 04/12/2026

Após o cutover do PR #309, o proprietário informou a ativação dos cabeçalhos básicos, de `Permissions-Policy: camera=(), microphone=(), geolocation=()` e de HSTS gradual `max-age=300`, sem `includeSubDomains` nem preload. Uma amostra pública confirma esses valores nas rotas verificadas, mas não substitui inspeção das regras no painel. A política versionada registra os valores e o gerador de expressões exatas das cinco classes. A regra `cors-html` e o enforcement CSP continuam sem ativação comprovada. O candidato `same-origin` para Referrer-Policy e qualquer promoção de HSTS exigem aprovação separada. Nenhuma mudança de status da ADR decorre desta revisão.
