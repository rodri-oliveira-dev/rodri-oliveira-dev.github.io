# Evidências visuais — issue #334

Capturas Chromium local em 07/12/2026. Cada trio compara o componente histórico (`7e1d55eb7cec`), o modal anterior à correção (`1ac26be054138b2ffc9565cb9757678a0982b691`) e o cartão corrigido. O script reproduzível está em [capture-issue-334-evidence.cjs](../../../.github/scripts/capture-issue-334-evidence.cjs). Viewports: desktop 1440 × 900 e mobile 390 × 844 com User-Agent emulado de iPhone; Service Worker bloqueado para manter a revisão de cada checkout. Não são capturas de dispositivos físicos.

Para reproduzir a partir da raiz do repositório, prepare os dois checkouts de referência e o Playwright conforme [ambiente de desenvolvimento](../../development-environment.md). Em PowerShell:

```powershell
git worktree add --detach ..\site-neovo-334-historical 7e1d55eb7cec
git worktree add --detach ..\site-neovo-334-before 1ac26be054138b2ffc9565cb9757678a0982b691
npm install --no-save --no-package-lock --ignore-scripts playwright@1.65.0
npx --no-install playwright install chromium
$env:PWA_HISTORICAL_ROOT = (Resolve-Path ..\site-neovo-334-historical).Path
$env:PWA_BEFORE_ROOT = (Resolve-Path ..\site-neovo-334-before).Path
node .github/scripts/capture-issue-334-evidence.cjs
```

As variáveis também aceitam outros caminhos absolutos ou relativos. Evite repetir `git worktree add` se os checkouts já existirem. O guia de ambiente descreve a instalação das dependências de navegador no Linux.

| Preferência | Desktop | Mobile |
| --- | --- | --- |
| Escura | [Histórico](historical-desktop-dark.png) · [Modal](before-desktop-dark.png) · [Corrigido](corrected-desktop-dark.png) | [Histórico](historical-mobile-dark.png) · [Modal](before-mobile-dark.png) · [Corrigido](corrected-mobile-dark.png) |
| Clara | [Histórico](historical-desktop-light.png) · [Modal](before-desktop-light.png) · [Corrigido](corrected-desktop-light.png) | [Histórico](historical-mobile-light.png) · [Modal](before-mobile-light.png) · [Corrigido](corrected-mobile-light.png) |

O portfólio usa paleta escura fixa e oferece modo de alto contraste, não um tema visual claro separado. Por isso as capturas com `colorScheme: light` e `dark` são visualmente iguais; elas registram que a preferência do sistema não altera indevidamente o componente. O cartão histórico foi tornado visível manualmente em desktop para comparar a composição, porque o JavaScript daquela revisão oferecia a sugestão automaticamente apenas em iOS/Android. As capturas do modal e do cartão corrigido mostram a oferta automática em ambiente reconhecido.

O cartão corrigido mantém a geometria e a identidade RO do histórico; a descrição foi encurtada e o botão passou a abrir o guia contextual atual. A revisão humana deve conferir também iPhone/iPad, Android e Windows reais, safe areas, leitor de tela e instalação nativa.
