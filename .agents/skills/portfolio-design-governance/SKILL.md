---
name: portfolio-design-governance
description: >-
  Auditar e orientar refinamentos de UX/UI do portfólio web e PWA,
  preservando a identidade visual e os contratos existentes. Usar para
  revisão de hierarquia, tipografia, espaçamento, CTAs, iconografia,
  consistência editorial, composição, cores semânticas, jornadas de uso,
  aderência ao Design System, documentação dimensional, estados de
  componentes e regressões visuais.
---

# Governança de design do portfólio

## Contexto e limites

- Ler `AGENTS.md`, `docs/design-system/README.md`, `docs/specs/design-system-navigation-motion.md`, `docs/information-classification.md` e a issue/SDD ativa. Consultar `docs/adr/0055-propor-design-system-e-motion-mini.md` sem presumir aceite de uma ADR Proposed.
- Consultar `docs/specs/design-governance-visual-audit.md` como exemplo histórico de evidência, não como diagnóstico atual. Confrontar achados anteriores com a revisão e a interface observadas.
- Carregar `portfolio-accessibility` para requisitos WCAG, responsividade, testes de acessibilidade e desempenho; usar `portfolio-localization`, `portfolio-seo-sitemap` e `portfolio-resume-pages` conforme o impacto. A governança visual complementa essas skills e não redefine seus critérios.
- Manter a identidade profissional sóbria, os fatos publicados, a paleta, os tokens semânticos, a navegação e as variantes editoriais. Não aplicar tendências, trocar componentes ou introduzir dependências sem benefício verificável e autorização compatível.
- Não executar instaladores, skills externas, hooks, CLI ou MCP de terceiros, downloads de ferramentas, envios de relatórios ou alteração de segurança, telemetria e permissões por iniciativa desta skill. Consultar `docs/agent-skills.md` apenas para procedência e referências previamente avaliadas.

## Escolher o modo de trabalho

1. **Auditoria e proposta (padrão):** inspecionar fonte, renderização e jornadas; produzir relatório e recomendações. Não editar ativos publicados, sitemap, dependências, Service Worker ou configurações. Não acionar inscrição, cancelamento, consentimento, compartilhamento, contato real ou varredura ativa em produção.
2. **Refinamento autorizado:** trabalhar na issue/PR específico após aceite do escopo e dos critérios de teste. Corrigir somente o achado aprovado, comparar antes/depois e aplicar as regras de compatibilidade, SEO, acessibilidade e entrega de `AGENTS.md`. Não interpretar uma auditoria, proposta ou aprovação documental como autorização de redesign, deploy ou alteração de runtime.

Se faltar objetivo de jornada ou existir conflito com o escopo, registrar hipótese e solicitar decisão antes de editar. Se não houver defeito ou benefício demonstrável, recomendar manter a interface.

## Executar a auditoria

1. Registrar data, objetivo da superfície, revisão Git, ambiente, versão de navegador, idioma, tema, largura/altura CSS, estado e método de teste. Separar fonte versionada, site publicado (informar revisão se comprovada), fixture local, CI anterior e nova evidência do navegador.
2. Inventariar as superfícies relevantes: home, projetos e estudos de caso, currículo HTML/PDF, catálogo e leitura de artigos, biblioteca offline, serviços, notificações e privacidade. Selecionar amostra proporcional ao impacto, explicitando todas as combinações não executadas.
3. Verificar coerência visual: ordem de leitura e objetivos dos CTAs; legibilidade, contraste e ritmo tipográfico; espaçamento e alinhamento; ícones com propósito; distinção entre ação primária, secundária, estado selecionado e indisponível. Conferir textos longos, estados vazios, carregamento, falha, offline e retomada quando pertinentes. Diferenciar consistência intencional de repetição que dificulta uma jornada.
4. Conferir tokens e componentes existentes em `assets/css/design-tokens.css`, `assets/css/contrast.css`, `assets/css/navigation.css`, `assets/css/site.css`, `assets/css/mobile-enhancements.css` e `assets/js/site.js`. Incluir folhas por superfície (authorial, serviços, web-push e currículo) conforme necessário. Comparar variantes e valores específicos; não converter toda diferença de dimensão/cor em defeito nem criar token para uso isolado.
5. Fazer observação visual local quando possível. Para cada barra, menu, botão, cartão ou campo selecionado, usar `getBoundingClientRect()` e `getComputedStyle()` para registrar dimensões em CSS px, padding, gap, raio, borda, fonte, alvos, overflow, foco e estados. Distinguir valor declarativo de medida renderizada. Não deduzir medida ausente de screenshot, breakpoint ou token; usar “pendente”. Não criar uma segunda fonte de verdade de tokens.
6. Cobrir 320, 360, 390, 768, 1024 e 1440 CSS px e altura relevante; PT-BR, EN e ES-419; claro/escuro normal e alto contraste, movimento reduzido, teclado e reflow. Priorizar a matriz de acordo com o componente alterado e a skill de acessibilidade. No PWA incluir navegação instalada, Mais, idioma escolhido, safe areas, estados online/offline e dispositivos reais quando disponíveis; simulação de viewport não comprova instalação ou comportamento físico.
7. Conferir o propósito de cada superfície: home apresenta evidências e caminhos; artigos favorecem leitura; biblioteca favorece tarefas; currículo HTML e PDF preservam conteúdo, ordem, A4 e legibilidade/extração. Não impor número de páginas, tamanhos ou hierarquia de ações sem justificar o benefício.
8. Preservar navegação, idioma, preferências locais, favoritos e progresso, disponibilidade offline, compartilhamento, notificações, consentimento/analytics, WebMCP somente leitura e PDF. Usar fixtures e mocks para estados mutáveis; não disparar efeitos reais para demonstrar um cenário.

