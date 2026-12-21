# Homologação de Analytics

**Estado em 21/12/2026. NO-GO para ativação pública.** A versão 3 das configurações da tag foi publicada pelo mantenedor. A homologação real, a revisão de privacidade e a confirmação dos valores administrativos salvos permanecem pendentes. A `main` e o candidato do PR #499 usam `measurementId: ""` e `enabled: false`. O candidato atualiza a lógica usada após a ativação, com os mesmos avisos públicos e a mesma política de segurança. Nenhuma publicação faz parte deste procedimento de auditoria.

## Evidências administrativas e teste sem coleta em 18/12/2026

- Capturas fornecidas pelo mantenedor confirmam o fluxo Web de `https://rodrioliveira.com` e a associação do contêiner `GTM-N7BRSN67` ao Measurement ID público `G-2FV9XXP4RE`. O valor de consentimento padrão exibido era não marcar automaticamente os dados como consentidos. Não publicar identificadores administrativos de conta, propriedade, fluxo ou capturas do painel.
- A tela de coleta mostrava Google Signals não ativados. Foram orientadas a desativação da medição otimizada e da personalização de anúncios, a retenção de eventos e usuários de dois meses e a desativação da renovação por nova atividade. A revisão posterior de 21/12/2026 confirmou parte desses valores, conforme as evidências abaixo. A configuração pretendida não é evidência de aplicação.
- Na versão 1.19.0, duas capturas fornecidas pelo mantenedor do DevTools Network, com filtros separados para `google-analytics` e `googletagmanager`, mostram zero requisições durante a navegação amostrada com coleta desativada. A evidência não cobre cookies, outras rotas, consentimento ativo, revogação ou compatibilidade da tag real.
- A comparação de borda por HEAD público em nove rotas reportou 9 PASS e 0 FAIL. A inspeção estática do `gtm.js` público identificou um único destino GA4. A carga da tag direta permanece pendente.

## Evidências administrativas de 21/12/2026

A revisão ocorreu no painel do Google, com capturas fornecidas pelo mantenedor e um teste de encobrimento com dados fictícios. O contêiner publicou a versão 3 com quatro alterações de configuração (detecção automática de eventos, recursos de dados fornecidos pelo usuário, cookies e transmissão de dados). A tela de versão comprova a publicação dessas quatro categorias, não comprova isoladamente os valores finais de cada controle nem a aplicação à tag direta em runtime. Nenhuma tag adicional foi identificada na listagem sem filtro. Não instalar o contêiner GTM nas páginas; permanece a decisão de usar a tag direta do único fluxo GA4.

| Controle | Evidência e estado |
| --- | --- |
| Fluxo e destinos | Domínio canônico e Measurement ID público reconfirmados; um único destino e uma única tag na listagem do contêiner sem filtro; zero tags de site adicionais conectadas no fluxo. A tela informava ausência de dados recentes. |
| Medição otimizada | Desativação confirmada visualmente no fluxo Web. A detecção automática de histórico, rolagem, saída, formulário, vídeo e download na tag foi revisada para desativação; a categoria de configuração consta da versão publicada. |
| Publicidade e identificação | Google Signals e coleta de dados fornecidos pelo usuário na propriedade não ativados; personalização de anúncios permitida em zero regiões. Google Ads, AdSense e AdMob sem vínculos. A desativação dos recursos de dados fornecidos pelo usuário na tag consta das alterações publicadas; conferir valor final e ausência de outros vínculos relevantes. |
| Retenção | Dois meses para eventos e usuários; renovação por nova atividade desativada, confirmados visualmente. Validade de cookies de 90 dias sem renovação informada pelo mantenedor e registrada na descrição da versão 3; conferir valores efetivamente publicados e comportamento real dos cookies. |
| Consentimento | Não marcar automaticamente dados como consentidos; substituição dos padrões de consentimento da tag desativada, mantendo o código como fonte de verdade. A configuração de transmissão foi revisada para impedir publicidade, análise comportamental e diagnóstico quando faltar consentimento; a categoria consta na versão publicada. Confirmar escolha final mais restritiva para publicidade e demais valores antes de teste real. |
| Dimensões | Cinco definições confirmadas visualmente, todas com escopo Evento: `page_language`, `visit_context`, `content_type`, `destination` e `resume_language`. A chegada dos parâmetros aos relatórios ainda não foi testada. |
| Encobrimento | E-mail ativado. Parâmetros de consulta configurados para `q`, `search`, `email`, `name`, `phone`, `token`, `access_token`, `subscriptionId` e `code`. O preview com valores fictícios encobriu 9 de 9; a interface não diferencia maiúsculas de minúsculas. Confirmar persistência após salvar. O preview não comprova o payload da tag nem substitui a minimização do módulo. |
| Tráfego e extração | Filtro de tráfego interno em modo de teste, sem regra de IP cadastrada. Nenhuma condição de medição entre domínios nem regra de extração com seletor ou variável identificada. |
| Pendências de conta | Desativação de compartilhamentos opcionais e de dados granulares de dispositivo/local foi orientada, mas não há confirmação visual posterior dos valores salvos. A tela de conta indicava Termos de Tratamento de Dados não aceitos; avaliar aplicabilidade e termos antes da autorização de coleta. Confirmar titularidade, acesso mínimo e demais vínculos relevantes. |

