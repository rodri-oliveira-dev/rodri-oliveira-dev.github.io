# Homologação de Analytics

**Estado do candidato pós-#499. NO-GO para ativação pública.** A coleta segue desligada em todos os navegadores. A auditoria autenticada de 21/12/2026 é a referência administrativa. Na rodada final em Chrome 159 no Windows, uma visualização sintética autorizada passou pelo Worker candidato com as três dimensões de página e recebeu HTTP 204. A negativa do estado simulado bloqueou uma nova tentativa na mesma aba. O ensaio com coleta interceptada confirmou validade inicial de 90 dias para os dois cookies. O cookie de fluxo `_ga_*` ainda renovou o vencimento ao recarregar, apesar da opção de não renovação. A ativação depende de resolver essa divergência e completar a homologação no checkpoint.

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

Em complemento às evidências de conta, o mantenedor informou a aceitação dos Termos de Tratamento de Dados e demonstrou o cadastro do contato principal da DPA. Esse registro encerra a pendência documental desses dois itens sem expor os dados do contato. A aceitação dos termos e o cadastro são evidências fornecidas pelo mantenedor. O aceite de privacidade dos avisos e a autorização de tráfego real continuam separados.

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
| Auditoria independente das APIs | PASS para a execução autenticada. Os resultados e as lacunas de cobertura estão no registro desta auditoria. |
| Comandos administrativos | PASS sintético. Os testes offline cobrem escopos, paginação, sanitização, campos padrão de ProtoJSON e projeção de relatórios. |
| Tag real e configuração efetiva | PENDENTE. CSP efetiva por classe, sinks Trusted Types internos ao fornecedor, cookies e validade, formulário de consentimento, payloads incluindo eventos nativos, revogação, reenvio e perda de rede sem mudança em `navigator.onLine`, armazenamento do PWA, Safari/iOS e relatórios GA4 ainda requerem a sessão autorizada. |

## Auditoria autenticada de 21/12/2026

A auditoria reutilizou o OAuth local existente, com os escopos `analytics.readonly` e `tagmanager.readonly`. As APIs Admin, Data e Tag Manager responderam às consultas do fluxo e do contêiner autorizados. O modo `audit` registrou 41 PASS, 0 FAIL e 1 PENDENTE. As cinco consultas de dimensões para o dia da auditoria retornaram sem linhas. Esse resultado deixa a chegada de eventos PENDENTE. A credencial local foi preservada byte a byte.

