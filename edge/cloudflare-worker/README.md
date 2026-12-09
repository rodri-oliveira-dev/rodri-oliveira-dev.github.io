# Worker API Gateway (#360)

O `wrangler.jsonc` declara três Workers isolados (`dev`, `staging`, `production`), sem rota, `workers.dev` ou Version/Preview URLs. O entrypoint TypeScript implementa o [contrato HTTP da #360](../../docs/specs/issue-360-cloudflare-worker-http-gateway.md) para `GET /api/web-push/config`, `POST /api/subscriptions` e `DELETE /api/subscriptions`. As demais rotas e métodos são negados. Nenhum ambiente foi publicado ou ligado à rota nesta etapa.

O upstream é uma origem HTTPS constante no código, correspondente à Function versionada no frontend atual. O Worker constrói os três caminhos permitidos; não usa URL, `Host`, query, `Origin` ou headers do cliente para escolher o destino. A resposta pública contém apenas os campos do contrato Web Push, `X-Correlation-Id` aleatório e headers seguros com `Cache-Control: no-store`. Erros do upstream são reduzidos a códigos estáveis. O corpo de entrada e a resposta são lidos com limites de tamanho.

**Gate operacional:** a #361 implementa token Entra de aplicação e chave individual por Function, mas a prova em Azure isolado e a transição dos clientes legados ainda são necessárias antes de ativar a rota. Consulte o [contrato de autenticação](../../docs/specs/issue-361-cloudflare-azure-origin-authentication.md). A #362 aplicará os bindings de limite e Turnstile; os valores 60/4/8 por minuto continuam provisórios e **não são usados pelo handler nesta etapa**. O hostname Azure direto, PWA antigo e o host GitHub Pages continuam fora da cobertura do Worker. A ADR 0040 permanece `Proposed`.

## Ownership e bootstrap manual

- **Painel Cloudflare, operador:** conferir plano Free, quotas reais e nomes/namespaces não utilizados. Seguir `turnstile-policy.json`: widget **Managed** de produção com hostname exato `rodrioliveira.com`, sem *any hostname* ou pre-clearance; dev usa [chaves de teste oficiais](https://developers.cloudflare.com/turnstile/troubleshooting/testing/) e staging só recebe widget próprio após aprovação de hostname controlado. Nunca compartilhar o widget de produção com dev/staging. Free: até 20 widgets e dez hostnames por widget; confirmar a ocupação real antes de criar.
- **Painel Cloudflare, operador:** criar os Workers vazios com os nomes declarados e negar `workers.dev` e Version URLs. A criação inicial exige papel Workers Admin no escopo do produto; o pipeline não recebe Admin. Conferir que o entrypoint de produção permanece sem rota durante preparação. O script de negação pode ser publicado somente em etapa autorizada posterior.
- **Painel/secret store privado, operador:** adicionar por ambiente `TURNSTILE_SECRET`, `ENTRA_CLIENT_SECRET` e demais credenciais definidas nas etapas #360/#361 como Worker secrets, nunca como `vars`, `.dev.vars` versionado, Terraform variable/State, workflow literal ou argumento de CLI. A sitekey é pública, mas seu valor efetivo não é necessário nesta entrega; registrar a associação com o widget no inventário privado. Rotacionar sem imprimir valores. O contrato de nomes definitivo pertence à implementação #360/#361.
- **Publicação automatizada futura:** usar **API Token account-owned** com papel **Individual Worker > Editor** apenas no Worker existente do ambiente que será publicado. [Cloudflare confirma](https://developers.cloudflare.com/workers/authorization/workers/) que Editor pode fazer deploy e gerir secrets do Worker existente; criar Worker requer Admin e mudar rota exige também `Zone > Workers Routes > Write`. O token do pipeline **não** recebe Admin, Routes Write, DNS, Zone Settings, KV, R2, Turnstile Sites Write, Billing ou Global API Key. Um token separado por ambiente, com expiração e rotação, fica em GitHub Environment protegido como `CLOUDFLARE_API_TOKEN`; `CLOUDFLARE_ACCOUNT_ID` também vem do Environment privado, sem valor no repositório. O workflow de deploy e a aprovação são assunto da #364.
- **Rota:** Terraform é o único dono da Route. Não adicionar `route`/`routes` ao Wrangler nem clicar em *Add route* fora do procedimento de migração de ownership. A ativação futura usa outro token temporário e autorização operacional, conforme o [root Terraform](../../infra/terraform/cloudflare-edge/README.md).

Os IDs de namespace no `wrangler.jsonc` são escolhas locais, não IDs emitidos pela Cloudflare. Antes de qualquer deploy, confirmar no inventário privado que não colidem com bindings de outros Workers na mesma conta; IDs iguais compartilham contadores por localização. Se houver colisão, mudar os três IDs do ambiente afetado, repetir testes e revisar o diff. `ratelimits` e `vars` são não herdáveis entre environments, por isso estão declarados em cada um. Não usar WAF/rate limit Ruleset nesta etapa: a quota/ordem da #311 não está comprovada e o binding atende à necessidade inicial sem ocupar Transform Rules nem alterar regras alheias. A decisão de limites efetivos e chave de discriminação pertence à #362.

## Validação local sem publicação

Dependência exata `wrangler@4.172.1` no lockfile. Instalar com `npm ci --ignore-scripts` após revisão do pacote; os comandos abaixo compilam localmente e não chamam a API Cloudflare. Não usar `--temporary`, `wrangler login`, `deploy` sem `--dry-run`, `secret put` ou `terraform apply` nesta issue.

```text
cd edge/cloudflare-worker
npm ci --ignore-scripts
npm run check
npm run dry-run:dev
npm run dry-run:staging
npm run dry-run:production
```

O dry-run prova apenas que a configuração e o bundle são aceitos pelo Wrangler local. Ele não prova disponibilidade de quota, token, widget, DNS/proxy, rota, fail mode efetivo, secrets, autenticação Azure ou segurança do gateway final. Para reproduzir os testes locais, `npm ci --ignore-scripts --no-audit --no-fund`, `npm run check` e `npm run bench`. `check` executa ESLint, TypeScript, build local via dry-run e testes Node/Miniflare com upstream isolado. `bench` mede uma referência sintética, a configuração no gateway com origem mockada e a negação de rota no mesmo processo Node; não mede Cloudflare, Azure ou latência de rede. A suite Miniflare não envia tráfego externo. O runtime Miniflare reescreve o `Host` e intercepta requisições com `Origin`; os testes de CORS invocam o handler diretamente.

Fontes oficiais consultadas em 09/12/2026: [Workers Fetch API](https://developers.cloudflare.com/workers/runtime-apis/fetch/) (`cache: no-store`, redirect manual), [testes Workers](https://developers.cloudflare.com/workers/testing/) e [Miniflare](https://developers.cloudflare.com/workers/testing/miniflare/). O Miniflare v5 instalado usa `workers[].config` e `dev.outboundService` para simular a origem; exemplos antigos com `createFetchMock` não se aplicam a esta versão.
