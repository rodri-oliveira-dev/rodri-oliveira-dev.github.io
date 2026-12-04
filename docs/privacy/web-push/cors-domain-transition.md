# CORS do Web Push na transição de domínio

## Estado e fonte de configuração

O GitHub Pages já atende `https://rodrioliveira.com` por HTTPS. A origem principal do backend permanece no host legado para preservar a transição das inscrições Web Push. No GitHub Environment `terraform-dev`, as **variables** (não Secrets) são:

**Alvo preparado, ainda não aplicado:** `SITE_PUBLIC_ORIGIN=https://rodrioliveira.com` e `SITE_ADDITIONAL_ORIGINS=[]`. A retirada efetiva depende de homologação e aprovação operacional. A decisão do proprietário sobre a compatibilidade das inscrições sob seu controle está no runbook privado; o documento persistido não contém origem, portanto é necessário excluir a possibilidade de inscrições de terceiros antes da retirada antecipada. Não excluir registros automaticamente.

| Variable | Valor atual | Uso |
| --- | --- | --- |
| `SITE_PUBLIC_ORIGIN` | `https://rodri-oliveira-dev.github.io` | Origem principal obrigatória |
| `SITE_ADDITIONAL_ORIGINS` | `["https://rodrioliveira.com"]` | Array JSON com a nova origem aprovada |

`Release and Deploy` passa esses valores a `TF_VAR_site_public_origin` e `TF_VAR_site_additional_origins`. Terraform valida, normaliza caixa, ordena e elimina duplicatas. A lista única configura `Microsoft.Web/sites/config@2024-11-01` (`web.properties.cors.allowedOrigins`, `supportCredentials=false`) e o app setting `Notifications__AllowedOriginsJson`. O runtime valida a lista antes de executar funções públicas; nenhuma origem de produção é embutida como fallback. O tratamento `OPTIONS` e os cabeçalhos pertencem ao host da Azure. A aplicação rejeita um `Origin` não autorizado nas chamadas que chegam ao worker, mas não escreve cabeçalhos CORS.

Terraform e runtime aceitam na configuração somente os hosts exatos legado e `https://rodrioliveira.com`. A release preparatória da issue #202 aplicou a lista dual após Plan protegido; GET ARM de `config/web` e smoke HTTP comprovaram as duas origens e a negativa de origem adversária, sem credenciais. Testes com provider mock e `command = plan` rejeitam `www`, host semelhante e valores fora do contrato. O destino de clique Web Push tem allowlist própria; campanhas já persistidas conservam a URL antiga e o produtor permanece no legado nesta transição.

O `sw.js` publicado antes da preparação da Etapa 04 aceita notificações apenas quando a URL de clique tem a mesma origem do próprio Service Worker. Assim, aceitar um destino novo no backend não comprova entrega a uma inscrição legada: um payload com `rodrioliveira.com` seria descartado por esse worker. O worker atualizado valida os dois hosts e usa a própria origem no clique, mas instalações antigas podem não atualizar. O produtor agora deriva o destino da origem primária validada: com a configuração efetiva legada, mantém o destino legado; com o alvo aprovado, passa ao canônico. Não executar envio real antes dos gates do [runbook PWA](../../pwa-origin-transition-runbook.md). CORS dual não prova compatibilidade de notificações.

Uma chamada sem `Origin`, como cliente HTTP direto, segue o contrato existente: GET da configuração e operações públicas podem ser atendidos se o recurso estiver habilitado; `DELETE` exige capacidade e `POST` conserva consentimento, validação, limites e proteção contra abuso. Preflight pode receber resposta nativa mesmo com as funções de inscrição desligadas; essa resposta não habilita a função ou substitui os kill switches. CORS é uma política de navegador, não um mecanismo de autenticação, autorização ou antiabuso.

## Diagnóstico e validação pós-release

Antes da janela autorizada, inspecionar o plano protegido e exigir **zero delete/replacement**. A alteração esperada é atualização do filho `config/web` e dos app settings do site existente; não há novo recurso, troca de identidade ou State. Após o apply, o job `Verify persisted native CORS contract` compara o GET ARM do filho com as variables. Se falhar, não publicar frontend. Após deploy do pacote, o smoke HTTP testa todas as origens configuradas e uma origem não autorizada antes do build do Pages. Falha do smoke impede a publicação e conserva o rollback de pacote já implementado; Terraform não possui rollback automático.

Para diagnóstico somente leitura de um preflight, usar uma origem efetivamente autorizada:

