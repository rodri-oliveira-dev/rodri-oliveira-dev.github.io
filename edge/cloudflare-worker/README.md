# Worker de preparação do gateway (#359)

O `wrangler.jsonc` declara três Workers isolados (`dev`, `staging`, `production`), sem rota, `workers.dev` ou Version/Preview URLs. Cada ambiente tem três namespaces numéricos de rate limiting distintos: configuração 60/min, inscrição 4/min e revogação 8/min, valores provisórios da [spec #358](../../docs/specs/issue-358-cloudflare-edge-api-gateway-baseline.md). O binding é aproximado e local a cada PoP; a proteção Cosmos existente continua necessária. O entrypoint atual responde sempre 503 sem upstream e será substituído na #360. Nenhum ambiente é publicado nesta issue.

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

O dry-run prova apenas que a configuração e o bundle são aceitos pelo Wrangler local. Ele não prova disponibilidade de quota, token, widget, DNS/proxy, rota, fail mode efetivo, secrets, autenticação Azure ou segurança do gateway final. Fontes consultadas em 09/12/2026: [Wrangler environments](https://developers.cloudflare.com/workers/wrangler/environments/), [configuração](https://developers.cloudflare.com/workers/wrangler/configuration/), [dry-run](https://developers.cloudflare.com/workers/wrangler/commands/workers/), [rate limiting](https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/) e [permissões](https://developers.cloudflare.com/workers/authorization/workers/).
