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

## Navegação

- [site.js](../../assets/js/site.js) fornece a ordem, os rótulos, os ícones e os destinos da navegação principal. Início, Currículo, Projetos, Artigos, Publicações, Serviços e Contato aparecem na mesma ordem em todos os idiomas. Publicações abre o catálogo externo existente em PT-BR e os destaques editoriais locais em EN e ES.
- No desktop web, a navegação fica junto à marca e os controles utilitários ficam à direita. **Nesta página** identifica as âncoras no submenu do destino correspondente. Currículo usa os títulos de suas seções, Serviços usa as âncoras do cabeçalho e Projetos reúne as âncoras do estudo de caso aberto. O texto do item pai abre seu destino e a seta adjacente abre ou recolhe o submenu. Artigos mantêm seu sumário de leitura. Os links HTML conservam os caminhos de navegação quando JavaScript está indisponível.
- O menu compacto inclui **Nesta página** como região identificada. Na janela ampla do PWA instalado, o rótulo identifica o seletor nativo do cabeçalho.
- O cabeçalho mantém a navegação e os controles em uma linha enquanto todos couberem na largura útil. Se faltarem espaço ou condições de leitura, um único botão abre os destinos globais e a seção contextual localizada. O PWA instalado mostra atalhos e Mais na barra inferior quando a janela tem até 700 px de largura e pelo menos 480 px de altura útil. Mais abre a navegação principal completa e oferece acesso à biblioteca offline.
- A rota atual usa `aria-current="page"`. As seções e as páginas subordinadas usam `location`. A cor de destaque e o sublinhado indicam a seleção. Tab percorre o botão e os links do submenu aberto. Escape fecha o submenu e devolve o foco à seta. Um clique externo ou a saída do foco fecham o submenu. O redimensionamento transfere o foco para o controle visível e a escolha de uma âncora move o foco para o conteúdo.
- O currículo tem um ícone de download antes do seletor de idioma. Ele aponta para o PDF gerado e comunica quando a conexão é necessária. O sino é o acesso principal aos controles de notificação. Impressão oculta a navegação e as ações do cabeçalho.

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
