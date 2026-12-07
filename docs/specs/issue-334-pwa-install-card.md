# Issue #334 — restaurar o convite flutuante de instalação

## Discovery e baseline

- Em 07/12/2026 UTC, `main` e `origin/main` local estavam em `1ac26be054138b2ffc9565cb9757678a0982b691`; a integração GitHub confirmou o mesmo SHA como commit remoto mais recente. O working tree já tinha uma alteração não relacionada no lockfile de testes do backend, preservada fora desta entrega.
- Consultadas as issues #334, #331, #323 e #281; PRs #133, #179, #316, #326 e #328; ADRs 0002, 0029, 0030 e 0037; `AGENTS.md`, `.github/AUTOMATION.md`, especificações `features-283-286-installed-pwa-notifications.md` e `ux-pwa-bugs-321-325.md`.
- Referência visual: HTML e CSS do SHA `7e1d55eb7cec`. Referência funcional anterior ao modal: JavaScript do SHA `3df19036383f`. O CSS histórico tinha cartão fixo à direita/base, largura máxima 360 px, margem 12 px, ícone 48 px, raio 18 px, hierarquia compacta e instruções recolhidas.
- O PR #326 substituiu o `aside` flutuante por `<dialog>` modal de até 520 px com backdrop; texto de cache e seletor de plataforma ficaram visíveis na oferta. O PR #328 devolveu a abertura automática uma vez por sessão, mas manteve o modal e a captura de foco.
- A restauração é visual e comportamental dentro do frontend existente; não muda uma decisão arquitetural, infraestrutura, manifesto, cache executável, Web Push ou WebMCP. Nenhuma ADR muda de status.

## Contrato SDD

| Estado | Interface e ação |
| --- | --- |
| Ambiente reconhecido, primeira visita da aba | Cartão compacto no canto inferior direito; foco e rolagem permanecem na página; guia recolhido. |
| `beforeinstallprompt` disponível | Botão nativo é mostrado; `prompt()` ocorre apenas após clique e o evento é consumido uma vez. |
| Sem evento nativo | “Como instalar” expande apenas o guia identificado; seleção manual fica sob “Outro dispositivo ou navegador”. |
| Fechar ou navegar entre idiomas | A oferta não reaparece na mesma sessão da aba; o controle no rodapé permite reabrir. |
| Standalone ou `appinstalled` detectado | Cartão e controle manual são ocultados; `appinstalled` é lembrado na sessão da aba. |
| Ambiente desconhecido ou Firefox desktop, sem evento nativo | Sem oferta automática; ajuda manual permanece disponível no rodapé. Um evento nativo confiável pode abrir o cartão com a ação explícita. |
| Sem JavaScript | O `<noscript>` já existente mantém os guias por plataforma no rodapé. |

A detecção de dispositivo escolhe a orientação, sem afirmar elegibilidade de instalação. `navigator.standalone`, `display-mode: standalone` e `appinstalled` são os sinais usados para suprimir oferta redundante. A ausência de `beforeinstallprompt` não prova instalação, e browsers não oferecem uma consulta universal e confiável de PWAs instalados em outro contexto. Sem `sessionStorage`, a dispensa funciona na página atual; a persistência entre navegações não é garantida. Aceitar o prompt não é tratado como instalação concluída.

## UI e acessibilidade

O cartão recupera proporções, ícone e cores do componente original; usa os tokens atuais para o fundo e o texto, inclusive alto contraste, e respeita safe areas. A largura se adapta a 320–1920 px; no mobile, a altura é limitada e o menu de navegação fica acima do cartão. A ajuda recolhida evita cobrir ações essenciais na abertura. Os controles têm alvo mínimo de 44 px, foco visível, nomes acessíveis e Escape fecha o cartão quando o foco está nele. A abertura automática não move o foco; a reabertura manual leva o foco ao botão de ajuda do cartão. Nenhuma animação é adicionada, portanto `prefers-reduced-motion` é respeitado sem exceção.

Os textos curtos foram revisados em PT-BR, EN e ES-419. As instruções detalhadas continuam localizadas e condicionais. Canonical, hreflang e JSON-LD permanecem intactos.

## Verificação e evidência

Executar os contratos de idioma, produto, PWA em Chromium/Firefox/WebKit, acessibilidade, responsividade, SEO, revisão do shell, WebMCP, ADR Guard e segurança existentes. Capturas comparativas de desktop/mobile e preferências claro/escuro ficam em `docs/evidence/issue-334/`; são emulações Chromium, não homologação física. As capturas históricas mostram o cartão original; nas de desktop, o cartão foi exibido para comparar a composição, pois o JavaScript daquele SHA oferecia automaticamente apenas iOS/Android.

As três homepages já tinham `<lastmod>2026-12-07</lastmod>` na baseline, a mesma data UTC desta alteração real. O sincronizador preservou essas datas e as demais URLs. A revisão determinística de `sw.js` foi atualizada para incluir os bytes novos, sem alterar a política de cache. Falhas ou divergências de checks remotos devem ser registradas no PR; nenhuma homologação física ou publicação é inferida das emulações.

## Pendências humanas

Homologar em iPhone/iPad Safari, Android Chrome, Windows Chrome/Edge e, se disponível, macOS Safari e Firefox desktop; registrar versão, modo de abertura, instalação versus atalho, safe areas, leitor de tela e capturas reais. Revisar UX e checks do PR antes de qualquer merge ou release. As issues #334 e #331 permanecem abertas até aceite humano.
