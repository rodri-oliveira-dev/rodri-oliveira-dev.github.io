# Homologação de Analytics

**Piloto aprovado para publicação manual.** Os PRs [#499](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/499) e [#500](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/500) fornecem a auditoria administrativa e a homologação para Chrome 159 desktop Windows x64 em abas do navegador. O PR de ativação configura o site para uma única publicação Full com a negativa do Worker vigente. A liberação da coleta depende do smoke e da habilitação manual na borda. A confirmação das cinco dimensões processadas segue **PENDENTE**, sob o aceite explícito registrado abaixo.

A revisão substitui os filtros do piloto e acrescenta recuperação e diagnóstico. O mantenedor aprovou expressamente a elegibilidade por capacidades na ADR 0057 em 22/12/2026. A coleta ampliada depende de homologação da revisão, aprovação protegida da publicação, smoke sob negativa e autorização operacional antes de habilitar a borda. Consulte a [homologação da revisão](#diagnóstico-de-indisponibilidade-e-homologação-da-revisão) e a [ADR 0057](../../adr/0057-propor-eligibilidade-e-recuperacao-ga4.md).

O piloto e seus resultados abaixo se referem às abas convencionais. A ampliação ao modo instalado segue a [ADR 0058 proposta](../../adr/0058-propor-ga4-em-pwa-instalado.md) e o procedimento de [homologação e ativação do PWA](#homologação-e-ativação-do-pwa-instalado).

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
- `audit` fica reservado para uma auditoria nova quando houver mudança de escopo. Ele pagina as coleções aplicáveis e verifica a configuração local do piloto ou do rollback e os contratos administrativos. O código `0` cobre apenas as verificações executadas. Os códigos `1`, `2`, `3` e `4` indicam, respectivamente, erro de execução, erro de argumentos, evidência incompleta e divergência confirmada.
- `realtime` filtra o fluxo e a janela de 1 a 30 minutos. Mostra os eventos previstos e a contagem agregada dos demais. Com `--expect`, compara as contagens explicitamente informadas e sinaliza divergência. Na auditoria com a coleta desativada, o fluxo mostrou zero eventos na janela de 30 minutos. Uma janela vazia informa ausência de eventos reportados naquela janela.
- `dimensions` consulta a data no fuso da propriedade. Depois de processados os eventos, mostra contagens de valores previstos, ausentes e fora do contrato para `page_language`, `visit_context`, `content_type`, `destination` e `resume_language`. Ausência de linhas ou limitações do relatório deixam a evidência pendente. Os agregados podem incluir outros emissores do mesmo fluxo. Comparar com o registro da sessão, validar os payloads em contexto privado e usar DebugView e Network para as etapas negativas de consentimento e revogação. [Dimensões da Data API](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema) · [Esquema em tempo real](https://developers.google.com/analytics/devguides/reporting/data/v1/realtime-api-schema)
- A versão publicada e o destino são consultados diretamente. A auditoria evita enumerar recursos de outras propriedades, solicitações de permissões, segredos do Measurement Protocol e configurações de campanhas fora do escopo.

## Homologação incremental do PR #500

Reutilizar os resultados do #499, inclusive a amostra dos headers, a auditoria autenticada, a DPA e o contato principal. A tag direta e o fluxo atual permanecem a referência. O ensaio público executado baixa apenas o script publicado do Google e roda com a coleta interceptada. Esse cenário usa as duas CSPs com a autorização do Worker simulada. A suíte do PWA também exercita o Worker real em loopback com um coletor sintético.

O protótipo do #499 continua na matriz. Ele demonstra que um documento ativo sem contenção pode enviar após a negativa, que o Firefox exercitado não interceptou a sonda keepalive e que o WebKit exercitado pôde enviar cookie no controle apesar de `credentials: omit`. O teste do código candidato cobre o shell em cache, fetch, keepalive, beacon e imagem, destino divergente e estados do controle indisponíveis ou inválidos. A prova com tag pública confirmou a divergência de duração nominal que ficou pendente na auditoria, além da renovação de um vencimento após recarregar.

Na sessão real autorizada, o `preflight` autenticado confirmou fluxo, contêiner ao vivo, versão revisada e destino, sem repetir a auditoria. O perfil descartável reproduziu a origem canônica localmente, usou as duas CSPs candidatas e o Worker ativo, e recebeu estado de borda simulado. Na primeira passagem, o coletor recebeu uma visualização sem as três dimensões de página, apesar dos parâmetros no evento explícito. Suprimir a visualização automática e definir a duração dos cookies no escopo global da tag corrigiram as duas divergências. Na repetição autorizada, o payload apresentou `page_language`, `content_type` e `visit_context` com os valores previstos. A Data API registrou de 5 para 6 visualizações na janela de cinco minutos, com um `session_start` e um `first_visit` após o disparo. A contagem anterior é do agregado do fluxo e fica sem atribuição. As duas passagens autorizadas admitiram uma visualização sintética cada, com URL canônica e sem referenciador bruto. A revogação removeu os cookies e os perfis foram encerrados.

A CSP conteve em outra passagem isolada uma tentativa de conexão a `www.google.com`.

### Relatórios processados de 21/12/2026

A primeira consulta diária voltou sem linhas. Após o processamento, a Data API retornou 14 ocorrências de `page_view` do fluxo. Dessas, 11 tinham as três dimensões com os valores previstos e três tinham as três dimensões ausentes. A consulta conjunta por minuto, rota e dimensões mostrou que as três ocorrências incompletas vieram de `/en/`, em três minutos distintos. Dois desses minutos também continham visualizações com as três dimensões preenchidas. A passagem anterior à correção registrou um único envio incompleto na mesma rota. Os agregados são compatíveis com essa evidência, mas deixam a origem dos três registros indeterminada. O relatório do dia também não retornou cliques profissionais nem downloads.

### Sessão controlada de 22/12/2026

O mantenedor autorizou um envio sintético de cada um dos três eventos. O ensaio usou um perfil descartável do Chrome 159 desktop Windows x64, o candidato `9fa9786` e o Worker candidato ativo em origem canônica servida pela fixture local. As três ações ocorreram no mesmo documento, `/en/resume/`. Só foram encaminhados os envios previstos para o fluxo homologado, com os parâmetros do contrato e URL canônica sem query ou fragmento. A inspeção confirmou ausência de referenciador bruto, cookie no transporte e identificador de usuário fornecido pelo site.

| Evento | Dimensões comprovadas no payload | Rede | Tempo real |
| --- | --- | --- | --- |
| `page_view` | `page_language=en`, `visit_context=browser`, `content_type=resume` | 204 | 1 |
| `professional_link_click` | `destination=github` | 204 | 1 |
| `file_download` | `resume_language=en` | 204 | 1 |

A Data API mostrou zero ocorrências dos três eventos na janela de dez minutos antes do teste e uma de cada na janela consultada após o envio. A consulta inicial e a nova consulta autenticada de 22/12/2026 em `runReport` retornaram zero linhas para cada evento. **PENDENTE** para as cinco dimensões processadas. Os três HTTP 204 e as contagens no Tempo real são evidências dos respectivos estágios.

O aceite do relatório processado exige uma ocorrência com os valores da tabela e zero ocorrências com valores ausentes ou divergentes para cada evento. Usar a métrica `eventCount` em três relatórios com filtros exatos de `streamId`, `pagePath=/en/resume/`, `dateHourMinute=202612220813` no fuso da propriedade e `eventName`, com 22/12/2026 como início e fim do intervalo. Solicitar as três dimensões `customEvent:…` de `page_view` no mesmo relatório e a dimensão correspondente para cada um dos outros dois eventos. Preservar a consulta e seu resultado detalhado em contexto privado. [Dimensões da Data API](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema)

### Reconsulta autenticada de 22/12/2026 às 12h33

A Data API respondeu HTTP 200 aos três relatórios `runReport` da sessão do candidato `9fa9786`, no minuto 08h13 de `America/Sao_Paulo`. Cada relatório retornou zero linhas. A verificação dos indicadores de amostragem, limiar, truncamento e perda por cardinalidade passou nas três respostas.

| Evento | Dimensões esperadas | Linhas | Resultado |
| --- | --- | ---: | --- |
| `page_view` | `page_language=en`, `visit_context=browser`, `content_type=resume` | 0 | PENDENTE |
| `file_download` | `resume_language=en` | 0 | PENDENTE |
| `professional_link_click` | `destination=github` | 0 | PENDENTE |

Às 12h34, duas consultas de controle agrupadas por `eventName` também retornaram zero linhas para os três eventos. A primeira manteve a rota e o minuto. A segunda filtrou pelo fluxo e pelo minuto, entre os mesmos eventos. O mantenedor relatou que os três eventos aparecem no painel. O aceite das cinco dimensões continua **PENDENTE** até que haja linhas processadas atribuíveis à sessão. As requisições e respostas detalhadas foram preservadas no registro local privado.

### Expiração fixa e desempenho

O cookie de fluxo avançava o vencimento ao recarregar apesar de `cookie_update: false`. O candidato usa `cookie_expires: 0` para suprimir o prazo relativo e fornece `Expires` no `cookie_flags` com a data do aceite vigente. O ensaio com a biblioteca real e coleta interceptada verificou que os dois cookies têm exatamente essa data, que o recarregamento e um novo clique em aceitar preservam a data e que a revogação remove os cookies. O ensaio separado com `cookie_expires: 0` sozinho gerou dois cookies de sessão. Essa alternativa exigiria informar a duração da sessão e a possível restauração pelo navegador nos três avisos. A menor continuidade entre sessões pode aumentar a contagem de novos usuários e afetar atribuição. O candidato mantém o prazo já informado, com primeira validade de até 90 dias e sem renovação. [Configuração do Google](https://developers.google.com/analytics/devguides/collection/ga4/reference/config) · [Semântica de Expires e Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

Lighthouse 12.6.1 mediu três pares intercalados de navegações desktop em `/en/` no Chrome 159 Windows x64. O mesmo shell e Worker estiveram ativos nas duas condições. A condição com aceite baixou a tag real e interceptou o coletor com 204 simulado. A condição de recusa fez zero cargas da tag. As medianas de desempenho, acessibilidade, boas práticas e SEO foram 100 em ambas. O LCP foi de 581 ms com recusa e 647 ms com aceite (+66 ms). O TBT foi de 11 ms e 10 ms. O CLS permaneceu em 0,00019. O teste mede o impacto local da tag, sem incluir latência do coletor ou propagação da Cloudflare. [Lighthouse programático 12.6.1](https://github.com/GoogleChrome/lighthouse/blob/v12.6.1/docs/readme.md)

Para repetir a prova da tag pública sem enviar eventos:

```powershell
$env:GA4_TEST_PUBLIC_TAG = '1'
$env:GA4_BROWSER_CHANNEL = 'chrome'
node --test --test-name-pattern 'current public Google tag' .github/scripts/test-analytics.cjs
Remove-Item Env:GA4_TEST_PUBLIC_TAG, Env:GA4_BROWSER_CHANNEL
```

Com autorização de envio, o modo `GA4_TEST_LIVE=1` e `GA4_BROWSER_CHANNEL=chrome` habilita somente o teste `authorized Chrome session` no mesmo script. O navegador serve o site candidato por interceptação local, bloqueia a resolução do domínio publicado e só libera a tag e uma visualização sintética após o aceite. O teste rejeita payload com dados privados ou parâmetros divergentes. Dimensões ausentes fazem o teste falhar mesmo se o coletor responder com sucesso. Os dois modos ficam desabilitados na execução normal da CI.

Para reproduzir a comparação, apontar `GA4_LIGHTHOUSE_DIR` para a instalação local de Lighthouse 12.6.1, definir `GA4_BROWSER_CHANNEL=chrome` e executar `node --test --test-name-pattern 'Lighthouse compares' .github/scripts/test-analytics.cjs`. O modo intercepta a coleta e recusa execução se o envio real também estiver habilitado.

### Prova de propagação na Cloudflare

A leitura pública de baseline verificou recusa do estado, do pedido com cookie e da sonda fora do Service Worker. O gateway atende 100% do tráfego com a versão indicada por `wrangler deployments status --json`. Capturar essa versão e confirmar sua identidade antes de cada transição. Usar a listagem somente para consultar o histórico, ordenado pela data de criação. O novo header `X-Portfolio-Analytics-Policy: v1` identifica o contrato candidato, inclusive na negativa. A aplicação do site continua dependendo do status 204 e do header de permissão exato. [Versões e propagação](https://developers.cloudflare.com/workers/versions-and-deployments/)

Na janela autorizada, carregar as versões candidatas apenas no Worker existente, com as rotas e as configurações de acesso atuais. Manter o Worker ativo a 100%. Inserir a versão candidata permissiva a 0% e solicitar o estado pelo override de versão apenas no caminho do Analytics. Conferir a permissão 204, as negativas com cookie/query e a recusa da sonda fora do Service Worker. Trocar a candidata a 0% pela versão com negativa. Verificar se o override da versão anterior deixa de obter permissão e se o override da candidata de negação retorna 404 com o marcador. Observar dois resultados consecutivos de cada transição nos pontos de teste autorizados e registrar latência e abrangência agregadas. Restaurar a versão originalmente ativa como única versão a 100% e repetir a leitura de baseline. Desativar publicações adicionais se a linha de base divergir. A prova a 0% verifica o contrato e a propagação dos overrides. O smoke do deploy definitivo deve comprovar a nova versão protegida a 100% durante a janela de publicação. [Overrides com 0%](https://developers.cloudflare.com/workers/versions-and-deployments/version-overrides/) · [Retorno a uma versão](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/)

`python .github/scripts/verify-analytics-edge.py baseline` executa a leitura pública inicial e de encerramento. Para a candidata, preencha `PORTFOLIO_ANALYTICS_VERSION_OVERRIDE` privadamente e use `verify-analytics-edge.py allow --wait-seconds 120` ou `deny --wait-seconds 120`. Para confirmar a retirada de uma versão que permitia, use o override antigo com `baseline --wait-seconds 120`. Cada execução retorna apenas fase, contagens, resultado e tempo. Qualquer upload, alteração de distribuição, teste com versão remota ou restauração depende do aceite explícito da janela.

Na janela de 21/12/2026, uma referência incorreta ao histórico exigiu restaurar o Worker original antes da repetição. Na prova concluída, o Worker original serviu 100% do tráfego padrão durante as duas transições e a candidata serviu 0%. Em uma localização observada, duas consultas consecutivas confirmaram permissão em 5,50 s, negativa em 5,56 s e retirada do override permissivo em 5,57 s. Os tempos incluem o intervalo de 5 s entre leituras. Os controles com cookie, query e sonda de rede foram recusados. A retirada das candidatas deixou a versão original como única ativa a 100%, com a baseline pública confirmada. Esses resultados descrevem a amostra acessível e a propagação por override durante o ensaio.

### Critérios indispensáveis

| Controle | Evidência exigida no candidato |
| --- | --- |
| Cookies e finalidade | A correção do vencimento fixo e a remoção na revogação passaram com a tag real. Confirmar no checkpoint o prazo do primeiro aceite, os avisos PT-BR, EN e ES-419, a titularidade, o acesso mínimo, a granularidade, os compartilhamentos residuais, a finalidade, a base legal, a transferência, a retenção e os direitos. |
| Consentimento e dados | Em perfil descartável, ausência, recusa, escolha vencida e armazenamento indisponível produzem zero requisições Google e zero cookies. Com aceite, inspecionar o tráfego sanitizado e verificar um destino, um page view por navegação elegível, downloads, links profissionais e eventos nativos compatíveis. Cruzar os cinco valores do contrato com a Data API após o processamento. Verificar exclusões, publicidade sempre negada, zero pings após revogação, inclusive durante a carga e entre duas abas. Conferir query, fragmento, referenciador, campos privados, BFCache, offline e reconexão. |
| Transporte e contenção | Testar a tag real com o Worker candidato ativo e sem Bypass for network. Revisar o método e destino de cada requisição, CORS, CSP HTTP e meta nas duas classes, Trusted Types e a negativa de destinos e redirects. Confirmar bloqueio de uma aba com a tag carregada e de um shell antigo que volta à rede. Confirmar a decisão negada a partir da borda, sem cache, cookies ou encaminhamento para Azure. Medir latência da consulta e comparar Lighthouse nos mesmos cenários com e sem aceite. |
| Elegibilidade | Registrar navegador, versão, modo de exibição e resultado da sonda interceptada. Validar Chromium, Firefox, WebKit, Chrome e Edge, além de Android e iOS em dispositivos quando disponíveis. Em qualquer navegador escolhido, confirmar que uma sonda enviada diretamente à rede mantém a tag desligada. O modo instalado continua excluído. |
| Qualidade e reversão | Confirmar Site validation, SEO validation, Accessibility, Lighthouse CI, PWA e GitHub Actions security no SHA aprovado. Verificar teclado, foco, reflow em 320/360/390/768/1024/1440 px, caminho de recusa, revogação e avisos. Fixar e identificar o artefato desabilitado, o responsável pela negativa e a autorização para o procedimento de rollback. |

### Decisão do mantenedor em 22/12/2026

O mantenedor aprovou a expiração fixa, os avisos e a ADR para Chrome 159 desktop Windows x64. A janela de validação da Cloudflare a 0% e a sessão isolada dos três eventos foram concluídas conforme as evidências acima. Após a reconsulta sem linhas, o mantenedor respondeu explicitamente “Aceito o risco e a confirmação pós-deploy”. O aceite permite preparar a ativação do piloto de baixo tráfego e transfere a confirmação das cinco dimensões para o monitoramento pós-deploy. O resultado permanece **PENDENTE**. Os gates do SHA, o merge manual, as aprovações de publicação e os smokes continuam exigidos.

Para o ensaio real, baixar uma cópia efêmera do candidato em perfil descartável. Servir shell, módulo e Worker do mesmo candidato sob origem canônica isolada, com a meta e o header candidatos e com todos os caminhos fora do ensaio bloqueados. Fazer o estado alternar somente nessa instância de teste, sem usar credenciais nem ativar o domínio público. O teste com overrides públicos e Bypass for network fica restrito à conferência isolada da CSP do documento. O Service Worker, sua prova de cache antigo e as duas CSPs devem ser aferidos juntos antes de aprovar a coorte. Registrar o consentimento e o conjunto de ações controladas antes de enviar qualquer evento. Usar `preflight`, `realtime --expect` e `dimensions` da ferramenta existente, com as contagens derivadas das ações e a data no fuso da propriedade. DebugView só se necessário no perfil descartável. Eliminar os dados de teste conforme a retenção e o procedimento já aprovados.

### Publicação manual do piloto

1. **Fixar o SHA.** Após o merge manual, confirmar os gates do SHA efetivo na `main`. Usar um checkout limpo desse SHA. Registrar em contexto privado a versão ativa do Worker, as referências de rollback e o responsável pela janela. Confirmar que `PORTFOLIO_ANALYTICS` está ausente ou em `deny-v1` e preservar os demais bindings. Reutilizar as políticas e rotas atuais no ambiente produtivo.
2. **Publicar o Worker com negativa.** Despachar o workflow protegido abaixo e aprovar o Environment do job `Publish reviewed production Worker` para o SHA exato. Em Cloudflare, confirmar uma única versão candidata a 100%, com os bindings exigidos preservados. Limpar o override local e exigir PASS do comando `deny`, incluindo 404 sem cache, negativas com cookie e query e sonda direta negada. O marcador `X-Portfolio-Analytics-Policy: v1` distingue esse código do Worker anterior.

   ```powershell
   $gaReleaseRepo = 'rodri-oliveira-dev/rodri-oliveira-dev.github.io'
   $gaReleaseSha = gh api "repos/$gaReleaseRepo/git/ref/heads/main" --jq '.object.sha'
   gh workflow run edge-worker.yml --repo $gaReleaseRepo --ref main -f target=production -f "expected_sha=$gaReleaseSha"
   Remove-Item Env:PORTFOLIO_ANALYTICS_VERSION_OVERRIDE -ErrorAction SilentlyContinue
   python .github/scripts/verify-analytics-edge.py deny --wait-seconds 120
   ```

   Conferir também os cabeçalhos HTTP de `/`, `/en/`, `/es/`, `/curriculo/`, `/en/resume/` e `/es/curriculo/`. A última evidência versionada de cabeçalhos antecede a sonda. Se os cabeçalhos ainda divergirem, na janela autorizada usar **Rules → Transform Rules → Modify Response Header** do domínio. Editar as regras existentes `csp-institutional` e `csp-resume` para aplicar, com **Set static**, seus valores de `enforcementCsp` em `.github/security-edge-policy.json`. Preservar expressões, ordem e demais controles. Repetir o HEAD e exigir um único cabeçalho igual ao valor da classe em todas as seis rotas antes do Full. [Referência operacional de CSP](../../security/cloudflare-final-runbook.md#revisão-para-analytics-em-18122026) · [Transform Rules](https://developers.cloudflare.com/rules/transform/response-header-modification/)

3. **Publicar uma única Full.** Confirmar que a `main` continua no SHA fixado e que o Worker está em negativa. Despachar `Release and Deploy` e conferir o `headSha` do run antes das aprovações. Aprovar `release-dev` e os gates protegidos aplicáveis aos planos da tentativa, conforme o [runbook de releases](../../release-workflows.md#autorização-versionada-e-aprovação-da-execução). Usar Web Push em `dry-run` nesta publicação. Se o diff acumulado exigir migração de chaves, aplicar a confirmação e o gate específico do Full com as evidências nele exigidas. Aguardar Pages, smoke, tag, GitHub Release e estado final do Full.

   ```powershell
   if ((gh api "repos/$gaReleaseRepo/git/ref/heads/main" --jq '.object.sha') -cne $gaReleaseSha) {
       throw 'A main mudou. Revise o novo SHA antes de publicar.'
   }
   gh workflow run deploy-pages.yml --repo $gaReleaseRepo --ref main -f validation_only=false -f bump=patch -f web_push_mode=dry-run -f indexnow_mode=submit
   ```

4. **Fazer smoke com coleta bloqueada.** Repetir `verify-analytics-edge.py deny --wait-seconds 120`. Conferir o módulo e a revisão de `sw.js` servidos contra o artefato publicado. Conferir a CSP HTTP e a meta das classes institucional e currículo, nas três línguas, incluindo a URL exata da sonda e Trusted Types. Em um perfil descartável Chrome 159 desktop Windows x64, aguardar o controle do Service Worker e verificar os avisos e as preferências no rodapé. Mesmo após o clique de aceite, exigir zero requisições Google e zero cookies analíticos enquanto a borda estiver negada. Encerrar esse perfil.

   Para ter uma amostra atribuível nos relatórios processados, manter a borda em `deny-v1` durante uma sessão isolada autorizada, a partir do SHA publicado. Usar o perfil descartável e a fixture local sob a origem canônica, com o Worker servindo a sonda nessa instância e apenas os três envios previstos liberados. Reservar o fluxo para essa sessão e suspender outros ensaios até o fim da janela. Registrar privadamente rota, evento e minuto de cada envio no fuso da propriedade, com evidências de negativa pública antes e depois, payloads sanitizados, HTTP 204 e Tempo real. Executar no checkout do SHA publicado.

   ```powershell
   $env:GA4_BROWSER_CHANNEL = 'chrome'
   $env:GA4_TEST_LIVE = 'dimensions'
   try {
       node --test --test-name-pattern 'the authorized Chrome session verifies only the three pilot events' .github/scripts/test-analytics.cjs
       if ($LASTEXITCODE) { throw 'O ensaio isolado falhou.' }
   } finally {
       Remove-Item Env:GA4_BROWSER_CHANNEL, Env:GA4_TEST_LIVE
   }
   ```

5. **Habilitar a borda sob supervisão.** Para a elegibilidade ampliada, registrar a homologação da matriz desta revisão com coletor simulado, a aprovação protegida da Full, o smoke do SHA publicado com `deny-v1` e a autorização operacional explícita do mantenedor para ativar. A ADR 0057 registra a aprovação arquitetural. Cumpridos os gates operacionais, em Cloudflare, no Worker produtivo existente, abrir **Settings → Variables and Secrets**, definir a variável de texto `PORTFOLIO_ANALYTICS` como `allow-v1` e selecionar **Deploy**. Confirmar em **Deployments** a nova versão única a 100% e executar `python .github/scripts/verify-analytics-edge.py allow --wait-seconds 120`. Exigir 204 sem cache e controles negativos aprovados. Manter a sessão do operador aberta para a reversão imediata. [Variáveis no painel Cloudflare](https://developers.cloudflare.com/workers/configuration/environment-variables/)
6. **Fazer smoke com coleta permitida.** Em perfil descartável autorizado, conferir zero requisições e cookies antes do aceite e após recusar. Em um perfil limpo e em aba elegível, aceitar e executar uma vez cada evento da sessão controlada. Conferir no navegador o destino, as cinco dimensões, o prazo fixo dos cookies e o 204. Consultar o Tempo real como observação do fluxo, pois pode incluir visitantes. Revogar, confirmar remoção dos cookies e ausência de novos envios. Confirmar que navegadores sem contenção verificada e o PWA instalado ficam sem coleta. Durante a janela, voltar a `deny-v1` com uma aba que já carregou a tag, cronometrar a convergência e comprovar que a aba não volta a enviar. Só restabelecer `allow-v1` após esse teste passar e confirmar novamente a versão única e o smoke da borda.

### Monitoramento pós-deploy e rollback

- O mantenedor reconsulta a sessão de 22/12 e a amostra isolada pós-deploy nas primeiras 24 horas e, se necessário, até 48 horas após o smoke. Usar os filtros e valores da [sessão controlada](#sessão-controlada-de-22122026), ajustando data, minuto e rota para cada evento da amostra pós-deploy. Vincular o resultado à janela em que o fluxo estava reservado e a borda negava a coleta pública. Qualquer linha de origem ambígua, incluindo as observadas durante `allow-v1`, fica **PENDENTE**. Relatórios vazios, com limitação ou incompletos também ficam **PENDENTE**. Valores ausentes ou divergentes em resultado completo e atribuível ficam **FAIL**. Publicar apenas contagens e estados sanitizados, com evidência vinculada ao SHA e à janela. O prazo operacional considera a janela típica de processamento. [Atualização dos dados do GA4](https://support.google.com/analytics/answer/11198161?hl=pt-BR)
- Se houver divergência, coleta sem aceite, duplicação, falha de revogação, cookie fora do prazo ou relatório ainda pendente após 48 horas, publicar imediatamente `deny-v1` no mesmo Worker. Confirmar a versão única a 100%, o PASS de `verify-analytics-edge.py deny --wait-seconds 120` e a interrupção dos novos envios em uma aba que já carregou a tag. Uma requisição já iniciada pode chegar ao Google.
- Manter o Worker com o bloqueio e publicar a reversão do site pelo fluxo protegido. Restaurar `enabled: false`, esvaziar `measurementId`, restaurar os avisos desativados e regenerar sitemap e revisão do shell. Manter `deny-v1` durante a atualização dos clientes em cache.

### Melhorias posteriores

Ampliar navegadores e PWA instalado após evidência equivalente. Ajustar painéis e eventos principais quando houver volume para uma decisão. Manter a consulta por requisição no piloto de baixo tráfego. Avaliar otimização somente com medição que preserve a contenção. Relatórios consolidados de tendências podem esperar.


## Diagnóstico de indisponibilidade e homologação da revisão

### Entrada por âncora e aquisição do controlador

- `page-ineligible` em `/#projects` era consequência da comparação literal entre a URL de entrada e a canônica. O registro síncrono em `site.js` valida os destinos públicos do próprio documento quando o restante da URL coincide exatamente com a canônica. O contrato inclui links de acessibilidade, seções das homepages, currículos, serviços, estudos de caso, sumários editoriais e seções das páginas de RSS. A sonda e a tag continuam fora das entradas com query, fragmentos privados ou retomada de leitura, mesmo quando outro script remove o fragmento antes de o módulo carregar. Um documento elegível envia a URL canônica e emite no máximo um `page_view`, inclusive após navegação por âncoras ou troca do controlador.
- `worker-unavailable` indica que `/sw.js` ainda não controla o documento ou que o controlador ainda está ativando. Um registro que falhava na primeira tentativa era ignorado e deixava a aba sem nova tentativa. Uma instalação rejeitada antes de existir um worker ativo também deixava a aba sem recuperação. A fixture reproduz a rejeição do script de registro e a rejeição da instalação com um arquivo divergente. O registro agora permite até duas novas tentativas automáticas e reavalia o registro ao reconectar ou voltar à aba. O Analytics espera o controlador ativado e executa a sonda de contenção usando a preferência persistida.
- No perfil descartável, após ativar o modo de diagnóstico, conferir `data-pwa-worker-diagnostic` no elemento `html`. Os valores `policy-blocked`, `registration-failed` e `installation-failed` identificam a etapa local da falha. A última também pode ocorrer durante a instalação de uma atualização enquanto a versão anterior continua controlando a página. Em Application → Service Workers, verificar a URL do script e se a página está controlada. Para uma falha de instalação, verificar se a revisão do worker e os recursos do shell correspondem ao mesmo artefato. Para falha de registro ou política, verificar status, tipo de mídia, CSP HTTP e meta e o uso de Trusted Types no console local. Compartilhar somente os códigos e estados sanitizados. [Registro e Trusted Types](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register)
- A leitura pública da revisão publicada de 23/12/2026 encontrou 78 de 78 recursos do shell com os hashes esperados. Em Chromium com perfil novo, o worker assumiu o controle sem consentimento de Analytics. Essas verificações confirmam o estado observado nessa visita. O diagnóstico enviado pelo visitante não identifica o gatilho original da falha de registro, instalação ou controle.
- Após publicação autorizada, repetir o smoke com um perfil limpo e outro com consentimento armazenado e worker anterior. Cobrir as três homepages por URL canônica e por âncora pública, controle tardio, troca do worker e a exclusão no PWA instalado. Confirmar o comportamento em desktop e em dispositivos móveis reais, com a borda e a tag real sob a autorização operacional aplicável. A simulação local usa um coletor de loopback.

- Para conferir a privacidade de diretivas nativas de texto, usar uma frase sintética com `#:~:text=` e com `#projects:~:text=` na fixture. O navegador pode ocultar a diretiva antes da execução do JavaScript. Se a URL observável for canônica ou tiver apenas uma âncora pública, a coleta autorizada pode emitir uma visualização canônica. Se a diretiva continuar visível ou sobrar um fragmento privado, a coleta fica bloqueada. Verificar o payload e registrar somente o resultado e o motor usado. [Contrato de âncoras públicas](../../specs/ga4-consent.md#contrato-de-âncoras-públicas)

### Diagnóstico de falhas de transporte

O aviso do Chromium indica que a resposta do evento fetch foi um erro de rede. No código anterior, `analyticsTransport()` devolvia `Response.error()` para todas as recusas e falhas. A mesma sequência notificava o documento para definir `stopped = true` sem caminho de recuperação. O consentimento persistia, mas o botão de aceite e a reconexão já não podiam reativar a sessão.

Reprodução local anterior à correção em Chromium com o módulo e o Service Worker do site, borda simulada permissiva e coletor loopback. A primeira requisição chegou ao coletor, que devolveu 204 sem o header CORS. O `fetch` interno do Worker rejeitou a resposta e o documento exibiu a indisponibilidade. Com CORS restabelecido, um evento `online` e um novo clique de aceite não recuperaram a sessão. A reprodução identifica a causa do estado persistente e um gatilho concreto. O aviso isolado de produção não identifica qual falha disparou a primeira transição. As evidências fornecidas de CSP e autorização da borda já cobrem esses controles nas janelas verificadas. Não houve alteração da CSP, da configuração da Cloudflare ou dos três prazos.

Para reproduzir e diagnosticar com coletores simulados:

1. Em um perfil descartável na fixture local, ativar `sessionStorage.setItem("portfolio-analytics-debug", "1")` e recarregar. A região `[data-analytics-status]` passa a exibir o código em `data-analytics-diagnostic`. Remover a chave ao encerrar.
2. Abrir as preferências e aceitar. Conferir a resposta da sonda POST e o marcador local do Worker atual. Um 204 da sonda confirma a autorização para aquele ciclo, não a entrega de um evento. Se o Worker reiniciar, `cycle-unavailable` indica que a primeira requisição foi descartada e que uma nova sonda é necessária. No Firefox 159 exercitado, a sonda `keepalive` chegou ao servidor da fixture sem intercepção, recebeu 404 e produziu zero requisições ao coletor. A alternativa de usar uma sonda sem `keepalive` verificaria outro transporte e deixaria de comprovar a contenção.
3. Simular recusa (`edge-denied`), timeout (`edge-timeout`), estado inválido (`edge-response`) e falha de rede (`edge-unreachable`). Confirmar que só falhas transitórias permitem nova sonda e que um aceite válido não anula a negativa naquele documento.
4. Simular ausência, expiração e revogação (`consent-absent`, `consent-expired`, `consent-revoked`), atraso (`consent-timeout`) e falha de comunicação (`document-communication`). Mudar de aba, navegar por âncoras após a entrada, restaurar pelo BFCache e testar a troca do controlador. Conferir zero eventos em segundo plano quando a sessão está suspensa e só um `page_view` por documento.
5. Simular HTTP inesperado (`transport-http`), timeout de coleta (`transport-timeout`), desconexão (`offline`) e falhas sem resposta observável (`transport-unreachable` ou `tag-unreachable`). Rede, CORS e extensões podem produzir o mesmo erro. Para investigar bloqueadores, comparar perfis locais com e sem a extensão e verificar a indicação do navegador. Compartilhar somente os códigos e resultados agregados.
6. Aguardar a nova sonda ou reconectar com autorização vigente. Confirmar que a próxima interação elegível é entregue e que a falha anterior não foi reenviada. Atrasar separadamente a autorização da borda, o recibo do documento e a resposta do coletor durante a revogação. Verificar o cancelamento local após o Worker receber a invalidação, a remoção de cookies em duas abas e o bloqueio de um aceite tardio ou de uma recuperação pendente. Tráfego já recebido pelo Google não pode ser desfeito localmente. Conferir também PWA instalado, cache antigo e abertura offline.
7. Em publicação autorizada, começar com o kill switch em `deny-v1`. Confirmar as seis rotas, CSP e Trusted Types conforme o procedimento acima. A validação em propriedade GA4 real exige autorização específica. Para rollback, usar `deny-v1`, conservar o Worker protetor e publicar a configuração com coleta desativada pelo fluxo protegido.

## Homologação e ativação do PWA instalado

### Matriz física

| Dispositivo e instalação | Estado da homologação física |
| --- | --- |
| Windows, Chrome instalado pelo navegador | Pendente |
| Windows, Edge instalado pelo navegador | Pendente |
| Android, Chrome instalado pelo navegador | Pendente |
| iOS, Safari com app adicionado à Tela de Início | Pendente |

Começar em checkout descartável servido em HTTPS confiável para os dispositivos. Reproduzir a [fixture com dois servidores](../../../.github/scripts/test-pwa-analytics-containment.cjs) com a origem do site e um coletor de teste sem saída para Google. Na cópia de homologação, alinhar canônicas, origem do módulo, CSP (meta e HTTP) e destinos de teste, mantendo as mesmas diretivas e caminhos. Usar um ID sintético no módulo, no Worker e no coletor e gerar novamente os hashes da cópia. O servidor do site responde 404 à sonda que alcançar a rede e simula o endpoint de estado com negativa geral, permissão geral sem marcador PWA e permissão para ambos. No segundo servidor, adaptar a [tag simulada](../../../.github/scripts/test-analytics.cjs) para enviar ao coletor de teste, com o ID sintético na query de `/g/collect` e CORS habilitado para a origem da fixture. Registrar apenas contagens e parâmetros esperados. Usar o inspetor do aplicativo e as contagens do servidor para conferir o tráfego. Descartar a cópia e a configuração de teste ao terminar.

1. Instalar e abrir pelo atalho. Registrar SHA, revisão do Worker, sistema e versão do navegador. Verificar o rodapé e os estados nos três idiomas. Em perfil limpo, verificar ausência de tag, cookies e coletas antes do aceite e após recusar. Com transporte bloqueado, aceitar, revogar e autorizar novamente. Conferir que cada escolha salva sobrevive à reabertura e que a autorização salva indica coleta indisponível.
2. Com permissão simulada, exigir controlador ativo e sonda `keepalive` interceptada, protocolo 4 e coleta com `visit_context=pwa`. Em sessão convencional, confirmar protocolo 3 e `visit_context=browser`. Exercitar uma entrada por âncora pública com canônica no evento e uma entrada privada excluída. Se a sonda chegar ao servidor ou o Worker antigo só responder com protocolo 3, exigir zero contato com tag e coletor e registrar coleta indisponível nesse ambiente.
3. Alternar aba e PWA no mesmo perfil e observar concessão e revogação quando compartilharem armazenamento. Quando o armazenamento for separado, conferir a independência das escolhas. Revogar durante um transporte pendente do coletor simulado, confirmar invalidação do ciclo e remoção dos cookies acessíveis. Reautorizar explicitamente e confirmar um ciclo novo, com um `page_view` no novo documento elegível.
4. Colocar em segundo plano, bloquear a tela e retomar. Perder conexão, interagir offline e reconectar. Abrir um documento em cache e um fallback offline, alterar a preferência e conferir zero replay. Reabrir online com e sem consentimento salvo. Exercitar atualização e troca de controlador, inclusive após falha de instalação. Exigir uma nova sonda por retomada e um único `page_view` por documento elegível.
5. Retirar a permissão PWA com uma tag ativa. O próximo transporte deve falhar e o documento deve registrar `edge-pwa-denied`. Uma aba elegível continua operando sob a permissão geral. Em seguida, negar a permissão geral e exigir zero novos envios em ambos os contextos. Registrar por combinação as etapas aprovadas, bloqueios esperados, riscos e pendências. Compartilhar apenas resultados sanitizados.

### Publicação, ativação e rollback

1. Aprovar a ADR e registrar a decisão operacional separadamente. A publicação do código da borda usa o workflow protegido de Cloudflare para o SHA revisado e requer a permissão adicional ausente ou em `deny-v1`. A lógica de `sw.js` exige o perfil **Full** para Pages. São duas publicações autorizadas, em qualquer ordem enquanto a permissão adicional estiver em negativa. Conferir a versão única da borda a 100% e o SHA e hashes publicados por Pages.
2. Fazer o smoke de negativa do PWA com as preferências e o protocolo 4 publicados. Com a coleta geral permitida, `python .github/scripts/verify-analytics-edge.py allow --wait-seconds 120` exige 204 sem o marcador PWA e valida os controles negativos. Com a coleta geral negada, usar `deny`. Conferir zero requisições ao Google no PWA após aceite. Verificar as páginas equivalentes, a CSP e Trusted Types e confirmar o comportamento convencional sob o estado geral vigente.
3. Somente após homologação física, smoke e autorização operacional explícita, definir `PORTFOLIO_ANALYTICS_PWA` como `allow-v1` no Worker existente e aplicar o controle de versão única a 100% do piloto. A permissão PWA depende também de `PORTFOLIO_ANALYTICS=allow-v1`. Confirmar `python .github/scripts/verify-analytics-edge.py allow --pwa --wait-seconds 120`. Em janela autorizada, confirmar `visit_context=pwa`, URL canônica, deduplicação, cookies e revogação com a tag real. As validações anteriores com mock não comprovam entrega ou comportamento interno da tag real em cada instalação.
4. Para interromper a ampliação, retirar a variável adicional ou voltar a `deny-v1` nela e confirmar a convergência com `verify-analytics-edge.py allow` quando a permissão geral continuar ativa. Repetir o transporte no PWA que já carregou a tag e confirmar negativa. Para interromper toda a medição, aplicar `deny-v1` em `PORTFOLIO_ANALYTICS` e validar com `verify-analytics-edge.py deny`. Em ambos os casos, preservar o Service Worker protetor. Uma requisição já recebida pelo Google segue o processo de retenção ou exclusão.

## Homologação dos novos eventos

Aplicar o [contrato de eventos](../../specs/ga4-consent.md#eventos-e-atribuição) em checkout efêmero com tag e coletor simulados. Testar em PT-BR, EN e ES-419 com perfil limpo, perfil que recusou e perfil com consentimento vigente. As fixtures distinguem a lógica em Chromium, Firefox e WebKit da execução em instalações e aparelhos reais.

| Família física | Combinações a verificar | Evidência |
| --- | --- | --- |
| Windows | Chrome e Edge em aba e PWA, Firefox em aba | Pendente |
| macOS | Safari, Chrome e Firefox em aba, app instalado quando oferecido | Pendente |
| Linux | Chrome e Firefox em aba, app instalado quando oferecido | Pendente |
| Android | Chrome em aba e PWA, Firefox em aba, smartphone e tablet disponíveis | Pendente |
| iOS | Safari em aba e app da Tela de Início | Pendente |
| iPadOS | Safari em aba e app da Tela de Início, teclado e toque | Pendente |
| ChromeOS | Chrome em aba e PWA, modos disponíveis do dispositivo | Pendente |

1. Repetir negativa, retomada, troca do Worker, revogação e deduplicação do [roteiro PWA](#homologação-e-ativação-do-pwa-instalado). Registrar se a sonda foi interceptada e se houve permissão geral e de instalação. Se faltar capacidade, conferir controles e zero tráfego Google. Exercitar mouse, teclado e toque onde disponíveis.
2. Verificar uma visualização por página institucional, currículo, serviço, projeto, listagem, artigo e página de RSS, em rota canônica e âncoras públicas. Exercitar tags de catálogo conhecidas, `utm_source` permitido, valores malformados, query privada, entrada por busca e filtros pessoais. Usar endereços sintéticos e conferir a canônica e a ausência de query, textos digitados e referenciadores brutos no coletor.
3. Instalar pelo fluxo real. Conferir `pwa_install` quando o navegador emitir a confirmação confiável, sem atribuir instalação por reabertura ou acesso à Tela de Início. Exercitar rolagem imediata ao fim, leitura em etapas, retomada e ocultação da página. Conferir o único evento estimado somente após os limiares documentados.
4. Acionar contato e newsletter. Conferir destinos categorizados e ausência de duplicação com `professional_link_click`. Alternar idioma pelo seletor e comparar com navegação direta e retorno pelo histórico. Exercitar busca digitada, entrada por URL e restauração do filtro.
5. Testar cópia autorizada, falha e fallback manual em RSS e artigos. Abrir e cancelar o seletor nativo. Conferir que `native_requested` descreve uma solicitação e que `link_copied` depende do retorno da área de transferência. Nenhum evento identifica o destinatário. Comprovar que uma resposta que chega depois da revogação, suspensão, desconexão ou substituição de ciclo fica sem coleta.

### Configuração administrativa pendente

- Conferir as cinco dimensões existentes, incluindo os valores adicionais `article_index` e `rss` de `content_type` e as categorias adicionais de `destination`. Se aprovada, registrar a dimensão personalizada `traffic_source` com escopo Evento. O parâmetro aparece no `page_view` e indica uma categoria de origem conhecida ou `direct_or_unknown`. A propriedade mantém sua configuração de aquisição. [Dimensões com escopo Evento](https://support.google.com/analytics/answer/14239696)
- Avaliar `contact_click` e `newsletter_click` como eventos principais para acompanhar intenções. Considerar `file_download` se solicitar o PDF for um objetivo mensurável. Os três são sinais de intenção. Selecionar contagem e relatórios com o mantenedor após validar volumes e repetições. [Eventos principais no GA4](https://support.google.com/analytics/answer/9267568)
- Manter medição otimizada automática, Google Signals, remarketing e personalização desabilitados. Conferir Consent Mode básico e ausência de identificações personalizadas. Em sessão real autorizada, comparar payload sanitizado, Tempo real e relatórios processados. Registro administrativo e ativação continuam dependentes de autorização. As evidências públicas se limitam a resultados sanitizados.
