# Design System, navegação e Motion no site e no PWA

Esta especificação estende os contratos de identidade instalada, leitura offline e foco responsivo. [ADR 0029](../adr/0029-propor-integridade-e-leitura-offline-do-pwa.md) · [ADR 0037](../adr/0037-preservar-identidade-e-idioma-do-pwa-instalado.md) · [SDD da issue 480](issue-480-artigos-minha-biblioteca.md)

| Fluxo | Aceite verificável |
| --- | --- |
| Identidade e preferências | A home e o currículo usam a mesma paleta de tela, o mesmo cabeçalho e os mesmos controles em PT-BR, EN e ES-419. Claro, escuro e alto contraste mantêm o estado ao navegar. PDF A4 mantém aparência, ordem e paginação. |
| Destinos | O navegador usa uma linha quando os destinos e controles cabem na largura útil. Em modo compacto, um botão abre os destinos globais e a seção contextual. O PWA estreito usa a barra inferior e o mesmo painel no botão Mais. Conferir ordem, ausência de duplicatas visíveis, estado atual, idioma equivalente e download contextual. |
| Foco e movimento | Testar Enter, Escape, Tab, clique externo, mudança de largura, retorno do foco e preferência de movimento reduzido. O compromisso visual limita a animação a entradas e pressionamentos breves. |
| Offline e segurança | Depois de ativar o worker, interromper a rede e abrir um currículo e seu menu. Comprovar que HTML, tokens, CSS compartilhado e Motion são servidos pelo worker. Verificar CSP, Trusted Types, Analytics e WebMCP com os gates existentes. |
| Regressão visual | Comparar as propriedades renderizadas do cabeçalho, botão de aparência e barra inferior na home e no currículo nas quatro combinações de tema e contraste. A [spec da issue 487](issue-487-cabecalho-acoes-e-pdf.md) detalha larguras intermediárias e amplas, transferência de foco, ações de leitura e verificação do papel PDF. |
| Qualidade | Manter os gates de SEO, HTML, segurança das Actions, acessibilidade, desempenho e PDFs. Verificar foco visível e sem obstrução, reflow e contraste conforme WCAG 2.2 AA. Cobertura automatizada complementa homologação com teclado, leitor de tela e instalação física. |

A revisão física cobre Chrome ou Edge no desktop, Android e Safari no iOS, nos modos navegador e instalado, com uma rodada offline e movimento reduzido. O PR abre a revisão técnica e a aprovação da ADR. A homologação física e o deploy seguem o processo manual existente.

Orientação consultada em 19/12/2026. [Modern Web Guidance sobre movimento](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/motion) · [Baseline de Element.animate](https://developer.mozilla.org/en-US/docs/Web/API/Element/animate) · [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
