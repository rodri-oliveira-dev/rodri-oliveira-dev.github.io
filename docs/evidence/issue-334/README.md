# Evidências visuais — issue #334

Capturas Chromium local em 07/12/2026. Cada trio compara o componente histórico (`7e1d55eb7cec`), o modal anterior à correção (`1ac26be054138b2ffc9565cb9757678a0982b691`) e o cartão corrigido. O script reproduzível está em [capture-issue-334-evidence.cjs](../../../.github/scripts/capture-issue-334-evidence.cjs). Viewports: desktop 1440 × 900 e mobile 390 × 844 com User-Agent emulado de iPhone; Service Worker bloqueado para manter a revisão de cada checkout. Não são capturas de dispositivos físicos.

| Preferência | Desktop | Mobile |
| --- | --- | --- |
| Escura | [Histórico](historical-desktop-dark.png) · [Modal](before-desktop-dark.png) · [Corrigido](corrected-desktop-dark.png) | [Histórico](historical-mobile-dark.png) · [Modal](before-mobile-dark.png) · [Corrigido](corrected-mobile-dark.png) |
| Clara | [Histórico](historical-desktop-light.png) · [Modal](before-desktop-light.png) · [Corrigido](corrected-desktop-light.png) | [Histórico](historical-mobile-light.png) · [Modal](before-mobile-light.png) · [Corrigido](corrected-mobile-light.png) |

O portfólio usa paleta escura fixa e oferece modo de alto contraste, não um tema visual claro separado. Por isso as capturas com `colorScheme: light` e `dark` são visualmente iguais; elas registram que a preferência do sistema não altera indevidamente o componente. O cartão histórico foi tornado visível manualmente em desktop para comparar a composição, porque o JavaScript daquela revisão oferecia a sugestão automaticamente apenas em iOS/Android. As capturas do modal e do cartão corrigido mostram a oferta automática em ambiente reconhecido.

O cartão corrigido mantém a geometria e a identidade RO do histórico; a descrição foi encurtada e o botão passou a abrir o guia contextual atual. A revisão humana deve conferir também iPhone/iPad, Android e Windows reais, safe areas, leitor de tela e instalação nativa.
