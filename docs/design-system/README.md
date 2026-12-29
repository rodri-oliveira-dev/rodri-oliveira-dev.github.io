# Design System do portfólio

O portfólio e o currículo compartilham os tokens de tela de [design-tokens.css](../../assets/css/design-tokens.css). A folha [contrast.css](../../assets/css/contrast.css) carrega os tokens e os estilos de [navegação](../../assets/css/navigation.css). Os estilos de impressão A4 continuam em [curriculo.css](../../curriculo/curriculo.css).

| Token | Escuro padrão | Uso |
| --- | --- | --- |
| `--bg` | `#111A2D` | Fundo da página |
| `--site-chrome` | `#070B14` | Cabeçalho, menu e barra do PWA |
| `--bg-elevated`, `--surface` | `#1A263B` | Superfícies elevadas, seletores e folha do currículo |
| `--text` | `#EDF2FF` | Texto principal |
| `--muted` | `#9AA8C1` | Texto secundário |
| `--accent` | `#7DD3FC` | Links, destaque e foco |

Use os tokens semânticos para cor, tipo, espaços, dimensões dos controles, raio, borda e sombra. O tema claro e o alto contraste redefinem a mesma paleta em tela. O tema e o contraste continuam usando `portfolio-theme` e `portfolio-contrast`.

## Tipografia de tela

Escala semântica compartilhada por web e PWA instalado, sem uma segunda fonte de verdade. Os limites abaixo são equivalentes em CSS px com raiz de 16 px; as definições em rem e clamp estão em [design-tokens.css](../../assets/css/design-tokens.css).

| Token | Faixa ou valor | Finalidade |
| --- | --- | --- |
| `--type-display` | 36–56 px | Nome na apresentação da home |
| `--type-page` | 32–48 px | Serviços, estudo de caso e livro |
| `--type-utility` | 28–40 px | Catálogo, artigo, biblioteca, RSS, notificações, privacidade e currículo |
| `--type-section` | 26–32 px | Seções institucionais e mensagem sem conexão |
| `--type-card` | 20–24 px | Cards, seções editoriais e títulos de grupos |
| `--type-subheading` | 18–20 px | Subseções, cargos e destaque secundário |
| `--type-lead` | 18 px | Introdução e resumo em destaque |
| `--type-body` | 16 px | Texto principal |
| `--type-secondary` | 14 px | Texto de apoio, rótulos e ações |
| `--type-meta` | 12 px | Metadados curtos |
| `--type-error-code` | 48–64 px | Número decorativo de erro 404, não o título textual |

A hierarquia HTML continua semântica: H1, H2, H3 e H4 não devem ser trocados para obter outro tamanho. Use o token pelo papel visual, não pelo nível da tag. Preserve contraste, entrelinha sem unidade, quebras de texto, links e áreas de toque. Os tokens de cabeçalho/controles existentes conservam suas dimensões por compatibilidade; o currículo mantém regras de impressão A4 e usa a escala compartilhada somente em tela. Não aplicar limites rígidos que impeçam ampliação de texto.

Para novos componentes, usar os tokens existentes antes de criar uma variante. Exceções devem registrar finalidade e evidência de leitura, reflow e compatibilidade. Validar PT-BR, EN e ES-419 em 320, 360, 390, 768, 1024 e 1440 px; web, PWA, temas, alto contraste, ampliação de texto e impressão quando pertinente. A verificação dimensional usa `node .github/scripts/test-typography.cjs` com a dependência Playwright fixada no workflow PWA e um servidor local (`SITE_ORIGIN`).

## Navegação

