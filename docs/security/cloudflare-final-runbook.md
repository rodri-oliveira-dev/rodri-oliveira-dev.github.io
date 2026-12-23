# Cloudflare e homologação da política de borda

Revisão de 14/12/2026. A [política versionada](../../.github/security-edge-policy.json) registra a referência para a borda do domínio canônico. `status=proposed`, `enabled=false` e `corsHtmlRule.enabled=false` mantêm a política declarativa e sem automação de aplicação. Os resultados HTTP e o relato do mantenedor têm o escopo indicado abaixo. A leitura autenticada da configuração completa do painel segue pendente.

## Consolidação homologada

| Regra CSP | Escopo da referência versionada |
| --- | --- |
| `csp-404` | Reaproveita `csp-institutional-azure`. Aplica `Content-Security-Policy` com `frame-ancestors 'none'` às respostas HTML 404. O acesso direto a `/404.html` também apresentou a política dedicada. |
| `csp-notification-gateway` | `/notificacoes/` usa CSP exclusiva. `script-src` e `frame-src` permitem o Turnstile em `challenges.cloudflare.com`. `connect-src 'self'` permite o gateway na mesma origem. |
| `csp-institutional` | Inclui `/`, as rotas institucionais existentes e os prefixos `/artigos/`, `/en/articles/` e `/es/articulos/`. A revisão para GA4 está descrita abaixo. |
| `csp-resume` | Preserva a classe dedicada aos três currículos. A revisão para GA4 está descrita abaixo. |
| `csp-redirect`, `csp-offline` | Preservam os caminhos e valores versionados de redirect e fallbacks offline. |

