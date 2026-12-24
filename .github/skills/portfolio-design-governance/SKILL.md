---
name: portfolio-design-governance
description: >-
  Auditar e orientar refinamentos de UX/UI do portfólio web e PWA,
  preservando a identidade visual e os contratos existentes. Usar para
  revisão de hierarquia, tipografia, espaçamento, CTAs, iconografia,
  consistência editorial, aderência ao Design System, documentação
  dimensional, estados de componentes e regressões visuais.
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
- Em alteração exclusivamente interna, validar `git diff --check`, referências locais, nome/frontmatter e exclusão de `.github/skills/` e `AGENTS.md` do artefato gerado por `.github/scripts/assemble-site.py`; não alterar conteúdo público nem lastmod.
- Submeter às revisões humana e automatizada do repositório. Aprovação da CI não equivale à aprovação de uma proposta, conformidade WCAG ou autorização de publicação.