- [site.js](../../assets/js/site.js) fornece a ordem, os rótulos, os destinos e os ícones usados na navegação instalada. Início, Currículo, Projetos, Artigos, Serviços e Contato aparecem na mesma ordem nos três idiomas. Na Web, os destinos usam apenas seu rótulo e a seta funcional continua disponível nos itens com submenu.
- No desktop web, a navegação fica junto à marca e os controles utilitários ficam à direita. **Nesta página** identifica as âncoras no submenu do destino correspondente. Currículo usa os títulos de suas seções, Serviços usa as âncoras do cabeçalho e Projetos reúne as âncoras do estudo de caso aberto. O texto do item pai abre seu destino e a seta adjacente abre ou recolhe o submenu. Artigos mantêm seu sumário de leitura. Os links HTML conservam os caminhos de navegação quando JavaScript está indisponível.
- O menu compacto inclui **Nesta página** como região identificada. Na janela ampla do PWA instalado, o rótulo identifica o seletor nativo do cabeçalho.
- O cabeçalho mantém a navegação e os controles em uma linha enquanto todos couberem na largura útil. Se faltarem espaço ou condições de leitura, um único botão abre os destinos globais e a seção contextual localizada. O PWA instalado mostra atalhos e Mais na barra inferior quando a janela tem até 700 px de largura e pelo menos 480 px de altura útil. Mais abre a navegação principal completa e oferece acesso à biblioteca offline.
- A rota atual usa `aria-current="page"`. As seções e as páginas subordinadas usam `location`. Nos menus Web, uma superfície arredondada com contorno de destaque indica a seleção. Hover nos outros destinos usa a superfície interativa e o foco de teclado mantém o contorno externo. O modo de cores forçadas segue as cores de seleção do sistema. A navegação instalada conserva seu tratamento de seleção e seus ícones. Tab percorre o botão e os links do submenu aberto. Escape fecha o submenu e devolve o foco à seta. Um clique externo ou a saída do foco fecham o submenu. O redimensionamento transfere o foco para o controle visível e a escolha de uma âncora move o foco para o conteúdo.
- O currículo tem um ícone de download antes do seletor de idioma. Ele aponta para o PDF gerado e comunica quando a conexão é necessária. O sino é o acesso principal aos controles de notificação. Impressão oculta a navegação e as ações do cabeçalho.

## Ações da home

Os quatro links da apresentação usam o botão primário na ordem Projetos open source, Currículo, Contato e Livro. A grade estreita forma duas linhas e permite quebra dos rótulos dentro dos botões. Projetos e Contato apontam para seções da home. Currículo e Livro abrem as páginas do idioma atual. O fragmento histórico `#contributions` leva ao título da seção Projetos open source.

## Motion

O módulo [navigation-motion.mjs](../../assets/js/navigation-motion.mjs) usa Motion Mini para a entrada do menu e dos seletores. Limite a animação a opacidade e deslocamentos de até 4 px. Aplique os tempos dos tokens.

| Duração | Uso |
| --- | --- |
| 120 ms | Resposta ao pressionar um controle via CSS |
| 180 ms | Entrada dos seletores e do menu do cabeçalho |
| 250 ms | Entrada do painel aberto pelo botão Mais |

Aplique visibilidade, foco e ARIA imediatamente. Respeite `prefers-reduced-motion` também quando a preferência muda com a página aberta. Preserve as transições nativas para pressões e efeitos locais simples. A página inicia com o CSS e carrega o módulo de animação na primeira abertura elegível. O Service Worker verifica o módulo e o pacote junto com o shell na instalação e na ativação. Se o navegador remover apenas os arquivos de animação do cache, a disponibilidade das páginas e a navegação offline continuam funcionais.

## Atualização da dependência

O pacote é `motion@15.0.3` sob MIT. O navegador usa a distribuição `framer-motion/dist/dom-mini.js` da mesma versão, correspondente a `motion/mini`, e a [licença MIT distribuída](../../assets/js/vendor/motion-mini-LICENSE.md). O pacote npm fica no [lockfile](../../.github/frontend-motion/package-lock.json). A validação instala com `npm ci --ignore-scripts`, audita a árvore e compara os bytes do bundle e da licença.

Ao atualizar, fixe a nova versão, atualize o lockfile, copie os dois arquivos da distribuição oficial, ajuste o import e o inventário do shell e regenere a revisão do Service Worker. Confirme a origem, a licença, o tamanho, a auditoria npm e os testes do menu nos três motores.

[ADR 0055](../adr/0055-propor-design-system-e-motion-mini.md) · [SDD e matriz de aceite](../specs/design-system-navigation-motion.md)