## Critérios de composição, UX e consistência

Aplicar os critérios à jornada e à finalidade da superfície, não como checklist de mudanças obrigatórias. As referências abaixo orientam a avaliação; não substituem o Design System local nem autorizam redesign.

- **Hierarquia e ações:** definir primeiro a informação e a tarefa prioritárias. Conferir ordem de leitura, proporção entre títulos, texto, evidências e ações, e destaque relativo de CTAs primários, secundários e terciários. Evitar várias ações competindo pela atenção quando houver uma prioridade comprovada; preservar igual destaque quando as intenções tiverem importância equivalente. Não escolher por conta própria a ação principal da home.
- **Composição e ritmo:** comparar alinhamentos de cabeçalhos, contêineres, cards e controles equivalentes; verificar largura útil, grade, gutters, margem externa e distância vertical entre seções. Usar a escala de espaço existente para reforçar agrupamento, proximidade, similaridade e separação de elementos com funções diferentes (Gestalt). Avaliar equilíbrio e espaços em branco pelo conteúdo e pela leitura, não pela simetria obrigatória ou igualdade de todas as dimensões.
- **Densidade e simplicidade:** comparar páginas da mesma família, mantendo diferenças justificadas entre apresentação profissional, conteúdo editorial, currículo e superfícies operacionais. Identificar ornamentos, rótulos redundantes, agrupamentos excessivos e elementos que competem com a tarefa; recomendar remoção somente se não prejudicar significado, contexto, acessibilidade ou feedback necessário. Preferir reutilizar componentes e variantes existentes para funções equivalentes.
- **Tipografia e leitura:** comparar escala de títulos, pesos, entrelinha, comprimento de linha e quebras de texto nos três idiomas. Nos artigos e textos longos, verificar se a largura permite leitura confortável; cerca de 75 caracteres por linha é referência orientativa, não limite obrigatório nem critério WCAG AA. Não reduzir fonte ou espaçamento para obter simetria, para encaixar traduções ou para atingir uma quantidade de páginas.
- **Escala de tela:** a fonte de verdade é a tabela Tipografia de tela em `docs/design-system/README.md` e os tokens `--type-*` em `assets/css/design-tokens.css`. Reutilizar os papéis, não criar tamanhos avulsos por página ou idioma; manter a semântica dos títulos. Não reduzir texto de leitura para encaixar conteúdo, nem usar uma escala adicional no PWA. Preservar tokens de navegação/controles e impressão A4. Justificar exceções com evidência dimensional e validar com `test-typography.cjs` e os gates existentes.
- **Cores por finalidade:** preservar a paleta aprovada e o significado dos tokens semânticos. Conferir fundo, superfície, texto, texto secundário, destaque e cores de estado (informação, sucesso, alerta, erro e indisponível) conforme existentes; reservar destaque para ações, foco ou informação que realmente precisem de ênfase. A mesma finalidade deve conservar o significado entre páginas, componentes e temas, sem exigir o mesmo valor hexadecimal. Não usar cor decorativa para simular prioridade ou comunicar estado sozinha; verificar texto/ícone, foco e contraste com `portfolio-accessibility`. Se faltar um papel de cor recorrente, documentar a lacuna e propor evolução mínima do Design System, sem introduzir token, cor ou variante automaticamente. Não impor proporção 60/30/10, novas paletas ou tendências.
- **Jornadas e previsibilidade:** verificar se ações equivalentes têm rótulos e comportamentos consistentes, respeitando convenções da Web e do PWA, feedback e possibilidade de retorno. Selecionar tarefas realistas, por exemplo encontrar um projeto, localizar/baixar o currículo, ler um artigo e reencontrá-lo na biblioteca; avaliar identificação da próxima ação, conclusão, confusão e recuperação. Testar estados mutáveis apenas em fixture/mock. Quando houver participantes representativos e consentimento apropriado, registrar observações qualitativas e dificuldades sem dados pessoais; sem participantes, classificar conclusões como inspeção heurística/hipóteses, não teste de usabilidade com usuários. Não adicionar telemetria ou experimentos em produção.
- **Evidência dimensional:** para qualquer discrepância de grade, alinhamento, ritmo, largura de leitura ou hierarquia, identificar os componentes comparáveis, seletores e tokens/fontes, medir quando possível e registrar a consequência para a jornada. Distinguir padrão intencional, preferência estética, hipótese e defeito. Em refinamento autorizado, verificar a comparação antes/depois nas combinações relevantes de idioma, tema, viewport, navegador e contexto instalado/offline.

