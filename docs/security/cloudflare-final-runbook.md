# Execução manual — Cloudflare e homologação

Revisão: 09/12/2026. Fonte versionada: `.github/security-edge-policy.json`. Evidência administrativa fornecida pelo mantenedor na #311; este documento não é export autenticado nem autorização para aplicar configuração. O [plano Free](https://developers.cloudflare.com/rules/transform/) tem quota observada de 10/10 regras ativas. Não criar regras duplicadas; preservar a origem GitHub Pages e os controles existentes. `enabled=false` e `corsHtmlRule.enabled=false` referem-se exclusivamente à automação; as regras manuais estão ativas.

## Inventário observado

| Ordem | Regra | Contrato a preservar |
| --- | --- | --- |
| 1 | security-baseline-headers | Referrer-Policy atual, nosniff, XFO DENY |
| 2 | csp-institutional-azure | CSP enforcement da classe Azure |
| 3 | csp-institutional | CSP enforcement institucional |
| 4 | csp-redirect | CSP enforcement do redirect |
| 5 | cors-html | Remove ACAO nos 47 caminhos esperados |
| 6 | permissions-policy | camera=(), microphone=(), geolocation=() |
| 7 | hsts-gradual | HTTPS canônico, max-age=604800 |
| 8 | csp-resume | CSP enforcement dos três currículos |
| 9 | csp-offline | CSP enforcement dos três fallbacks |
| 10 | Agent Readiness - Discovery Headers | Link para /llms.txt nas três homepages |

O mantenedor forneceu a expressão CORS de 44 caminhos e confirmou, por GET com Origin externo, a ausência de ACAO nas três bibliotecas após a ampliação. O conjunto versionado de 47 representa os 44 anteriores mais essas três rotas: 42 HTML classificados, três variantes index.html de publicações, manifest e SW. Não afirmar que todos os 47 responderam conforme o contrato ou que a expressão administrativa final foi relida integralmente. As variantes restantes não são incluídas implicitamente; recursos públicos fora da lista permanecem inalterados. Os controles positivos /llms.txt, /.well-known/ard.json e /sitemap.xml apresentaram ACAO * em GET antes da ampliação. Confirmar GET/HEAD no estado final. A captura administrativa comprovou nomes, ordem, estado e quota, não todos os valores truncados. A configuração efetiva completa ainda exige comparação com os valores gerados.

## Evidências e decisões

