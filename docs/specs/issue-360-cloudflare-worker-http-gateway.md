# #360 — Worker API Gateway e contrato HTTP

Implementação local na branch `feature/cloudflare-edge-api-gateway`, dependente das entregas #358 (`ff292ff0f19df483e9d29cae3df0b954250b6388`) e #359 (`1f98af1bce68922cb0710cff713b24adc585974b`). A [ADR 0040](../adr/0040-propor-gateway-edge-para-web-push.md) foi aceita em 10/12/2026, sem autorizar cutover. Na revisão inicial desta implementação, nenhuma rota, script, secret ou regra havia sido ativada na conta Cloudflare.

## Contrato executado

| Entrada canônica | Corpo aceito | Saída aceita | Falha local |
| --- | --- | --- | --- |
| `GET /api/web-push/config` | nenhum | 200 JSON `{enabled:false}` ou `{enabled:true,vapidPublicKey}` | 404/405 para rota/método, 400 para query/corpo, 503 para upstream inválido |
| `POST /api/subscriptions` | JSON exato de inscrição, até 8192 bytes | 201 com ID, duas capacidades e expiração; 202 sem corpo para duplicata | 400/413/415 antes do upstream, 503 em falha de transporte |
| `DELETE /api/subscriptions` | JSON `{subscriptionId,capability}`, até 512 bytes | 202 sem corpo, idempotente | 400/413/415 antes do upstream, 503 em falha de transporte |

O Worker usa somente HTTPS e origem canônica. Query strings, caminhos percent-encoded, backslash, segmentos inesperados, caminhos administrativos e métodos fora da tabela não são encaminhados. O parser de URL da plataforma pode normalizar segmentos `.`/`..` antes do handler receber a requisição; mesmo nesse caso, o Worker nunca concatena o caminho original ao upstream. O destino e os caminhos são constantes. Headers do visitante, inclusive `Authorization`, `Cookie`, `CF-Connecting-IP`, `X-Forwarded-*` e `Host`, não são copiados. O header `Host` da subrequisição é gerado pelo runtime para a origem fixa. `OPTIONS` é local, restrito à origem canônica, métodos e `Content-Type` da rota; sem fetch.

O upstream tem timeout de 6 s, `redirect: manual` e `cache: no-store`. Qualquer 3xx é indisponibilidade 503 sem seguir `Location`; falhas de rede, timeout, resposta excessiva, JSON fora de schema, status inesperado ou 5xx também viram 503. Erros 400/403/413/415/429 conhecidos são mapeados para JSON `{code}`; 429 só repassa `Retry-After` decimal curto. Respostas nunca copiam `Set-Cookie`, `Location`, cabeçalhos administrativos ou corpo de erro da origem. Sucesso 201 retorna apenas os quatro campos esperados; 202 não devolve corpo/capacidade. Toda resposta do handler, inclusive erro e preflight, tem `Cache-Control: no-store`, `nosniff`, `no-referrer` e `X-Correlation-Id` UUID gerado no Worker. A origem recebe somente esse ID e os headers `Accept`/`Content-Type` necessários. O ID fornecido pelo cliente nunca é reutilizado.

## Prova local e limites

`test/gateway.test.mjs` executa o bundle do Wrangler no runtime Miniflare com serviço de saída sintético e sem rede externa. Cobre três rotas válidas, duplicata, negações antes do upstream, payloads excessivos ou malformados, método/rota/query/encoding, tentativa de SSRF no endpoint, spoofing de headers, preflight, redirects, corpo e headers maliciosos do upstream. `test/config.test.mjs` verifica isolamento do Wrangler e negação de rota. Timeout de 6 s e CORS são testados diretamente no handler para controlar o relógio e contornar a interceptação de `Origin` pelo harness local. `npm run bench` executa 200 amostras por cenário no Node local, após 30 de aquecimento; números são comparáveis só no mesmo processo/máquina e não representam Cloudflare ou Azure.

O endpoint Push passa por validação de esquema e host na borda; a Function continua responsável por verificar a chave P-256, consentimento e capacidades. A autenticação do serviço Worker → Azure, fechamento do hostname direto e regras por rota são trabalho da #361; os bindings 60/4/8 e o challenge Turnstile da #362 ainda não são invocados. Até essas etapas, o gateway não oferece proteção operacional contra chamadas diretas à Function. O Worker não deve ser conectado à rota antes da autenticação e dos gates de cutover. Também faltam testes de navegador/PWA, quota real, fail mode de produção, latência e custo reais. Nenhuma credencial foi criada ou usada nesta etapa.

Fontes oficiais consultadas em 09/12/2026: [Fetch API do Workers](https://developers.cloudflare.com/workers/runtime-apis/fetch/), [testing](https://developers.cloudflare.com/workers/testing/) e [Miniflare](https://developers.cloudflare.com/workers/testing/miniflare/). A versão instalada de Miniflare usa a configuração `workers[].config` e `dev.outboundService`; a documentação antiga de `createFetchMock` não corresponde a ela.
