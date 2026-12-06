# Triagem OWASP ZAP — baseline sanitizada

Data: 2026-12-02 (UTC). Origem: [run manual 46795933203](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46795933203), SHA `ce81ad80d54edd0a2f93d4adc7d64f91f19e8d0d`, ZAP 2.17.1, imagem fixada por digest no [workflow](../../.github/workflows/owasp-zap.yml). Os quatro artifacts sanitizados estavam disponíveis, não expirados (validade até 2026-12-09 UTC). Os manifests registram cobertura completa: frontend 28 GET, backend público 8 GET/OPTIONS e host efêmero 1.950 respostas/requisições. Estado agregado `ALERTS`, manual informativo (`strictAlerts=false`): **19 Medium, 14 Low, 14 Informational, zero High**. São ocorrências de scanner, não 47 vulnerabilidades confirmadas. O PR #270 alterou o frontend após esse SHA; a baseline não valida seu candidato nem o ambiente atual.

Fonte dos alertas: `dast-frontend/alerts.json`, `dast-backend/alerts.json`, `dast-active/alerts.json` do run, sem copiar os artifacts para o repositório. O sanitizador preservou apenas `ruleId`, gravidade, alvo, caminho e `accepted=false`; **subregra, confiança, evidência HTTP, método por alerta, versão individual de add-ons e payload não foram preservados**. Portanto, os campos são `não verificado` para cada linha abaixo. Nos alvos públicos, o método conhecido é apenas o escopo do probe (GET ou GET/OPTIONS), não a requisição que gerou cada alerta. Nenhuma exceção foi aprovada; allowlist permanece vazia. Responsável proposto por reavaliação: mantenedor do repositório; data proposta: antes de uma decisão de aceite da #269, sem prazo de exceção aprovado.

## Matriz por regra e decisão técnica

