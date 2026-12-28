---
name: portfolio-editorial-ux
description: >-
  Validar a experiência editorial do portfólio web e PWA antes de criar,
  traduzir, alterar ou revisar páginas, artigos, catálogos, livros e estudos
  de caso. Avaliar objetivo da jornada, hierarquia, composição, legibilidade,
  espaçamento, navegação, estados e regressões nos três idiomas; registrar
  evidências de aceite antes de abrir ou concluir o PR.
---

# Validação de UX editorial

## Antes de implementar

1. Ler AGENTS.md, o contrato editorial aplicável, docs/design-system/README.md
   e a issue/SDD. Carregar portfolio-design-governance, portfolio-accessibility
   e as skills de SEO/GEO e localização indicadas em AGENTS.md.
2. Identificar público, intenção e tarefa essencial: artigo = ler e continuar
   o estudo; livro = entender, escolher formato, baixar ou explorar capítulos;
   página institucional = localizar informação ou ação pertinente.
3. Identificar fonte de verdade, geradores, templates, componentes e traduções
   impactados. Ajustar a fonte geradora e regenerar artefatos; não editar
   apenas HTML que será sobrescrito. Preservar URLs, âncoras, dados, licenças,
   ordem pedagógica, CSP, contratos de analytics, offline e sincronização.
4. Comparar com uma página equivalente existente. Reutilizar tokens e
   componentes, sem criar novo sistema visual, dependência ou telemetria.

## Checklist antes da entrega

- Primeira dobra: título, propósito e ação essencial identificáveis; não
  esconder valor relevante atrás de texto introdutório ou notas de versão.
- Hierarquia: um H1, subtítulos úteis, ordem lógica, sem rótulos redundantes,
  badges decorativos, informação técnica irrelevante ou CTA concorrente.
- Composição: medir espaços, alinhamento, largura útil e legibilidade com
  getComputedStyle/getBoundingClientRect; comparar com a família da página.
  Evitar padding cumulativo, vazios excessivos e quebras ruins; não impor
  medidas rígidas sem evidência.
- Artigos: proporção da capa, largura de leitura, índice quando útil,
  códigos/tabelas/imagens responsivos, autoria, links e navegação de retorno.
  Não alterar a data editorial por ajuste apenas visual.
- Livros/catálogos: destacar formatos, idioma e edição, manter títulos dos
  capítulos íntegros e ordem original; distinguir novidades datadas das
  não datadas sem fabricar datas. Preferir divulgação progressiva nativa.
- Acessibilidade: landmarks, foco visível, teclado, contraste, alvos,
  texto alternativo, nomes acessíveis e reflow. Validar links externos,
  âncoras com cabeçalho fixo e fallback sem JavaScript.
- Web/PWA: validar carregamento, offline, retorno, preferências, idioma,
  cópia e download; simulação não comprova instalação física.
- Localização: testar PT-BR, EN e ES-419 com textos reais; não traduzir
  títulos de conteúdo que permanece no idioma original.
- Verificar sitemap, revisão do shell e gates existentes conforme impacto.

## Evidência e decisão

Registrar no PR uma matriz de rotas/idiomas, claro/escuro/alto contraste,
320, 360, 390, 768, 1024 e 1440 CSS px, navegador, contexto web/PWA e
estado. Executar testes relevantes, incluindo sem JS quando aplicável.
Para cada achado: evidência antes/depois, consequência, severidade,
correção mínima, critério de aceite e resultado. Marcar o que não foi
executado como pendente, nunca como aprovado. Bloqueantes/altos confirmados
devem ser corrigidos ou ter exceção explícita do mantenedor antes da
publicação. Não alterar a CI, acionar deploy ou declarar WCAG com base
somente na inspeção heurística. Preservar o fluxo de importação externa
automatizada; revisar seu template quando ele for alterado.