### Referências de orientação (consultadas em 23/12/2026)

- Nielsen Norman Group: [princípios de design visual](https://www.nngroup.com/articles/principles-visual-design/), [heurísticas de usabilidade](https://www.nngroup.com/articles/ten-usability-heuristics/) e [testes de usabilidade](https://www.nngroup.com/articles/usability-testing-101/).
- GOV.UK Design System: [layout e legibilidade](https://design-system.service.gov.uk/styles/layout/) e [espaçamento](https://design-system.service.gov.uk/styles/spacing/).
- U.S. Web Design System: [design tokens](https://designsystem.digital.gov/design-tokens/), [uso de cores](https://designsystem.digital.gov/design-tokens/color/overview/) e [cores de estado](https://designsystem.digital.gov/design-tokens/color/state-tokens/).
- IBM Carbon Design System: [temas e tokens semânticos](https://www.carbondesignsystem.com/building-blocks/foundations/themes/overview).
- W3C WAI: [contraste textual](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) e [contraste não textual](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html), conforme a skill de acessibilidade.

Usar somente como referências de leitura, sem instalar bibliotecas, copiar interfaces ou aplicar valores/paletas de outros sistemas. A severidade decorre da evidência e do impacto na jornada, não da prioridade geral de uma prática.

## Registrar evidências e priorizar

Manter uma matriz de cobertura real (rota/componente, idioma, tema, viewport, navegador, estado e método) e outra de achados, usando a classificação de informação do repositório. Incluir somente evidências públicas sanitizadas.

| Campo | Conteúdo obrigatório |
| --- | --- |
| Identificação | ID, rota/componente e referência de fonte ou captura sanitizada |
| Contexto | Revisão, idioma, tema, viewport, ambiente, estado |
| Evidência | Observação reproduzível; valor declarado e medido quando aplicável; teste efetivamente executado |
| Natureza | Defeito confirmado, hipótese de UX, preferência estética, dívida documental ou lacuna de cobertura |
| Impacto e severidade | Consequência para a jornada e classificação justificada |
| Recomendação | Menor intervenção verificável, critério de aceite, teste e limitação |

- **Bloqueante:** tarefa essencial impedida com evidência reproduzível.
- **Alta:** dificuldade relevante ou risco sustentado por evidência; lacunas críticas podem exigir investigação prioritária sem serem defeitos confirmados.
- **Média:** atrito ou inconsistência relevante, com alternativa funcional.
- **Baixa:** acabamento, oportunidade de documentação ou melhoria opcional.

Separar observações positivas, pendências e limitações dos defeitos confirmados. Não inventar métricas, scores de qualidade, conformidade WCAG, causa de falha ou resultados de testes. Confirmar falso positivo e transiente antes de propor alteração; a ausência de falha na amostra não comprova cobertura integral.

## Verificar e entregar

- Em auditoria, entregar escopo, matriz, medidas, achados e recomendações priorizadas; encaminhar mudanças aprovadas para issue própria. Se não houver navegador, documentar a análise estática e manter medições/estados não observados como pendentes.
- Em refinamento, registrar diferença antes/depois, critérios de aceite e regressões pertinentes. Aplicar a skill `portfolio-accessibility` e os gates de navegação, idiomas, PWA, PDF e SEO conforme a superfície; preservar os contratos e registrar somente testes feitos.
- Em alteração exclusivamente interna, validar `git diff --check`, referências locais, nome/frontmatter e exclusão de `.agents/skills/` e `AGENTS.md` do artefato gerado por `.github/scripts/assemble-site.py`; não alterar conteúdo público nem lastmod.
- Submeter às revisões humana e automatizada do repositório. Aprovação da CI não equivale à aprovação de uma proposta, conformidade WCAG ou autorização de publicação.