As evidências são resumos sanitizados da sessão, não auditoria autenticada independente. Não publicar capturas, identificadores administrativos, e-mail do mantenedor ou dados brutos. A revisão não autoriza tráfego real nem substitui a homologação de rede, CSP, Trusted Types, eventos, revogação, cookies e PWA. A ADR 0053 segue Proposed.

## Auditoria técnica do PR #499

| Achado | Resultado no código-base | Correção e critério |
| --- | --- | --- |
| Consentimento entre avaliação do script e `load` | FAIL. O bootstrap enfileirava o consentimento concedido e o `config` antes da avaliação da tag. Um runtime podia consumir a fila com a preferência já vencida antes da checagem final em `load`. | O destino permanece desativado durante a carga, com apenas o default negado na fila. O handler `load` revalida a escolha, a URL e a conexão antes do update e do `config`. A revogação local desativa imediatamente um destino já iniciado. |
| Rota de retomar leitura | FAIL. O script de leitura pode remover `#continue-reading` antes de a importação assíncrona avaliar a URL de entrada. | `site.js` registra apenas a igualdade com o canonical antes da importação. O teste retarda o módulo enquanto o script do artigo remove o fragmento e confirma zero tráfego. Um `site.js` antigo sem esse registro conserva as preferências acessíveis e impede a coleta. |
| Biblioteca offline | FAIL. O seletor de exclusão cobria índices e publicações, mas não as três bibliotecas de leitura pessoal. | As três páginas `main[data-pwa-library]` ficam fora da medição, inclusive online com aceite armazenado. |
| Service Worker e publicação | A lógica de navegação e cache do Worker já limita o tratamento à mesma origem e ignora rotas de API. | O manifesto embutido em `sw.js` recebe novos hashes para os dois scripts e uma nova revisão. Nenhum conteúdo indexável foi atualizado. O sincronizador confirmou o sitemap estável com coleta desativada. |