| Regra oficial / ocorrências | Causa indicada e evidência disponível | Classificação, risco efetivo e controle | Correção, teste, dependência e estado |
| --- | --- | --- | --- |
| [10055 CSP](https://www.zaproxy.org/docs/alerts/10055/) — 5 frontend Medium | O ID cobre várias subregras; o artifact não diz qual. As cinco rotas possuem CSP via meta no código. | **Não verificado** como vulnerabilidade específica. Trusted Types e DOM seguro do PR #270 reduzem exposição, mas meta não substitui header. | Obter subregra e resposta sanitizada numa execução autorizada; não afrouxar CSP. Se depender de header, #202/edge e aprovação humana. Nenhuma correção de código justificada ainda. |
| [10038 CSP header ausente](https://www.zaproxy.org/docs/alerts/10038/) — 3 currículos Medium | As três rotas declaram CSP limitada via meta; amostra pública HEAD/GET de currículo não trouxe header CSP. | **Dependente de infraestrutura**, risco residual de política HTTP ausente. A meta tem alcance distinto; não é falso positivo. | Critério futuro #202: emitir header CSP adequado em todas as três rotas e medir com GET, sem regressão de scripts/estilos. Pendente; nenhum `http-equiv` artificial. |
| [10098 CORS](https://www.zaproxy.org/docs/alerts/10098/) — 5 frontend Medium | Amostra pública de currículo retornou `Access-Control-Allow-Origin: *`; o scanner não preservou headers por rota. | **Parcialmente avaliado**. Conteúdo do Pages é público, sem credenciais no cliente; o header permissivo é real e o risco de leitura de dados privados nessas rotas parece baixo. Não classificar como falso positivo geral. | Conferir exatamente as cinco respostas, métodos e eventuais dados privados na nova execução. Ajustar CORS apenas na camada que controla o header, com aprovação; sem alteração do frontend. #202 se aplicável. |
| [10020 anti-clickjacking](https://www.zaproxy.org/docs/alerts/10020/) — 5 frontend Medium | Amostra pública não trouxe `X-Frame-Options`; `frame-src 'none'` da meta restringe quadros filhos, não quem enquadra a página. | **Dependente de infraestrutura**, risco residual de enquadramento; gravidade efetiva depende de ações possíveis na página. | Critério #202: testar `frame-ancestors` em header CSP e/ou XFO, com prova em navegador, mantendo CSP existente. Pendente de edge e decisão humana. |
| [10106 HTTP Only Site](https://www.zaproxy.org/docs/alerts/10106/) — 1 host ativo Medium | Regra ativa observa HTTP no host de teste em rede Docker `--internal`, sem portas publicadas; produção usa HTTPS. | **Não aplicável à superfície pública; confirmado apenas no harness**. O isolamento reduz exposição, mas o alerta estrito permanece não aceito. | Não alterar TLS/infra do harness nesta entrega. Revalidar isolamento; eventual exceção exata e temporária exige aprovação humana e não pode ser inferida do contexto. |
| [10035 HSTS](https://www.zaproxy.org/docs/alerts/10035/) — 5 frontend + 2 backend Low | Amostra pública do Pages não trouxe HSTS; backend não foi reamostrado por resposta. | **Dependente de header/ambiente**; ausência no Pages observada, backend ainda não verificado. | Medir cada resposta no ambiente publicado; eventual header depende da plataforma/infra e aprovação. #202 para frontend. |
| [10021 X-Content-Type-Options](https://www.zaproxy.org/docs/alerts/10021/) — 5 frontend + 1 backend + 1 host ativo Low | `nosniff` ausente na amostra Pages; detalhes por rota não preservados. | **Parcialmente avaliado**; MIME correto e ausência de conteúdo não confiável nessas páginas reduzem risco, sem eliminar o header faltante. | Verificar `Content-Type` e `nosniff` por rota. Pages/edge: #202; backend/harness: confirmar causa antes de propor alteração isolada. |
| [10027 comentários suspeitos](https://www.zaproxy.org/docs/alerts/10027/) — 1 frontend Info | Caminho `/sw.js`; texto do comentário foi removido do artifact. | **Não verificado**; não há evidência sanitizada suficiente para afirmar exposição sensível ou falso positivo. | Rever comentário concreto em canal seguro na próxima execução; corrigir apenas se houver informação indevida. |
| [10015 cache-control](https://www.zaproxy.org/docs/alerts/10015/) — 5 frontend + 2 backend Info | Amostra Pages usou `Cache-Control: max-age=600`; páginas estáticas são públicas. O cache runtime do PR #270 rejeita respostas privadas/no-store. | **Baixo risco aparente para páginas estáticas; backend não verificado**. Cache HTTP e Cache Storage têm controles diferentes. | Conferir respostas backend e conteúdo das rotas; nenhuma mudança de cache sem causa confirmada. |
| [10050 retrieved from cache](https://www.zaproxy.org/docs/alerts/10050/) — 5 frontend Info | Regra registra uso de cache; artifact não preserva qual camada ou cabeçalho. | **Comportamento do scanner/ambiente a confirmar**; não demonstra vulnerabilidade isoladamente. | Reproduzir e verificar se conteúdo privado foi cacheado; sem evidência de correção necessária. |
| [10104 User Agent Fuzzer](https://www.zaproxy.org/docs/alerts/10104/) — 1 host ativo Info | Regra compara respostas com diferentes User-Agents; diferença concreta ausente do artifact. | **Não verificado**; possível comportamento exclusivo do harness. | Revalidar resposta sanitizada e contratos do host local antes de decidir. |

Os testes de backend da baseline e o preflight do DAST demonstram negação administrativa, registro/revogação sintéticos e bloqueio de egress no host efêmero; não demonstram Easy Auth, Cosmos, Key Vault ou transporte Web Push reais. Não foi confirmada vulnerabilidade de código no backend que autorize alteração nesta entrega. Também não foi fundamentado falso positivo definitivo com os dados disponíveis. Nenhuma regra, threshold, allowlist ou workflow foi flexibilizado.

## Ocorrências rastreadas

Cada linha corresponde a uma entrada sanitizada do run. `M`, `L` e `I` são as gravidades originais. O estado e a decisão técnica vêm da matriz por regra acima; confiança, subregra, método exato e evidência HTTP permanecem **não verificados em todas as linhas**. `F` = frontend público, `B` = backend público, `T` = host de teste isolado. O artifact sanitizado permitiu confirmar o caminho `/api/subscriptions` do alerta 10106. Nenhuma exceção foi aprovada.

| ID | Alvo | Regra | Gravidade | Caminho sanitizado | Estado |
| --- | --- | --- | --- | --- | --- |
| Z01 | F | 10055 | M | `/` | não verificado |
| Z02 | F | 10055 | M | `/en/` | não verificado |
| Z03 | F | 10055 | M | `/en/services/` | não verificado |
| Z04 | F | 10055 | M | `/es/` | não verificado |
| Z05 | F | 10055 | M | `/servicos/` | não verificado |
| Z06 | F | 10038 | M | `/curriculo/` | dependente de infraestrutura |
| Z07 | F | 10038 | M | `/en/resume/` | dependente de infraestrutura |
| Z08 | F | 10038 | M | `/es/curriculo/` | dependente de infraestrutura |
| Z09 | F | 10098 | M | `/` | parcialmente avaliado |
| Z10 | F | 10098 | M | `/curriculo/` | parcialmente avaliado |
| Z11 | F | 10098 | M | `/en/` | parcialmente avaliado |
| Z12 | F | 10098 | M | `/es/` | parcialmente avaliado |
| Z13 | F | 10098 | M | `/es/curriculo/` | parcialmente avaliado |
| Z14 | F | 10020 | M | `/` | dependente de infraestrutura |
| Z15 | F | 10020 | M | `/curriculo/` | dependente de infraestrutura |
| Z16 | F | 10020 | M | `/en/` | dependente de infraestrutura |
| Z17 | F | 10020 | M | `/es/` | dependente de infraestrutura |
| Z18 | F | 10020 | M | `/es/curriculo/` | dependente de infraestrutura |
| Z19 | T | 10106 | M | `/api/subscriptions` | harness isolado; aprovação pendente |
| Z20 | F | 10035 | L | `/` | dependente de infraestrutura |
| Z21 | F | 10035 | L | `/curriculo/` | dependente de infraestrutura |
| Z22 | F | 10035 | L | `/en/` | dependente de infraestrutura |
| Z23 | F | 10035 | L | `/en/services/` | dependente de infraestrutura |
| Z24 | F | 10035 | L | `/es/` | dependente de infraestrutura |
| Z25 | F | 10021 | L | `/` | parcialmente avaliado |
| Z26 | F | 10021 | L | `/curriculo/` | parcialmente avaliado |
| Z27 | F | 10021 | L | `/en/` | parcialmente avaliado |
| Z28 | F | 10021 | L | `/en/services/` | parcialmente avaliado |
| Z29 | F | 10021 | L | `/es/` | parcialmente avaliado |
| Z30 | F | 10027 | I | `/sw.js` | não verificado |
| Z31 | F | 10015 | I | `/` | baixo risco aparente |
| Z32 | F | 10015 | I | `/curriculo/` | baixo risco aparente |
| Z33 | F | 10015 | I | `/en/` | baixo risco aparente |
| Z34 | F | 10015 | I | `/es/` | baixo risco aparente |
| Z35 | F | 10015 | I | `/es/curriculo/` | baixo risco aparente |
| Z36 | F | 10050 | I | `/` | comportamento a confirmar |
| Z37 | F | 10050 | I | `/curriculo/` | comportamento a confirmar |
| Z38 | F | 10050 | I | `/en/` | comportamento a confirmar |
| Z39 | F | 10050 | I | `/en/services/` | comportamento a confirmar |
| Z40 | F | 10050 | I | `/es/` | comportamento a confirmar |
| Z41 | B | 10035 | L | `/api/health` | ambiente não verificado |
| Z42 | B | 10035 | L | `/api/web-push/config` | ambiente não verificado |
| Z43 | B | 10021 | L | `/api/health` | ambiente não verificado |
| Z44 | B | 10015 | I | `/api/health` | ambiente não verificado |
| Z45 | B | 10015 | I | `/api/web-push/config` | ambiente não verificado |
| Z46 | T | 10021 | L | `/api/health` sintético | harness isolado; não verificado |
| Z47 | T | 10104 | I | rota sintética omitida | harness isolado; não verificado |

## Próxima evidência e risco residual

A #269 exige nova execução **manual e estrita** (`fail_on_alerts=true`) nos três alvos em `main`, após a publicação apropriada do candidato. Até então, a execução histórica não prova ausência de High/Medium na versão atual. O workflow só admite `main`; não foi disparado novamente por esta entrega. `ALERTS` esperados não são `ERROR`, mas nenhum Medium está aceito. Para confirmar causas e propor correções ou exceções, coletar em canal controlado os identificadores de subregra, confiança e headers/evidência sanitizada por ocorrência, sem publicar payloads, capacidades ou dados pessoais. Repetir o inventário de rotas e métodos, conferir cobertura e preservar os limites de tráfego e isolamento do active scan.

Riscos residuais principais: headers HTTP ausentes ou permissivos no Pages, classificação ainda incompleta das regras 10055/10098, e HTTP intencional no harness que bloqueia o modo estrito até decisão humana específica. Nenhuma aceitação formal foi registrada. Para #202, critério futuro verificável: header CSP com `frame-ancestors`, anti-clickjacking, HSTS, `nosniff` e demais headers aplicáveis em cada rota publicada, com teste GET/HEAD e navegador; avaliar CORS por conteúdo e não por regra genérica. Implementação de edge/DNS ou aprovação de exceção não está autorizada aqui.

## Revalidação separada em 04/12/2026

A matriz Z01–Z47 acima conserva a baseline completa original, sem reescrever as ocorrências históricas. A baseline frontend posterior de 45 ocorrências (24 Medium, 10 Low, 11 Informational) é outra execução; não deve ser somada à de 47. Nova coleta local informativa em `main` antes desta branch: frontend canônico 28 GET, 33 alertas (16 Medium, 17 Informational); backend público 8 GET/OPTIONS, 5 alertas (3 Low, 2 Informational); ativo efêmero 1.950 respostas, 4 alertas (1 Medium, 3 Informational). Total 42 (17 Medium, 3 Low, 22 Informational, zero High). Cobertura completa nas três superfícies. O probe frontend confirmou separadamente HTTP 301 exato para HTTPS e não seguiu o redirect. A coleta não substitui o DAST estrito pós-merge.

| Regra e alvo atual | Ocorrências | Disposição e evidência | Próxima ação |
| --- | ---: | --- | --- |
| 10055-13 frontend, homepages e dois currículos | 5 M | **Dependente de configuração manual**: `frame-ancestors` ausente na política meta efetiva; Report-Only HTTP não bloqueia framing. XFO DENY já foi comprovado em HTTP, mas não torna a CSP completa. | Homologar e promover enforcement por classe após teste real, preservando a meta. |
| 10055-4/-5/-6 frontend, três currículos | 9 M | **Dependente de configuração manual**: meta dos currículos declara apenas worker/Trusted Types; ZAP identifica diretivas sem restrição, equivalentes a wildcard/unsafe inline. Candidato de header completo existe somente em Report-Only ou nem aparece nas amostras de currículo. | Validar header candidato em navegador e emitir enforcement completo, sem `unsafe-inline`/`unsafe-eval`. |
| 10098 frontend, `/site.webmanifest` e `/sw.js` | 2 M | **Comportamento esperado com risco residual**: ACAO `*` observado em recursos públicos sem credenciais; consumidores cross-origin não estão inventariados. Não há prova de acesso a dados privados. | Avaliar consumidores. Se o proprietário aceitar o risco, propor exceções **separadas** para cada caminho exato, com regra 10098, alvo frontend, responsável e expiração; nenhuma foi adicionada. |
| 10038-3 frontend, cinco rotas | 5 I | **Pendente de evidência após enforcement**: CSP Report-Only observada, mas ausência de header enforcement permanece. | Repetir ZAP após promoção; não declarar corrigido. |
| 10027 frontend, `/sw.js` | 2 I | **Pendente de evidência**: comentário apontado não foi retido pelo artifact sanitizado; revisão do código não revelou segredo nesta coleta. | Revisar referência sanitizada em execução final; remover comentário apenas se confirmado inadequado. |
| 10015/10050 frontend | 5 I + 5 I | **Comportamento esperado fundamentado** para páginas públicas cacheáveis, sem dados de usuário; cache e MIME foram amostrados. | Preservar cache Standard/Respect Existing Headers e verificar publicação entre releases. |
| 10035 backend público | 2 L | **Dependente de configuração manual da plataforma Azure**: HSTS ausente em `/api/health` e `/api/web-push/config`; não é defeito da Cloudflare. | Avaliar ajuste do frontend Azure/host com autorização específica; não alterar CORS. |
| 10021 backend público, `/api/health` | 1 L | **Defeito de código** corrigido nesta branch com `nosniff`, `no-store` e `Referrer-Policy`; teste de handler passou e o ativo local não reproduziu 10021. O público continua sem o header até release. | Comprovar por GET público após deploy autorizado. |
| 10015 backend público | 2 I | **Comportamento esperado/risco baixo**: o endpoint de configuração já usa `no-store`; saúde usa `no-store` após esta branch. | Reavaliar após release, sem aceitar como vulnerabilidade isolada. |
| 10106 ativo, `/api/subscriptions` | 1 M | **Candidato a exceção específica**: HTTP é interno ao Docker, sem portas publicadas, com egress bloqueado e dependências sintéticas. O alerta persistiu. TLS por proxy local mudaria a superfície e exigiria CA/imagem extra; não há correção de código de produção. | Decisão humana sobre exceção exata da SDD (`expires=2027-01-04`); strict permanece bloqueado sem ela. |
| 10104 ativo, `/api/subscriptions` | 3 I | **Comportamento do scanner a reavaliar**: variação por User-Agent em handler sintético, sem evidência de efeito real de negócio nos artifacts sanitizados. | Comparar com novo DAST; manter registrado. |

O frontend publicado já comprovou XFO DENY, `nosniff`, Referrer `strict-origin-when-cross-origin`, Permissions `camera=(), microphone=(), geolocation=()` e HSTS `max-age=300` nas respostas amostradas, por isso os Low históricos de headers do frontend não reapareceram. A CSP Report-Only com Azure diverge do JSON por `connect-src 'self'` em `/` e `/notificacoes/`; os testes de navegador das 11 rotas em Chromium, Firefox e WebKit não reproduziram bloqueio legítimo. O relatório completo de borda registrou 104 respostas HTTPS, dez redirects e duas provas TLS, 956 PASS, 155 PENDENTE e quatro FAIL, todos de divergência CSP nessas duas rotas. As 30 rotas HTML listadas não emitiram ACAO nas amostras, mas 27 variantes `/index.html` emitiram; estado do painel e consumidores seguem pendentes. A origem GitHub Pages direta não recebe os headers Cloudflare e deve ser avaliada separadamente no rollback, sem substituir o canônico no DAST.

Referências de subregras: [10055-13](https://www.zaproxy.org/docs/alerts/10055-13/), [10055-4](https://www.zaproxy.org/docs/alerts/10055-4/), [10055-5](https://www.zaproxy.org/docs/alerts/10055-5/), [10055-6](https://www.zaproxy.org/docs/alerts/10055-6/) e [10106](https://www.zaproxy.org/docs/alerts/10106/). O resultado ZAP é uma indicação técnica; a classificação acima depende do contexto de cada superfície e da evidência HTTP observada.

## Run estrito 47647987659 e correção de código — 06/12/2026

Esta execução (`97e7970`) é outra baseline. Os artifacts sanitizados `dast-frontend/{alerts,coverage,manifest}.json` e `dast-backend/{alerts,coverage,manifest}.json` foram lidos fora do checkout. O frontend cobriu 31 GET, 31 caminhos e registrou 36 ocorrências (19 Medium, 17 Informational), com `ALERTS`; o backend cobriu oito GET/OPTIONS e registrou quatro ocorrências Low/Informational, com `PASS`. O alvo ativo foi `SKIPPED`. O artifact não preservou os valores concretos dos cabeçalhos nem a evidência das instâncias CSP/CORS, portanto o sub-ID e a rota são fatos do relatório, enquanto a diretiva exata e o cabeçalho são corroborados separadamente pela documentação oficial e por GET canônico.

| Regra | Rotas do run | Causa e disposição nesta branch |
| --- | --- | --- |
| 10055-4/-5/-6 | Três currículos; nove Medium | A meta anterior só declarava `worker-src`/Trusted Types, deixando `connect-src`, `script-src` e `style-src` sem restrição efetiva. A meta agora impõe as mesmas diretivas completas do candidato HTTP, sem wildcard, `unsafe-inline` ou `unsafe-eval`. Não havia script executável, handler ou estilo inline no HTML; o JSON-LD é dado estruturado inerte. A geração do PDF passou a carregar o CSS vinculado sob a CSP. Correção de código local; confirmação em produção depende de publicação e novo ZAP. |
| 10055-13 | `/`, `/curriculo/`, `/en/`, `/en/resume/`, `/es/`; cinco Medium | A subregra oficial aponta `frame-ancestors`, sem fallback. Essa diretiva não funciona em meta; o candidato HTTP já contém `frame-ancestors 'none'`, mas as rotas amostradas não recebem enforcement. Depende de promoção manual da regra Cloudflare após homologação. XFO `DENY` já foi observado, sem substituir a disposição da CSP. |
| 10098 | `/publicacoes/`, `/en/publications/`, `/es/publicaciones/`, `/site.webmanifest`, `/sw.js`; cinco Medium | GET canônico confirmou ACAO `*` nessas cinco respostas, sem credenciais ou dados privados observados. Não há header CORS emitido pelo código HTML/JS; a origem Pages ou a borda controla a resposta. A remoção seletiva das três páginas requer inventário de consumidores. Manifest e SW exigem avaliação separada de consumidores cross-origin. Nenhuma alteração global foi aplicada. |

Os cinco `10038-3` Informational indicam Report-Only nas páginas institucionais, sem enforcement; `10027` (dois comentários no SW), `10015` e `10050` permanecem Informational. O backend apresenta dois `10035-1` Low de HSTS e dois `10015` Informational de cache. Não há evidência neste run de novo defeito de código backend. A matriz histórica de 02/12 e o ativo de 04/12 permanecem distintos deste run.

Fontes oficiais consultadas: [10055-4](https://www.zaproxy.org/docs/alerts/10055-4/), [10055-5](https://www.zaproxy.org/docs/alerts/10055-5/), [10055-6](https://www.zaproxy.org/docs/alerts/10055-6/), [10055-13](https://www.zaproxy.org/docs/alerts/10055-13/), [10098](https://www.zaproxy.org/docs/alerts/10098/) e [MDN frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors). A orientação [Modern Web Guidance: Secure external subresources](https://developer.chrome.com/docs/modern-web-guidance/guides/security/secure-external-subresources) foi revisada em 06/12/2026. Nenhuma API experimental foi introduzida.

Uma verificação passiva local adicional usou ZAP 2.17.1 em contêiner com API exposta apenas em `127.0.0.1` e três GET diretos, sem spider nem active scan, contra um servidor estático local. Após a fila passiva zerar, os alertas `10055-4/-5/-6` não apareceram nos currículos; `10055-13` apareceu nas três rotas porque o servidor local não emite `frame-ancestors` por header. O ambiente local não emite ACAO e não valida a regra Cloudflare. Isso demonstra o comportamento dos artefatos alterados, não a eliminação de alertas em produção.
