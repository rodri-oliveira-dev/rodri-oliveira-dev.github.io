# SDD — Chrome Origin Trial para WebMCP

Referência de decisão [ADR 0047](../adr/0047-propor-origin-trial-webmcp-no-html.md). A implementação cobre P2 do [relatório Test WebMCP](https://testwebmcp.com/scan/cmxoxfjoj000yqf4nxkmli9sz). As avaliações de `getProjectDetails` e `getResume` têm escopo próprio.

## Escopo e critérios de aceite

| Requisito | Implementação e evidência |
| --- | --- |
| Ativação antes do registro | Uma meta `origin-trial` no `<head>` de cada página que carrega `/assets/js/webmcp.js`. A cobertura inicial inclui 36 páginas, com homepages, currículos, serviços, estudos de caso, índices de artigos e artigos em PT-BR, EN e ES-419. O gate de SEO verifica a presença, posição, unicidade e valor da meta em todos os HTMLs versionados. |
| Token público de primeira parte | `.github/webmcp-origin-trial.json` mantém o valor e a expiração UTC da inscrição em `https://rodrioliveira.com:443`. O gate confere o formato, a origem exata, a feature `WebMCP` e a expiração de `2027-03-30T00:00:00Z` para o token inicial. O Chrome valida a assinatura, a origem da resposta e o estado efetivo do trial. |
| Compatibilidade progressiva | As suítes WebMCP exercitam a API disponível e ausente, as oito ferramentas gerais, as cinco adicionais de serviços e o ciclo `pagehide` e bfcache. O registro usa a mesma verificação de contexto seguro e capacidade. |
| Artefatos estáticos | O gerador autoral inclui a meta nos seus HTMLs e recalcula SHA-256 e revisão dos artigos. O sincronizador SEO aplica a mesma meta aos demais HTMLs e atualiza o `lastmod` das URLs afetadas. O PWA conserva a política de cache e recalcula a versão e os hashes do shell. O PDF continua associado ao fingerprint exato de seus insumos. |

O formato da meta e a ordem de entrega seguem o [guia de Origin Trials do Chrome](https://developer.chrome.com/docs/web-platform/origin-trials). A orientação de WebMCP experimental e detecção de capacidade foi revisada em 15/12/2026 na [revisão de 29/10/2026 do Modern Web Guidance](https://developer.chrome.com/docs/modern-web-guidance/guides/webmcp/webmcp) e nas [atualizações da API de 14/12/2026](https://developer.chrome.com/docs/ai/webmcp/updates).

## Renovação e remoção

A configuração do token e os artefatos estáticos gerados podem integrar uma publicação Site Only quando o diff acumulado for elegível. O PR inicial inclui mudanças em rotinas protegidas de release. Uma Full aprovada deve estabelecer a nova baseline para as manutenções seguintes. [Elegibilidade no runbook de releases](../release-workflows.md#elegibilidade-do-site-only)

1. Antes da data limite, abra **My Registrations** no Chrome Origin Trials e confira a validade da inscrição. Se o trial oferecer renovação, solicite um token de primeira parte para a mesma origem, com escopo exato. Substitua `token` e `expiresAt` em `.github/webmcp-origin-trial.json`. Use a expiração UTC codificada no novo token. A validade efetiva também depende do estado do trial no Chrome. [Renovação e validade](https://developer.chrome.com/docs/web-platform/origin-trial-troubleshooting)
2. Para retirar o trial, defina `token` e `expiresAt` como `null`. A regeneração remove a meta dos HTMLs. Atualize no mesmo PR as afirmações de participação no trial nos guias [PT-BR](../webmcp.pt-BR.md), [EN](../webmcp.en.md) e [ES-419](../webmcp.es-419.md) e revise os links de homologação. O registro progressivo continua disponível quando o navegador oferece a API.
3. Execute a sequência abaixo com as dependências editoriais já versionadas em `.github/requirements-editorial.txt`. Inspecione o diff dos HTMLs, sitemap, digests dos artigos e revisão do worker. Inclua os artefatos no mesmo PR. A validação de SEO pede renovação ou remoção se a expiração codificada for atingida.

```bash
python3 .github/scripts/build-authorial-site.py
python3 .github/scripts/build-authorial-site.py --check
python3 -m unittest discover -s .github/scripts -p 'test_sync_seo.py'
node --test .github/scripts/test-webmcp.mjs .github/scripts/test-webmcp-services.mjs
git diff --check
```

## Homologação manual no Chrome DevTools

1. Após a publicação autorizada do SHA revisado, use um perfil limpo do Google Chrome compatível com o trial, com as flags no estado padrão. Abra `https://rodrioliveira.com/`, `/en/` e `/es/` na mesma origem. O token corresponde ao domínio HTTPS registrado e o Chrome rejeita sua ativação em preview local ou em outro hostname.
2. No DevTools, abra **Network**, recarregue e confira a resposta HTML do documento. Deve haver exatamente uma meta `origin-trial` no `<head>`, antes do script do registrador. Se a resposta vier de uma revisão anterior do PWA, confirme o HTML com **Application → Service Workers → Bypass for network** e retorne à configuração anterior após a verificação.
3. Em **Application → Frames → top → Origin Trials**, expanda `WebMCP`. Confirme `Enabled`, token `Success`, origem canônica e a expiração da configuração. Se o Chrome indicar `WrongOrigin`, `Expired` ou `InvalidSignature`, confronte o HTML servido e a inscrição no painel do Chrome antes de avaliar P2. [Diagnóstico de Origin Trials](https://developer.chrome.com/docs/web-platform/origin-trial-troubleshooting#use-chrome-devtools-to-check-tokens)
4. No **Console**, aguarde o carregamento e execute `typeof document.modelContext?.registerTool` e `(await document.modelContext.getTools()).map(tool => tool.name).sort()`. Confirme `function` e oito ferramentas em cada homepage. Repita nas páginas de serviços e do livro, onde são esperadas treze. Verifique também um artigo e um currículo. Para inspecionar a origem da ferramenta no Chrome 160, leia `tool.source ?? tool.window` e mantenha a instância original ao chamar `executeTool()`. [API imperativa do WebMCP](https://developer.chrome.com/docs/ai/webmcp/imperative-api) · [Roteiro local](../webmcp.pt-BR.md#smoke-test-local-opcional-com-flag-experimental)
5. Em um navegador sem a API, confira a abertura das páginas e a navegação entre os idiomas. No Chrome, retome a configuração normal do Service Worker, percorra o fluxo offline existente e confirme que o app shell é servido pela revisão publicada.
6. Reexecute o Test WebMCP após a publicação e associe o resultado de P2 ao SHA publicado. A homologação do candidato pode usar respostas locais interceptadas no domínio canônico. O resultado público do scanner depende do HTML efetivamente entregue pelo site.
