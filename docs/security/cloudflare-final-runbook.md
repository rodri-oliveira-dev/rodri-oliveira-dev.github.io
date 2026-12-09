# Execução final manual — Cloudflare e homologação

Revisão: 2026-12-09 UTC; evidências operacionais de 08/12 registradas na #311; fonte de verdade: `.github/security-edge-policy.json` e `node .github/scripts/print-security-edge-rules.cjs` no SHA do PR a homologar. Este runbook prepara operações; nenhuma regra foi alterada pelo PR. Registrar antes o estado, nome, ordem e quota das regras no painel. Reutilizar regras existentes. No plano Free, a proposta usa nove posições no máximo (baseline, cinco CSP, CORS, Permissions e HSTS), dentro do [limite publicado de dez Transform Rules ativas](https://developers.cloudflare.com/rules/transform/); confirmar a quota real antes de salvar. Não criar duplicatas. A origem direta GitHub Pages não passa pela borda.

## Estado vigente e limites da evidência

Em 08/12, o mantenedor registrou as cinco classes CSP em enforcement (amostras GET), HSTS 86400, Rocket Loader Off, cabeçalhos básicos e Permissions-Policy. O CORS foi observado sem ACAO em oito caminhos anteriores e seis estudos de caso adicionados. A lista de 14 caminhos do JSON é um recorte revisado, **não** a expressão administrativa completa. Não substituir o filtro existente pelo recorte do gerador, nem retirar restrições anteriores. O estado administrativo completo, a ordem e a quota ainda devem ser conferidos. `enabled=false` e `corsHtmlRule.enabled=false` impedem ativação automatizada; não indicam que a regra manual esteja desligada. As diretivas CSP são mantidas; os valores Report-Only gerados servem a rollback seletivo.

A decisão de 08/12 na #311 encerrou administrativamente a #269: DAST integral estrito dispensado, 10106 restrito ao harness isolado e Low/Info do backend dispensados. Não há exceção na allowlist, nem alteração do scanner. O [resultado frontend](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48139307118/attempts/2) e os [achados históricos](owasp-zap-findings.md) permanecem rastreáveis. As instruções históricas de promoção e testes abaixo não exigem repetir etapas já aceitas; novas alterações exigem regressão proporcional.

## Comandos de coleta e critério geral

```powershell
node .github/scripts/print-security-edge-rules.cjs
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .github/scripts/homologate-domain-edge.ps1
curl.exe -sS -I -H "Origin: https://example.org" https://rodrioliveira.com/publicacoes/
curl.exe -sS -I -H "Origin: https://example.org" https://rodrioliveira.com/sw.js
curl.exe -sS -I https://rodrioliveira.com/
```

