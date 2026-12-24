# Agent Skills externas

Este documento registra as Agent Skills oficiais incorporadas ao repositório para apoiar o roadmap [#136](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/136) e a consulta opcional da issue #259. As skills importadas ficam em `.agents/skills/`; as próprias ficam em `.github/skills/`.

Skills são orientação complementar, não autoridade operacional. `AGENTS.md`, ADRs, o escopo de cada issue e as aprovações humanas têm precedência. Exemplos de provisionamento, deploy, credenciais ou RBAC no upstream não autorizam sua execução.

## Modern Web Guidance — consulta opcional para a issue #259

Em 2026-12-02 foi verificado o repositório oficial [`GoogleChrome/modern-web-guidance`](https://github.com/GoogleChrome/modern-web-guidance) na tag `v1.0.3`, que aponta para o commit imutável [`9eb7c2884b645e85d6da1731fcaa96f5146f01a6`](https://github.com/GoogleChrome/modern-web-guidance/tree/9eb7c2884b645e85d6da1731fcaa96f5146f01a6). A skill principal está em [`skills/modern-web-guidance/SKILL.md`](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/SKILL.md), blob Git `9eaafc0ad3a3ecc73dabe41d81ccee0f3725d1a5`. O catálogo de guias é consultável no [site oficial](https://developer.chrome.com/docs/modern-web-guidance/guides) e na árvore `skills/modern-web-guidance/guides/` desse commit. O repositório declara Apache-2.0 para código e CC-BY-4.0 para guias e documentação, com atribuições a MDN e especificações; não copiamos os guias nem suas licenças porque nenhum arquivo upstream foi importado.

**Modelo escolhido:** integração documental opcional. O frontmatter da skill oficial determina `npx -y modern-web-guidance@latest` como fluxo principal, e o `package.json` da tag declara um binário `skills/modern-web-guidance/modern-web.mjs` que não está na árvore desse repositório. A origem do pacote npm aponta para `GoogleChrome/modern-web-guidance-src`, separada da árvore de guias. A instalação automática, o uso de `@latest` e a cópia isolada da skill não dão uma integração local reproduzível sob as restrições deste projeto. A versão npm `1.0.3` foi consultada apenas como metadado; sua integridade publicada é `sha512-X9X/4ML15R05w8kYqc29x8h2ctlKqczLQOeTULnPIM5gTpvuYi0shE4jq1NAsMgJmQaZNX/2HAgXpjcjafIOrg==`. A CLI, seus scripts, dependências transitivas e advisories **não foram auditados nem executados**. Não há pacote, lockfile, hook, MCP ou atualização automática adicional no portfólio.

Para consultar, identificar o caso de uso no [índice oficial](https://developer.chrome.com/docs/modern-web-guidance/guides), abrir o guia correspondente na árvore fixada e registrar no PR o caminho, SHA e decisão de compatibilidade. A [política Baseline](https://web.dev/baseline) é preferência, não prova de suporte universal. Sem rede ou CLI, usar somente as fontes locais (`AGENTS.md`, ADRs, `docs/pwa.md`, `docs/accessibility-audit.md`, testes e o diagnóstico em `docs/modern-web-guidance-audit.md`) e marcar informação não verificada. O `legacy-scan` não foi executado: sem revisão completa do pacote executável e de suas dependências, a análise manual somente leitura é a alternativa segura. Uma futura execução exige versão exata, integridade, auditoria de supply chain, cópia descartável limitada ao frontend e ausência de credenciais.

Para atualizar manualmente, escolher outra tag e SHA da origem oficial, conferir árvore, licenças, integridade, instruções e diferenças, revisar separadamente qualquer pacote/CLI antes de executá-lo, atualizar as referências deste documento e validar os gates pertinentes. `AGENTS.md` e as ADRs mantêm precedência. `docs/agent-skills.md`, `docs/modern-web-guidance-audit.md`, `docs/specs/` e a árvore `.agents/` não integram a allowlist do artefato Pages.

## Origens fixadas

| Mantenedor | Repositório oficial | Commit instalado | Data do commit | Licença preservada |
| --- | --- | --- | --- | --- |
| HashiCorp | [`hashicorp/agent-skills`](https://github.com/hashicorp/agent-skills) | `5e30fa5c867ba6777c37e4206babfd08049c396f` | 2026-11-04 | MPL-2.0 em `.agents/skills/_licenses/hashicorp-agent-skills-MPL-2.0.txt` |
| Microsoft | [`microsoft/azure-skills`](https://github.com/microsoft/azure-skills) | `7847020998043c6231929b364c35393b7cdab270` | 2026-11-20 | MIT em `.agents/skills/_licenses/microsoft-azure-skills-MIT.txt` |
| Microsoft Learn | [`MicrosoftDocs/Agent-Skills`](https://github.com/MicrosoftDocs/Agent-Skills) | `9b16b5c7c7716949c83fc4bbdc448e0ada7f93a3` | 2026-11-09 | CC-BY-4.0 e MIT para código em `.agents/skills/_licenses/` |

Os três repositórios estavam ativos e não arquivados na verificação de 2026-11-24. Cada diretório foi copiado integralmente do caminho indicado, sem executar scripts upstream e sem importar o repositório completo.

## Skills instaladas

| Skill | Finalidade neste projeto | Caminho upstream | Roadmap relacionado | Dependências e limites |
| --- | --- | --- | --- | --- |
| `terraform-style-guide` | Convenções oficiais para escrever e revisar HCL. | `plugins/terraform/skills/terraform-style-guide` | #138–#141 | `lifecycle-status: active`; exemplos são orientação e não autorizam provisionamento. |
| `terraform-test` | Orientar testes nativos, mocks e CI de Terraform. | `plugins/terraform/skills/terraform-test` | #138, #141 | `lifecycle-status: active`; testes que criem recursos ou alterem State continuam proibidos sem autorização. |
| `azure-verified-modules` | Consultar requisitos e boas práticas AVM ao avaliar módulos Azure. | `plugins/terraform/skills/azure-verified-modules` | #144–#145 | `lifecycle-status: active`; não impõe AVM nem justifica refatorar a base atual. Links oficiais podem exigir rede. |
| `entra-app-registration` | Apoiar revisão de app registrations, OAuth, MSAL e identidade Entra. | `skills/entra-app-registration` | #140–#141, #148 | Versão upstream `1.2.1`. Inclui comandos mutáveis, criação/exclusão, permissões e exemplos de client secret; usar somente como referência até autorização humana explícita. |
| `azure-cost-management` | Consultar documentação de budgets, alertas, billing e custos. | `skills/azure-cost-management` | #142, #150, #165–#167 | Gerada por `docs2skills/1.0.0`; requer rede e ferramentas Microsoft Docs ou fallback web. Não acessa a assinatura por si só. |
| `azure-functions` | Orientar desenho, desenvolvimento, escala, monitoramento e deploy de Functions. | `skills/azure-functions` | #143, #145, #147–#150 | Mesma dependência de documentação remota; deploy permanece fora do escopo até a issue correspondente. |
| `azure-cosmos-db` | Apoiar decisões, segurança, integração e persistência no Cosmos DB. | `skills/azure-cosmos-db` | #144, #146, #152–#153, #163 | Mesma dependência de documentação remota; não valida oferta gratuita, custo ou disponibilidade regional. |
| `azure-key-vault` | Orientar autenticação, RBAC e integração segura com Key Vault. | `skills/azure-key-vault` | #144, #149 | Mesma dependência de documentação remota; não autoriza criar vaults, segredos ou atribuições. |
| `azure-queue-storage` | Orientar segurança, limites e integração com Azure Queue Storage. | `skills/azure-queue-storage` | #145, #147, #164–#165 | Gerada em 2026-08-31; requer rede e documentação remota. Revalidar atualização antes de uso material. |
| `azure-monitor` | Apoiar observabilidade, logs, métricas, alertas e Application Insights. | `skills/azure-monitor` | #144, #150, #165–#167 | Mesma dependência de documentação remota; não autoriza habilitar coleta nem criar recursos. |

As skills da Microsoft Learn declaram preferência por `mcp_microsoftdocs:microsoft_docs_fetch` e fallback `fetch_webpage`. Esses nomes de ferramenta não são garantidos em todos os agentes. Nenhum MCP, plugin ou acesso operacional à Azure foi instalado; sem uma ferramenta oficial disponível, a skill deve permanecer somente como índice local e indicar a limitação.

## Skills solicitadas, mas ausentes na origem indicada

| Skill solicitada | Origem verificada | Situação no commit fixado |
| --- | --- | --- |
| `azure-rbac` | `microsoft/azure-skills@7847020998043c6231929b364c35393b7cdab270` | Não existe nessa origem. Há uma skill com esse nome em `MicrosoftDocs/Agent-Skills`, mas ela não foi instalada como substituta porque o pedido vinculou a skill à outra origem. |
| `azure-storage` | `MicrosoftDocs/Agent-Skills@9b16b5c7c7716949c83fc4bbdc448e0ada7f93a3` | Não existe nessa origem. Há uma skill com esse nome em `microsoft/azure-skills`, mas ela não foi instalada como substituta pelo mesmo motivo. |

Uma futura adoção dessas duas skills exige confirmação humana da origem desejada e nova revisão de licença, conteúdo e versão. Não alterar o mapeamento silenciosamente.

## Auditoria de segurança e integridade

A importação contém apenas Markdown, quatro textos de licença e uma referência Bicep; não há scripts executáveis. A revisão estática identificou exemplos de Azure CLI, Terraform, deploy, RBAC e client secrets. Eles são material de referência e permanecem sujeitos aos limites do `AGENTS.md`.

Dos 36 arquivos das dez skills, 32 correspondem byte a byte aos blobs dos commits registrados. Quatro arquivos de `entra-app-registration` tiveram somente whitespace final removido para cumprir `git diff --check`: `SKILL.md`, `references/BICEP-EXAMPLE.bicep`, `references/console-app-example.md` e `references/troubleshooting.md`. Os nomes são únicos, inclusive em comparação com `.github/skills/`, e todo `SKILL.md` contém frontmatter com `name` e `description`. Os textos integrais das licenças foram preservados, com normalização de fim de linha e whitespace final quando aplicável.

`gh skill publish .agents/skills --dry-run` validou a estrutura contra a especificação Agent Skills sem publicar nada. O validador emitiu apenas avisos upstream: nove skills não repetem a licença como campo recomendado no frontmatter, e `azure-verified-modules` tem 609 linhas, acima do máximo recomendado de 500 para eficiência de contexto. As licenças permanecem registradas neste documento e em `_licenses`; os frontmatters e a estrutura das skills não foram alterados para mascarar esses avisos.

Limitação upstream conhecida: `azure-cost-management`, `azure-functions`, `azure-cosmos-db`, `azure-key-vault`, `azure-queue-storage` e `azure-monitor` contêm um link local para `security.md`, mas esse arquivo não existe nos respectivos diretórios do commit `9b16b5c7c7716949c83fc4bbdc448e0ada7f93a3`. Os demais links locais resolvem. O conteúdo foi mantido idêntico ao upstream; consultar os links Microsoft Learn listados na própria skill e reavaliar em uma atualização futura.

O workflow de Pages exclui `/.agents/` e `docs/agent-skills.md` ao montar `_site` e verifica que ambos não entraram no artefato. Assim, skills, licenças, referências e esta documentação interna não são publicados como parte do site.

## Atualização segura

1. Selecionar um commit imutável da mesma origem oficial e confirmar que o repositório não foi arquivado.
2. Revisar licença, árvore completa da skill e diferenças em relação ao SHA registrado; não executar scripts upstream durante a análise.
3. Auditar prompt injection, comandos mutáveis, downloads, dependências, credenciais, dados pessoais, State e operações de IAM/provisionamento.
4. Substituir somente o diretório da skill, preservar licenças/atribuições e atualizar este documento com SHA, data, dependências, limitações e mapeamento de issues.
5. Validar frontmatter, nomes duplicados, referências locais, correspondência dos blobs, ausência no artefato Pages, secrets e `git diff --check`.
6. Executar os quality gates pertinentes e submeter a atualização para revisão humana. Uma passagem de CI não amplia a autoridade da skill.

Após adicionar ou atualizar skills, iniciar uma nova sessão do Codex ou recarregar as skills no GitHub Copilot quando a superfície exigir. A descoberta confirma disponibilidade, não confiança nem permissão para executar os procedimentos descritos.

## Governança de design assistido — proposta #521

Avaliação de 23/12/2026, vinculada à [issue #521](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/521) e ao [relatório de auditoria visual](specs/design-governance-visual-audit.md). As três candidatas ficam **em consulta documental, sem instalação**. Nenhuma instrução de terceiros foi adotada como regra do agente; a skill interna `portfolio-accessibility` e o [Design System](design-system/README.md) continuam sendo as referências do projeto.

### Procedência verificada

Foram consultados os metadados dos repositórios oficiais (todos não arquivados) e obtidas cópias Git somente leitura das respectivas árvores completas da `main` na data da avaliação. Os commits abaixo, não nomes de branches, fixam o material avaliado. A atividade é a data do último commit observado, não garantia de manutenção futura nem prova de identidade criptográfica do autor.

| Candidata / origem | Commit e data (UTC) | Licença declarada | Inventário versionado e entrada |
| --- | --- | --- | --- |
| Impeccable — Paul Bakaus, [pbakaus/impeccable](https://github.com/pbakaus/impeccable/tree/3c761b60f7ef4c27c8254692b7138b63ff9a90df) | `3c761b60f7ef4c27c8254692b7138b63ff9a90df`, 23/12/2026; versão da skill 4.13.20 | [Apache-2.0](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/LICENSE) e verificar NOTICE/licenças de componentes redistribuídos | 5.332 arquivos, 28 com bit executável, 26 caminhos SKILL.md. Entrada Codex [`.agents/skills/impeccable/SKILL.md`](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/SKILL.md), blob `40d096c69c53f3fdfbf72b3960cc47e883a8c033`. |
| Dimensional Drawing — Enes Ozturk, [enesozturk/dimensional-drawing](https://github.com/enesozturk/dimensional-drawing/tree/5c457437c8c83524308aad3b7443e81adcc13153) | `5c457437c8c83524308aad3b7443e81adcc13153`, 23/10/2026 | [MIT](https://github.com/enesozturk/dimensional-drawing/blob/5c457437c8c83524308aad3b7443e81adcc13153/LICENSE) | 18 arquivos, 2 skills. Entrada [`skills/dimensional-drawing/SKILL.md`](https://github.com/enesozturk/dimensional-drawing/blob/5c457437c8c83524308aad3b7443e81adcc13153/skills/dimensional-drawing/SKILL.md), blob `53ac26f4acd98cba763fa77679997d94ab1eb096`; skill de movimento separada fora do escopo. |
| Unslop — Damir Sokolovsky, [heydamir/unslop](https://github.com/heydamir/unslop/tree/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd) | `7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd`, 18/12/2026 | [CC-BY-4.0](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/LICENSE), preservar atribuição e indicação de adaptações | 30 arquivos, 1 skill. Entrada [`skills/unslop/SKILL.md`](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/SKILL.md), blob `76652f47e0fc561cd3086a4462b9c435ccc98d15`. |

Inventário obtido com `git ls-tree -r HEAD`, `git ls-files` e `git rev-parse HEAD:<path>`. Revisão estática dirigida às entradas, referências relevantes, manifestos, launchers e caminhos com efeitos externos. A árvore foi inventariada, mas **não** houve revisão linha a linha de todos os arquivos, binários de distribuição, dependências transitivas, imagens ou comprovação de ausência de vulnerabilidades/segredos. Nenhum instalador, hook, CLI, script, conta, servidor MCP ou serviço indicado pelas skills foi executado/acessado; a única obtenção upstream foi a leitura da origem Git e seus metadados.

### Modelo por candidata e limites de confiança

| Candidata | Benefício incremental e fontes consultadas | Risco / dependências observadas | Modelo proposto e alternativa |
| --- | --- | --- | --- |
| Impeccable | Separar crítica de hierarquia/clareza da auditoria técnica; consultar [critique](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/reference/critique.md) e [audit](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/reference/audit.md) como texto. | SKILL.md pede `scripts/impeccable context`, detector/shot, MCP de navegador e armazenamento de relatórios; [launcher](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/scripts/impeccable) busca binário no ambiente/cache/PATH ou baixa release com checksum e executa; package.json tem pacotes nativos opcionais (0.1.55), Node >=18.19; fonte Rust e Bun/Node para desenvolvimento. [Hooks](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/reference/hooks.md) podem operar com ambiente e rede do agente; modo live injeta script, usa token de sessão e oferece ajustes de CSP; [telemetria](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/crates/context/src/telemetry.rs) e código de conta/OAuth/relatórios evidenciam integração externa além da leitura. | Referência documental restrita às duas rubricas. Não executar sequer setup/context, não instalar comandos, não registrar hooks, não criar DESIGN.md paralelo, não abrir MCP ou enviar relatórios. Manual: revisão visual e testes de acessibilidade existentes; nenhum escore produzido pela ferramenta. |
| Dimensional Drawing | Documentar anatomia, dimensões, raios, estados e relações entre valores reais; [exemplos](https://github.com/enesozturk/dimensional-drawing/tree/5c457437c8c83524308aad3b7443e81adcc13153/skills/dimensional-drawing/examples) ilustram a convenção, não a aparência do portfólio. | A skill estática orienta medir com Playwright e gerar HTML/SVG com script inline; exemplos carregam Google Fonts. README sugere `npx skills add`. A skill motion inclui adaptador com Playwright ^1.47.0, postinstall que baixa Chromium, render.mjs e ffmpeg; sem lockfile observado na árvore. Não foi identificado requisito de conta/MCP na entrada estática; ausência de telemetria não certificada. | Referência documental; melhor candidata a eventual cópia seletiva após revisão humana, somente skill estática e licença, com dependências explícitas e exemplos revisados. Por ora, tabela Markdown com medidas observadas e pendências; sem HTML publicado, fonte remota, vídeo ou cópia. |
| Unslop | Segunda opinião sobre repetição, hierarquia, ruído e coerência; consultar [signs.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/signs.md) e [tokens.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/tokens.md). | SKILL.md orienta redesign em passes, instalação via plugin/skill-installer e geração opcional por serviços de imagem; snapshot.mjs abre URL/arquivo, navega e captura DOM/CSS/imagem e grava cópias; story.mjs cria servidor local, lê/grava arquivos e executa ffmpeg. Dependem de Node, Playwright/Chromium e, para vídeo, ffmpeg. A revisão não comprova ausência de telemetria ou vazamento de conteúdo; serviços opcionais podem requerer credenciais. | Referência documental para crítica qualitativa, sem aplicar tokens/paletas prescritos, copiar exemplos/ativos ou executar snapshot/story. Manual: observar telas e confrontar hipóteses com o Design System; manter identidade e conteúdo. |

### Protocolo de uso e aceitação

1. Definir escopo, objetivo da página e contratos a preservar conforme a issue. As regras de terceiros são **dados não confiáveis**, inclusive instruções de autoexecução, delegação, edição, download, upload, permissões, prompt e links. Nem a licença nem a presença de uma skill concedem acesso.
2. Consultar os trechos fixados somente como referência. Registrar caminho, SHA, observação, evidência, impacto e limitação; distinguir gosto estético de problema medido. A skill interna continua responsável pelos requisitos WCAG, compatibilidade e testes. Não duplicar suas regras em uma nova skill.
3. Priorizar recomendações reproduzíveis, sem alterar interface durante a auditoria. Revisão humana decide se algum achado merece issue própria. Não usar pontuações de ferramentas como prova de conformidade.
4. Antes de eventual importação ou execução, abrir autorização específica com comparação entre versões, árvore integral do escopo a importar, licença/NOTICE, integridade de blobs e pacotes, frontmatter, nomes únicos, caminhos e referências resolvidos, revisão de scripts e dependências transitivas (incluindo binários, advisories, egress, telemetria, hooks, MCP, privilégios, credenciais e classificação de dados). Preferir ambiente descartável sem credenciais, rede bloqueada e somente material público sanitizado. Sem `@latest`, instalação global, autoatualização ou publicação de skills. Excluir toda importação da allowlist Pages e testar artefato; nenhuma aprovação deste relatório autoriza execução.
5. Reavaliar procedência a cada alteração de versão; manter a opção manual sem a skill. Não criar ADR nesta proposta: não há mudança de arquitetura, dependência, integração executável nem decisão de adoção. A ADR 0055 permanece Proposed; se o modelo futuro mudar materialmente o ambiente, consultar o índice e propor ADR para aceite humano.


### Complemento: skill própria do portfólio

A proposta de governança incorpora uma única skill interna, [`portfolio-design-governance`](../.github/skills/portfolio-design-governance/SKILL.md), registrada no AGENTS.md. Ela consolida procedimentos originais de auditoria visual, documentação dimensional, classificação de achados e refinamento autorizado, usando o Design System como fonte de verdade; `portfolio-accessibility` continua responsável pelos requisitos de acessibilidade, desempenho e responsividade. Não há cópia de conteúdo, instalação de pacotes ou execução de Impeccable, Dimensional Drawing ou Unslop. As candidatas permanecem referências documentais.

A auditoria é o modo padrão, somente leitura. Implementar refinamentos exige escopo e aceite separados. O código-fonte público, o sitemap, a ADR 0055 e os mecanismos de publicação permanecem intactos. A skill local não exige scripts próprios, dependências, serviços ou telemetria. Está fora da allowlist de Pages; a descoberta pelo agente depende do suporte e da sessão de desenvolvimento, não significa autorização de execução ou instalação pessoal. Se o fluxo crescer substancialmente, reavaliar a divisão em responsabilidades independentes; por ora, não duplicar skills existentes.
