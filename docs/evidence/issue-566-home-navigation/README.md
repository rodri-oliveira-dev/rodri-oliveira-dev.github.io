# Evidências visuais da tipografia, da home e da navegação Web

## Refinamento da home e do menu

Amostra PT-BR capturada em 29/12/2026 no servidor local do repositório, com Chromium 158.0.8127.18 em Windows, escala de dispositivo 1 e movimento reduzido. Referência anterior no commit `9778b9a`, já com a escala tipográfica do PR #567. As capturas posteriores incluem as quatro ações da home e os estados do menu Web. O PWA foi simulado com `navigator.standalone`.

| Superfície | Dimensões em CSS px | Tema claro | Tema escuro |
| --- | --- | --- | --- |
| Home e navegação Web desktop | 1440 × 900 | [Antes](home-desktop-light-before.jpg) · [Depois](home-desktop-light-after.jpg) | [Antes](home-desktop-dark-before.jpg) · [Depois](home-desktop-dark-after.jpg) |
| Submenu do currículo Web aberto pelo teclado | 1440 × 510, recorte | [Antes](submenu-desktop-light-before.jpg) · [Depois](submenu-desktop-light-after.jpg) | [Antes](submenu-desktop-dark-before.jpg) · [Depois](submenu-desktop-dark-after.jpg) |
| Home Web móvel | 390 × 844 | [Antes](home-web-mobile-light-before.jpg) · [Depois](home-web-mobile-light-after.jpg) | [Antes](home-web-mobile-dark-before.jpg) · [Depois](home-web-mobile-dark-after.jpg) |
| Menu Web móvel aberto pelo teclado | 390 × 844 | [Antes](menu-web-mobile-light-before.jpg) · [Depois](menu-web-mobile-light-after.jpg) | [Antes](menu-web-mobile-dark-before.jpg) · [Depois](menu-web-mobile-dark-after.jpg) |
| Home em standalone simulado | 390 × 844 | [Antes](home-pwa-mobile-light-before.jpg) · [Depois](home-pwa-mobile-light-after.jpg) | [Antes](home-pwa-mobile-dark-before.jpg) · [Depois](home-pwa-mobile-dark-after.jpg) |
| Painel Mais aberto pelo teclado em standalone simulado | 390 × 844 | [Antes](menu-pwa-mobile-light-before.jpg) · [Depois](menu-pwa-mobile-light-after.jpg) | [Antes](menu-pwa-mobile-dark-before.jpg) · [Depois](menu-pwa-mobile-dark-after.jpg) |

Medições renderizadas na home Web PT-BR, no tema escuro, com `getBoundingClientRect()` e `getComputedStyle()`.

| Largura | Destino Início antes → depois | Ações antes → depois | H1 antes → depois |
| --- | --- | --- | --- |
| 1440 px | 53 × 29 → 57 × 32 px, raio final 6 px | 3 → 4 em uma linha, 48 px de altura | 56 → 56 px |
| 390 px | 362 × 48 → 362 × 48 px, raio final 6 px | 3 linhas → 2 linhas, 177 × 46 px por botão após a revisão | 36 → 36 px |

## Comparação da escala tipográfica

Comparação de `46dd4e8`, base anterior à escala, com `a7b5c8b`, revisão com os quatro refinamentos. Recortes superiores de 13 páginas representativas em PT-BR, no tema escuro, com viewport de 1440 × 900 CSS px em Chromium 158.0.8127.18 no Windows. Os valores de H1 foram medidos com `getComputedStyle()` antes de reduzir os recortes proporcionalmente para a comparação lado a lado.

| Comparação visual | H1 antes → depois em CSS px |
| --- | --- |
| [Páginas institucionais](typography-institutional.jpg) | Home 82 → 56, serviços 76 → 48, estudo de caso 82 → 48, livro 56 → 48, currículo 49 → 40 |
| [Artigos e biblioteca](typography-editorial.jpg) | Catálogo 55,2 → 40, artigo 45,12 → 40, RSS 92 → 40, biblioteca 55,2 → 40 |
| [Páginas utilitárias](typography-utilities.jpg) | Notificações 78 → 40, privacidade 42 → 40, página não encontrada 56 → 40, sem conexão 33,6 → 32 |
