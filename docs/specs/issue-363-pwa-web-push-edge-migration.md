# #363 — PWA Web Push no gateway same-origin

## Contrato implementado

O cliente publicado usa `/api/` relativo no domínio da página. O endpoint efetivo continua restrito a `GET /api/web-push/config` e `POST`/`DELETE /api/subscriptions`, sem credenciais de navegador, sem redirects e com `cache: no-store`. O registro exige um token Turnstile em `X-Turnstile-Token`; o corpo de inscrição e o contrato de revogação não mudam. O token é consumido uma vez em memória antes do prompt de permissão e nunca entra em URL, JSON, IndexedDB ou log da aplicação. Falha ou expiração deixam a ativação indisponível. O cancelamento e a recuperação não dependem de Turnstile.

O widget Managed usa renderização explícita e é carregado somente após a seleção dos dois consentimentos. A interface PT-BR anuncia carregamento, sucesso, expiração, timeout e indisponibilidade em `role=status`, com botão de nova tentativa. A página de gerenciamento continua PT-BR porque a finalidade da inscrição é exclusivamente de artigos PT-BR; os acessos já existentes nas homepages PT/EN/ES permanecem. Não foi criada inscrição em outros idiomas.

O Service Worker ignora todo caminho `/api/` antes de aplicar cache ou fallback offline, inclusive quando uma navegação ou cliente PWA antigo usa esse caminho. A API também devolve `Cache-Control: no-store` no Worker. Sem rede, a resposta não é substituída por uma página offline com aparência de sucesso. A revisão do shell inclui o novo módulo Turnstile, e a navegação de atualização continua controlada pela revisão PWA.

## Política de segurança e #311

A CSP da página `/notificacoes/` permite o script e o iframe apenas de `https://challenges.cloudflare.com`; `connect-src 'self'` cobre o gateway. A origem Azure específica permanece temporariamente em `connect-src` para clientes legados com JavaScript em cache. As demais classes não ganharam esta permissão. A política candidata em `.github/security-edge-policy.json` separa a rota de notificações da classe institucional e conserva `frame-ancestors 'none'`, Trusted Types, HSTS e o filtro CORS exato da #311. O código cria `TrustedScriptURL` apenas para a URL fixa do script Turnstile; não utiliza `unsafe-inline`, `unsafe-eval` ou wildcard. A política candidata segue `proposed`/`enabled:false`; o painel Cloudflare não foi alterado. O header CSP efetivo e a compatibilidade do script real com Trusted Types exigem validação em ambiente controlado antes da ativação.

## Privacidade e versões

O aviso público e o texto de consentimento foram preparados como `1.3.0` para identificar Cloudflare como fornecedor e a possível transferência internacional. O consentimento de notificação e o consentimento específico de transferência seguem separados. A divulgação informa que o widget pode receber IP e sinais de navegador; a aplicação não registra IP bruto, tokens ou dados sensíveis. Termos de fornecedor, retenção própria e enquadramento jurídico precisam de revisão humana antes de habilitar o serviço. O widget não carrega enquanto a configuração pública local está desabilitada.

Gateway e Azure aceitam os pares exatos `1.2.0` e `1.3.0`; rejeitam pares mistos. Clientes instalados com shell antigo podem chamar diretamente a Azure até que essa origem seja fechada conforme #361; manter temporariamente o host Azure específico na CSP não autentica a origem. Após fechamento da origem, esses clientes devem atualizar o PWA. O proprietário aceitou a indisponibilidade e a reinscrição dos próprios dispositivos na revisão de 11/12/2026 da ADR 0040; reconfirmar a titularidade das inscrições legadas imediatamente antes do cutover. Se houver inscrição de terceiro ou de titularidade incerta, a estratégia deve ser reavaliada. A remoção da versão legada, da origem Azure na CSP e da CORS antiga exige decisão revisada, não um mecanismo de coexistência permanente.

## Sequência de implantação futura e rollback

1. Revisar aviso 1.3.0, contrato de fornecedores e parâmetros do widget; confirmar hostname, action `web_push_register`, quotas e configuração fail-closed na conta, sem usar credenciais reais nos testes.
2. Preparar a origem com autenticação Worker→Azure em testes isolados. O pacote atual muda as Functions públicas para `AuthorizationLevel.Function`; essa publicação interrompe clientes antigos. Reconfirmar titularidade exclusiva do proprietário nas inscrições legadas ativas imediatamente antes do Full, aceitar a indisponibilidade na janela e suspender o cutover se surgir inscrição de terceiro ou de titularidade incerta. Não enfraquecer a autenticação da origem.
3. Publicar o Worker produtivo sem rota por despacho manual aprovado; `workers.dev` e preview permanecem desligados, logo isso não comprova HTTP real. O Full publica backend antes de Pages. Ativar Route e CSP candidata sob autorização separada na janela, então validar o caminho real. O site com `/api/` pode devolver 404 até a Route; não encerrar a janela antes de `GET`, `POST` e `DELETE` reais seguros. Validar Chrome/Edge, Firefox, Safari/iOS, instalação e atualização em dispositivos reais.
4. Não restaurar pacote backend anônimo como rollback. Se falhar a migração antes de existir uma revisão autenticada anterior, manter Web Push indisponível e recuperar por roll-forward aprovado, preservando a origem autenticada. A Route deve permanecer enquanto o PWA publicado depender de `/api/`.

## Evidências locais e limites

