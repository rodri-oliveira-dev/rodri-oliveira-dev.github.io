# Revisão de UX, navegação e aparência do site e PWA

Issue [#457](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/457).

## Cenários de aceite

| Dado | Quando | Então |
| --- | --- | --- |
| Uma página em PT-BR, EN ou ES-419 | É aberta em viewport móvel ou standalone | Menu, idioma ativo, aparência e sino ficam em uma linha, com alvos de 44 × 44 px |
| Um controle de navegação, idioma ou aparência | É acionado por teclado ou toque | O painel abre com foco previsível, permite Tab e fecha com Escape, devolvendo foco ao disparador |
| Uma preferência de aparência | É selecionada e a página é reaberta | Claro, escuro ou automático é aplicado antes de renderizar. O valor anterior de `portfolio-contrast` continua válido |
| Um artigo com uma cópia ou progresso local | As ações são exibidas em modo compacto | Ícones têm rótulos localizados, a cópia salva tem marca própria e a retomada mostra o percentual |
| Um título longo | É exibido no breadcrumb | O título ocupa uma linha e o texto completo continua disponível à tecnologia assistiva |
| Uma URL legada EN/ES | É aberta diretamente | A página de redirecionamento canônica e não indexável leva ao índice de artigos do mesmo idioma |
| Um cliente com revisão anterior do PWA | Ativa a nova revisão | O shell exclui as páginas redirecionadas e mantém ações, tema e cópias de leitura disponíveis offline |

## Restrições e verificação

- O desktop mantém os links de idioma visíveis e as ações de leitura com texto. Os feeds autorais e a newsletter PT-BR continuam públicos.
- O controlador de aparência usa CSS e armazenamento local de primeira parte sob a CSP existente. Preferências são independentes. O PDF mantém o estilo de impressão.
- Executar contratos de SEO, localização, WebMCP, layout, acessibilidade e cache, em Chromium, Firefox e WebKit quando aplicável. A instalação e as integrações nativas de iOS e Android exigem evidência física.
- A branch segue a main atual. O PR único solicita revisão do CodeRabbit e não dispara publicação.
