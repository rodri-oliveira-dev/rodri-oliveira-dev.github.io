# Auditoria inicial de UX/UI assistida por IA — issue #521

Data: 2026-12-23. Baseline de código: [`bf6b5a923ae639a00c619bb6484232bb38d60a3d`](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/commit/bf6b5a923ae639a00c619bb6484232bb38d60a3d). Estado: **revisão preliminar, não homologada**. Referência: [#521](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/521).

> Registro histórico da análise preliminar, preservado após a sincronização com a main em 24/12/2026. Para o parecer de governança consolidado, medições adicionais, matriz de evidências e a skill interna, consultar [auditoria visual #521](design-governance-visual-audit.md) e [`portfolio-design-governance`](../../.agents/skills/portfolio-design-governance/SKILL.md). As observações deste documento continuam vinculadas à baseline acima; as pendências descritas refletem a etapa original e não foram reavaliadas nesta sincronização.

## Objetivo e método

Avaliar se o desenho existente oferece identidade própria e oportunidades comprováveis de refinamento, não se a interface foi escrita por humanos ou por IA. O posicionamento é profissional, técnico e editorial; evitar converter o portfólio em landing page promocional. Este relatório usa inspeção visual qualitativa da versão pública desktop em PT-BR (tema escuro, viewport observado de aproximadamente 1348 × 926 px), revisão estática da baseline via GitHub e cálculo de contraste de pares de tokens opacos. Não foi verificada equivalência binária entre a publicação observada e a baseline. Não há capturas preservadas como artefatos nem medições computadas de outros viewports nesta etapa. Nenhuma ferramenta upstream foi instalada, executada ou utilizada para alterar o site; isto não é um relatório produzido pelos comandos Impeccable, Unslop ou Dimensional Drawing.

Fontes internas: [Design System](../design-system/README.md), [SDD de navegação e Motion](design-system-navigation-motion.md), [ADR 0055](../adr/0055-propor-design-system-e-motion-mini.md), [auditoria de acessibilidade](../accessibility-audit.md), [skill interna](../../.agents/skills/portfolio-accessibility/SKILL.md), [procedência das skills](../agent-skills.md) e [AGENTS.md](../../AGENTS.md). As issues #480 e #487 já foram homologadas e encerradas; a presente avaliação não invalida essas evidências históricas.

## Direção que deve ser preservada

- Identidade RO e superfícies azul-escuras, destaque ciano e temas claro/alto contraste; não remover a assinatura visual da marca devido a uma heurística genérica.
- Hierarquia tipográfica clara, texto factual, exemplos de engenharia e estudos de caso como prova de trabalho. Componentes equivalentes devem manter aparência e comportamento previsíveis.
- Site estático, leitura editorial, modos instalados, acessibilidade, navegação progressiva e integração offline. Manter Motion Mini 15.0.3 e as animações existentes de curta duração; nenhuma biblioteca adicional de runtime.
- Texto técnico e identidade editorial em PT-BR, EN e ES-419; não criar novos claims, dados, depoimentos ou indicadores. A impressão/PDF A4 mantém seu contrato próprio.

## Achados e recomendações

Severidade indica impacto comprovado; uma preferência estética não é defeito. Não foi confirmado impedimento bloqueante/alto na amostra. A ausência de achados graves na amostra não comprova conformidade global.

| ID / estado | Local e evidência | Impacto / severidade | Decisão e validação seguinte |
| --- | --- | --- | --- |
| UX-01 — hipótese | Home PT observada; [três homepages](../../index.html), [EN](../../en/index.html), [ES](../../es/index.html) dão a projetos, currículo e contato a classe `button primary`. Existe opção CSS secundária. | Três ações de mesmo peso visual; benefício de hierarquizar não demonstrado. Baixa, preferência. | Preservar o padrão atual até validar objetivos do visitante e preferência do mantenedor. Comparar só alternativas discretas, sem eliminar destinos, em mobile e desktop. |
| UX-02 — confirmação estrutural, sem defeito | Home PT: três projetos principais em uma grade uniforme e quatro projetos complementares; `project-grid` e `project-card` nos três HTML e em [site.css](../../assets/css/site.css). | Repetição possibilita comparação e previsibilidade. Baixa, hipótese de refinamento. | Manter a grade; avaliar se elementos informativos reais (captura própria, diagrama explicativo, tipo de artefato) agregariam valor aos estudos de caso. Não criar cards decorativos. |
| UX-03 — hipótese | Lista de artigos PT pública observada em formato editorial com miniatura à direita; uma capa de eventos de domínio tem tratamento futurista, outra tem fotografia de ambiente de trabalho. [authorial.css](../../assets/css/authorial.css) confirma fluxo de título/miniatura. | Coerência editorial das imagens, não erro funcional. Baixa. | Revisar acervo atual, adequação à tecnologia e qualidade do alt de cada capa; usar evidência técnica e imagens originais quando mais úteis. Sem trocar imagens nesta issue. |
| UX-04 — melhoria de governança | [design-tokens.css](../../assets/css/design-tokens.css) oferece controles, raios, espaços e movimento; [navigation.css](../../assets/css/navigation.css) consome tokens, e [site.css](../../assets/css/site.css) contém medidas contextuais próprias. | O contrato dimensional é parcialmente documentado; risco de deriva em mudanças futuras. Média como oportunidade de documentação, não falha visual. | Criar inventário declarativo inicial (abaixo), medir valores computados nas larguras da matriz, registrar exceções justificadas em vez de forçar tokenização global. |
| UX-05 — verificação pendente | CSS mobile contém texto auxiliar de 11–13 px e ajustes por largura em [mobile-enhancements.css](../../assets/css/mobile-enhancements.css); CSS de navegação mantém controles de 44 px por token. | Possível dificuldade de leitura e toque em casos específicos, não demonstrada por fonte. Média para verificar. | Testar zoom, tamanho computado, contraste, clipping e alvos reais em 320/360/390 px, com texto localizado longo; não impor tamanho mínimo universal sem considerar propósito. |
| UX-06 — manter | Currículo PT desktop observado com a mesma paleta e identidade, distribuição diferente das seções e experiência profissional cronológica. Contrato de impressão no Design System. | Coerência visual sem uniformizar toda página. Sem achado negativo. | Não alterar a estrutura ou PDF para satisfazer heurísticas genéricas; validar impressão e PDF equivalentes somente quando houver mudança de interface. |
| UX-07 — manter | [site.js](../../assets/js/site.js) usa estados `aria-current`, foco contextual, preferência de movimento, seleção de modo instalado e breakpoint de barra inferior. | Estrutura explícita e degradável; cobertura de comportamento real pendente. | Conservar contratos e repetir teste manual/automatizado; não substituir por biblioteca de UI ou efeitos visuais. |
| UX-08 — preservar marca | [navigation.css](../../assets/css/navigation.css) inclui sombra azul discreta em `brand-symbol-image`; fonte Inter no token `--font-ui` e peso alto na microtaxonomia `eyebrow` em [site.css](../../assets/css/site.css). | Heurísticas de “AI slop” podem acusar características intencionais da marca. Baixa; falso positivo potencial, não resultado de detector. | Não remover nem criar waiver automática. Julgar por legibilidade, contraste e identidade antes de propor alteração. |

## Inventário dimensional declarativo (referência inicial)

Valores retirados da fonte, **não** de estilos computados. Unidades e sobreposições por media queries devem ser preservadas; `TBD` indica medição ainda necessária.

| Componente / dimensão | Fonte / valor declarado | Computado em 320, 360, 390, 768, 1024, 1440 px |
| --- | --- | --- |
| Controle do cabeçalho | `--control-size: 44px`; `.header-control` width/height pelo token, radius 10 px, borda 1 px | TBD em todas as larguras |
| Cabeçalho | `--header-size: 64px`; min-height inicial 64 px + `--space-2` (0,5 rem), variante compacta usa 64 px | TBD; considerar fonte raiz, borda e safe area |
| Barra instalada | `--bottom-nav-size: 72px` (reserva do corpo); elemento com min-height de 64 px mais safe area, 5 colunas e padding superior de 4 px | TBD; medir altura real incluindo safe area e foco |
| Regra de barra inferior | `site.js`: viewport até 700 px de largura e pelo menos 480 px de altura, além das condições de instalação | TBD; testar também 700/701 px e 479/480 px |
| Botão da home | Base `.button`: min-height 48 px, padding horizontal 19 px, radius 12 px; variante responsiva tem min-height 46 px e padding horizontal 10 px | TBD; comparar áreas interativas e textos longos |
| Grade de projetos | `.project-card`: padding 34 px, min-height 410 px; variante de projetos em destaque 390 px e regras responsivas próprias | TBD; medir padding, largura, altura e linhas de texto |
| Foco | `--focus-ring: 3px solid var(--accent)`; offset 2 px | TBD; visibilidade e obstrução por cabeçalho/barra |
| Movimento | 120/180/250 ms; deslocamento 4 px, segundo tokens e Design System | TBD; validar preferência reduzida e estados imediatos |

Não criar desenhos que pareçam especificação medida antes de completar os TBD. Uma ficha técnica deve indicar variante, viewport, idioma, preferências, SHA e fonte. Usar tabelas ou diagramas internos originais; nenhum HTML de exemplo upstream foi copiado ou publicado.

## Contraste — verificação estática limitada

Cálculo de luminância relativa sRGB e razão (L clara + 0,05)/(L escura + 0,05), arredondada a duas casas, para pares opacos em `design-tokens.css`, sem medir a renderização.

| Par | Escuro | Claro |
| --- | ---: | ---: |
| texto principal / fundo | 15,50:1 | 14,30:1 |
| texto secundário / fundo | 7,23:1 | 6,79:1 |
| destaque / fundo | 10,41:1 | 10,44:1 |
| texto secundário / superfície | 6,32:1 | 6,19:1 |

Esses oito pares isolados superam 4,5:1; isso não certifica WCAG 2.2 AA. Opacidade, composição sobre imagens, bordas, controles, links, foco e quatro combinações de tema/contraste requerem testes renderizados; não desativar regras de axe ou Pa11y.

## Cobertura real versus matriz de aceite

| Superfície | Realizado nesta etapa | Pendente |
| --- | --- | --- |
| Home e grade de projetos | Inspeção pública PT desktop escuro; revisão fonte PT/EN/ES e CSS | Outros temas, larguras, teclado, temas em EN/ES |
| Currículo | Inspeção pública PT desktop escuro; contrato e tokens compartilhados consultados | Três idiomas, PDF A4, seleção e download offline, foco |
| Catálogo de artigos | Inspeção pública PT desktop escuro; CSS editorial consultado | Estados de busca/filtros/favoritos, lista e leitura nos três idiomas, miniaturas/alt |
| Estudos de caso, artigo individual, biblioteca offline, serviços, notificações e privacidade | Contratos pertinentes consultados; CSS de serviços/autorais consultado | Inspeção visual e funcional de cada rota representativa |
| PWA instalado, estados offline e perda de rede | Leitura de contratos, navegação CSS/JS e documentação de Motion | Ensaio controlado em iOS, Android e Windows, modo instalado, reconexão, cache, idioma/preservação de preferências |
| Acessibilidade/compatibilidade | Leitura da skill interna e auditoria histórica; oito contrastes de tokens | 320/360/390/768/1024/1440 px, teclado, screen reader, zoom, reflow, Pa11y, axe, Lighthouse e Firefox/Safari/Chromium |
| Exclusão Pages | [assemble-site.py](../../.github/scripts/assemble-site.py) tem allowlist explícita; `docs/specs/` e `docs/agent-skills.md` não são listados | Executar montagem e verificar artefato no candidato |
| Ferramentas externas | Procedência e revisão estática parcial registradas em [agent-skills.md](../agent-skills.md) | Inventário integral, dependências e revisão humana antes de qualquer importação/execução |

## Próxima atividade

1. Completar matriz usando checkout local/efêmero, browsers já mantidos pelo projeto e testes oficiais existentes; não instalar ferramentas externas para isso.
2. Produzir fichas dimensionais internas de cabeçalho e barra do PWA com valores computados verificados, incluindo os casos limítrofes.
3. Revisar achados com mantenedor; só após esta rodada classificar mudanças candidatas em issue própria.
4. Submeter este PR documental a revisão de CodeRabbit e CI. Não alterar código publicado, sitemap, cache, segurança, workflow ou ADR. Não realizar deploy.

Este relatório preliminar não conclui a #521. A conclusão depende da cobertura e aprovação ainda pendentes; não há autorização implícita de instalação, execução ou alteração visual.