O mantenedor informou que a quota de dez regras foi preservada. A referência ocupa dez posições ao contar as seis regras CSP, `security-baseline-headers`, `cors-html`, `hsts-gradual` e a regra `Agent Readiness - Discovery Headers`. `Permissions-Policy` integra o bloco de referência dos headers-base. A ordem global, o agrupamento, a operação e a expressão exatas de todas as regras salvas no painel requerem conferência administrativa. Preserve `Referrer-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Permissions-Policy`, o `Link` de descoberta e os escopos de HSTS e CORS. [Inventário histórico da #311](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7566973270)

### Fallback 404 do GitHub Pages

O Pages entrega o documento `404.html` no endereço solicitado. A meta CSP desse documento preserva `default-src 'none'`, script, estilo e imagens da mesma origem, e veda a criação de políticas Trusted Types. `frame-ancestors 'none'` entra em vigor pelo cabeçalho HTTP. A origem direta do GitHub Pages fica fora do proxy Cloudflare. [Página 404 personalizada do GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-custom-404-page-for-your-github-pages-site)

Na referência, a regra dedicada combina host canônico, HTTPS, tipo `text/html` e status 404 ou acesso direto a `/404.html`. O filtro exclui `/api/` e páginas de desafio. A operação `Add static` reaproveita o candidato anterior e preserva cabeçalhos existentes. A consulta administrativa precisa confirmar a operação e o filtro salvos.

Uma amostra HTTP pública desta reconciliação encontrou a CSP dedicada no 404 fora dos prefixos e no acesso direto a `/404.html` com HTTP 200. Nos 404 amostrados sob os três prefixos de artigos, a CSP institucional apareceu no header de enforcement, também com `frame-ancestors 'none'`. A referência reproduz esse resultado com `csp-institutional` depois de `csp-404`. O navegador aplica também a meta CSP restritiva do fallback. As regras de alteração de headers são avaliadas em ordem e `Set static` pode substituir um valor anterior. [Response Header Transform Rules, revisão de 27/11/2026](https://developers.cloudflare.com/rules/transform/response-header-modification/) · [Campos de resposta](https://developers.cloudflare.com/rules/transform/response-header-modification/reference/fields-functions/)

## Evidências de 14/12/2026

| Verificação | Resultado sanitizado | Origem |
| --- | --- | --- |
| Release 1.15.0 | Concluída no SHA `6d0e0ad`. | [Run Full 49398127656](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49398127656) · [Release 1.15.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.0) |
| Publicação do Worker | Concluída no mesmo SHA. | [Run 49397303873](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49397303873) |
| Homologação HTTP e CSP | 16 PASS, 0 FAIL. | Relato do mantenedor. |
| Comparação integral das CSPs após a consolidação | 7 PASS, 0 FAIL. | Relato do mantenedor. |
| PWA | Atualização homologada em Windows, Android e iOS. | Relato do mantenedor. |
| Turnstile e inscrições Web Push | Homologados pelo mantenedor. | Relato do mantenedor. |
| Filas `web-push-campaigns` e `web-push-campaigns-poison` | HTTP 200 em ambas e contagem aproximada de zero mensagens no momento da consulta. | Relato do mantenedor. |

O run Full registrou os jobs de validação de secrets do Worker, de Function Keys nomeadas e de aceite humano como `skipped`. O sucesso desses workflows confirma as publicações registradas. O aceite funcional vem do mantenedor. Permanecem pendentes a leitura integral no painel, a comparação administrativa de todas as expressões, o inventário de secrets, a distribuição de tráfego por versão do Worker e a confirmação administrativa das Function Keys. A leitura pontual das filas descreve o momento da consulta. [Jobs da release 1.15.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49398127656)

### Tentativa de release no mesmo SHA

O run `49422231399` tentou executar o Full novamente no SHA `6d0e0ad`. O preflight falhou em `Resolve verified backend rollback before infrastructure changes` porque o último backend comprovadamente implantado pela 1.15.0 já estava nesse SHA e o resolvedor exige um commit ancestral **distinto**. A autorização, Terraform, o deploy do backend e a publicação de Pages foram pulados. A etapa final rejeitou a release incompleta. [Run 49422231399](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/49422231399)

A limitação se aplica às releases somente de configuração que passam pelo Full nesse mesmo SHA, inclusive quando a intenção operacional dispensa um novo binário. A [ADR 0046](../adr/0046-propor-release-de-configuracao-no-mesmo-sha.md) propõe um fluxo de configuração com identidade e recuperação próprias. O [contrato de rollback do Full](../release-workflows.md#rollback-exceções-e-recuperação) continua vigente.

## Coleta somente leitura

```powershell
node .github/scripts/print-security-edge-rules.cjs
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .github/scripts/homologate-domain-edge.ps1
```

Compare GET e HEAD das classes CSP, índices de artigos e URLs inexistentes com a política inteira. Confirme o status, o MIME `text/html`, a ausência de `Location` em 404 e o cabeçalho de enforcement. Em navegador, confirme a URL original, idioma, recursos locais e a distinção entre erro do Pages e fallback offline com Service Worker ativo. Use rotas válidas dos três idiomas, um artigo publicado, os fallbacks offline e a API como controles das verificações autorizadas. Compare também os 47 caminhos CORS, as variantes de publicação, os controles positivos, Link, HSTS, redirects e TLS. O modo `-Sample` mede apenas uma amostra e `-NoNetwork` verifica a execução local sem requisições.

O relatório registra `PASS`, `FAIL`, `PENDENTE` e observações fora do contrato. Registre SHA, data, status e resultados agregados. A comparação administrativa requer conferir nome, ordem, estado, operação, expressão e valores em acesso autorizado. Guarde resultados autenticados, identificadores e logs brutos em contexto privado. O gerador serve para comparar a referência em uma revisão específica do Git e opera localmente. [Classificação da informação](../information-classification.md)

### Revisão para Analytics em 18/12/2026

Em 18/12/2026, o mantenedor informou a atualização manual de `csp-institutional` e `csp-resume`. Uma comparação por HEAD público observou HTTP 200 e um único cabeçalho CSP de enforcement nas três homepages, nos três índices de artigos e nos três currículos. Os nove cabeçalhos observados correspondiam ao `enforcementCsp` daquela revisão e estão registrados em `observedCsp` e `observedCspHttpHead`. Os cabeçalhos incluíam Trusted Types e omitiam `unsafe-inline` e `unsafe-eval`. Naquela data o módulo de Analytics estava desabilitado. A amostra cobre os cabeçalhos das nove rotas naquela revisão. [Checklist de homologação](../privacy/analytics/runbook.md)

O piloto acrescenta à diretiva `connect-src` das duas classes apenas `https://rodrioliveira.com/api/analytics/probe`. Os valores observados em 18/12 são históricos. Confirmar os cabeçalhos efetivos e, se necessário, aplicar os valores candidatos às duas regras existentes na janela de publicação do piloto. [Sequência e smokes do piloto](../privacy/analytics/runbook.md#publicação-manual-do-piloto)

### Controles e histórico

- O escopo CORS versionado tem 47 caminhos. São 42 HTML, três variantes `index.html` de publicações, manifest e Service Worker. O histórico comprova amostras e a ausência de ACAO nas três bibliotecas. A comparação integral dos 47 caminhos e da expressão final do painel segue pendente. Preserve os controles positivos `/llms.txt`, `/.well-known/ard.json` e `/sitemap.xml`, com ACAO `*` nas amostras anteriores. [CORS inicial](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7566997446) · [Bibliotecas](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7567032713)
- **HSTS — reconciliação de 23/12/2026:** coleta HEAD pública concluída às `20:56:32Z` (17:56:32 em São Paulo). As 14 URLs HTTPS canônicas listadas em `hsts.observedHttpHead.canonicalHttpsPaths` retornaram HTTP 200 com um único `Strict-Transport-Security: max-age=2592000`, sem `includeSubDomains` ou preload; `https://www.rodrioliveira.com/` retornou 301 com o mesmo valor e `http://rodrioliveira.com/` retornou 301 sem HSTS. Evidência pontual, sanitizada e restrita às respostas amostradas; não comprova configuração administrativa, data efetiva da promoção de sete para 30 dias nem estabilidade contínua. A [evidência histórica de 09/12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311#issuecomment-7567061695) confirmou `604800`; não retroagir a data de ativação dos 30 dias sem evidência. Usar a coleta de 23/12 como marco conservador: próxima avaliação para `max-age=31536000` **não antes de 22/01/2027 às 17:56:32 (America/Sao_Paulo; `2027-01-22T20:56:32Z`)**, após 30 dias de estabilidade e aprovação humana específica. Confirme TLS, certificados, redirects e ausência de HSTS em HTTP. A promoção permanece não autorizada (`promotionApproved=false`); a data não dispara alteração automática. Após eventual promoção, atualize política, testes, evidências e literais deste runbook. Uma reversão autorizada usa `max-age=0` em HTTPS; clientes que ainda não receberam a resposta podem conservar o valor anterior.
- Preserve TLS mínimo 1.2, TLS 1.3, Full (strict), cache Standard/Respect Existing Headers, Rocket Loader Off e DNS existente como referências operacionais. O aceite de risco de 09/12 cobre CBC legado e SHA-1 na assinatura da negociação TLS 1.2. Reavalie diante de mudança de ameaça, provedor, compatibilidade ou requisito. [Internet.nl 4474187](https://internet.nl/site/rodrioliveira.com/4474187/)
- O DAST frontend histórico registrou 37 GET, zero High/Medium/Low e 15 Info. A disposição de `10106` vale exclusivamente para o fixture Docker isolado. Preserve allowlist, severidade e scanner. [Run 48139307118, tentativa 2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48139307118/attempts/2)

## Literais gerados para conferência

O bloco reproduz a saída do gerador. Os valores de enforcement são a referência HTTP. As linhas Report-Only documentam valores de recuperação sujeitos à aprovação operacional da classe afetada. Preserve a meta CSP e Trusted Types e repita a homologação proporcional após qualquer alteração autorizada.

```text
Reference policy enabled=false; CSP homologation 2026-12-14; dashboardVerified=false
Reported quota preserved: 10/10; historical dashboard inventory: 2026-12-09
1. security-baseline-headers | Set static
Expression: http.host eq "rodrioliveira.com"
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Permissions-Policy: camera=(), microphone=(), geolocation=()
2. csp-404 | Add static
Expression: (http.host eq "rodrioliveira.com" and ssl and not starts_with(http.request.uri.path, "/api/") and not cf.response.error_type in {"managed_challenge" "iuam" "legacy_challenge" "country_challenge" "precursor_interstitial"} and http.response.content_type.media_type eq "text/html" and (http.response.code eq 404 or http.request.uri.path eq "/404.html"))
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; form-action 'none'; trusted-types 'none'; require-trusted-types-for 'script'; frame-ancestors 'none'
Content-Security-Policy-Report-Only (rollback reference): default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; form-action 'none'; trusted-types 'none'; require-trusted-types-for 'script'; frame-ancestors 'none'
3. csp-notification-gateway | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/notificacoes/"})
Content-Security-Policy: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self' https://challenges.cloudflare.com; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'self'; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker web-push-turnstile; require-trusted-types-for 'script'; upgrade-insecure-requests
Content-Security-Policy-Report-Only (rollback reference): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self' https://challenges.cloudflare.com; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'self'; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker web-push-turnstile; require-trusted-types-for 'script'
4. csp-institutional | Set static
Expression: (http.host eq "rodrioliveira.com" and (http.request.uri.path in {"/" "/biblioteca-offline/" "/case-studies/adr-guard/" "/case-studies/dapper-fluentmap/" "/case-studies/dotnet-observability-lab/" "/case-studies/engenharia-dotnet/" "/case-studies/portfolio/" "/case-studies/reliable-webhooks/" "/case-studies/repo-control-center/" "/en/" "/en/case-studies/adr-guard/" "/en/case-studies/dapper-fluentmap/" "/en/case-studies/dotnet-observability-lab/" "/en/case-studies/engenharia-dotnet/" "/en/case-studies/portfolio/" "/en/case-studies/reliable-webhooks/" "/en/case-studies/repo-control-center/" "/en/offline-library/" "/en/publications/" "/en/services/" "/es/" "/es/biblioteca-offline/" "/es/case-studies/adr-guard/" "/es/case-studies/dapper-fluentmap/" "/es/case-studies/dotnet-observability-lab/" "/es/case-studies/engenharia-dotnet/" "/es/case-studies/portfolio/" "/es/case-studies/reliable-webhooks/" "/es/case-studies/repo-control-center/" "/es/publicaciones/" "/es/servicios/" "/privacidade-web-push/" "/publicacoes/" "/servicos/"} or starts_with(http.request.uri.path, "/artigos/") or starts_with(http.request.uri.path, "/en/articles/") or starts_with(http.request.uri.path, "/es/articulos/")))
Content-Security-Policy: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; script-src-elem 'self' https://www.googletagmanager.com; style-src 'self'; img-src 'self' https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com; font-src 'none'; connect-src https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com https://rodrioliveira.com/api/analytics/probe; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker portfolio-analytics; require-trusted-types-for 'script'; upgrade-insecure-requests
Content-Security-Policy-Report-Only (rollback reference): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; script-src-elem 'self' https://www.googletagmanager.com; style-src 'self'; img-src 'self' https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com; font-src 'none'; connect-src https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com https://rodrioliveira.com/api/analytics/probe; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker portfolio-analytics; require-trusted-types-for 'script'
5. csp-redirect | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/pt-br/"})
Content-Security-Policy: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'none'; form-action 'none'; upgrade-insecure-requests
Content-Security-Policy-Report-Only (rollback reference): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; font-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'none'; form-action 'none'
6. cors-html | Remove | candidateEnabled=false | observed=absent-in-reviewed-samples-including-three-offline-libraries; full-47-probe-pending; variants=publication-variants-absent-in-samples; remaining-variants-unverified
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/" "/notificacoes/" "/case-studies/adr-guard/" "/case-studies/dapper-fluentmap/" "/case-studies/dotnet-observability-lab/" "/case-studies/engenharia-dotnet/" "/case-studies/portfolio/" "/case-studies/reliable-webhooks/" "/case-studies/repo-control-center/" "/en/" "/en/case-studies/adr-guard/" "/en/case-studies/dapper-fluentmap/" "/en/case-studies/dotnet-observability-lab/" "/en/case-studies/engenharia-dotnet/" "/en/case-studies/portfolio/" "/en/case-studies/reliable-webhooks/" "/en/case-studies/repo-control-center/" "/en/services/" "/es/" "/es/case-studies/adr-guard/" "/es/case-studies/dapper-fluentmap/" "/es/case-studies/dotnet-observability-lab/" "/es/case-studies/engenharia-dotnet/" "/es/case-studies/portfolio/" "/es/case-studies/reliable-webhooks/" "/es/case-studies/repo-control-center/" "/es/servicios/" "/privacidade-web-push/" "/servicos/" "/curriculo/" "/en/resume/" "/es/curriculo/" "/offline.html" "/en/offline.html" "/es/offline.html" "/pt-br/" "/publicacoes/" "/publicacoes/index.html" "/en/publications/" "/en/publications/index.html" "/es/publicaciones/" "/es/publicaciones/index.html" "/site.webmanifest" "/sw.js" "/biblioteca-offline/" "/en/offline-library/" "/es/biblioteca-offline/"})
Header: Access-Control-Allow-Origin
CORS preserve: JSON, Markdown, feeds, scripts/modules, PDFs, vCards and the Azure backend
7. hsts-gradual | Set static | reportedActive=true
Expression: (http.host eq "rodrioliveira.com" and ssl)
Strict-Transport-Security: max-age=2592000
8. csp-resume | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/curriculo/" "/en/resume/" "/es/curriculo/"})
Content-Security-Policy: default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; script-src-elem 'self' https://www.googletagmanager.com; style-src 'self'; img-src 'self' https://www.google-analytics.com https://region1.google-analytics.com; font-src 'none'; connect-src https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com https://rodrioliveira.com/api/analytics/probe; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker portfolio-analytics; require-trusted-types-for 'script'
Content-Security-Policy-Report-Only (rollback reference): default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; script-src-elem 'self' https://www.googletagmanager.com; style-src 'self'; img-src 'self' https://www.google-analytics.com https://region1.google-analytics.com; font-src 'none'; connect-src https://www.googletagmanager.com https://www.google-analytics.com https://region1.google-analytics.com https://rodrioliveira.com/api/analytics/probe; frame-src 'none'; frame-ancestors 'none'; media-src 'none'; worker-src 'self'; form-action 'none'; trusted-types pwa-worker portfolio-analytics; require-trusted-types-for 'script'
9. csp-offline | Set static
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/offline.html" "/en/offline.html" "/es/offline.html"})
Content-Security-Policy: default-src 'none'; base-uri 'none'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'none'
Content-Security-Policy-Report-Only (rollback reference): default-src 'none'; base-uri 'none'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'none'
10. Agent Readiness - Discovery Headers | Set static | reportedActive=true
Expression: (http.host eq "rodrioliveira.com" and http.request.uri.path in {"/" "/en/" "/es/"})
Link: </llms.txt>; rel="describedby"
```
