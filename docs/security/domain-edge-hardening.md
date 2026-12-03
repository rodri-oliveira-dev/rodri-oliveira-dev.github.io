# Política preparatória de segurança da borda — issue #202

Estado: proposta versionada, sem ativação. A configuração revisável está em [`.github/security-edge-policy.json`](../../.github/security-edge-policy.json), sob a [ADR 0033](../adr/0033-preparar-politicas-de-seguranca-por-classe-de-recurso.md) Proposed. Este documento não autoriza mudança no Cloudflare, no GitHub Pages, na Azure ou em produção. A triagem DAST da [issue #269](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/269) permanece independente.

## Estado observado e limites

Em uma amostra `HEAD` de 03/12/2026 no domínio legado, HTML, `sw.js`, manifest e sitemap retornaram 200, `Access-Control-Allow-Origin: *` e `Cache-Control: max-age=600`, com MIME compatível com o recurso. A amostra não mostrou CSP HTTP, `X-Frame-Options`, `X-Content-Type-Options` ou HSTS. Ela não prova a configuração da nova origem, todos os recursos, o estado atual da regra no painel ou o conteúdo servido depois de um deploy. O worker publicado ainda tinha revisão anterior à `main` dessa data.

O frontend tem CSP via meta em cinco classes: duas páginas institucionais com `connect-src` Azure, 21 institucionais sem conexão externa, três currículos, três páginas offline e uma página de redirecionamento. O Service Worker é JavaScript, não documento HTML. WebMCP usa módulos locais; os currículos alimentam PDF gerado no workflow. Os candidatos em JSON listam as rotas exatas e preservam as diretivas meta. Uma política HTTP enforcement adicional se acumulará com a meta; Report-Only só pode ser servido em header, e `frame-ancestors` também exige header. [MDN CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP), [MDN frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

## Cabeçalhos e CSP propostos

| Classe | Proposta preparatória | Gate de ativação |
| --- | --- | --- |
| HTML institucional com Azure | Preservar meta atual; candidato Report-Only com `connect-src` Azure exato e `frame-ancestors 'none'`. | Exercitar notificações, consentimento, navegação e browser; aprovar RO/enforcement separadamente. |
| HTML institucional sem Azure | Preservar `connect-src 'none'`, WebMCP, SW e scripts locais; candidato Report-Only com anti-frame. | Testar PT/EN/ES, serviços, estudos e privacidade. |
| Currículos | Preservar meta parcial; testar candidato Report-Only mais restritivo e PDF nos três idiomas. | Só propor enforcement depois de browser/PDF sem violação legítima. |
| Offline | Preservar `default-src 'none'`; testar scripts/CSS locais e fallback trilíngue. | Teste real de offline e worker atualizado. |
| Redirecionamento `/pt-br/` | Preservar CSP da página e testar navegação. | Validar redirect/navegação depois do domínio novo. |
| SW, JS, manifest, PDF, JSON, XML, Markdown, vCard, imagens | Não aplicar CSP de documento por extensão de forma genérica. Verificar MIME antes de `nosniff`. | GET/HEAD por recurso, instalação PWA, PDF, WebMCP e Agent Readiness. |

A regra básica candidata para `http.host eq "rodrioliveira.com"` usa `Set static` para `Referrer-Policy: strict-origin-when-cross-origin`, `X-Content-Type-Options: nosniff` e `X-Frame-Options: DENY`. A ordem proposta é: (1) headers básicos no host exato; (2–6) CSP Report-Only por classe, com expressão que combina o mesmo host e somente os caminhos exatos listados no JSON; (7) eventual `Remove` de `Access-Control-Allow-Origin` apenas nos HTML listados, após validar consumidores. As sete posições são propostas, não sete regras instaladas; quotas/ordem reais precisam de inspeção no painel. A regra administrativa preparada permanece desabilitada até verificação no painel e aprovação operacional. `frame-ancestors 'none'` em header enforcement deve acompanhar anti-frame apenas depois de confirmar ausência de embedding legítimo. `Permissions-Policy` exige inventário de recursos do navegador antes de um valor final. Não adicionar HSTS nesta etapa.

Report-Only local é observado por eventos/console do navegador. Uma prova sintética verifica que CSP meta e HTTP enforcement se acumulam em ambas as direções, enquanto Report-Only registra violação sem bloquear o script. Não existe coletor CSP aprovado nesta etapa; ausência de relatórios públicos não demonstra ausência de violações. Nenhum valor proposto amplia `script-src` com `unsafe-inline`, `unsafe-eval` ou wildcard.

Na fixture local, Firefox tenta buscar implicitamente `/favicon.ico` nas páginas offline. A meta existente com `default-src 'none'` já bloqueia esse pedido. O teste registra e tolera apenas essa combinação exata de classe, diretiva e URL; qualquer outra violação Report-Only observada até `load` mais 100 ms reprova. Eventos posteriores não são cobertos pela fixture e exigem homologação real. A política não foi afrouxada para eliminar o aviso.

## CORS, cache e origem direta

O HTML público pode ser candidato a remoção seletiva de `Access-Control-Allow-Origin` **após** mapear consumidores. A proposta não remove o header de toda a zona: JSON/Markdown de Agent Readiness, módulos, manifest, imagens, PDF e outros recursos precisam de teste de consumo antes de qualquer decisão. Origem Azure e preflight da Function continuam sob contrato próprio, sem credenciais no cliente. CORS não substitui autorização. Uma resposta que variar por `Origin` precisa ser avaliada também quanto a `Vary: Origin`. [MDN CORS](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CORS).

Cache continua em **Standard** e **Respect Existing Headers**. Separar cache HTTP do Pages, cache CDN e Cache Storage do Service Worker; verificar revalidação de HTML, SW, manifest, feed, sitemap, vCards, PDF e recursos não versionados. Não usar Cache Everything nem TTL arbitrário. Modificar `Cache-Control` por Response Header Transform Rule não muda a decisão de cache já tomada pela Cloudflare; uma mudança de elegibilidade exigiria Cache Rule própria e aprovação separada. [Cloudflare Response Header Transform Rules](https://developers.cloudflare.com/rules/transform/response-header-modification/).

Os controles da borda não cobrem acesso direto ao host `rodri-oliveira-dev.github.io`. Esse limite deve aparecer na disposição dos alertas e na análise de rollback; não declarar um achado resolvido apenas porque a rota no domínio novo recebeu header.

## Triagem de código e dependências

O inventário dos arquivos publicáveis não encontrou carregamento de `polyfill.io` nem script remoto em HTML, e não encontrou `iframe` declarado. Isso não comprova que nenhum terceiro consome ou incorpora o site. O alerta de comentário suspeito do Service Worker permanece **não verificado**: o artifact histórico não preservou o trecho concreto. Comentários presentes no código não serão apagados sem evidência de exposição. O mesmo critério vale para e-mails públicos e informações de versão: classificar antes de alterar.

As ocorrências históricas exigem disposição individual com evidência. A matriz privada do projeto preserva 45 entradas de um run do frontend; a matriz pública da issue #269 registra outro run com 47 entradas nos três alvos. As contagens não são intercambiáveis, e a nova baseline pública depende de autorização própria. Até novos dados, sub-ID ausente continua marcado como ausente, nunca como falso positivo ou exceção aceita.

## Runbook de validação e rollback

1. Antes de E07, verificar no painel a regra de resposta preparada, seu estado desabilitado, expressão, ordem e quota Free. Cloudflare Free permite até dez Transform Rules ativas e não disponibiliza regex nesse recurso. [Cloudflare Transform Rules](https://developers.cloudflare.com/rules/transform/).
2. Registrar SHA/artifact e respostas GET/HEAD com `Content-Type`, CSP meta/HTTP/RO, ACAO, `Vary`, XFO, nosniff, referrer, cache e redirects por classe. Sanitizar evidências.
3. Executar a fixture local em Chromium, Firefox e WebKit e depois a matriz manual em dispositivos/PWA. Report-Only público, se viável, precisa de aprovação própria e observação de violações; não usar um coletor novo por inferência.
4. Em E07, ativar **uma mudança aprovada por vez**: headers básicos depois de MIME/embedding, CORS seletivo depois dos consumidores, política CSP após RO/testes, cache apenas se houver causa demonstrada. Validar rota e rollback antes do passo seguinte. Uma regra Cloudflare deve usar operação/expressão exatas; não ampliar host para `www` automaticamente.
5. Se houver regressão, desabilitar a regra específica por intervenção aprovada, conferir propagação/cache e repetir smoke de HTML, PDF, SW/offline, WebMCP e Azure. Preservar meta CSP e não limpar armazenamento dos visitantes.
6. Em E08, exigir DAST estrito sem High ou Medium não aceitos e testes funcionais reais. HSTS só após TLS, redirects, estabilidade e rollback validados, com aprovação específica; sem `includeSubDomains` ou `preload` por padrão.
