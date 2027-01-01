# Decisões arquiteturais do portfólio

Este diretório registra escolhas que alteram responsabilidades, infraestrutura ou operação do portfólio. As ADRs descrevem o problema, a decisão e os custos aceitos. Detalhes de implementação permanecem na documentação técnica e no código.

| ADR | Decisão | Status |
| --- | --- | --- |
| [0001](0001-manter-portfolio-estatico-no-github-pages.md) | Manter o portfólio público no GitHub Pages | Accepted |
| [0002](0002-oferecer-pwa-progressiva-com-suporte-offline.md) | Instalação e navegação offline como recursos progressivos | Accepted |
| [0003](0003-versionar-decisoes-e-validar-com-adr-guard.md) | Versionar decisões e validá-las no CI | Accepted |
| [0004](0004-planejar-backend-separado-para-web-push.md) | Serviço Web Push serverless na GCP | Superseded |
| [0005](0005-notificar-artigos-apos-publicacao-confirmada.md) | Notificar apenas artigos PT-BR após publicação confirmada | Proposed |
| [0006](0006-proteger-dados-de-inscricoes-web-push.md) | Minimizar e proteger dados das inscrições | Accepted |
| [0007](0007-oferecer-web-push-em-navegadores-compativeis.md) | Inscrição em navegadores compatíveis, inclusive desktop | Proposed |
| [0008](0008-gerenciar-infraestrutura-gcp-com-terraform-no-monorepo.md) | Terraform e governança da GCP no monorepo | Superseded |
| [0009](0009-adotar-azure-para-web-push-por-custo.md) | Adotar Azure para Web Push por controle de custos | Accepted |
| [0010](0010-tratar-acessibilidade-como-requisito-transversal.md) | Tratar acessibilidade como requisito transversal e selecionar auditorias de PR por impacto | Proposed |
| [0011](0011-preferencias-de-contraste-locais.md) | Preferências locais de contraste | Proposed |
| [0012](0012-controlar-publicacao-por-release-manual.md) | Coordenar releases manuais do monorepo | Accepted |
| [0013](0013-sonarqube-cloud-no-ci.md) | Executar análise SonarQube Cloud no CI e delimitar a duplicação de HTML autoral gerado | Proposed |
| [0014](0014-gerenciar-cosmos-sem-chaves-e-separar-iam.md) | Gerenciar Cosmos sem chaves e separar o IAM de runtime | Accepted |
| [0015](0015-segregar-resource-groups-state-workload.md) | Segregar os Resource Groups de State e workload | Accepted |
| [0016](0016-gerenciar-flex-via-azapi-sem-credenciais.md) | Gerenciar Function Flex via AzAPI sem credenciais de publicação | Accepted |
| [0017](0017-gerenciar-log-analytics-via-azapi-sem-chaves.md) | Gerenciar Log Analytics via AzAPI sem chaves locais | Accepted |
| [0018](0018-segregar-diagnostic-settings.md) | Segregar o provisionamento de Diagnostic Settings | Accepted |
| [0019](0019-restringir-escrita-de-diagnostics-do-provisionador.md) | Restringir escrita de Diagnostics do provisionador | Accepted |
| [0020](0020-gerenciar-tls-da-function-no-config-web.md) | Gerenciar TLS da Function no recurso config/web | Accepted |
| [0021](0021-publicar-contratos-estaticos-agent-readiness.md) | Publicar contratos estáticos de Agent Readiness | Accepted |
| [0022](0022-consolidar-privacidade-web-push-antes-do-piloto.md) | Consolidar a privacidade Web Push e abrir em duas janelas sem piloto independente | Accepted |
| [0023](0023-isolar-teste-manual-web-push.md) | Isolar o teste manual de Web Push do fluxo editorial | Proposed |
| [0024](0024-gerenciar-cors-nativo-e-origem-publica.md) | Gerenciar CORS nativo e restringir origens na transição de domínio | Proposed |
| [0025](0025-harmonizar-releases-e-autorizacao-operacional.md) | Harmonizar releases e autorização operacional persistente | Accepted |
| [0026](0026-reconciliar-publicacao-editorial-com-site-only.md) | Reconciliar publicação editorial com Site Only | Proposed |
| [0027](0027-classificar-informacoes-do-repositorio-publico.md) | Classificar informações do repositório público | Proposed |
| [0028](0028-adotar-dast-passivo-publico-e-ativo-isolado.md) | Adotar DAST passivo público e ativo isolado com orçamento explícito de inventário | Proposed |
| [0029](0029-propor-integridade-e-leitura-offline-do-pwa.md) | Adotar integridade de revisão e leitura offline explícita do PWA | Accepted |
| [0030](0030-orientar-compatibilidade-frontend-pela-web-platform-baseline.md) | Orientar adoção de recursos Web pela Baseline e por evidência de compatibilidade | Proposed |
| [0031](0031-centralizar-identidade-publica-do-dominio.md) | Centralizar a identidade pública do domínio para a migração | Proposed |
| [0032](0032-preparar-cliques-web-push-entre-origens.md) | Preparar cliques Web Push durante a transição de origem | Proposed |
| [0033](0033-preparar-politicas-de-seguranca-por-classe-de-recurso.md) | Preparar políticas de segurança por classe de recurso, com reconciliação operacional em 14/12/2026 | Proposed |
| [0034](0034-aprovar-plano-terraform-binario-antes-do-apply.md) | Aprovar plano Terraform binário antes do Apply | Proposed |
| [0035](0035-expor-biblioteca-offline-no-shell-institucional.md) | Expor biblioteca offline no shell institucional com disponibilidade verificada | Accepted |
| [0036](0036-gerar-acervo-editorial-estatico-a-partir-dos-catalogos.md) | Gerar acervo editorial estático, cumulativo e classificado pelo idioma dos artigos | Accepted |
| [0037](0037-preservar-identidade-e-idioma-do-pwa-instalado.md) | Preservar identidade e idioma do PWA instalado | Proposed |
| [0038](0038-propor-publicacao-editorial-incremental.md) | Propor publicação editorial incremental com evidência por revisão e auditoria Lighthouse por impacto | Proposed |
| [0039](0039-propor-cache-exato-dos-pdfs.md) | Propor cache exato e validado dos PDFs derivados | Proposed |
| [0040](0040-propor-gateway-edge-para-web-push.md) | Gateway de borda para Web Push; ambiente único, cutover coordenado com reinscrição de dispositivos próprios, IAM, State OIDC, Turnstile e regras Free | Accepted |
| [0041](0041-preparar-custodia-do-plano-da-route-cloudflare.md) | Custódia privada configurada para o plano da Route Cloudflare e gate OIDC dedicado | Accepted |
| [0042](0042-vincular-plano-binario-da-route-cloudflare-ao-apply.md) | Plano binário privado da Route Cloudflare, revisão humana e Apply dos mesmos bytes | Accepted |
| [0043](0043-governar-janela-administrativa-web-push.md) | Governar janela administrativa temporária de Web Push e nomes de Functions Linux | Accepted |
| [0044](0044-adotar-fonte-markdown-para-artigos-autorais.md) | Adotar Markdown versionado para artigos autorais multilíngues e suspender temporariamente a sincronização RSS automática externa | Proposed |
| [0045](0045-propor-web-push-para-artigos-autorais-pt-br.md) | Integrar artigos autorais PT-BR à reconciliação Web Push e preservar a compatibilidade dos clientes | Proposed |
| [0046](0046-propor-release-de-configuracao-no-mesmo-sha.md) | Propor release de configuração no mesmo SHA com evidência e recuperação próprias | Proposed |
| [0047](0047-propor-origin-trial-webmcp-no-html.md) | Propor Origin Trial do WebMCP nas páginas estáticas que registram ferramentas | Proposed |
| [0048](0048-concentrar-descoberta-editorial-em-artigos-autorais.md) | Concentrar a descoberta editorial em inglês e espanhol nos artigos autorais | Proposed |
| [0049](0049-propor-evolucao-compativel-do-webmcp.md) | Propor evolução compatível dos contratos e do ciclo de vida do WebMCP | Proposed |
| [0050](0050-propor-consulta-e-lista-de-leitura-local.md) | Propor consulta e lista de leitura local de artigos | Proposed |
| [0051](0051-propor-prova-de-recuperacao-isolada-web-push.md) | Propor prova de recuperação isolada de Web Push | Proposed |
| [0052](0052-propor-narracao-local-dos-artigos.md) | Propor narração local dos artigos | Proposed |
| [0053](0053-propor-ga4-com-consentimento-basico.md) | GA4 com Consent Mode básico e contenção no Service Worker | Accepted |
| [0054](0054-propor-recuperacao-isolada-entre-tentativas.md) | Propor recuperação isolada entre tentativas de release | Proposed |
| [0055](0055-propor-design-system-e-motion-mini.md) | Propor identidade visual compartilhada e Motion Mini para a navegação | Proposed |
| [0056](0056-propor-aprovacao-consolidada-e-recuperacao-de-release.md) | Propor aprovação consolidada e recuperação de release | Proposed |
| [0057](0057-propor-eligibilidade-e-recuperacao-ga4.md) | Elegibilidade por capacidade e recuperação segura do GA4 | Accepted |
| [0058](0058-propor-ga4-em-pwa-instalado.md) | GA4 em PWA instalado com autorização independente | Proposed |
| [0059](0059-propor-medicao-de-interacoes-publicas-ga4.md) | Medição de interações públicas com GA4 | Proposed |
| [0060](0060-propor-snapshot-editorial-engenharia-dotnet.md) | Integrar Engenharia .NET por snapshot editorial verificado | Proposed |
| [0061](0061-propor-web-push-para-edicoes-do-livro.md) | Notificar edições oficiais de Engenharia .NET com consentimento próprio | Proposed |
| [0062](0062-propor-evolucao-da-descoberta-agentica.md) | Evoluir a descoberta agêntica estática | Proposed |
| [0063](0063-propor-contagem-publica-de-downloads-do-livro.md) | Propor contagem pública de downloads do livro | Proposed |

A [reconciliação de dezembro de 2026](../specs/reconciliacao-adr-2026-12.md) relaciona as decisões a implementação, evidências e encaminhamentos de aceite.

## Como manter

- Cada decisão ocupa um arquivo `NNNN-descricao.md`, com as seções canônicas `Status`, `Context`, `Decision` e `Consequences`.
- `Accepted` identifica uma decisão adotada. `Proposed` significa que ela ainda depende de avaliação e aprovação, mesmo quando o texto descreve uma solução preferida.
- Atualizações devem preservar a história e explicitar mudança de contexto, substituição ou impacto. Não tratar o resultado da CI como aprovação da decisão.
- Incluir novas ADRs e alterações de status neste índice no mesmo PR. A validação automática está em [ADR Guard](../../.github/workflows/adr-guard.yml) e utiliza `command: check`.
- ADRs são documentação interna e não alteram, por si só, o conteúdo indexável do site ou o `sitemap.xml`.

O [ADR Guard](https://github.com/rodri-oliveira-dev/adr-guard) valida estrutura e relacionamentos. A revisão do mérito técnico permanece responsabilidade humana.