Comparar GET e HEAD; inspecionar as respostas sem copiar identificadores operacionais para artifacts públicos. O script registra `PASS`, `FAIL` e `PENDENTE`. `PENDENTE` de Cloudflare, navegador, CORS ou DAST não vira sucesso por ausência de erro local. Em cada regra, salvar o estado anterior para rollback e aguardar propagação antes de medir. Usar **Rules → Transform Rules → Modify Response Header** para as nove posições abaixo. `Set static` substitui o valor do header; `Remove` remove todas as instâncias desse nome. Regras posteriores podem sobrescrever as anteriores. [Documentação Cloudflare](https://developers.cloudflare.com/rules/transform/response-header-modification/).

## Ordem operacional

| Ordem e prioridade | Regra, objetivo e estado esperado | Filtro, operação, header e valor | Dependência, validação, rollback e risco |
| --- | --- | --- | --- |
| 1 — alta | `security-baseline-headers`: confirmar proteção básica já observada; manter ativa | `http.host eq "rodrioliveira.com"`; `Set static`; `Referrer-Policy: strict-origin-when-cross-origin`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` | Conferir GET/HEAD e MIME de HTML, JS, manifest e PDF. Se houver regressão, restaurar valores anteriores somente nesta regra. Risco: MIME errado com `nosniff` bloqueia recurso. |
| 2 — alta | `csp-institutionalWithAzure`: alinhar RO público divergente e depois enforcement | Filtro no bloco literal; valores completos via gerador no SHA publicado; primeiro `Set static` de `Content-Security-Policy-Report-Only`; após homologação, `Set static` de `Content-Security-Policy` | Em `/` e `/notificacoes/`, remover `connect-src 'self'` extra da regra RO; o candidato permite só a Function Azure. Testar consentimento, configuração Web Push, clique, PWA, Trusted Types e navegador. Sem fetch legítimo bloqueado, promover. Rollback: remover o header CSP de enforcement e manter ou restaurar o valor RO anterior **desta classe**; repetir testes. Risco: bloquear fetch legítimo não observado; coletar diretiva, URL e tipo sem payload. |
| 3 — alta | `csp-institutional`: RO e depois enforcement | Filtro e valores completos no bloco literal; `Set static`; header RO e depois CSP | Testar PT/EN/ES, serviços, estudos, bibliotecas, publicações, WebMCP e navegação. `connect-src 'none'` deve permanecer. Rollback: remover o header CSP de enforcement e manter ou restaurar o valor RO desta classe. Risco: JS/worker local bloqueado. |
| 4 — alta | `csp-resume`: aplicar RO ausente e depois enforcement | Filtro e valores completos no bloco literal; `Set static`; header RO e depois CSP | Confirmar publicação da meta CSP completa nos três currículos e PDFs gerados. Testar HTML/PDF PT/EN/ES. Rollback: remover o header CSP de enforcement e manter ou restaurar o valor RO desta classe. Risco: estilo do PDF ou script local bloqueado. |
| 5 — média | `csp-offline`: RO e depois enforcement | Filtro e valores completos no bloco literal; `Set static`; header RO e depois CSP | Testar os três fallbacks, instalação, perda/reconexão de rede e atualização do SW. Rollback: remover o header CSP de enforcement e manter ou restaurar o valor RO desta classe. Risco: offline indisponível. |
| 6 — média | `csp-redirect`: RO e depois enforcement | Filtro e valores completos no bloco literal; `Set static`; header RO e depois CSP | Testar `/pt-br/` e chegada a `/`, inclusive teclado. Rollback: remover o header CSP de enforcement e manter ou restaurar o valor RO desta classe. Risco: redirecionamento ou link de recuperação bloqueado. |
| 7 — alta | `cors-html`: preservar remoção observada nos 14 caminhos revisados; automação desabilitada | Filtro completo no bloco literal; `Remove`; `Access-Control-Allow-Origin`; valor **inexistente** após remoção | Confirmar PWA, SW, publicações PT/EN/ES e variantes `index.html`; GET/HEAD com `Origin: https://example.org` deve não conter ACAO nessas 14 rotas revisadas. JSON, Markdown, feeds, JS/MJS, PDFs, vCards e Azure devem manter seu comportamento. Se terceiro legítimo depender de ACAO, retirar só a rota afetada do filtro e revalidar; rollback desativando somente esta regra. Risco: `fetch` cross-origin de terceiro ainda não inventariado. |
| 8 — média | `permissions-policy`: confirmar mínimo já informado ativo | `http.host eq "rodrioliveira.com"`; `Set static`; `Permissions-Policy: camera=(), microphone=(), geolocation=()` | Testar Clipboard, PWA, Web Push e WebMCP; estes não exigem câmera, microfone ou geolocalização. Rollback ao valor anterior desta regra. Risco: nova funcionalidade futura que solicite uma dessas permissões. |
| 9 — gradual | `hsts-gradual`: manter último valor confirmado de 86400 s e avançar somente por aprovação em cada janela | `(http.host eq "rodrioliveira.com" and ssl)`; `Set static`; `Strict-Transport-Security: max-age=300` inicialmente, depois `max-age=3600`, `max-age=86400`, `max-age=604800`, `max-age=2592000`, `max-age=31536000` | Confirmar HTTPS, TLS, redirect HTTP sem HSTS, certificados e disponibilidade por ao menos a janela atual. Sem `includeSubDomains`/preload. Rollback com `Strict-Transport-Security: max-age=0` em HTTPS; clientes sem nova resposta retêm política até expirar. Risco: acesso bloqueado se TLS falhar durante janela longa. |

Para as cinco classes, `frame-ancestors 'none'` deve existir no **header enforcement**; a meta não o aplica. Preservar `trusted-types pwa-worker` e `require-trusted-types-for 'script'` nas classes institucionais e currículos. A meta existente continua ativa e se acumula com a política HTTP. Não acrescentar `unsafe-inline`, `unsafe-eval`, wildcard ou `report-uri` sem destino aprovado. Report-Only não substitui enforcement; validar uma classe por vez em Chromium, Firefox e WebKit/Safari disponível. Se o enforcement bloquear um fluxo legítimo, remover `Content-Security-Policy` da regra da classe afetada e manter ou restaurar o valor `Content-Security-Policy-Report-Only` **dessa mesma classe**. Restaurar apenas Report-Only sem remover o header de enforcement mantém o bloqueio. [Guia Modern Web Guidance](https://developer.chrome.com/docs/modern-web-guidance/guides/security/security), revisado em 06/12/2026.

## Configurações adicionais

| Controle | Caminho e operação | Estado esperado, prova e rollback |
| --- | --- | --- |
| Referrer-Policy | Mesma regra `security-baseline-headers` em **Rules → Transform Rules → Modify Response Header** | Manter `strict-origin-when-cross-origin`; `same-origin` é proposta sem aceite. Conferir links externos e integração antes de qualquer mudança. Rollback ao valor acima. |
| Cache-Control | **Caching → Configuration** | Manter `Standard` e `Respect Existing Headers`; HTML público observado com `max-age=600`. Não criar regra TTL por `Age` ou pelos informativos 10015/10050-2. Verificar revisão/bytes após release. Rollback à configuração anterior se houver mudança autorizada. |
| Rocket Loader | **Speed → Settings → Content Optimization → Rocket Loader** ([caminho oficial](https://developers.cloudflare.com/speed/optimization/content/rocket-loader/enable/)) | Verificar e manter **Off** durante homologação; se estiver On, registrar estado e desligar na janela aprovada, testar PWA, Push e WebMCP. Rollback ao estado anterior somente se a compatibilidade for comprovada. Risco: reordenação de scripts/worker. |
| TLS, redirects e certificados | **SSL/TLS → Overview / Edge Certificates** e **Rules → Redirect Rules** | Conferir Full (strict), TLS mínimo 1.2, 0-RTT Off, certificados e redirects canônicos já informados. Não mudar DNS, CAA, cipher suites ou Azure para pontuação. Se divergirem, parar e abrir decisão operacional específica. |

## Sequência de homologação e DAST final

1. Registrar SHA publicado e painel; executar o script PowerShell e comparar literais abaixo. Conferir recursos com `curl.exe -I` e `curl.exe -sS -D - -o NUL` para HEAD/GET. Para CORS, testar os 14 caminhos revisados com `Origin` externo e um JSON/Markdown/JS/PDF/vCard de controle. Resultado esperado: ACAO ausente apenas nos 14 caminhos revisados filtrados, MIME correto e nenhum header CSP duplicado.
2. Homologar RO e enforcement das cinco classes, uma por vez, com consola limpa de violações legítimas, PT/EN/ES, currículos/PDF, offline, instalação/atualização PWA, Web Push sem envio real, WebMCP e Clipboard. Confirmar que o header enforcement contém `frame-ancestors 'none'` e que XFO continua `DENY`. Em falha, remover o header de enforcement apenas da classe alterada e manter ou restaurar o valor RO correspondente.
3. O DAST frontend pós-hardening foi aprovado no run 48139307118, tentativa 2 (37 GET, cobertura completa, zero High/Medium/Low, 15 Info). A #269 foi encerrada por decisão explícita; não repetir DAST integral como gate da #311. Novos achados continuam sujeitos à política de segurança; active scan apenas no Docker isolado, nunca em produção.
4. Executar [Internet.nl](https://en.internet.nl/site/rodrioliveira.com/) após HSTS/CSP e comparar com a baseline 95%; reexecutar SSL Labs se TLS/certificado mudar, comparando IPv4/IPv6. Não exigir pontuação 100% nem comprar serviço pago. Manter #311 aberta até disposição das pendências residuais; #269 encerrada.

## Literais gerados para copiar no painel

O bloco abaixo é a saída de `node .github/scripts/print-security-edge-rules.cjs` nesta revisão, exceto os dois valores da classe Azure. Para cumprir a classificação pública de recursos cloud, copiar esses dois valores **literalmente da saída do gerador** no SHA publicado; não abreviar nem reconstruir a origem. Todos os demais filtros, headers e valores literais completos constam aqui. `Content-Security-Policy-Report-Only` é a etapa inicial; `Content-Security-Policy` é a etapa posterior aprovada. O nome `cors-html` é legado e a regra agora cobre também manifest e SW.

```text
Candidate policy enabled=false; HTTP observation 2026-12-08; dashboardVerified=false
1. security-baseline-headers | Set static
Expression: http.host eq "rodrioliveira.com"
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
2. csp-institutionalWithAzure | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/"})
Content-Security-Policy-Report-Only: [copiar o valor literal completo do gerador no SHA publicado]
Content-Security-Policy (after approval): [copiar o valor literal completo do gerador no SHA publicado]
3. csp-notificationGateway | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/notificacoes/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self' https://challenges.cloudflare.com; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'self' https://func-portpush-dev-1350159615.azurewebsites.net; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker web-push-turnstile; require-trusted-types-for 'script'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self' https://challenges.cloudflare.com; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'self' https://func-portpush-dev-1350159615.azurewebsites.net; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker web-push-turnstile; require-trusted-types-for 'script'; upgrade-insecure-requests
4. csp-institutional | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/biblioteca-offline/" "/case-studies/adr-guard/" "/case-studies/dapper-fluentmap/" "/case-studies/dotnet-observability-lab/" "/case-studies/engenharia-dotnet/" "/case-studies/portfolio/" "/case-studies/reliable-webhooks/" "/case-studies/repo-control-center/" "/en/" "/en/case-studies/adr-guard/" "/en/case-studies/dapper-fluentmap/" "/en/case-studies/dotnet-observability-lab/" "/en/case-studies/engenharia-dotnet/" "/en/case-studies/portfolio/" "/en/case-studies/reliable-webhooks/" "/en/case-studies/repo-control-center/" "/en/offline-library/" "/en/publications/" "/en/services/" "/es/" "/es/biblioteca-offline/" "/es/case-studies/adr-guard/" "/es/case-studies/dapper-fluentmap/" "/es/case-studies/dotnet-observability-lab/" "/es/case-studies/engenharia-dotnet/" "/es/case-studies/portfolio/" "/es/case-studies/reliable-webhooks/" "/es/case-studies/repo-control-center/" "/es/publicaciones/" "/es/servicios/" "/privacidade-web-push/" "/publicacoes/" "/servicos/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'; upgrade-insecure-requests
5. csp-resume | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/curriculo/" "/en/resume/" "/es/curriculo/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'
6. csp-offline | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/offline.html" "/en/offline.html" "/es/offline.html"})
Content-Security-Policy-Report-Only: default-src 'none'; base-uri 'none'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'none'
Content-Security-Policy (after approval): default-src 'none'; base-uri 'none'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'none'
7. csp-redirect | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/pt-br/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'none'; form-action 'none'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'none'; form-action 'none'; upgrade-insecure-requests
8. cors-html | Remove | candidateEnabled=false | observed=absent-in-14-reviewed-route-samples; variants=publication-variants-absent-in-samples; remaining-variants-unverified
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/publicacoes/" "/publicacoes/index.html" "/en/publications/" "/en/publications/index.html" "/es/publicaciones/" "/es/publicaciones/index.html" "/site.webmanifest" "/sw.js" "/case-studies/engenharia-dotnet/" "/case-studies/portfolio/" "/en/case-studies/engenharia-dotnet/" "/en/case-studies/portfolio/" "/es/case-studies/engenharia-dotnet/" "/es/case-studies/portfolio/"})
Header: Access-Control-Allow-Origin
CORS preserve: JSON, Markdown, feeds, scripts/modules, PDFs, vCards and the Azure backend
9. permissions-policy | Set static | reportedActive=true
Expression: http.host eq "rodrioliveira.com"
Permissions-Policy: camera=(), microphone=(), geolocation=()
10. hsts-gradual | Set static | reportedActive=true
Expression: (http.host eq "rodrioliveira.com" and ssl)
Strict-Transport-Security: max-age=86400
```
