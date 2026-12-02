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

Cada linha corresponde a uma entrada sanitizada do run. `M`, `L` e `I` são as gravidades originais. O estado e a decisão técnica vêm da matriz por regra acima; confiança, subregra, método exato e evidência HTTP permanecem **não verificados em todas as linhas**. `F` = frontend público, `B` = backend público, `T` = host de teste isolado. A rota de inscrição sintética é omitida conforme a política de minimização de informação; não há exceção que dependa de publicar seu caminho.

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
| Z19 | T | 10106 | M | rota sintética omitida | harness isolado; aprovação pendente |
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
