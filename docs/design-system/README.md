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

- O menu convencional parte de Início, Currículo, Projetos e Artigos, seguidos por Publicações quando disponíveis, Serviços e Contato. Links de seção específicos da página continuam disponíveis. O seletor de idioma, a aparência e as notificações mantêm seus próprios controles.
- A 900 px ou menos, o mesmo cabeçalho mostra o acionador do menu. O PWA em modo instalado mostra Início, Projetos, Artigos, Currículo e Mais na barra inferior quando a janela tem até 700 px de largura e pelo menos 480 px de altura útil. Mais abre o mesmo painel, omite os destinos da barra e inclui a biblioteca offline.
- O item atual usa `aria-current`, cor de destaque e sublinhado. Nos seletores e na barra, o fundo é sutil. Escape volta ao acionador e o redimensionamento move o foco para o controle que ficou disponível.
- O PDF continua como ação do currículo em todas as larguras. Os links HTML mantêm a navegação disponível com JavaScript desativado. A impressão oculta o cabeçalho, a barra e a ação de download.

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