As entregas anteriores verificadas na branch incluem infraestrutura declarativa sem ativação (`1f98af1`), gateway de rotas fixas (`54f4b47`), autenticação da origem (`22a8c7d`) e rate limiting/Turnstile server-side (`e7094de`), com documentação nos commits seguintes. Os testes desta issue usam mocks, credenciais sintéticas e HTTP local; não demonstram comportamento real da conta Cloudflare, Azure, Siteverify de produção, quota Free, dispositivo iOS instalado ou acessibilidade do iframe real. A interface permanece com `enabled:false` e `turnstileSiteKey:null` até os gates externos. Nenhum deploy, alteração de recursos cloud ou envio real de Web Push integra esta entrega.

Validações locais de 09/12/2026:

| Gate | Resultado | Limite da evidência |
| --- | --- | --- |
| `npm run check` no Worker | lint, typecheck, build dry-run e 26 testes Miniflare aprovados | Sem binding, secret, quota ou origem cloud reais |
| `dotnet build` e `dotnet test` | build sem avisos; 174 testes aprovados | Serviços Azure simulados |
| PWA e Web Push Node | 88 testes aprovados, incluindo não armazenamento de `/api/`, token só no header e cancelamento sem desafio | Simulação de Worker e browser |
| CSP candidata | 6 testes de política; navegador em report e enforce nos três motores, 11 rotas + redirect | Header local sintético, não configuração Cloudflare |
| Interface de notificações | Chromium, Firefox e WebKit: seis larguras e estados de ativação, cancelamento, falhas e desafio simulado; navegação por teclado | PushSubscription e Siteverify simulados |
| Instalação/idiomas/offline | Navegação instalada simulada nos três motores; fallback offline no Chromium | WebKit instalado e iOS reais pendentes |
| Acessibilidade | Pa11y WCAG2AA sem achados em `/notificacoes/` e `/privacidade-web-push/` | Widget de produção e leitor de tela real pendentes |
| Widget público de teste | Sitekey oficial de teste carregou sob CSP/Trusted Types em Chromium local, sem erro de página e sem overflow a 320 px | Não prova widget/hostname de produção |
| SEO e integridade | `sync-seo.py`, testes de sitemap, i18n, serviços, WebMCP, revisão PWA e `git diff --check` aprovados | Não substitui checks remotos do CI |

Referências consultadas em 09/12/2026: [CSP Turnstile](https://developers.cloudflare.com/turnstile/reference/content-security-policy/), [chaves de teste Turnstile](https://developers.cloudflare.com/turnstile/troubleshooting/testing/), [Siteverify](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/) e [Modern Web Guidance — desempenho e cache de Service Workers](https://developer.chrome.com/docs/modern-web-guidance/guides/performance/performance).

## Revisão da exceção CSP — 13/12/2026

O código atual do cliente cria `WebPushApiClient` com `apiBaseUrl: "/api/"`; o Service Worker ignora `/api/` antes do cache. A busca nos recursos executados pelo navegador encontra a origem Azure apenas nas duas CSPs antigas, não em uma chamada de aplicação. O teste de interface agora aborta requisições ao hostname antigo e exige zero chamadas no fluxo local de registro/cancelamento. As CSPs versionadas da home PT-BR e de `/notificacoes/`, e os respectivos candidatos de header, retiram a fonte Azure. A home EN/ES já usa `connect-src 'none'`; a rota de notificações mantém `'self'` para o gateway e os hosts estritos exigidos pelo Turnstile. O nome da regra `csp-institutional-azure` é histórico e não descreve uma permissão remanescente no candidato.

A [homologação operacional da #399](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/399#issuecomment-7674044861) comprovou registro, cancelamento e reinscrição Windows pelo gateway e recebimento visual iPhone após envio administrativo individual. O proprietário dispensou testes visuais adicionais em Windows e Android; eles não foram executados. Essa evidência demonstra o cliente atualizado nesses dispositivos, sem provar que todos os shells legados em cache desapareceram. Um shell antigo pode conservar JavaScript, HTML e CSP próprios e tentar a origem Azure; a origem segue autenticada e o caminho de recuperação/reinscrição permanece documentado na ADR 0040. Não retirar a ponte legada, chaves ou CORS da origem por inferência desta mudança.

A política Cloudflare versionada permanece `enabled:false`; este commit não altera a regra ativa no painel. Antes de trocar o header produtivo, confrontar o valor efetivo da classe `/` e da classe `/notificacoes/` com o gerador no mesmo SHA, verificar `GET` e `HEAD`, Trusted Types, Turnstile e falhas CSP por diretiva nos navegadores suportados, e confirmar que a atualização de um PWA legado preserva cancelamento ou apresenta recuperação explícita. Ausência de telemetria de shells instalados impede afirmar extinção global dos clientes antigos. Se houver requisição legítima bloqueada, manter a regra produtiva e investigar; não reabrir a origem nem ampliar a CSP sem evidência e decisão.

Referências consultadas em 13/12/2026: [CSP do Turnstile](https://developers.cloudflare.com/turnstile/reference/content-security-policy/) (script e iframe em `challenges.cloudflare.com`, `'self'` em `connect-src` para pre-clearance, que não é usado aqui) e [Modern Web Guidance — catálogo de segurança](https://developer.chrome.com/docs/modern-web-guidance/guides) (guia de Connection Allowlists é volátil e não foi adotado). A revisão usa CSP existente, amplamente suportada, sem nova API experimental.
