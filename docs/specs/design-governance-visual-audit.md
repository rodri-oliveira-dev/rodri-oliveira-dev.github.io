# Governança de design assistido por IA — auditoria visual #521

**Data:** 23/12/2026. **Estado:** proposta documental para revisão humana.
**Baseline da fonte:** `bf6b5a923ae639a00c619bb6484232bb38d60a3d` (main, PR #514).
[Issue #521](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/521) · [Design System](../design-system/README.md) · [SDD de navegação](design-system-navigation-motion.md) · [ADR 0055](../adr/0055-propor-design-system-e-motion-mini.md) · [Procedência e proposta das skills](../agent-skills.md).

## 1. Parecer e método

Preservar o posicionamento profissional, a paleta e a navegação já homologadas nas issues #480 e #487. A leitura crítica manual inspirada nas três candidatas não é uma execução das skills nem certificação WCAG. Nenhum redesign foi recomendado como condição de aceite. A decisão de priorizar ações deve partir do objetivo da página: apresentar evidências de arquitetura na home/projetos, ler nos artigos, consultar uma ficha profissional no currículo e operar controles na biblioteca/notificações.

- **Fonte (F):** checkout da main atualizada; inspeção de HTML, tokens, folhas específicas, navegação, regras de impressão, configuração e documentação de testes.
- **Visual (V):** acesso passivo ao site público em Chrome remoto, viewport DOM de 1348 × 936 CSS px, capturas do primeiro viewport e medidas pontuais via DOM/computed styles; análise de elementos não visíveis no primeiro viewport quando montados no DOM. As capturas foram examinadas, não versionadas; não reproduzir dados pessoais ou diagnósticos operacionais. O SHA da release efetivamente servida não foi identificado; as duas baselines não são assumidas idênticas.
- **Interação (I):** somente aparência local e submenu do currículo; sem alterar consentimento de estatísticas, favoritos, inscrições, permissões, download offline, compartilhamento, Web Push ou chamadas WebMCP.
- **CI (C):** resultados existentes consultados na execução da baseline, distinguindo etapas executadas e ignoradas. Não confundir com execução desta auditoria.
- **Local (L):** testes de contrato, tokens e montagem; Chromium local indisponível (binário ausente), portanto sem medições responsivas novas no checkout nem novas execuções Pa11y, axe, Lighthouse ou PWA cross-browser. Não foi instalado navegador ou dependência.

## 2. Matriz de cobertura real

V = captura/observação e geometria principal; I = interação pontual; F = fonte; P = pendente. Em todos os onze documentos HTML, houve um h1, um main e largura de rolagem do documento igual ao viewport (1348 px), no escuro. Não é prova de ausência de recortes internos. A inspeção foi amostral, não uma revisão integral de cada fluxo.

| Superfície / rota pública | PT-BR escuro | EN escuro | ES-419 escuro | Claro / contraste alto | Limitação |
| --- | --- | --- | --- | --- | --- |
| Home e projetos (/, /en/, /es/ e região #projects) | V, F | V, F | V, F | P | Cards medidos via DOM; não inspecionadas todas as seções inferiores visualmente. |
| Estudo de caso (/case-studies/adr-guard/) | V, F | P | P | P | Um dos sete estudos; não exercitado salvar. |
| Currículo HTML (/curriculo/) | V, F, I | P | P | P | Submenu testado com Enter e Escape; conteúdo completo e impressão não validados por teclado/leitor de tela. |
| Currículo PDF (/curriculo/rodrigo-de-oliveira.pdf) | V, F | P | P | Não aplicável ao PDF | Visualizador: três páginas, primeira e terceira vistas em 100%; A4 declarado na fonte, dimensões do binário e extração não medidas. |
| Catálogo (/artigos/) | V, F, I | P | P | V, I (claro normal e claro alto) | Duas primeiras capas decodificadas; as demais com lazy loading ainda não carregadas na consulta. Filtros não exercitados. |
| Leitura (/artigos/eventos-de-dominio-perspectiva-arquitetural/) | V, F | P | P | P | Primeiro viewport e ações; leitura longa, narração, favoritos e retomada não exercitados. |
| Biblioteca (/biblioteca-offline/) | V, F | P | P | P | Estado vazio online; estados com itens, perda de cache e reconexão não exercitados. |
| Serviços (/servicos/) | V, F | P | P | P | Hero e navegação; sem contato real. |
| Notificações (/notificacoes/) | V, F | Não há rota própria | Não há rota própria | P | Estado inicial exibido, sem simular inscrição, cancelamento ou consentimento. |
| Privacidade (/privacidade-web-push/) | V, F | Não há rota própria | Não há rota própria | P | Início do aviso; sem alteração de preferências. |

No catálogo PT-BR, a preferência local de aparência foi alternada para claro, alto contraste e retornada ao escuro normal. Foi observado texto preto sobre fundo branco em alto contraste, sem extrapolar para todas as combinações.

| Largura CSS solicitada | Nova medição de browser / dispositivos | Evidência de fonte |
| --- | --- | --- |
| 320 px | P | Layout estreito; regras até 640/700/900 px. |
| 360 px | P | Idem; confirmar destinos, alvos, safe areas e reflow. |
| 390 px | P | Idem; confirmar iOS/Android. |
| 768 px | P | Layout tablet; regras até 900 px e miniaturas a partir de 48em. |
| 1024 px | P | Cabeçalho mede encaixe real; regra adicional entre 901 e 1150 px. |
| 1440 px | P | Cabeçalho amplo; medidas a 1348 não são medidas a 1440. |
| 1348 px | V, I parcial | Única largura efetivamente medida nesta inspeção. |

Tablet, móvel, PWA instalado, todos os seis tamanhos solicitados e modo escuro com alto contraste permanecem sem nova evidência visual. Os resultados históricos de homologação física não foram refeitos nem substituídos. Reexecutar em ambiente local isolado, com altura registrada e preferência de movimento reduzido, sem testar ações reais contra produção.

## 3. Referência dimensional

Valores de tela em CSS px, não pixels físicos. O código define valores de referência, e a coluna de medida mostra somente o que foi efetivamente observado; o desenho dimensional é documental, sem novo componente ou especificação vinculante. Fontes: [tokens](../../assets/css/design-tokens.css), [navegação](../../assets/css/navigation.css), [site.css](../../assets/css/site.css), [editorial](../../assets/css/authorial.css), [currículo](../../curriculo/curriculo.css).

| Elemento | Valor declarativo | Medida 1348 × 936 / contexto |
| --- | --- | --- |
| Cabeçalho / conteúdo | header-size 64; padding e gap token space-2 (.5rem); min-height header-size + space-2 no desktop | 1308 × 72; padding vertical 8; gap 8, nas onze rotas HTML do recorte. |
| Nav principal | gap dependente de encaixe e variante | Home PT 481,3 × 29; gap 8 vertical / 12 horizontal; uma linha. |
| Aparência, sino, download do currículo | control-size 44; radius-control 10 | 44 × 44; raio 10 nas rotas aplicáveis. |
| Idiomas expandidos desktop | min-width 34; min-height 30; radius-small 6; compacto min-height 44 e min-width 56 | 34 × 30; raio 6; compacto pendente. |
| Seta de submenu | max(24px, 1.75rem); margem inicial space-1 | 28 × 28; foco no currículo de 3 px sólido (accent). |
| CTA principal da home | min-height 48; padding 0 19; radius 12; gap do conjunto 12 | PT: 211,6 / 127,8 / 165,6 de largura por 48 de altura; mesmo fundo/texto e raio 12. |
| Cards de projetos | padding 34; min-height 390 destaques / 350 demais; zera mínimos até 700 px | PT: 393 × 406,6 (três) e 589,5 × 350 (quatro); raio 0. EN: destaques 393 × 390; ES: 393 × 406,6. |
| Item do catálogo editorial | gap clamp(.75rem, 3vw, 1.75rem); padding vertical 1rem; linha divisória | PT: 880 de largura, alturas variam 243,3–314; padding 16 vertical e gap 28 (claro). |
| Barra instalada e Mais | bottom-nav-size 72 para reserva; min-height header-size + safe area; cinco colunas; controles min-height 56 e radius-control | P; anotar altura real com safe area e largura de cada destino, menu aberto e foco. Condição de entrada no site.js: instalado e até 700 × pelo menos 480 px de altura. |
| Cartão de notificações | superfície elevada; estados descritos no HTML/JS | PT: 1180 × 319,8; raio 24 e padding 48 no estado inicial. Estado final P. |
| Impressão | A4, margens 13mm vertical / 15mm horizontal; fonte base 9.5pt, fluxo único, quebra interna evitada em grupos | Visualizador mostrou 3 páginas PT; sem confirmação de medida A4 do arquivo, demais idiomas P. |

Tokens comuns: espaço 0.25/0.5/0.75/1rem; raios 6/10/22; foco 3px sólido, offset 2; motion 120/180/250ms e deslocamento 4px. As diferenças de raio (CTA 12, artigo com raio 0, notificação 24) não são automaticamente defeitos. A variante editorial e o currículo impresso cumprem objetivos diferentes. Medir antes de propor novos tokens.

## 4. Achados e encaminhamentos

Bloqueante = impede tarefa essencial; alta = impedimento relevante ou risco confirmado a investigar com prioridade; média = atrito ou dívida de consistência; baixa = acabamento/preferência. Pendência de evidência não é defeito confirmado. As recomendações só seguem para implementação após aceite, em issue própria.

| ID / severidade | Achado, localização e evidência | Impacto | Recomendação e validação proposta |
| --- | --- | --- | --- |
| V01 / média | **Confirmado, editorial:** PDF PT, página 3/3 no visualizador a 100%, contém apenas Projetos independentes e rodapé, com grande área em branco (V). Fonte: curriculo.css, regras de impressão e de quebra interna. | Paginação pouco econômica e leitura fragmentada; não é erro factual nem perda comprovada de conteúdo. | Avaliar equilíbrio em A4 nos três idiomas, sem impor duas páginas, reduzir legibilidade ou alterar fatos. Comparar páginas, margens opacas, extração de texto, ordem ATS e links com o gerador e testes existentes. |
| V02 / média (hipótese) | **Observação confirmada, impacto a validar:** três CTAs `.button.primary` na home PT/EN/ES, todos preenchidos no mesmo estilo; caso ADR Guard diferencia ação principal e secundária (V, F; 1348 escuro). | Pode dificultar priorização do próximo passo, mas as três intenções podem ser igualmente importantes. | Definir com mantenedor qual jornada deve se destacar; comparar somente o estilo dos CTAs, mantendo destinos e rótulos; teste de identificação e teclado nos três idiomas e seis larguras. Nenhuma escolha de CTA presumida. |
| V03 / baixa | **Dívida documental confirmada:** tokens 44/64/72 e raios 6/10/22 coexistem com valores específicos de CTA, idiomas e submenu (F, V). | Sem uma tabela dimensional explícita, agentes podem homogeneizar controles por engano. | Usar a tabela da seção 3 como referência inicial, completar medições por breakpoint e documentar variantes/exceções. Não aumentar automaticamente 34×30 ou 28×28: ambos excedem 24×24 no desktop; o alvo de 44 é boa meta do projeto, não o mínimo geral WCAG 2.2 AA. |
| V04 / baixa | **Hipótese, não defeito:** cards de projetos repetem a estrutura, com duas grades e alturas mínimas distintas (V/F, 1348 escuro, três idiomas). | Facilita comparação; repetição poderia dificultar diferenciação se descrições não fossem suficientes. | Manter organização por tipo e links claros. Se houver evidência de dificuldade em localizar projeto, testar diferenciação pelo conteúdo e evidência, não por cores aleatórias ou decoração adicional. |
| V05 / baixa | **Observação editorial:** as duas primeiras capas do catálogo PT combinam ilustração técnica diagramática e fotografia, com estilos distintos. Na primeira captura a área estava vazia; nova observação confirmou ambas decodificadas (V, 1348, escuro e claro). | A diferença não prova falta de coerência nem de carregamento; miniatura pode reduzir a leitura de texto embutido. | Preservar capas aprovadas; estabelecer guia editorial prospectivo de relevância técnica, legibilidade em miniatura e texto alternativo. Não editar capas existentes nesta entrega. |
| V06 / baixa (hipótese) | Biblioteca PT online vazia mostra contadores zero, mensagem vazia, ação de limpar favoritos e orientação para consultar artigos (V). | A limpeza pode parecer desnecessária quando vazia; não foi clicada. | Verificar estado desabilitado/condicional nos estados vazio e populado em fixture, preservando controle de dados, rótulo, foco e feedback; só propor mudança se houver atrito. |
| P01 / alta (pendência, não defeito) | PWA cross-browser da baseline falhou na etapa de leitura/cópia de código/estilos offline em Chromium (C, seção 5); testes subsequentes Chromium ignorados. | Não há evidência de aprovação integral do PWA nesta revisão. | Diagnosticar a execução separadamente sem presumir causa ou modificar workflow, site ou segurança nesta issue; obter CI verde e homologação no fluxo apropriado. |
| P02 / média (pendência) | Cobertura manual insuficiente em mobile, tablet, alto contraste escuro, leitor de tela, zoom e PWA físico; seis larguras novas não medidas (seção 2). | Não sustenta conformidade WCAG 2.2 AA nem homologação atual dos estados instalados. | Completar matriz com medidas e testes em fixture local e dispositivos próprios; registar navegador, idioma, tema, foco, zoom e regressões. |

Nenhum defeito bloqueante foi demonstrado na amostra visual. Não há indicação de redesign, nova paleta, framework, efeitos decorativos ou animação adicional. O contraste de cores semânticas e o foco observado são pontos positivos; a aparência de leitura e o currículo são deliberadamente distintos do hero. Notificações e privacidade comunicam caráter opcional e limites; não simplificar esses textos em detrimento da informação necessária.

## 5. Acessibilidade e contratos

- [Skill interna](../../.agents/skills/portfolio-accessibility/SKILL.md) e [matriz de acessibilidade do projeto](../accessibility-audit.md) são o ponto de partida; manter Pa11y/axe (inclusive contraste), Lighthouse, landmarks, teclado, reflow, WCAG 2.2 AA, foco não obscurecido (2.4.11) e tamanho de alvo (2.5.8, considerando exceções).
- Contraste: `check-contrast.mjs` local confirmou os 23 pares definidos no script; exemplos: texto/fundo 15,50:1, muted/fundo 7,23:1 e accent/fundo 10,41:1; borda de controle/fundo 4,57:1. Isso não mede cada estado renderizado.
- Teclado: Enter abriu submenu do currículo (aria-expanded true), Escape fechou e manteve foco na seta, outline 3px sólido. Escape após alterar aparência fechou painel e deixou foco no botão. Não foi percorrida a sequência completa Tab/Shift+Tab, nem medido foco obscurecido durante rolagem.
- Movimento reduzido: fonte de `navigation-motion.mjs` verifica preferência, cancela animação quando muda e evita iniciar com reduce. Teste visual dinâmico pendente; preservar Motion Mini 15.0.3 e degradação progressiva.
- Contratos protegidos: navegação e idioma, preferências locais, biblioteca/favoritos, leitura e compartilhamento offline, notificações e consentimento/analytics, ferramentas WebMCP somente leitura, currículo PDF. Nenhuma ação mutável de produção executada. Preferências de apresentação foram alteradas apenas na sessão de inspeção e retornadas visualmente ao escuro normal.

### CI existente consultada (não reexecutada)

- [Accessibility 51456855537](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/51456855537), baseline: sucesso; etapas de tokens, descoberta e sitemap, WCAG 2 AA, responsividade/teclado, leitura editorial responsiva, adaptações/árvore AX e preferências de contraste executadas com sucesso. Etapas proporcionais específicas ignoradas; não atribuir total de cenários sem relatório.
- [PWA cross-browser 51456855601](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/51456855601), baseline: Firefox e WebKit com sucesso; Chromium falhou na etapa de leitura de artigo, cópia de código e estilos offline; instalação, navegação instalada/idioma e gestão de notificações passaram nesse job. Etapas seguintes, inclusive biblioteca offline e verificações de analytics, foram ignoradas em Chromium. Causa não investigada nesta auditoria. Não reabrir #480 ou #487 por preferência estética.
- Site validation, SEO validation e ADR Guard da baseline concluíram com sucesso. Lighthouse usa configuração e seleção de impacto próprias; não houve execução nova nem pontuação consultada. Não inferir conformidade ou performance atual a partir de uma aprovação histórica.

## 6. Plano de governança continuada

1. Antes de qualquer mudança de interface, fechar pendências de evidência pertinentes, definir jornada prioritária e registrar propósito/limites. Prioridade: esclarecer P01 e completar P02, depois avaliar V01 e V02; V03–V06 somente quando houver benefício.
2. Medir tela real nas seis larguras, temas normal/alto nas variantes claro/escuro e idiomas existentes. Registrar para cada componente viewport e altura, seletor, CSS/computed style, estado visível/oculto, foco, contraste, geometria, impacto e resultado. Em PWA instalado registrar sistema/navegador, safe area, conexão e modo real; simulação não equivale a instalação.
3. Para melhoria aprovada, issue independente e PR pequeno com hipóteses e critérios verificáveis: comparação antes/depois, teste de teclado e leitor de tela, zoom de 200%, reflow de 320px, orientação, movimento reduzido, teste de gestos quando aplicável, contraste nos estados e testes das jornadas afetadas. Preservar contratos, traduções e A4; seguir regras de sitemap somente se mudar o publicado.
4. Aplicar [classificação da informação](../information-classification.md) a toda evidência. Não enviar capturas, DOM, relatórios ou qualquer credencial a serviços das candidatas. Não executar instaladores nem comandos de terceiros.
5. Revisão humana e CodeRabbit antes de merge; manter ADR 0055 Proposed. Critérios dependentes de novas medições e auditoria integral upstream estão pendentes. Aceite desta fase não autoriza importar/instalar skills, editar interface, publicar release ou executar deploy.

## 7. Validação documental

Testes locais de fato executados: `node .github/scripts/check-contrast.mjs` (23 verificações aprovadas), `node .github/scripts/test-site-i18n.cjs` (exit 0), `node .github/scripts/test-services.cjs` (6/6), `node --test .github/scripts/test-webmcp.mjs` (21/21) e `python3 -m unittest discover -s .github/scripts -p 'test_assemble_site.py'` (6/6). Os 14 links internos adicionados foram verificados quanto à existência dos destinos. A montagem integral com assemble-site.py foi executada na baseline e no checkout com os dois documentos; diff -qr mostrou os artefatos públicos idênticos, incluindo sitemap e Service Worker. Os dois documentos e .agents estão ausentes do artefato. git diff --check HEAD passou. A entrega documental inicial contém este relatório e a proposta em docs/agent-skills.md, fora da allowlist de Pages. Não atualizar sitemap/lastmod, ativos, dependências, Service Worker ou configurações de segurança.


## 8. Complemento de governança: skill interna

Após a avaliação das candidatas, o mantenedor solicitou aproveitar este PR para criar [`portfolio-design-governance`](../../.agents/skills/portfolio-design-governance/SKILL.md). A opção por uma única skill mantém a auditoria visual, a documentação dimensional e a triagem de refinamentos no mesmo fluxo; ela consulta a skill de acessibilidade e as demais referências específicas quando necessário. A entrada está registrada em [AGENTS.md](../../AGENTS.md).

A skill transforma o método deste relatório em orientação reutilizável; não representa nova auditoria, não confirma as pendências registradas na matriz nem instala ou executa código upstream. Nenhum achado V01–V06 foi corrigido nesta ampliação documental do escopo. O relatório continua distinguindo resultados da inspeção manual e da CI de hipóteses estéticas e lacunas de cobertura.

Validação do complemento: nomes únicos e frontmatter das 12 skills internas, referências locais e registro em AGENTS.md verificados; testes de montagem (6/6) e Agent Readiness (13/13) aprovados. A montagem integral do artefato permaneceu idêntica à baseline com diff -qr, sem AGENTS.md, o diretório de skills internas da baseline ou os documentos internos. git diff --check aprovado. Não houve nova execução de navegador ou homologação da skill em sessões independentes de Codex e GitHub Copilot.