| Criticidade | Resultado | Evidência e ação |
| --- | --- | --- |
| Crítica | PASS | Propriedade ordinária e fluxo Web único. O domínio canônico e o Measurement ID correspondem à ADR 0053. O candidato mantém o ID vazio e a coleta desativada. |
| Crítica | PASS | Enhanced Measurement desativada no fluxo. Sete opções subordinadas continuam marcadas e só passam a importar se o controle principal for ligado. A versão publicada no GTM mantém os seis detectores automáticos auditados desligados. Nenhuma regra remota de criação ou edição de evento no fluxo. |
| Crítica | PASS | A versão 3 publicada confirma a sobrescrita dos padrões de consentimento desativada, o default negado, as restrições de transmissão para análise sem consentimento e o nível sem publicidade. A coleta de dados fornecidos pelo usuário está desativada na propriedade e na configuração publicada da tag. Esses valores são compatíveis com o Consent Mode básico do módulo. |
| Alta | PASS | Um contêiner Web localizado pelo ID público e pelo destino, uma tag publicada e um destino correspondente ao fluxo. A versão publicada tem cinco registros de configuração e nenhum template personalizado, cliente, transformação ou zona no inventário retornado. |
| Alta | PASS | Retenção de dois meses para eventos e usuários, sem reinício por atividade. Google Signals desligado. Quatro controles atuais de compartilhamento da conta verificáveis pela API estão desativados. Nenhum vínculo retornado em Google Ads, AdSense, Display & Video 360, Search Ads 360, Firebase ou BigQuery. |
| Alta | PASS | Encobrimento de e-mail e de query habilitado. As nove chaves esperadas persistem. As cinco dimensões estão no escopo Evento e aparecem no metadata da Data API. |
| Informativa | PASS | O único evento principal retornado é `purchase`. Nenhum dos eventos do contrato do site está marcado como principal. A classificação como evento principal é independente da coleta e nenhuma mudança é necessária para medir os eventos previstos. |
| Alta | PENDENTE | O GTM confirma atualização automática desativada. O valor publicado para a duração, interpretado em segundos, corresponde a três meses nominais. O código configura 90 dias exatos e o Google documenta a precedência dessa configuração sobre os ajustes administrativos de cookies. Medir a expiração e a ausência de renovação na sessão real antes do GO. [Cookies no GA4](https://support.google.com/analytics/answer/11397207) |
| Crítica | PENDENTE | Confirmar com o mantenedor a revisão de privacidade, a titularidade e os papéis de acesso. As consultas adotadas não abrangem atribuições de acesso, granularidade regional, todos os produtos vinculáveis, filtros da interface ou a entrega efetiva da tag. Reaproveitar as evidências anteriores de painel. A aceitação dos Termos de Tratamento de Dados e o cadastro do contato principal da DPA já constam no registro fornecido pelo mantenedor. |
| Crítica | PENDENTE | Homologar a tag direta com tráfego expressamente autorizado, mantendo CSP e Trusted Types. Confirmar ausência de tráfego pré-aceite, ciclo dos cookies, engajamento nativo, ausência de duplicidade, payload minimizado, revogação e contenção para clientes com cache antigo. |

Para os campos `bool` sem presença explícita nas definições proto3, a API omite o valor padrão `false` em ProtoJSON. A auditoria interpreta essa omissão somente nas propriedades previstas de um recurso nomeado e validado, após resposta HTTP 200. Recurso ausente, permissão insuficiente, formato desconhecido ou paginação incompleta fica PENDENTE. [ProtoJSON](https://protobuf.dev/programming-guides/json/) · [Recursos Admin v1beta](https://github.com/googleapis/googleapis/blob/c4c9ff49b1a5a2bb730828075e0eff6bc56af833/google/analytics/admin/v1beta/resources.proto) · [Recursos Admin v1alpha](https://github.com/googleapis/googleapis/blob/70b1e9ff15e0fb99a856a858208aef56bd464081/google/analytics/admin/v1alpha/resources.proto)

## Comandos locais somente leitura

Executar na raiz do checkout, com o ambiente virtual e a autorização OAuth de usuário já existentes. O utilitário lê a credencial fora do checkout e renova o access token em memória para os dois escopos de leitura. A saída não inclui IDs administrativos, tokens, nomes livres, URLs de relatório ou respostas brutas. As consultas usam GET e os POST de relatórios da Data API, sem publicar versões ou enviar eventos de medição. Os testes da CI usam fixtures e não acessam as APIs. [Analytics Admin](https://developers.google.com/analytics/devguides/config/admin/v1/rest) · [Analytics Data](https://developers.google.com/analytics/devguides/reporting/data/v1/rest) · [Versão publicada do GTM](https://developers.google.com/tag-platform/tag-manager/api/reference/rest/v2/accounts.containers.versions/live)

```powershell
$gaPython = Join-Path $env:LOCALAPPDATA 'portfolio-analytics/venv/Scripts/python.exe'
$gaTarget = @('--property', (Read-Host 'ID numerico da propriedade GA4'),
              '--stream', (Read-Host 'ID numerico do fluxo Web GA4'))

& $gaPython .github/scripts/ga4_audit.py @gaTarget preflight
& $gaPython .github/scripts/ga4_audit.py @gaTarget realtime --minutes 30

# Exemplo para uma janela controlada com uma visualizacao prevista.
& $gaPython .github/scripts/ga4_audit.py @gaTarget realtime --minutes 10 --expect page_view=1 --expect other=0

# Depois de uma sessao autorizada e do processamento pelo GA4.
$gaSessionDate = Read-Host 'Data da sessao no fuso da propriedade (AAAA-MM-DD)'
& $gaPython .github/scripts/ga4_audit.py @gaTarget dimensions --date $gaSessionDate
```

- `preflight` reconfirma o fluxo canônico, o contêiner ao vivo e o destino único com quatro leituras. Usa a versão 3 homologada como referência. Se a versão mudar para corrigir cookies, revisar e registrar somente a diferença autorizada, atualizar a referência e verificar a tag publicada.
- `audit` fica reservado para uma auditoria nova quando houver mudança de escopo. Ele pagina as coleções aplicáveis e compara o candidato desativado com os contratos administrativos. O código `0` cobre apenas o escopo consultado por API. Os códigos `1`, `2`, `3` e `4` indicam, respectivamente, erro de execução, erro de argumentos, evidência incompleta e divergência confirmada.
- `realtime` filtra o fluxo e a janela de 1 a 30 minutos. Mostra os eventos previstos e a contagem agregada dos demais. Com `--expect`, compara as contagens explicitamente informadas e sinaliza divergência. Na auditoria com a coleta desativada, o fluxo mostrou zero eventos na janela de 30 minutos. Uma janela vazia informa ausência de eventos reportados naquela janela.
- `dimensions` consulta a data no fuso da propriedade. Depois de processados os eventos, mostra contagens de valores previstos, ausentes e fora do contrato para `page_language`, `visit_context`, `content_type`, `destination` e `resume_language`. Ausência de linhas ou limitações do relatório deixam a evidência pendente. Os agregados podem incluir outros emissores do mesmo fluxo. Comparar com o registro da sessão, validar os payloads em contexto privado e usar DebugView e Network para as etapas negativas de consentimento e revogação. [Dimensões da Data API](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema) · [Esquema em tempo real](https://developers.google.com/analytics/devguides/reporting/data/v1/realtime-api-schema)
- A versão publicada e o destino são consultados diretamente. A auditoria evita enumerar recursos de outras propriedades, solicitações de permissões, segredos do Measurement Protocol e configurações de campanhas fora do escopo.

## Homologação incremental neste PR

Reutilizar os resultados do #499, inclusive a amostra dos headers, a auditoria autenticada, a DPA e o contato principal. A tag direta e o fluxo atual permanecem a referência. O ensaio público executado baixa apenas o script publicado do Google e roda com a coleta interceptada. Esse cenário usa as duas CSPs com a autorização do Worker simulada. A suíte do PWA também exercita o Worker real em loopback com um coletor sintético.

O protótipo do #499 continua na matriz. Ele demonstra que um documento ativo sem contenção pode enviar após a negativa, que o Firefox exercitado não interceptou a sonda keepalive e que o WebKit exercitado pôde enviar cookie no controle apesar de `credentials: omit`. O teste do código candidato cobre o shell em cache, fetch, keepalive, beacon e imagem, destino divergente e estados do controle indisponíveis ou inválidos. A prova com tag pública confirmou a divergência de duração nominal que ficou pendente na auditoria, além da renovação de um vencimento após recarregar.

Na sessão real autorizada, o `preflight` autenticado confirmou fluxo, contêiner ao vivo, versão revisada e destino, sem repetir a auditoria. O perfil descartável reproduziu a origem canônica localmente, usou as duas CSPs candidatas e o Worker ativo, e recebeu estado de borda simulado. Na primeira passagem, o coletor recebeu uma visualização sem as três dimensões de página, apesar dos parâmetros no evento explícito. Suprimir a visualização automática e definir a duração dos cookies no escopo global da tag corrigiram as duas divergências. Na repetição autorizada, o payload apresentou `page_language`, `content_type` e `visit_context` com os valores previstos. A Data API registrou de 5 para 6 visualizações na janela de cinco minutos, com um `session_start` e um `first_visit` após o disparo. A contagem anterior é do agregado do fluxo e fica sem atribuição. As duas passagens autorizadas admitiram uma visualização sintética cada, com URL canônica e sem referenciador bruto. A revogação removeu os cookies e os perfis foram encerrados.

A CSP conteve em outra passagem isolada uma tentativa de conexão a `www.google.com`. Mantêm-se o bloqueio desse destino e a exigência de provar os demais transportes reais. A propagação do estado na Cloudflare e os relatórios de dimensões processadas permanecem pendentes.

Para repetir a prova da tag pública sem enviar eventos:

```powershell
$env:GA4_TEST_PUBLIC_TAG = '1'
$env:GA4_BROWSER_CHANNEL = 'chrome'
node --test --test-name-pattern 'current public Google tag' .github/scripts/test-analytics.cjs
Remove-Item Env:GA4_TEST_PUBLIC_TAG, Env:GA4_BROWSER_CHANNEL
```

Com autorização de envio, o modo `GA4_TEST_LIVE=1` e `GA4_BROWSER_CHANNEL=chrome` habilita somente o teste `authorized Chrome session` no mesmo script. O navegador serve o site candidato por interceptação local, bloqueia a resolução do domínio publicado e só libera a tag e uma visualização sintética após o aceite. O teste rejeita payload com dados privados ou parâmetros divergentes. Dimensões ausentes fazem o teste falhar mesmo se o coletor responder com sucesso. Os dois modos ficam desabilitados na execução normal da CI.

### Critérios indispensáveis

| Controle | Evidência exigida no candidato |
| --- | --- |
| Cookies e finalidade | Resolver a renovação constatada no cookie de fluxo. Reconfirmar a validade inicial de até 7.776.000 segundos observada no candidato, sem avanço do vencimento, escolha local de até 90 dias e remoção na revogação. Revalidar apenas a diferença remota autorizada com as APIs e o ensaio acima. Confirmar avisos PT-BR, EN e ES-419, titularidade, acesso mínimo, granularidade, compartilhamentos residuais, finalidade, base legal, transferência, retenção e direitos no checkpoint. |
| Consentimento e dados | Em perfil descartável, ausência, recusa, escolha vencida e armazenamento indisponível produzem zero requisições Google e zero cookies. Com aceite, inspecionar o tráfego sanitizado e verificar um destino, um page view por navegação elegível, downloads, links profissionais e eventos nativos compatíveis. Cruzar os cinco valores do contrato com a Data API após o processamento. Verificar exclusões, publicidade sempre negada, zero pings após revogação, inclusive durante a carga e entre duas abas. Conferir query, fragmento, referenciador, campos privados, BFCache, offline e reconexão. |
| Transporte e contenção | Testar a tag real com o Worker candidato ativo e sem Bypass for network. Revisar o método e destino de cada requisição, CORS, CSP HTTP e meta nas duas classes, Trusted Types e a negativa de destinos e redirects. Confirmar bloqueio de uma aba com a tag carregada e de um shell antigo que volta à rede. Confirmar a decisão negada a partir da borda, sem cache, cookies ou encaminhamento para Azure. Medir latência da consulta e comparar Lighthouse nos mesmos cenários com e sem aceite. |
| Elegibilidade | Validar primeiro um Chrome desktop Windows x64 com sua versão registrada. O filtro por versão e plataforma define o grupo candidato. A sonda do Worker e a confirmação de consentimento por envio são exigidas dentro do grupo. O Firefox da matriz falhou na sonda de keepalive. WebKit demonstrou que o controle pode receber cookie mesmo com credentials omit. Edge, Firefox, Safari, iOS, Android e PWA instalado permanecem fora até prova equivalente. Playwright com UA de fixture não comprova a versão de um navegador real. |
| Qualidade e reversão | Confirmar Site validation, SEO validation, Accessibility, Lighthouse CI, PWA e GitHub Actions security no SHA aprovado. Verificar teclado, foco, reflow em 320/360/390/768/1024/1440 px, caminho de recusa, revogação e avisos. Fixar e identificar o artefato desabilitado, o responsável pela negativa e a autorização para o procedimento de rollback. |

### Prova integrada e decisão única

Usar um único registro no PR vinculado ao SHA, com evidências sanitizadas e resultado por navegador, versão, sistema e modalidade. O mantenedor registra ali (1) aceites de privacidade e da ADR, e a autorização da janela isolada para o fluxo já homologado, (2) resultados e escopo da primeira coorte, e (3) GO ou NO-GO explícito para merge e publicação pública, com o mínimo de contexto operacional. Uma autorização de ensaio se limita ao perfil, fluxo, dispositivos e janela registrados. A renovação do cookie de fluxo bloqueia o GO.

Para o ensaio real, baixar uma cópia efêmera do candidato em perfil descartável. Servir shell, módulo e Worker do mesmo candidato sob origem canônica isolada, com a meta e o header candidatos e com todos os caminhos fora do ensaio bloqueados. Fazer o estado alternar somente nessa instância de teste, sem usar credenciais nem ativar o domínio público. O teste com overrides públicos e Bypass for network fica restrito à conferência isolada da CSP do documento. O Service Worker, sua prova de cache antigo e as duas CSPs devem ser aferidos juntos antes de aprovar a coorte. Registrar o consentimento e o conjunto de ações controladas antes de enviar qualquer evento. Usar `preflight`, `realtime --expect` e `dimensions` da ferramenta existente, com as contagens derivadas das ações e a data no fuso da propriedade. DebugView só se necessário no perfil descartável. Eliminar os dados de teste conforme a retenção e o procedimento já aprovados.

### Publicação e rollback autorizados

1. Incluir neste mesmo PR `measurementId: "G-2FV9XXP4RE"`, `enabled: true` e a versão comprovada em `approvedBrowser` depois de resolver os bloqueios. Gerar novamente SEO e PWA. Se houver mudança material na finalidade ou nos dados, renovar a versão de preferência antes do aceite. Fixar a versão do Worker que contém a rota de estado, com `PORTFOLIO_ANALYTICS` ausente ou em `deny-v1`.
2. Após o GO explícito, usar o fluxo protegido para publicar o gateway e o site. Conferir que o estado continua em 404 com `Cache-Control: no-store`, que um pedido com cookie continua negado e que a sonda de rede retorna 404. Revalidar o header e a meta das classes institucional e currículo. O único acréscimo de CSP é a URL exata da sonda. A borda existente usa o mesmo caminho `/api/*`; não criar rota ou ambiente adicional.
3. Só depois dos checks técnicos, o responsável habilita `PORTFOLIO_ANALYTICS=allow-v1` no Worker existente, de acordo com a autorização. Verificar a versão efetiva, o tráfego da borda e a coleta em perfil autorizado. Medir propagação ao retirar a permissão durante a janela, antes de liberar a coleta pública de forma continuada. Cada documento elegível continua exigindo consentimento vigente.
4. Diante de tráfego sem aceite, divergência de cookies, duplicação, dado fora do contrato ou falha de revogação, retirar primeiro a permissão na borda e verificar o 404 sem cache com uma aba que já carregou a tag. Em seguida, publicar a reversão protegida do módulo e manter o Worker com o bloqueio instalado. Preservar a negativa durante a atualização dos shells. Uma requisição já iniciada pode chegar ao fornecedor. Desativar relatórios ou pausar GTM não interrompe a tag direta.

### Melhorias posteriores

Ampliar navegadores e PWA instalado após evidência equivalente. Ajustar painéis e eventos principais quando houver volume para uma decisão. Manter a consulta por requisição no piloto de baixo tráfego. Avaliar otimização somente com medição que preserve a contenção. Relatórios consolidados de tendências podem esperar. A prova de recepção e das dimensões da sessão controlada continua obrigatória.