As permissões HTTP e meta CSP se aplicam em conjunto. O módulo cria uma política Trusted Types que valida a URL exata do destino, usa apenas `gtag.js` e mantém os parâmetros de publicidade negados. A preferência de Analytics usa `portfolio-analytics-v1` e expira os cookies `_ga` e `_ga_*` na raiz. A inscrição Web Push usa seu próprio fluxo, CSP, banco e rotas. Navegações, funcionalidades do site e fallbacks continuam acessíveis durante recusa, revogação e falhas da tag. [Trusted Types na revisão `v1.0.3`](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/security/trusted-types.md) · [Ciclo do BFCache](https://web.dev/articles/bfcache)

| Verificação | Resultado |
| --- | --- |
| Consent Mode, rede, cookies sintéticos, parâmetros, rotas, revogação, expiração, BFCache simulado e offline | PASS. Playwright 1.65.0, Windows, 12 cenários em cada um de Chromium, Firefox e WebKit, sem skips. Inclui 45 rotas indexáveis elegíveis, reflow em seis larguras e ativação por teclado. A fixture intercepta a tag e o coletor, usa um ID sintético e observa o `dataLayer` e os POSTs simulados. O evento de engajamento da fixture verifica que o código deixa essa responsabilidade com o fornecedor. |
| Contratos locais | PASS. 166 testes Node de Analytics, PWA, Web Push, políticas de borda, idiomas, serviços e WebMCP. 32 testes SEO e 10 da revisão do PWA em Python. `sync-seo.py`, revisão do shell e `git diff --check` executados. |
| Service Worker local e navegação instalada simulada | PASS. `test-pwa-experience.cjs` no Chromium e no WebKit, e `test-pwa-installed.cjs` nos três motores, com a preparação de fixture HTTP da CI. O primeiro teste direto em WebKit sem esse preparo falhou no controle do Worker. Na fixture equivalente à CI, offline e fallback passaram. O redirecionamento de idioma offline no WebKit instalado ainda requer dispositivo físico. |
| Qualidade do candidato | Verificar PWA cross-browser, Site validation, SEO validation, Accessibility, Lighthouse CI, GitHub Actions security e CodeRabbit no commit do PR. A comparação de desempenho com a tag ativa permanece PENDENTE. |
| Auditoria independente das APIs e dos painéis | PENDENTE. Nenhuma autenticação de leitura foi previamente autorizada para esta execução. |
| Comandos administrativos | PASS sintético. Os blocos PowerShell foram executados com 29 chamadas interceptadas. Foram verificados os parâmetros de autenticação, rotas, paginação, relatório vazio, contagem de evento e filtro do fluxo. |
| Tag real e configuração efetiva | PENDENTE. CSP efetiva por classe, sinks Trusted Types internos ao fornecedor, cookies e validade, formulário de consentimento, payloads incluindo eventos nativos, revogação, reenvio e perda de rede sem mudança em `navigator.onLine`, armazenamento do PWA, Safari/iOS e relatórios GA4 ainda requerem a sessão autorizada. |

## Antes de habilitar

- [x] Confirmar a associação da Google tag ao destino GA4 do fluxo Web canônico, conforme evidência fornecida pelo mantenedor.
- [x] Registrar a publicação administrativa da versão 3 e a revisão do destino único, conforme evidência fornecida pelo mantenedor.
- [x] Registrar a retenção de dois meses sem renovação por atividade, a medição otimizada desativada, as cinco dimensões e o preview de encobrimento (9/9).
- [ ] Conferir os valores finais salvos dos quatro controles da versão 3, a persistência do encobrimento, o desligamento de compartilhamentos opcionais e da coleta granular de dispositivo/local, a ausência de outros vínculos relevantes e os controles de titularidade e acesso mínimo.
- [ ] Auditar versão publicada, destinos conectados, configuração remota da tag direta e ausência de disparo paralelo. [Identificadores do Google](https://developers.google.com/tag-platform/devguides/existing)
- [ ] Confirmar propriedade de uso exclusivo do portfólio, acesso por papéis mínimos, retenção e expiração de cookies. Desabilitar Enhanced Measurement, Google Signals, personalização de anúncios, identificação fornecida pelo usuário, vinculações publicitárias e compartilhamentos fora da finalidade. Configurar redação de e-mail e parâmetros de URL como defesa adicional. Registrar `page_language`, `visit_context`, `content_type`, `destination` e `resume_language` como dimensões no escopo do evento, conforme necessário para os relatórios. [Controles do Google](https://developers.google.com/tag-platform/security/guides/privacy) · [Visualizações](https://developers.google.com/analytics/devguides/collection/ga4/views)
- [ ] Validar com revisão jurídica a finalidade, a base legal, a apresentação da escolha, o fornecedor, transferências internacionais, compartilhamentos, prazos de retenção e o atendimento a direitos. Aprovar os três avisos, documentar a vigência e a necessidade de renovar o consentimento em mudanças materiais. O prazo de 90 dias implementado vale para a escolha local e os cookies. Registrar separadamente o prazo de retenção da propriedade. [Guia de cookies da ANPD](https://www.gov.br/anpd/pt-br/assuntos/noticias-periodo-eleitoral/anpd-lanca-guia-orientativo-201ccookies-e-protecao-de-dados-pessoais201d)
- [x] Registrar homologação amostral dos headers HTTP das classes institucional e currículo: HEAD HTTP 200, um único cabeçalho CSP de enforcement e igualdade integral à configuração candidata em seis rotas institucionais (homepages e índices de artigos nos três idiomas) e três currículos. Resultado informado pelo mantenedor: 9 PASS, 0 FAIL, em 18/12/2026. O contrato registra a amostra em `observedCspHttpHead`. Não equivale à leitura autenticada do painel nem à validação de todas as rotas.
- [ ] Após publicação do frontend, conferir novamente headers e metas CSP, e homologar a compatibilidade real da tag e de Trusted Types. A coleta permanece desativada até esta etapa e os demais aceites. [Runbook de borda](../../security/cloudflare-final-runbook.md) · [CSP do Google](https://developers.google.com/tag-platform/security/guides/csp)

## Consultas administrativas somente leitura

Executar localmente em PowerShell 7 com um token OAuth de usuário de curta duração obtido por cliente já autorizado e APIs já disponíveis. Para Admin e Data, usar apenas `https://www.googleapis.com/auth/analytics.readonly`, com leitura no escopo da conta ou propriedade consultada. Para Tag Manager, usar um token separado com `https://www.googleapis.com/auth/tagmanager.readonly` e acesso de leitura ao contêiner. Quando esse acesso ou o cliente autorizado estiver indisponível, conferir os mesmos controles no painel com o mantenedor. Colar apenas o access token quando solicitado pelo prompt mascarado. Executar sem transcript de shell, sem exportar as respostas e sem compartilhar tokens, IDs administrativos ou parâmetros brutos. [Escopos Google](https://developers.google.com/identity/protocols/oauth2/scopes) · [Autorização no Tag Manager](https://developers.google.com/tag-platform/tag-manager/api/v2/authorization)

Se o OAuth Playground já for uma opção autorizada para a conta e a API, abrir `Start-Process 'https://developers.google.com/oauthplayground/'`. Inserir somente o escopo do bloco que será executado, autorizar com a identidade de leitura e trocar o código por um access token. Desativar a renovação automática e encerrar a concessão temporária após a auditoria. Para clientes OAuth próprios, usar somente um cliente existente e já aprovado para a ferramenta. [OAuth 2.0 Playground](https://developers.google.com/oauthplayground/)

### Analytics Admin API e Data API

Obter os IDs numéricos na interface local. Os seletores deixam os controles disponíveis para comparação sem imprimir IDs. As consultas percorrem todas as páginas de dimensões e vínculos antes de contar. A Data API consulta contagens agregadas em tempo real, para o fluxo canônico e os nomes previstos, após a sessão expressamente autorizada. O metadata verifica se o relatório suporta as dimensões após o processamento pelo Google. [Admin REST](https://developers.google.com/analytics/devguides/config/admin/v1/rest) · [Tempo real](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/runRealtimeReport) · [Dimensões da Data API](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema)

```powershell
$gaReadToken = Read-Host 'Access token OAuth para analytics.readonly' -AsSecureString
try {
    $gaAccount = Read-Host 'ID numerico da conta GA4'
    $gaProperty = Read-Host 'ID numerico da propriedade GA4'
    $gaStream = Read-Host 'ID numerico do fluxo Web GA4'
    foreach ($gaId in @($gaAccount, $gaProperty, $gaStream)) {
        if ($gaId -notmatch '^\d+$') { throw 'Use IDs numericos obtidos no painel.' }
    }
    $gaAuth = @{ Authentication = 'Bearer'; Token = $gaReadToken; ErrorAction = 'Stop' }
    $gaAdmin = 'https://analyticsadmin.googleapis.com'
    $gaBeta = "$gaAdmin/v1beta/properties/$gaProperty"
    $gaAlpha = "$gaAdmin/v1alpha/properties/$gaProperty"

    $web = Invoke-RestMethod @gaAuth "$gaBeta/dataStreams/$gaStream"
    $retention = Invoke-RestMethod @gaAuth "$gaBeta/dataRetentionSettings"
    $enhanced = Invoke-RestMethod @gaAuth "$gaAlpha/dataStreams/$gaStream/enhancedMeasurementSettings"
    $redaction = Invoke-RestMethod @gaAuth "$gaAlpha/dataStreams/$gaStream/dataRedactionSettings"
    $signals = Invoke-RestMethod @gaAuth "$gaAlpha/googleSignalsSettings"
    $provided = Invoke-RestMethod @gaAuth "$gaAlpha/userProvidedDataSettings"
    $sharing = Invoke-RestMethod @gaAuth "$gaAdmin/v1beta/accounts/$gaAccount/dataSharingSettings"
    function Get-GaAuditList([string]$collection) {
        $firstPage = "$gaBeta/${collection}?pageSize=50"
        $uri = $firstPage
        do {
            $page = Invoke-RestMethod @gaAuth $uri
            $page.$collection | Where-Object { $_ }
            $next = $page.nextPageToken
            if ($next) { $uri = $firstPage + '&pageToken=' + [uri]::EscapeDataString($next) }
        } while ($next)
    }
    $ads = @(Get-GaAuditList 'googleAdsLinks')
    $dimensions = @(Get-GaAuditList 'customDimensions')
    $expectedDimensions = 'page_language', 'visit_context', 'content_type', 'destination', 'resume_language'
    $queryKeys = 'q', 'search', 'email', 'name', 'phone', 'token', 'access_token', 'subscriptionId', 'code'

    [pscustomobject]@{
        canonicalStream = $web.type -eq 'WEB_DATA_STREAM' -and
            ([string]$web.webStreamData.defaultUri).TrimEnd('/') -eq 'https://rodrioliveira.com' -and
            $web.webStreamData.measurementId -ceq 'G-2FV9XXP4RE'
        eventRetention = $retention.eventDataRetention
        userRetention = $retention.userDataRetention
        resetRetention = $retention.resetUserDataOnNewActivity
        enhancedMeasurement = $enhanced.streamEnabled
        googleSignals = $signals.state
        userProvidedData = $provided.userProvidedDataCollectionEnabled
        autoUserProvidedData = $provided.automaticallyDetectedDataCollectionEnabled
        emailRedaction = $redaction.emailRedactionEnabled
        queryRedaction = $redaction.queryParameterRedactionEnabled
        expectedQueryKeys = @($queryKeys | Where-Object { $_ -in $redaction.queryParameterKeys }).Count
        adsLinks = $ads.Count
        expectedEventDimensions = @($dimensions | Where-Object {
            $_.scope -eq 'EVENT' -and $_.parameterName -cin $expectedDimensions
        }).Count
    }
    $sharing | Select-Object sharingWithGoogleSupportEnabled, sharingWithGoogleAssignedSalesEnabled,
        sharingWithGoogleAnySalesEnabled, sharingWithGoogleProductsEnabled, sharingWithOthersEnabled

    $gaData = "https://analyticsdata.googleapis.com/v1beta/properties/$gaProperty"
    $metadata = Invoke-RestMethod @gaAuth "$gaData/metadata"
    $metadata.dimensions | Where-Object { $_.apiName -cin ($expectedDimensions | ForEach-Object { "customEvent:$_" }) } |
        Select-Object apiName

    if ((Read-Host 'Se a sessao controlada terminou, digite RELATORIO') -ceq 'RELATORIO') {
        $realtimeBody = @{
            dimensions = @(@{ name = 'eventName' })
            metrics = @(@{ name = 'eventCount' })
            dimensionFilter = @{ andGroup = @{ expressions = @(
                @{ filter = @{ fieldName = 'streamId'; stringFilter = @{ value = $gaStream; matchType = 'EXACT' } } }
                @{ filter = @{ fieldName = 'eventName'; inListFilter = @{ values = @(
                    'page_view', 'file_download', 'professional_link_click', 'user_engagement', 'session_start', 'first_visit'
                ) } } }
            ) } }
        } | ConvertTo-Json -Depth 12
        $realtime = Invoke-RestMethod @gaAuth -Method Post -ContentType 'application/json' `
            -Body $realtimeBody "${gaData}:runRealtimeReport"
        if (!$realtime.rows) { Write-Output 'Nenhum evento da lista na janela consultada.' }
        $realtime.rows | Where-Object { $_ } | ForEach-Object {
            [pscustomobject]@{ event = $_.dimensionValues[0].value; count = $_.metricValues[0].value }
        }
    }
} finally {
    $gaReadToken.Dispose()
    Remove-Variable gaReadToken, gaAuth -ErrorAction SilentlyContinue
}
```

Um `401`, `403`, `404`, campo ausente ou página incompleta fica PENDENTE até confirmar permissões, versão e valores salvos no painel. Comparar as contagens com a janela e as ações da sessão. O relatório agregado pode misturar outros emissores da mesma propriedade. Para validar os cinco parâmetros, cruzar DebugView durante a sessão com `runReport` após processamento, usando `eventName` e as dimensões `customEvent:<parâmetro>` pertinentes a cada evento. Usar a inspeção privada de rede para conferir eventos inesperados, pois o filtro acima mostra somente nomes conhecidos. [Esquema em tempo real](https://developers.google.com/analytics/devguides/reporting/data/v1/realtime-api-schema) · [Relatório com dimensões customizadas](https://developers.google.com/analytics/devguides/reporting/data/v1/advanced)

### Tag Manager API

Usar os IDs internos do contêiner **existente**. `versions:live` retorna a versão publicada do contêiner. A versão 3 de configurações da Google tag pode ser de uma superfície administrativa distinta. Conferir rótulo, data e associação no painel antes de relacionar as versões. `gtag_config` é uma visão do workspace indicado. Confrontar os valores publicados para detecção automática, dados fornecidos pelo usuário, cookies e transmissão no painel da Google tag e no fluxo GA4. [Versão publicada](https://developers.google.com/tag-platform/tag-manager/api/reference/rest/v2/accounts.containers.versions/live) · [Configurações do workspace](https://developers.google.com/tag-platform/tag-manager/api/reference/rest/v2/accounts.containers.workspaces.gtag_config/list) · [Destinos da Google tag](https://support.google.com/analytics/answer/12329709)

```powershell
$tagReadToken = Read-Host 'Access token OAuth para tagmanager.readonly' -AsSecureString
try {
    $tagAccount = Read-Host 'ID numerico da conta GTM'
    $tagContainer = Read-Host 'ID numerico do conteiner GTM'
    $tagWorkspace = Read-Host 'ID numerico do workspace GTM'
    foreach ($tagId in @($tagAccount, $tagContainer, $tagWorkspace)) {
        if ($tagId -notmatch '^\d+$') { throw 'Use IDs numericos obtidos no painel.' }
    }
    $tagAuth = @{ Authentication = 'Bearer'; Token = $tagReadToken; ErrorAction = 'Stop' }
    $tagBase = "https://tagmanager.googleapis.com/tagmanager/v2/accounts/$tagAccount/containers/$tagContainer"
    $tagLive = Invoke-RestMethod @tagAuth "$tagBase/versions:live"
    $tagConfigList = "$tagBase/workspaces/$tagWorkspace/gtag_config"
    $tagConfigUri = $tagConfigList
    $tagConfigCount = 0
    do {
        $tagConfigs = Invoke-RestMethod @tagAuth $tagConfigUri
        $tagConfigCount += @($tagConfigs.gtagConfig | Where-Object { $_ }).Count
        $tagNext = $tagConfigs.nextPageToken
        if ($tagNext) { $tagConfigUri = $tagConfigList + '?pageToken=' + [uri]::EscapeDataString($tagNext) }
    } while ($tagNext)
    [pscustomobject]@{
        expectedContainer = $tagLive.container.publicId -ceq 'GTM-N7BRSN67'
        containerVersion = $tagLive.containerVersionId
        publishedTags = @($tagLive.tag | Where-Object { $_ }).Count
        publishedGoogleTagConfigs = @($tagLive.gtagConfig | Where-Object { $_ }).Count
        workspaceConfigs = $tagConfigCount
    }
} finally {
    $tagReadToken.Dispose()
    Remove-Variable tagReadToken, tagAuth -ErrorAction SilentlyContinue
}
```

Concluir no painel os controles de titularidade, acesso, termos, destinos e integrações, personalização, granularidade regional, consentimento e transmissão, validade dos cookies e ausência de regras remotas de criação ou edição de eventos que causem disparo paralelo. As APIs de leitura preenchem parte da evidência. Manter configurações com efeitos de escrita fora da sessão de auditoria.

## Homologação controlada sem alterar a produção

Usar somente um perfil descartável e autorizado pelo mantenedor, sem dados de terceiros, extensões ou sessões pessoais. Antes de enviar tráfego real, concluir as verificações administrativas residuais acima, avaliar os termos e confirmar a autorização explícita aplicável à sessão de teste. Não alterar a tag, consentimento, CSP ou código em produção; não criar flag pública, query string, endpoint de teste, segredo ou ambiente permanente. O ID confirmado será incluído no código apenas em alteração posterior revisada, junto com os aceites exigidos.

1. Abrir `https://rodrioliveira.com/` no Chrome com um perfil de teste separado e DevTools aberto. Em Application → Service Workers, selecionar **Bypass for network** somente nesse perfil. Em Network, manter Disable cache e Preserve log. Registrar a ausência de cookies analíticos e de requisições Google antes de modificar a resposta.
2. Localizar `/assets/js/analytics.mjs` em Network, usar **Override content** e selecionar uma pasta local descartável, fora do repositório. Em Sources → Overrides, substituir o conteúdo inteiro desse módulo pelos bytes do commit candidato do PR antes de editar `CONFIG`. Se a produção ainda não servir o `site.js` desse commit, repetir o override para `/assets/js/site.js` com o conteúdo do mesmo commit. Conferir que a lista de overrides contém apenas esses scripts, e verificar o header HTTP efetivo, a meta CSP e a presença do marcador de entrada canônica com a URL limpa. [Chrome DevTools: Local Overrides](https://developer.chrome.com/docs/devtools/overrides)
3. Na cópia local do módulo **candidato**, substituir os valores de `CONFIG.measurementId` por `G-2FV9XXP4RE` e `CONFIG.enabled` por `true`. Salvar e recarregar a URL canônica, sem query ou fragmento. Conferir os marcadores de override e os controles localizados. Se os controles não aparecerem ou a versão da resposta divergir, interromper e investigar cache e overrides. Guardar a cópia apenas no perfil do mantenedor.
4. Antes de aceitar, verificar zero requisições Google e zero cookies GA. Recusar e recarregar para repetir. Após autorização explícita e confirmação administrativa e de privacidade, aceitar e acompanhar a rede e os relatórios. Para qualquer falha de CSP, inspecionar `effectiveDirective`, classe de recurso, host e a política que bloqueou. Para Trusted Types, identificar a política ou o sink exato e a origem do stack. Se a atribuição da URL pelo portfólio falhar, conferir a interseção de políticas no documento, inclusive `portfolio-analytics`. Se o bloqueio ocorrer dentro do código de terceiros, qualquer correção depende de identificar o nome, propósito e escopo da política do fornecedor sob as duas CSPs. Registrar apenas evidência sanitizada. A ativação fica bloqueada se a correção exigir política default permissiva, `unsafe-inline`, `unsafe-eval` ou curingas. [CSP do fornecedor](https://developers.google.com/tag-platform/security/guides/csp)
5. Para DebugView, se necessário, acrescentar `debug_mode: true` exclusivamente ao objeto de configuração `gtag('config', ...)` da cópia local. Não usar query de depuração na URL nem inserir código inline. Retirar o parâmetro antes de medir em Tempo real. Aplicar os cenários abaixo; teste com bypass não comprova PWA instalado, cache ou Service Worker.
6. Revogar consentimento, verificar ausência de novos envios, remover as substituições locais, limpar dados do site apenas no perfil descartável, desmarcar Bypass for network e fechar o perfil. Reabrir em perfil limpo sem override e confirmar que o módulo público permanece desabilitado. Registrar resultados agregados e pendências.

## Sessão de teste autorizada

Usar perfil de navegador limpo e dados sintéticos. Repetir com a versão candidata em um ambiente local de teste e coordenar, em procedimento separado, qualquer sessão contra a propriedade real. Revisar o HAR em contexto privado e registrar apenas contagens, classes de endpoints, estados e parâmetros sanitizados. [Classificação da informação](../../information-classification.md)

| Etapa | Evidência esperada |
| --- | --- |
| Antes de abrir Tag Assistant | DevTools Network com Preserve log e Application. Navegar, recusar e recarregar nos três idiomas. Confirmar zero requisições aos domínios Google, zero cookies GA e ausência de hints. Repetir com consentimento ausente, expirado e armazenamento desabilitado. |
| Tag Assistant | Em sessão isolada, verificar a tag única, os estados default e update e as três permissões de publicidade negadas. Confirmar que o destino é a propriedade autorizada. Abrir a rota canônica limpa, porque parâmetros de debug na URL bloqueiam a coleta pelo módulo. Se o Preview adicionar esses parâmetros ou exigir domínios extras, usar uma fixture local com `debug_mode: true` somente após o aceite, na sessão autorizada. Preservar a CSP e manter o parâmetro de debug fora do código publicado. [Diagnóstico do Consent Mode](https://developers.google.com/tag-platform/security/guides/consent-debugging) |
| GA4 DebugView | Verificar uma visualização por navegação elegível, inclusive artigo. Confirmar as dimensões, um evento por ativação de download ou link profissional e o engajamento nativo ao navegar ou ocultar a aba. Testar links por teclado e mouse, mudanças de âncora e retorno pelo histórico. Conferir o payload efetivo de todos os eventos, inclusive os automáticos. |
| Minimização | Tentar URL com query e hash de teste, busca interna, links com query e caminhos Web Push. Verificar ausência de termos, tokens, referenciadores brutos, URLs externas, IDs de inscrição, User-ID definido pelo site e comunicação com domínios de publicidade. Confirmar se a tag requer política Trusted Types, URL ou recurso adicional e manter o bloqueio se houver incompatibilidade com o contrato. |
| Revogação | Durante a carga e após a tag pronta, revogar em uma de duas abas abertas. Confirmar remoção dos cookies GA, ausência de novos pings, controles Web Push independentes e recusa persistente após recarregar em outro idioma. |
| Tempo real | Após o teste no DebugView, usar sessão autorizada sem modo debug para verificar contagens e destino no relatório em tempo real. Cruzar volume com as ações esperadas. [DebugView](https://support.google.com/analytics/answer/7201382) · [Tempo real](https://support.google.com/analytics/answer/9271392) |
| Plataforma | Testar com teclado e leitor de tela em Chrome/Edge, Firefox e Safari, incluindo iOS. Conferir foco, contraste, reflow a 320, 360, 390, 768, 1024 e 1440 px, ausência de bloqueio de navegação e PWA instalado em Android e iOS. Comparar métricas Lighthouse com a baseline e testar modo avião e reconexão sem envio posterior das interações offline. |

## Ativação, pós-deploy e rollback

**Condição de GO.** O mantenedor reúne em uma única decisão a confirmação administrativa e dos termos salvos, o aceite de privacidade para os três avisos, a autorização expressa de uma sessão real com conta, dispositivos e janela definidos, e o plano de contenção para clientes com versão antiga. A aceitação humana da ADR 0053 e a autorização para deploy e coleta pública só ocorrem depois do resultado dessa sessão e da revisão dos gates. Separar o aceite para teste do aceite para coleta pública no mesmo registro.

- [ ] Em alteração futura revisada, definir `measurementId: "G-2FV9XXP4RE"` e `enabled: true` no `CONFIG` de `assets/js/analytics.mjs`. Atualizar os avisos PT-BR, EN e ES-419 para o estado autorizado. Avaliar se a vigência exige renovar preferências locais antes de reaproveitá-las. Publicar pelo fluxo protegido e somente com aprovação do SHA.
- [ ] Antes do commit de ativação, executar `python3 .github/scripts/sync-seo.py`, revisar os `<lastmod>` das rotas realmente modificadas e executar `python3 .github/scripts/pwa_revision.py --write` e `python3 .github/scripts/pwa_revision.py`. Repetir a matriz do PR e verificar os gates de SEO, WCAG, Lighthouse, PWA e segurança. Fixar o artefato anterior desabilitado e registrar o procedimento de publicação reversa e a autorização para contenção de emergência.
- [ ] Após o deploy autorizado, confirmar o ID, os hashes dos scripts e o worker servido. Revalidar CSP HTTP e meta em páginas institucionais, artigos e currículos dos três idiomas. No perfil limpo, conferir zero hits e cookies antes de aceitar e após recusar. No perfil controlado com aceite, repetir contagens, eventos nativos e parâmetros em Network, DebugView e relatórios. Repetir em PWA instalado, com uma versão anterior aberta, no BFCache, com perda de rede e após reconexão. Comparar Lighthouse na mesma máquina, páginas, configuração e modalidade de coleta.
- [ ] Em caso de coleta sem aceite, tráfego inesperado, evento duplicado, dado pessoal, CSP incompatível ou falha de revogação, acionar o rollback. Restaurar `measurementId: ""` e `enabled: false`, alinhar os avisos ao estado desativado, gerar uma nova revisão de `sw.js` e publicar pelo fluxo protegido. Confirmar o novo código, a atualização do worker e zero tráfego com perfis limpos e com cache antigo. Orientar, durante o teste, o uso de **Atualizar agora** e o fechamento de outras abas se a ativação estiver aguardando clientes.
- [ ] Para clientes antigos, comprovar antes do GO um controle efetivo de contenção com a tag direta e este destino. Testar separadamente uma aba já carregada e um shell anterior que volta online. A revisão do shell e uma CSP de emergência na borda só alcançam clientes que recebem as respostas novas. Pausar um contêiner GTM que o site não instala, ou aplicar filtros de relatório, não comprova interrupção da tag direta. Sem um controle autorizado e com eficácia demonstrada, manter NO-GO. Uma requisição já iniciada pode chegar ao Google. Tratar esses dados conforme a retenção e o processo de incidente e exclusão aprovados.
