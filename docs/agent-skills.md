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

## Skills de UX/UI — avaliação documental da issue #521

Consulta em 2026-12-23 aos repositórios upstream, não arquivados, e aos SHAs abaixo. **Candidatas, não instaladas**. O [relatório inicial de UX/UI](specs/issue-521-design-audit.md) distingue inspeção visual, revisão estática e testes pendentes. A política de atualização segura acima prevalece.

| Candidata / referência fixada | Licença da origem | Modelo proposto nesta etapa |
| --- | --- | --- |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable/tree/3c761b60f7ef4c27c8254692b7138b63ff9a90df) — commit de 2026-12-23; skill v4.13.20 ([SKILL.md](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/SKILL.md), blob `40d096c69c53f3fdfbf72b3960cc47e883a8c033`) | [Apache-2.0](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/LICENSE) na raiz; revalidar arquivos e notices na eventual importação | Referência documental somente leitura para revisão visual e técnica; sem detector, CLI, hooks, extensão, submódulo ou serviço. |
| [heydamir/unslop](https://github.com/heydamir/unslop/tree/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd) — commit de 2026-12-18 ([SKILL.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/SKILL.md), blob `76652f47e0fc561cd3086a4462b9c435ccc98d15`) | [CC BY 4.0](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/LICENSE); preservar atribuição Damir Sokolovsky em cópia/adaptação | Referência documental opcional para segunda opinião; não aplicar passes automáticos ou copiar exemplos. |
| [enesozturk/dimensional-drawing](https://github.com/enesozturk/dimensional-drawing/tree/5c457437c8c83524308aad3b7443e81adcc13153) — commit de 2026-10-23 ([SKILL.md](https://github.com/enesozturk/dimensional-drawing/blob/5c457437c8c83524308aad3b7443e81adcc13153/skills/dimensional-drawing/SKILL.md), blob `53ac26f4acd98cba763fa77679997d94ab1eb096`) | [MIT](https://github.com/enesozturk/dimensional-drawing/blob/5c457437c8c83524308aad3b7443e81adcc13153/LICENSE), preservar copyright/aviso na eventual cópia | Referência documental para especificações dimensionais internas; candidata à importação futura, somente após revisão. Excluir skill de motion. |

### Limites e riscos observados

- Impeccable: o fluxo oficial orienta instalação e hooks, e a skill exige launcher em seu setup. O [launcher](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/scripts/impeccable) (blob `81d0ed2d00767a18240911d8902ba4b9bc91866e`) encontra ou pode baixar binário de engine e possui caminhos de execução por ambiente/usuário. Os playbooks [critique](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/reference/critique.md) e [audit](https://github.com/pbakaus/impeccable/blob/3c761b60f7ef4c27c8254692b7138b63ff9a90df/.agents/skills/impeccable/reference/audit.md) preveem detector, navegador, persistência e operações adicionais. Há oferta de serviço, extensão e modo de edição ao vivo. Não executar instalador, launcher, hooks, detector ou comandos de criação/edição; não duplicar os arquivos de contexto do Design System. Revisão manual usa critérios técnicos, não uma alegação de execução do comando.
- Unslop: `SKILL.md` recomenda captura e pode produzir alterações de código, imagens, história ou vídeo. Foram consultados [signs.md](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/signs.md), [snapshot.mjs](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/scripts/snapshot.mjs) (Playwright, rede e escrita local) e [story.mjs](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/scripts/story.mjs) (servidor local, Playwright, ffmpeg e arquivos). Não executar scripts, instalar plugins, gerar imagens ou enviar material do projeto a terceiros. Heurísticas de cor, peso e tipografia não substituem a marca existente nem o contraste medido.
- Dimensional Drawing: a medição usa fonte real e propriedades computadas em navegador; desconhecidos devem permanecer TBD. Os exemplos [card](https://github.com/enesozturk/dimensional-drawing/blob/5c457437c8c83524308aad3b7443e81adcc13153/skills/dimensional-drawing/examples/card-sheet.html) e [dialog](https://github.com/enesozturk/dimensional-drawing/blob/5c457437c8c83524308aad3b7443e81adcc13153/skills/dimensional-drawing/examples/dialog-sheet.html) têm JavaScript inline e referências a Google Fonts; não são compatíveis por simples cópia com os contratos de CSP/offline. A documentação de motion envolve Node, Playwright e ffmpeg e está fora do escopo. Usar geometria real do projeto, não executar exemplos upstream, não publicar a documentação como página pública.

A revisão é parcial: foram lidos README, licença, SKILL.md e arquivos operacionais selecionados nos commits fixados; **não** foi realizada conferência de árvore integral, cadeia de dependências, SBOM, advisories, licença de todos os ativos ou binários, integridade de distribuição nem telemetria em execução. Nenhuma instalação ou execução ocorreu e não há aprovação para fazê-lo. Uma importação futura exige completar essas etapas, reconciliar requisitos de execução com `AGENTS.md`, validar exclusão Pages e submeter o diff à aprovação humana. Nomes e frontmatter principais foram identificados apenas na origem. Nenhum conteúdo upstream foi incorporado; links e descrições são referências documentais.

O [Design System](design-system/README.md) e a [skill interna de acessibilidade](../.github/skills/portfolio-accessibility/SKILL.md) seguem como fontes canônicas; não criar nova ADR para esta consulta documental, que não modifica arquitetura nem contratos executáveis. Sem alteração de runtime, deploy, sitemap ou imagens.