```sh
az functionapp cors show --name '<FUNCTION_APP_NAME>' --resource-group '<WORKLOAD_RESOURCE_GROUP>'
curl -i -X OPTIONS 'https://<FUNCTION_APP_NAME>.azurewebsites.net/api/subscriptions' \
  -H 'Origin: https://rodri-oliveira-dev.github.io' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

Repetir com `DELETE` e com origem não autorizada. Em ambas as origens permitidas, esperar um único `Access-Control-Allow-Origin` igual ao `Origin`, método solicitado em `Access-Control-Allow-Methods`, `content-type` em `Access-Control-Allow-Headers`, nenhum wildcard e nenhuma permissão de credenciais. Na origem negada, não aceitar `Access-Control-Allow-Origin`. Confirmar o mesmo comportamento para GET `/api/web-push/config`, chave VAPID pública válida quando habilitado, endpoint administrativo inacessível sem token e inscrição/cancelamento em navegador de teste do próprio controlador, sob consentimento aplicável. O smoke automatizado é somente leitura; essa última homologação física é separada e não integra a release automática.

Se a configuração ARM estiver correta e o HTTP divergir, registrar status e nomes dos cabeçalhos sanitizados, consultar logs de host sem dados de inscrição e bloquear a publicação. Verificar configuração efetiva do Flex e encaminhamento do host antes de alterar a responsabilidade CORS. Se o ARM divergir do Terraform, investigar persistência/drift com plano protegido; não editar a Function no portal, não forçar State e não contornar o smoke.

## Inventário para a issue #202

| Categoria | Referências atuais e tratamento futuro |
| --- | --- |
| CORS e origem no backend | `infra/terraform/functions.tf`, `variables.tf`, `NotificationsOptions.cs`, funções públicas, smoke e workflows passam a usar as variables do Environment nesta entrega. |
| VAPID Subject | `Notifications__VapidSubject` no Terraform deriva da origem primária operacional; o default de `WebPushOptions.cs` e o exemplo local apontam ao canônico. Segundo a [RFC 8292](https://www.rfc-editor.org/rfc/rfc8292.html), `sub` é URI de contato, distinta da allowlist CORS. O valor efetivo muda apenas com Plan/Apply protegido; não rotacionar chaves. |
| Destino de notificações e testes | `CampaignCatalog.cs`, `CampaignPersistence.cs` e `ManualPushTests.cs` validam URLs atuais; revisar antes de mudar destinos, sem redirecionamento implícito ou envio de teste real nesta entrega. |
| URLs de artigos | `ArticleCatalog.cs` aceita hosts de plataformas editoriais e tem contratos próprios; revisar se links próprios mudarem, sem aceitar host novo por inferência. |
| SEO e identidade pública | HTML trilíngue, canonical, hreflang, Open Graph/Twitter, JSON-LD, `robots.txt`, `sitemap.xml`, RSS, `llms.txt`, contratos Agent Readiness e vCards contêm URLs atuais; atualizar em conjunto com SEO e lastmod no cutover. |
| PWA e frontend | `manifest.webmanifest`, `sw.js`, scripts de notificações, CSP, caches e armazenamento local dependem da origem. Revisar escopo, instalação, `connect-src` e comportamento de revogação/recadastro. |
| CI e contratos | `deploy-pages.yml`, `deploy-site.yml`, testes, fixtures e scripts de SEO/publicação contêm URLs e bloqueios deliberados. Ajustar depois de aprovar a estratégia de domínio, preservando release completa para alterações protegidas. |

Nenhuma referência acima é motivo para substituição global. O host legado redireciona para o domínio canônico no Pages; os contratos operacionais legados permanecem para a coexistência das inscrições Web Push. `deploy-site.yml` permanece sem acesso Azure e conserva o bloqueio de mudanças protegidas.

## Sequência original da issue #202 e estado atual

Os passos abaixo registram o plano original. A etapa 1 e a configuração de DNS, Pages, TLS e redirecionamentos da etapa 2 foram concluídas na Etapa 07. As validações finais de SEO, PWA e CSP, assim como as etapas seguintes, dependem de seus gates próprios.

1. Aprovar explicitamente uma janela de transição e adicionar `https://rodrioliveira.com` a `SITE_ADDITIONAL_ORIGINS`, mantendo a origem principal atual. Revisar plano e executar release completa protegida; confirmar CORS nas duas origens. Não adicionar a origem futura antes dessa decisão.
2. Configurar e validar o novo domínio, DNS, GitHub Pages, TLS, redirecionamentos, CSP, PWA e SEO conforme plano próprio da #202. Antes de qualquer envio com URL nova, validar na Etapa 04 o comportamento de exibição e clique em Service Workers das duas origens; conferir também as políticas de artigos.
3. Mudar `SITE_PUBLIC_ORIGIN` para a nova origem; manter a antiga apenas na lista adicional durante a coexistência aprovada. Homologar CORS e o backend antes de publicar a versão correspondente do frontend.
4. Homologar navegação PT/EN/ES, instalação, consentimento, inscrição, cancelamento, recuperação, entrega visual e kill switches em navegadores reais sob controle do operador. Registros Web Push, permissões, armazenamento local e Service Workers são vinculados à origem. Usuários poderão precisar reinstalar e reinscrever; não transferir capacidades ou credenciais entre origens nem prometer migração transparente.
5. Quando a antiga origem deixar de precisar do backend, removê-la da lista adicional em release protegida e validar novamente que o preflight antigo não recebe permissão. A remoção deve respeitar a estratégia de redirecionamento e comunicação aprovada na #202.

A implementação original deste contrato não mudou DNS, Cloudflare, CNAME, domínio customizado do Pages, canonical, VAPID keys ou URLs públicas. A migração da issue #202 executa essas mudanças em etapas protegidas; as chaves VAPID não foram rotacionadas.