- [Inventário](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7566973270), [CORS inicial](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7566997446), [bibliotecas 3/3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7567032713) e [HSTS](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7567061695).
- Cinco classes CSP em enforcement nas amostras de 08/12. Preservar a meta, Trusted Types, frame-ancestors e valores exatos do gerador. Report-Only é opção de rollback seletivo, não estado esperado. Não alargar diretivas nem introduzir wildcard/unsafe-inline/unsafe-eval.
- Aceite do proprietário de PWA, WebMCP e Web Push em 08/12; PDF nos três idiomas, Clipboard, redirect e bibliotecas offline em 09/12. Não equivale a nova execução independente ou novo envio de notificações. Recuperação Web Push comprovada no run 48408166559; prova de no-work, não envio.
- DAST frontend aprovado no [run 48139307118, tentativa 2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48139307118/attempts/2): 37 GET, cobertura completa, 0 High/Medium/Low, 15 Info. #269 encerrada; DAST integral dispensado, 10106 aceito apenas no Docker isolado, Low/Info backend dispensados. Não alterar allowlist, severidade ou scanner.
- [Internet.nl 4474187](https://internet.nl/site/rodrioliveira.com/4474187/): 95%. Em 09/12, aceite explícito do risco CBC legado e SHA-1 na assinatura da negociação TLS 1.2, não do certificado. Manter Cloudflare Free, TLS mínimo 1.2 e TLS 1.3, sem contratar ACM por pontuação. Reavaliar diante de mudança de ameaça, requisitos, compatibilidade ou capacidade do plano. Não afirmar que os achados foram eliminados.
- Preservar Rocket Loader Off, cache Standard/Respect Existing Headers, Referrer-Policy atual, Full (strict) e DNS existente. CAA, DANE e assinatura security.txt fora do escopo imediato.

## Coleta final somente leitura

```powershell
node .github/scripts/print-security-edge-rules.cjs
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .github/scripts/homologate-domain-edge.ps1
```

Comparar GET e HEAD dos 47 caminhos (incluindo variantes de publicação), recursos positivos de CORS, demais recursos públicos, Link de descoberta, HSTS, redirects e TLS. O relatório sanitizado registra PASS, FAIL, PENDENTE e observações fora do contrato; um PENDENTE não é sucesso. Não publicar headers arbitrários, identificadores cloud ou logs brutos. O modo Sample não comprova cobertura completa. Registrar SHA, data e resultados agregados na #311. Não há nova operação Cloudflare/Azure autorizada pelo PR.

## HSTS e rollback

Último HEAD confirmado em 09/12: max-age=604800, sem includeSubDomains ou preload. Próxima promoção para 2592000 somente após sete dias estáveis (não antes de 16/12 no horário correspondente) e aprovação; depois 31536000 após 30 dias estáveis e aprovação (15/01/2027 é apenas a data mínima se a promoção anterior ocorrer em 16/12). Confirmar TLS, certificados, redirects e ausência do header no HTTP; atualizar política, testes e evidências por promoção. Rollback com max-age=0 em HTTPS; clientes que não receberem a resposta podem reter o valor anterior. Para CSP, remover enforcement apenas da classe afetada e restaurar Report-Only; para CORS, restaurar exclusivamente o caminho afetado se houver consumidor legítimo demonstrado. Repetir regressão proporcional. Reexecutar Internet.nl após mudanças relevantes e SSL Labs se TLS/certificados mudarem; não exigir 100%.

O acompanhamento futuro do HSTS é distinto da reconciliação atual, mas não está dispensado. Manter #311 aberta até coleta, merge e disposição explícita do acompanhamento residual.

## Fallback 404 do GitHub Pages

O build inclui `/404.html` na raiz publicada. O Pages usa esse documento para servir HTTP 404 no endereço solicitado. A meta CSP restringe recursos à mesma origem, bloqueia scripts e estilos inline e exige Trusted Types sem permitir a criação de políticas. `frame-ancestors` requer header HTTP. As classes de CSP por caminho exato e a expressão exclusiva `http.request.uri.path eq "/404.html"` deixam de fora os caminhos inexistentes arbitrários. O hostname direto do Pages fica fora do proxy Cloudflare. [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-custom-404-page-for-your-github-pages-site)

Para revisão do mantenedor, validar o seguinte candidato em **Modify Response Header**, condicionado à disponibilidade dos campos como filtro no plano, à ordem e à quota. Usar **Add static** para preservar eventuais CSPs existentes e conferir se nenhuma regra posterior as substitui. A expressão deixa de fora a API e os desafios. O caso literal do arquivo cobre apenas seu acesso direto.

```text
http.host eq "rodrioliveira.com" and ssl
and not starts_with(http.request.uri.path, "/api/")
and not cf.response.error_type in {"managed_challenge" "iuam" "legacy_challenge" "country_challenge" "precursor_interstitial"}
and http.response.content_type.media_type eq "text/html"
and (http.response.code eq 404 or http.request.uri.path eq "/404.html")
```

Header `Content-Security-Policy` em enforcement

```text
default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; form-action 'none'; trusted-types 'none'; require-trusted-types-for 'script'; frame-ancestors 'none'
```

O último inventário documentado não demonstra vaga para essa regra. Confirmar cobertura equivalente ou obter aprovação para acomodá-la preservando os controles atuais. Se expressão, ordem, quota ou cobertura continuarem pendentes, bloquear a homologação da borda e submeter o ajuste à revisão do mantenedor. O candidato está documentado para análise, sem provisionamento pelo PR. [Campos de resposta](https://developers.cloudflare.com/rules/transform/response-header-modification/reference/fields-functions/) · [Transform Rules](https://developers.cloudflare.com/rules/transform/response-header-modification/) · [Exclusão de desafios](https://developers.cloudflare.com/cloudflare-challenges/challenge-types/challenge-pages/additional-configuration/)

Após publicação autorizada, registrar SHA e resultados sanitizados de GET e HEAD para caminho inexistente na raiz, nos três espaços de artigos, em caminho profundo e com query sintética. Verificar status 404 sem `Location`, corpo correto, CSP HTTP enforcement com `frame-ancestors 'none'`, headers-base, recursos same-origin com MIME correto e ausência de violações em navegador. Usar uma rota válida de cada idioma, os fallbacks offline e a API como controles. Confirmar no navegador a URL original, o idioma, os links, a distinção offline com Service Worker ativo e o comportamento após a publicação de uma URL testada anteriormente. Verificar o TTL efetivo de erros no CDN, pois os ajustes de headers de resposta ocorrem após a decisão de cache. A fixture local comprova a aplicação e o teste de headers candidatos, e a coleta autorizada no domínio comprova a borda. Registrar apenas os status, as diretivas esperadas e o resultado por cenário.

## Candidato de migração do gateway — #365

O site sempre teve um único ambiente produtivo. Esta proposta usa apenas o Worker e widget produtivos; testes locais ou efêmeros não acrescentam regras permanentes. A ordem de publicação e os critérios de GO/NO-GO estão no [runbook #365](../specs/issue-365-edge-gateway-integrated-audit-and-runbook.md); o candidato de regras continua desativado.

O inventário acima descreve as **dez regras atualmente relatadas pelo mantenedor**. O cliente Web Push migrado da #363 exige CSP própria em `/notificacoes/`; a regra `csp-institutional-azure` da main ainda cobre essa rota e bloquearia o script/iframe Turnstile. O candidato abaixo retira `/notificacoes/` dessa regra, adiciona `csp-notification-gateway` e mantém dez regras ao **consolidar Permissions-Policy na regra global `security-baseline-headers`**, cuja expressão já é idêntica. A consolidação preserva os valores dos headers e não amplia a CSP das outras páginas. A regra atual `permissions-policy` só pode ser removida depois de comparar valores, ordem e respostas; confirmar no painel que um único rule aceita os quatro headers antes de editar. Se a consolidação não for possível ou a quota for diferente, bloquear o cutover e rever a política, sem excluir outro controle para abrir espaço. Este candidato está desativado; nenhuma regra real foi alterada.

Revisão de 13/12/2026: o candidato versionado para `/` e `/notificacoes/` remove a origem Azure de `connect-src`; a primeira rota fica em `'none'` e a segunda em `'self'`. A denominação da regra Azure no painel é histórica. O frontend atual só chama `/api/` na mesma origem, e o teste de interface rejeita qualquer chamada ao host antigo. A evidência da #399 comprova operações por gateway em dispositivos do proprietário, mas não enumera todos os PWA legados instalados. Preservar a autenticação e o procedimento de cancelamento/recuperação do legado enquanto a regra produtiva aguarda mudança autorizada e verificada. Não aplicar o valor candidato ao painel nem remover o caminho legado com base somente no diff.

**Ordem segura da troca, somente após autorização:** primeiro adicionar `Permissions-Policy` à regra global e provar o header efetivo; então remover a regra separada para liberar a vaga. Criar `csp-notification-gateway` para `/notificacoes/` em Report-Only e provar o novo header **enquanto a regra Azure ainda cobre a rota**. Habilitar a CSP de enforcement do gateway e confirmar `frame-ancestors` no header HTTP antes de retirar `/notificacoes/` da expressão Azure. Durante a sobreposição, duas CSPs podem restringir temporariamente Turnstile; manter a Route e o gate público desativados nessa janela. Conferir headers e ordem após cada edição; se faltar CSP ou a política esperada, reverter a edição anterior. Nunca retirar a rota Azure primeiro.

## Literais gerados para copiar no painel

O bloco é a saída esperada do gerador, com os dois valores da classe Azure omitidos para respeitar a classificação da informação. Copiar tais valores somente da saída do gerador na revisão adequada. Não aplicar o bloco como alteração automática; confirmar estado e autorizar cada mudança. O valor Report-Only serve ao rollback, enforcement é o estado esperado.

```text
Candidate policy enabled=false; HTTP observation 2026-12-09; dashboardVerified=false
Dashboard inventory 10/10; evidence 2026-12-09
1. security-baseline-headers | Set static
Expression: http.host eq "rodrioliveira.com"
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Permissions-Policy: camera=(), microphone=(), geolocation=()
2. csp-institutional-azure | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/"})
Content-Security-Policy-Report-Only: [copiar o valor literal completo do gerador no SHA publicado]
Content-Security-Policy (after approval): [copiar o valor literal completo do gerador no SHA publicado]
3. csp-notification-gateway | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/notificacoes/"})
Content-Security-Policy-Report-Only: [copiar o valor literal completo do gerador no SHA publicado]
Content-Security-Policy (after approval): [copiar o valor literal completo do gerador no SHA publicado]
4. csp-institutional | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/biblioteca-offline/" "/case-studies/adr-guard/" "/case-studies/dapper-fluentmap/" "/case-studies/dotnet-observability-lab/" "/case-studies/engenharia-dotnet/" "/case-studies/portfolio/" "/case-studies/reliable-webhooks/" "/case-studies/repo-control-center/" "/en/" "/en/case-studies/adr-guard/" "/en/case-studies/dapper-fluentmap/" "/en/case-studies/dotnet-observability-lab/" "/en/case-studies/engenharia-dotnet/" "/en/case-studies/portfolio/" "/en/case-studies/reliable-webhooks/" "/en/case-studies/repo-control-center/" "/en/offline-library/" "/en/publications/" "/en/services/" "/es/" "/es/biblioteca-offline/" "/es/case-studies/adr-guard/" "/es/case-studies/dapper-fluentmap/" "/es/case-studies/dotnet-observability-lab/" "/es/case-studies/engenharia-dotnet/" "/es/case-studies/portfolio/" "/es/case-studies/reliable-webhooks/" "/es/case-studies/repo-control-center/" "/es/publicaciones/" "/es/servicios/" "/privacidade-web-push/" "/publicacoes/" "/servicos/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'; upgrade-insecure-requests
5. csp-redirect | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/pt-br/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'none'; form-action 'none'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'none'; form-action 'none'; upgrade-insecure-requests
6. cors-html | Remove | candidateEnabled=false | observed=absent-in-reviewed-samples-including-three-offline-libraries; full-47-probe-pending; variants=publication-variants-absent-in-samples; remaining-variants-unverified
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/" "/notificacoes/" "/case-studies/adr-guard/" "/case-studies/dapper-fluentmap/" "/case-studies/dotnet-observability-lab/" "/case-studies/engenharia-dotnet/" "/case-studies/portfolio/" "/case-studies/reliable-webhooks/" "/case-studies/repo-control-center/" "/en/" "/en/case-studies/adr-guard/" "/en/case-studies/dapper-fluentmap/" "/en/case-studies/dotnet-observability-lab/" "/en/case-studies/engenharia-dotnet/" "/en/case-studies/portfolio/" "/en/case-studies/reliable-webhooks/" "/en/case-studies/repo-control-center/" "/en/services/" "/es/" "/es/case-studies/adr-guard/" "/es/case-studies/dapper-fluentmap/" "/es/case-studies/dotnet-observability-lab/" "/es/case-studies/engenharia-dotnet/" "/es/case-studies/portfolio/" "/es/case-studies/reliable-webhooks/" "/es/case-studies/repo-control-center/" "/es/servicios/" "/privacidade-web-push/" "/servicos/" "/curriculo/" "/en/resume/" "/es/curriculo/" "/offline.html" "/en/offline.html" "/es/offline.html" "/pt-br/" "/publicacoes/" "/publicacoes/index.html" "/en/publications/" "/en/publications/index.html" "/es/publicaciones/" "/es/publicaciones/index.html" "/site.webmanifest" "/sw.js" "/biblioteca-offline/" "/en/offline-library/" "/es/biblioteca-offline/"})
Header: Access-Control-Allow-Origin
CORS preserve: JSON, Markdown, feeds, scripts/modules, PDFs, vCards and the Azure backend
7. hsts-gradual | Set static | reportedActive=true
Expression: (http.host eq "rodrioliveira.com" and ssl)
Strict-Transport-Security: max-age=604800
8. csp-resume | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/curriculo/" "/en/resume/" "/es/curriculo/"})
Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'
Content-Security-Policy (after approval): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker; require-trusted-types-for 'script'
9. csp-offline | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/offline.html" "/en/offline.html" "/es/offline.html"})
Content-Security-Policy-Report-Only: default-src 'none'; base-uri 'none'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'none'
Content-Security-Policy (after approval): default-src 'none'; base-uri 'none'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'none'
10. Agent Readiness - Discovery Headers | Set static | reportedActive=true
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/" "/en/" "/es/"})
Link: </llms.txt>; rel="describedby"
```
