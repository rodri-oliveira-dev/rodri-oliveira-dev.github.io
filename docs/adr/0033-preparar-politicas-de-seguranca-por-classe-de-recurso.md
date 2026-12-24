# Preparar políticas de segurança por classe de recurso

**Disposição vigente de 09/12/2026 (#311):** prevalece o [runbook consolidado](../security/cloudflare-final-runbook.md). Inventário informado pelo proprietário: 10/10 regras ativas, ordem registrada, filtro CORS anterior de 44 caminhos mais três bibliotecas revalidadas (47 esperados), HSTS 604800 confirmado por HEAD em 09/12 (evidência histórica). Para HSTS, a [reconciliação de 23/12/2026](../security/cloudflare-final-runbook.md#controles-e-histórico) confirma `max-age=2592000`; próxima avaliação para `31536000` não antes de 22/01/2027, às 17:56:32 em São Paulo, condicionada à estabilidade e aprovação específica. A lista final completa não foi relida independentemente; coleta GET/HEAD consolidada ainda pendente. O proprietário aceitou os riscos residuais CBC e SHA-1 na negociação TLS 1.2, preservando Cloudflare Free e TLS 1.2/1.3, e homologou PDF, Clipboard, redirect e bibliotecas offline. Aceites anteriores e disposição DAST permanecem válidos. As propostas e medições abaixo são históricas; a próxima promoção HSTS requer estabilidade e aprovação. Não há autorização de mudança de produção neste PR.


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

## Fallback 404 do GitHub Pages

O arquivo estático na raiz do artefato preserva a URL solicitada e o status de erro do Pages. A CSP em meta entra em vigor no próprio documento, inclusive em caminhos fora das classes exatas. A classe HTTP correspondente deve considerar o status e o tipo da resposta, pois o filtro de requisição para `/404.html` só cobre o acesso direto. Uma CSP global poderia interferir nas páginas válidas e na integração de notificações. A proposta usa uma regra de resposta que acrescenta a política em enforcement sem substituir headers existentes, condicionada a comprovação de compatibilidade, quota e autorização operacional. A expressão, os controles e os critérios de homologação estão no [runbook da página 404](../security/cloudflare-final-runbook.md#fallback-404-do-github-pages).

## Revisão operacional — 04/12/2026

Após o cutover do PR #309, o proprietário informou a ativação dos cabeçalhos básicos, de `Permissions-Policy: camera=(), microphone=(), geolocation=()` e de HSTS gradual `max-age=300`, sem `includeSubDomains` nem preload. Uma amostra pública confirma esses valores nas rotas verificadas, mas não substitui inspeção das regras no painel. A política versionada registra os valores e o gerador de expressões exatas das cinco classes. A regra `cors-html` e o enforcement CSP continuam sem ativação comprovada. O candidato `same-origin` para Referrer-Policy e qualquer promoção de HSTS exigem aprovação separada. Nenhuma mudança de status da ADR decorre desta revisão.

## Revisão pós-cutover — 04/12/2026

A política HSTS versionada agora restringe a expressão a `(http.host eq "rodrioliveira.com" and ssl)`. Coleta HTTP de 97 respostas HTTPS e sete redirects confirma `max-age=300` no HTTPS amostrado e ausência de HSTS no HTTP; ela não comprova nome, estado ou ordem da regra no painel. As 30 rotas HTML da política responderam sem ACAO, enquanto as 27 variantes `/index.html` ainda o emitiram. O estado efetivo observado por HTTP diverge do campo `enabled=false` do **candidato declarativo** `cors-html`; a causa administrativa segue pendente de inspeção, sem inferir que a regra foi ativada. O gerador imprime ambas as expressões para revisão, sem aplicar alterações.

As cinco classes continuam candidatas em Report-Only e enforcement separado. A classe com Azure responde em produção com `connect-src 'self'` adicional em `/` e `/notificacoes/`, diferente do candidato versionado, mas os testes de navegador locais em Chromium, Firefox e WebKit não reproduziram fetch legítimo bloqueado. A CSP meta continua intacta. O ZAP passivo atual encontrou Medium 10055 em documentos sem `frame-ancestors` efetivo ou CSP completa, e 10098 em manifest/Service Worker públicos com ACAO `*`; isso não autoriza remoção global de CORS. Promoção de CSP, alteração seletiva de CORS e eventual exceção por recurso exigem aprovação humana e validação funcional real. Esta ADR permanece `Proposed`.

## Revisão de código após run 47647987659 — 06/12/2026

O run estrito reteve os sub-IDs `10055-4/-5/-6` nos três currículos. A meta parcial permitia que `script-src`, `style-src` e `connect-src` caíssem no padrão permissivo. As três metas agora reproduzem as diretivas completas do candidato `resume`, exceto `frame-ancestors`, que só pode ser emitido por cabeçalho HTTP. A alternativa de hashes para conteúdo estático foi dispensada: os currículos não possuem script executável ou estilo inline; o JSON-LD permanece como dado estruturado. O gerador de PDF abre o HTML local e usa o CSS vinculado, preservando a CSP. O teste de contrato exige igualdade da meta com o candidato de borda menos `frame-ancestors`. Esta é uma correção de código e não promove a proposta de Cloudflare nem altera o status da ADR.

O mesmo run apontou `10055-13` em cinco documentos e `10098` em publicações, manifest e Service Worker. Amostras GET canônicas não mostraram CSP enforcement nos currículos e mostraram ACAO `*` nos cinco recursos CORS. A política HTTP ainda depende de inspeção do painel, homologação e promoção manual; a origem GitHub Pages direta permanece fora da borda. Remover ACAO de manifest ou SW sem inventário de consumidores pode quebrar usos legítimos. A decisão de CORS por recurso continua em análise.

## Revisão de consolidação — 06/12/2026

O inventário de consumidores versionados não encontrou necessidade de ACAO nas três páginas de publicações, no manifest ou no Service Worker para os fluxos do próprio site. O GitHub Pages emite ACAO `*` nessas respostas; a Cloudflare o repassa. O candidato `cors-html` passa a corresponder apenas aos cinco caminhos do alerta 10098 e às três variantes `index.html` das páginas, em uma única regra `Remove` de `Access-Control-Allow-Origin`. JSON, Markdown, feeds, módulos, PDFs, vCards e CORS nativo da Azure Function ficam fora do filtro. A regra continua desabilitada como candidato versionado até inspeção e homologação manual, sem inferir ausência de consumidores externos não observados. A alternativa de remoção em todas as páginas HTML foi rejeitada por ampliar o risco de regressão sem necessidade para os achados atuais.

O active DAST local revalidou 10106 no transporte HTTP do harness `Docker --internal`, sem porta publicada ou egress, enquanto as funções públicas usam HTTPS. Um terminador TLS artificial mudaria a superfície analisada e exigiria outra imagem e confiança de certificado. A classificação e eventual exceção exata permanecem sob ADR 0028 e aprovação humana; a política estrita não foi alterada. A divergência `connect-src 'self'` no RO público da classe Azure permanece ajuste de painel, pois não foi reproduzido fetch legítimo que justifique ampliar a meta. O [runbook final](../security/cloudflare-final-runbook.md) registra ordem, valores literais, validação e rollback das cinco classes. Esta revisão não altera o status `Proposed` da ADR.

### Reconciliação proposta para o gateway — #365

A implementação Web Push da #363 exige política distinta em `/notificacoes/` para Turnstile, enquanto o inventário #311 ocupa 10/10 regras. O candidato versionado retira essa rota da CSP Azure institucional e propõe uma sexta classe. Para manter dez regras sem afrouxar CSP, combina `Permissions-Policy` com os outros headers da regra global que já possui a mesma expressão, após revisão administrativa de valores e ordem. O inventário de dez regras ativas continua histórico e separado do candidato; nenhuma consolidação ocorreu no painel. Se o operador não puder provar equivalência e espaço de quota, o cutover fica bloqueado. O status permanece `Proposed`.

## Reconciliação operacional — 14/12/2026

O mantenedor homologou a ampliação da classe institucional para a homepage PT-BR e os três prefixos autorais. A classe de notificações preserva sua CSP própria. A regra anteriormente dedicada à classe Azure passou a cobrir respostas HTML 404, com `frame-ancestors 'none'` em enforcement. O reaproveitamento preserva a quota de dez regras. A alternativa de uma regra adicional consumiria uma posição além da quota. A [revisão do runbook](../security/cloudflare-final-runbook.md#consolidação-homologada) registra a precedência observada nos 404, as evidências sanitizadas e as verificações administrativas pendentes. A política permanece declarativa e a ADR conserva o status `Proposed`.

## Reconciliação proposta — #515

A lista exata de remoção de ACAO deixou de acompanhar as classes CSP e omitiu o acervo autoral. A proposta reutiliza as classes versionadas para derivar o filtro CORS, condiciona a remoção a respostas HTML 200 e mantém quatro exceções exatas para preservar o comportamento observado no PWA e no catálogo aposentado. A condição de MIME impede que o prefixo editorial alcance feeds, scripts e outros recursos legíveis por máquina na regra CORS. Mantém a aplicação CSP que esses prefixos já tinham, inclusive nos feeds e nos erros HTML, e usa o fallback genérico para o catálogo PT-BR aposentado.

Os aliases `index.html` das classes existentes recebem a mesma CSP de enforcement quando a resposta é HTML 200. Os currículos usam o valor mais forte observado nas rotas canônicas, com `upgrade-insecure-requests`. A meta permanece como fallback no HTML. Uma regra baseada apenas na extensão capturaria variantes sem conhecer a classe e a política que cada documento exige. O filtro derivado cabe na quota existente e a revisão das expressões no painel e a aplicação dependem de aprovação separada. O estado desta ADR permanece `Proposed`. [Especificação #515](../specs/issue-515-integrated-security-hardening.md)
