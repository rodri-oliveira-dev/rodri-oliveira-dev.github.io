# Leitura e consulta técnica · roadmap #432

Grupo 2 (#441 a #447), sobre a `main` que integrou o PR #431 em `d83d9db`. Os dois artigos e suas traduções passam a oferecer consulta por seção, progresso e ações de leitura. O template continua sendo a fonte do HTML. A [ADR 0044](../adr/0044-adotar-fonte-markdown-para-artigos-autorais.md) e o [contrato editorial](editorial-content-contract.md) continuam aplicáveis.

| Issue | Cenário e comportamento esperado | Regressão a verificar |
| --- | --- | --- |
| #441 | A seção de um artigo longo pode ser aberta por fragmento e encontrada no sumário. A navegação lateral cabe fora do conteúdo. O sumário recolhível usa HTML nativo. | Duplicatas, acentos, código em títulos, HTML sanitizado, página sem H2, teclado, histórico, foco, largura da coluna e canonical. |
| #442 | A linha de progresso acompanha apenas o corpo de leitura. Um corpo curto chega a 100% assim que o seu fim fica visível na área útil. | Início, meio, fim, rolagem inversa, resize, imagens, sumário, tela instalada, preferência de movimento e ausência de persistência. |
| #443 | A capa mantém a proporção em telas estreitas e libera espaço no desktop. Artigo sem capa começa sem reserva de espaço. | Coordenada do primeiro parágrafo e dimensões da capa em 390, 768, 1363, 1440 e 1920 px. Comparar com #431. |
| #444 | O salvamento explícito e a remoção ficam disponíveis nos dois pontos de ação e usam o mesmo estado. | Cache íntegro, falha, clique repetido, salvamento e remoção cruzados, biblioteca, reabertura offline e estudos de caso. |
| #445 | A cópia usa o canonical da tradução. Um campo readonly atende a cópia manual após falha ou sem JS. O compartilhamento nativo depende da capacidade do navegador. | Clipboard simulada, cancelamento, foco, ausência de envio ou cópia automática e independência do botão de código. |
| #446 | Imagens isoladas em parágrafos do corpo são figuras para consulta. Uma imagem incorporada no texto, capa ou miniatura segue seu tratamento normal. | Três diagramas por idioma, artigo de controle, imagem local sem JS, diálogo com teclado e toque, rolagem interna e retorno do foco, inclusive offline. |
| #447 | Comparar com #431 e revisar em um único PR, com a matriz comum e evidência sanitizada. | Builds idempotentes, SEO e PWA, checks do último SHA, Site Only acumulado desde a Full aplicável, revisão do CodeRabbit e atualização do roadmap. |

## Fragmentos e leitura offline

O build cria IDs `section-…` a partir do texto dos H2 sanitizados. A normalização preserva a ordem de ocorrência e sufixos inteiros separam colisões. Para revisar um título publicado, copie seu fragmento anterior para o fim da linha Markdown, por exemplo `## Novo título {#section-titulo-anterior}`. O marcador reserva o ID antigo e fica fora do texto exibido. Preserve os marcadores ao mover ou inserir títulos com a mesma forma normalizada. IDs explícitos repetidos falham no build.

O progresso usa o topo do corpo sob o cabeçalho e termina quando o fim do corpo alcança o limite visível. A navegação instalada desconta a barra inferior quando presente. A leitura guarda somente a cópia offline escolhida explicitamente, conforme o contrato já publicado. Novas revisões HTML mudam o digest e a revisão do artigo no catálogo. A cópia anterior continua sob as regras do PWA existentes, que podem invalidá-la quando uma revisão nova for verificada online.

A homologação usa origens de loopback, os três idiomas e os navegadores da [matriz comum](authorial-homologation.md). A simulação de modo instalado e os testes headless documentam o layout e o cache da fixture. A verificação em dispositivo físico tem resultado próprio.

## Evidências da comparação com o grupo 1

Chromium headless no Windows, viewport de 1363 × 936 px, tema claro, modo navegador e PT-BR. A coordenada Y parte da borda superior do viewport após o carregamento. As duas capas de 1200 × 630 são apresentadas sem corte.

| Artigo | Primeiro parágrafo no #431 | Primeiro parágrafo no grupo 2 | Altura da capa |
| --- | ---: | ---: | ---: |
| Eventos de domínio | 946,1 px | 897,5 px | 448 → 320 px |
| EF Core 11 | 897,0 px | 848,3 px | 448 → 320 px |

| Issue | Evidência e recorte |
| --- | --- |
| #441 | [Sumário lateral](../evidence/issue-432/grupo-2-sumario-progresso-1920.png) em Eventos de domínio, 1920 × 936 px após abrir uma seção diretamente. O teste também alterna o sumário compacto por teclado nos três idiomas. |
| #442 | [Posição intermediária](../evidence/issue-432/grupo-2-sumario-progresso-1920.png) com progresso visual sob o cabeçalho. O teste verifica os valores ao subir, no fim do corpo e em conteúdo curto. |
| #443 | [Antes](../evidence/issue-432/grupo-2-leitura-1363-antes.png) e [depois](../evidence/issue-432/grupo-2-leitura-1363-depois.png) na mesma dimensão e tema. |
| #444 | [Ações no início](../evidence/issue-432/grupo-2-leitura-1363-depois.png) antes de salvar. A suíte usa Cache Storage e Service Worker em loopback para verificar o estado sincronizado, a cópia offline, a remoção, a tentativa sem rede e a indisponibilidade simulada de armazenamento. |
| #445 | [Cópia manual](../evidence/issue-432/grupo-2-copia-manual-390.png) após a recusa simulada do clipboard a 390 × 844 px. A suíte usa um stub para cancelar o compartilhamento nativo. |
| #446 | [Diagrama ampliado](../evidence/issue-432/grupo-2-diagrama-390.png) a 390 × 844 px com o foco inicial em Fechar. A suíte verifica Escape, toque simulado, rolagem contida e reabertura offline. |
| #447 | O PR associa consultas, evidências e checks ao SHA em revisão. A verificação com zoom de 200% usou a escala visual de um viewport móvel em Chromium, com sumário e retorno de foco por teclado. Dispositivos físicos, diálogo nativo de compartilhamento e produção ficam fora dessa evidência. |

## Orientação para a plataforma Web

Modern Web Guidance consultado em 16/12/2026 na revisão `v1.0.3` (`9eb7c2884b645e85d6da1731fcaa96f5146f01a6`). O sumário usa `details` e links nativos. O destaque de seção e a linha de progresso usam a mesma leitura de posição, agrupada por frame em resposta a rolagem e mudanças de layout. A linha acompanha o corpo autoral e conserva a preferência de movimento reduzido. [Accordion](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-components/accordion.md) · [Scrollspy](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-components/scrollspy.md) · [Scroll Progress Indicator](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-atoms/scroll-progress-indicator.md)

O diálogo HTML fornece a modalidade e o fechamento por plataforma. O link local permite abrir a imagem quando o recurso está indisponível. O acesso à área de transferência e ao compartilhamento nativo depende da ação explícita do leitor e da capacidade do navegador. O campo manual permanece acessível sem JavaScript. [Dialog](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-components/dialog.md) · [Prevent page scroll under modal dialog](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-behaviors/prevent-page-scroll-under-modal-dialog.md) · [Copy button](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-components/copy-button.md)

## Narração local

A [especificação da #472](issue-472-narracao-local-artigos.md) descreve a escuta opcional do corpo editorial e o uso da voz local do dispositivo.
