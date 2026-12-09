# SDD — consolidação técnica de segurança (#269, #311)

**Disposição vigente (09/12/2026; evidências e decisão do mantenedor de 08/12, #311):** o [runbook consolidado](../security/cloudflare-final-runbook.md) prevalece sobre propostas e resultados históricos abaixo. Cinco classes CSP foram observadas em enforcement; HSTS 86400 sem preload ou subdomínios; 14 caminhos CORS revisados, sem comprovação do filtro administrativo completo. PWA, WebMCP e Web Push receberam aceite do proprietário em 08/12; não equivale a novo envio real, nem dispensa regressão após mudanças. O DAST frontend passou (37 GET, 0 High/Medium/Low, 15 Info; [run 48139307118, tentativa 2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/48139307118/attempts/2)). #269 encerrada por decisão explícita: DAST integral dispensado, Low/Info backend dispensados, 10106 aceito administrativamente apenas no Docker isolado, sem allowlist ou mudança de severidade. Permanecem confirmação administrativa, progressão HSTS, decisão residual CBC/SHA-1 e evidências funcionais ainda não abrangidas pelo aceite. Preservar TLS 1.2/1.3, Referrer-Policy atual e plano Free; não presumir aceite formal dos riscos TLS.

Data de revisão: 2026-12-06 UTC. Base: `origin/main` em `007eeebd` (PRs #310, #312, #326 e #327 integrados). Esta especificação rege apenas a preparação versionada; não autoriza Cloudflare, Azure, DNS, Terraform Apply, deploy, active scan público ou aceitação de alertas. As ADRs 0024, 0028, 0031, 0032 e 0033 permanecem `Proposed`.

## Problema e evidência

O run frontend 47658912852 cobriu 31 GET canônicos e reteve dez Medium: cinco `10055-13` (ausência de diretiva sem fallback na política HTTP efetiva) e cinco `10098` (`/publicacoes/`, `/en/publications/`, `/es/publicaciones/`, `/site.webmanifest`, `/sw.js`). `10038-3` registra Report-Only sem enforcement. O `10106` é um alerta ativo Medium separado do host efêmero HTTP, historicamente em `/api/subscriptions`. Nenhuma exceção foi aprovada. Os artifacts sanitizados omitem payload e alguns detalhes; a reprodução local e as respostas HTTP são fontes complementares, não substitutos do run.

O active DAST local desta revisão (ZAP 2.17.1, SHA de base `007eeebd`) terminou em `ALERTS`, cobertura completa, 1.950 requisições, quatro instâncias: um Medium `10106` em `/api/subscriptions` e três Informational `10104`. `networkInternal=true`, três tentativas externas bloqueadas, administração negada e registro/revogação exercitados. Não houve `ERROR`; containers e rede efêmera foram removidos. O artifact não traz sub-ID nem evidência HTTP individual para 10106. A [regra oficial](https://www.zaproxy.org/docs/alerts/10106/) descreve a condição: serviço disponível em HTTP sem HTTPS/redirecionamento; no harness, `http://dast-stack:80` é intencional e não expõe porta do host. A conclusão de não aplicabilidade ao TLS público depende do isolamento comprovado, não de chamar o alerta genericamente de falso positivo.

Em 06/12/2026, `HEAD` com `Origin: https://example.org` confirmou ACAO `*` nas páginas de publicações e nos recursos PWA. `curl --resolve` para IP do GitHub Pages retornou `Server: GitHub.com` e ACAO `*` no HTML e no SW; logo, a origem Pages emite o header e a Cloudflare o repassa no canônico. A borda publicou `Content-Security-Policy-Report-Only` com `connect-src 'self'` extra em `/`; o candidato versionado e a meta aceitam apenas a origem Azure exata. Nenhum fetch local legítimo foi identificado: o probe local do PWA cria imagem sob `img-src 'self'`, enquanto Web Push consulta a Function Azure. Não ampliar `connect-src` sem violação concreta.

## Requisitos verificáveis

| ID | Requisito | Critério no repositório | Dependência remanescente |
| --- | --- | --- | --- |
| S01 | Isolar e classificar 10106, inclusive rota e transporte | Active DAST com Docker `--internal`, sem bindings, egress bloqueado, Azurite e dados sintéticos; registrar resultado e alternativa TLS | Aprovação humana de eventual exceção exata; scan estrito final |
| S02 | Inventariar CORS e tratar 10098 | Regra `cors-html` limitada aos cinco recursos observados e três variantes `index.html`; testes impedem ampliar a JSON/Markdown/JS/PDF/vCard/Azure | Inspecionar regra existente, aplicar `Remove` e homologar consumidores na Cloudflare |
| S03 | Preparar cinco classes CSP | Meta e política HTTP equivalentes salvo `frame-ancestors 'none'` em header; gerador imprime filtros e valores literais; navegador verifica Report-Only e enforcement | Corrigir valor RO Azure no painel e promover classes uma a uma |
| S04 | Preservar controles aceitos | XFO, nosniff, Permissions mínima, Referrer atual, HSTS 300, cache Standard/Respect Existing Headers, Trusted Types e Rocket Loader desligado durante homologação | Confirmar nomes, estados, ordem e quota no painel; aprovar HSTS gradual |
| S05 | Regredir contratos do site/backend | ZAP unitário, .NET, PWA/SW/Push/WebMCP, SEO, i18n, acessibilidade, borda, PS 5.1 e diff | Gates do PR e homologação física após merge |

## Inventário de consumidores cross-origin

| Recurso | Consumidor versionado e modo | Necessidade de ACAO no navegador |
| --- | --- | --- |
| HTML institucional, currículos e publicações | Navegação, links e fetch do SW na própria origem; importadores de artigos usam APIs externas e publicam HTML estático | Nenhuma encontrada; o filtro desta entrega cobre apenas as três publicações alertadas e variantes explícitas |
| `/site.webmanifest`, ícones e screenshots | `<link rel=manifest>` e URLs relativas à própria origem; instalação PWA local | Nenhuma encontrada no produto; validar Chrome/Firefox/WebKit e instalação real antes da remoção |
| `/sw.js` | `navigator.serviceWorker.register` na própria origem e atualização do SW | Nenhuma encontrada no produto; Service Worker não pode controlar origem alheia; validar atualização/offline |
| Web Push | Browser na origem canônica acessa Function Azure com CORS nativo de origem exata; URLs de clique são navegação | ACAO da Function é necessário e fica fora desta mudança; ACAO do site não é necessário para o fluxo versionado |
| WebMCP | Módulos JS/MJS locais, dados públicos compilados, sem fetch externo | Nenhuma para o fluxo versionado; módulos/JS permanecem fora do filtro para consumidores externos |
| Feeds, JSON, Markdown e recursos para agentes | Leitores/importadores externos e agentes podem solicitar texto ou usar `fetch` cross-origin | Preservar ACAO da origem; não incluir no filtro |
| PDFs e vCards | Links de download e leitores externos | Preservar ACAO; não incluir no filtro |

Este inventário cobre consumidores **versionados**, não demonstra ausência universal de terceiros. Por isso a aplicação e o smoke cross-origin das oito rotas são gates manuais. Se um consumidor legítimo concreto depender de ACAO, retirar somente seu caminho do filtro e reabrir a decisão; não adicionar exceção ZAP sem aprovação.

## Classificação e decisão

| Pendência | Classe | Decisão técnica |
| --- | --- | --- |
| Gerador CORS antes amplo e sem PWA/variantes | Código | Restringir ao conjunto exato de oito caminhos; manter `enabled=false` como proposta até ação manual |
| Comparação PS de CORS em todas as páginas HTML | Código | Comparar somente caminhos da regra candidata, incluindo manifest e SW |
| Teste CSP sem enforcement e redirect | Código | Cobrir cinco classes em Report-Only e enforcement local; testar navegação de `/pt-br/` |
| 10106 em HTTP interno | Aprovação humana | A regra identifica o transporte de `http://dast-stack:80` na rede isolada; esse teste não avalia o TLS do backend público e não demonstrou defeito público. TLS artificial mascararia a superfície e acrescentaria CA/proxy. Manter Medium não aceito; exceção exata proposta na SDD anterior, sem inseri-la |
| 10055-13/10038-3 e `connect-src 'self'` extra | Cloudflare e homologação externa | Corrigir header RO para candidato versionado; testar e promover header enforcement com `frame-ancestors` por classe |
| 10098 no Pages canônico | Cloudflare e homologação externa | `Remove` seletivo na regra existente; origem Pages direta continuará com ACAO |
| HSTS, Referrer, Permissions, Rocket Loader, cache | Cloudflare e homologação externa | Preservar valores observados, inspecionar painel e promover HSTS só com aprovação; nenhuma inconsistência de código comprovada |
| `10035` Low no backend Azure | Aprovação humana específica de Azure | HSTS ausente nas duas rotas de leitura do scan anterior; requer avaliar HTTPS-only/host e política do serviço, fora da Cloudflare e sem mudar CORS ou Function nesta entrega. Não declarar resolvido |

## Execução e aceite

1. Rodar testes de contrato e browser nos três motores, PowerShell 5.1 e testes pertinentes. O active DAST só usa o subcomando `active`, sem URL pública, e artifacts sanitizados fora do checkout.
2. Revisar `git diff`, `git diff --check`, classificação da informação e sitemap. Como este diff altera apenas política, gerador, testes e documentação de manutenção, não atualizar `lastmod`.
3. Após PR e merge autorizados, seguir [runbook manual](../security/cloudflare-final-runbook.md). Cada promoção exige GET/HEAD, browser e rollback por regra. O run estrito dos três alvos só ocorre depois da borda e da decisão humana sobre 10106.

Aceite técnico do repositório não equivale a ausência de Medium em produção. As issues #269 e #311 permanecem abertas até promoção da borda, decisão sobre 10106 e DAST estrito com cobertura completa e sem `ERROR`.

## Verificações locais desta revisão

Passaram: 39 testes unitários ZAP, 160 testes .NET, 26 testes SEO, seis testes de serviços, 22 de WebMCP, 41 de PWA/SW, quatro estados PWA, 41 Web Push em Node e 27 em Python, oito de revisão PWA, seis contratos de borda, parser PowerShell 5.1, i18n, E2E da biblioteca offline em Chromium, CSP das cinco classes em RO/enforcement nos três motores, 562 verificações de adaptações de acessibilidade e 248 verificações responsivas/teclado em 28 páginas e seis larguras. A primeira tentativa concorrente das duas suítes visuais falhou em imagem/texto; ambas passaram isoladamente, sem alteração das páginas. `sync-seo.py` e seu teste passaram, sem diff em `sitemap.xml`; `git diff --check` passou. O DAST passivo e o ativo isolado tiveram cobertura completa, com os alertas residuais registrados na matriz. Gates do PR e homologação física ainda dependem do GitHub e do mantenedor.
