# Correção consolidada de UX/UI e PWA — #321–#325

## Baseline e discovery (06/12/2026)

- `main` e `origin/main`: `97e7970a78ce1078e81e5afc87b9e343d1d39317`. As referências remotas foram atualizadas antes da branch. Os dois scripts `homologacao-dominio*.ps1` não rastreados já existiam e foram preservados.
- A homepage pública respondeu HTTP 200 em 06/12/2026, ainda com o CTA de contribuições e a seção permanente de instalação. O cabeçalho HTTP informou modificação em 06/12/2026; a comparação visual em dispositivo físico permanece pendente.
- Referências de implementação: #282 (homepage/serviços), #283 (barra instalada, idioma e ajuda de instalação), #284/#300 (biblioteca offline, startup e revisão do worker), #285 (acervo e casos), #286 (gestão de notificações). O histórico de `home-screen-install.js` e das homepages contém o convite fechável anterior, mas não um `<dialog>` nativo; apenas o comportamento de fechamento e o evento nativo foram reaproveitados.
- ADRs consultadas: 0002, 0007, 0010, 0022, 0029, 0030, 0032, 0035 e 0037. Esta correção não altera decisões arquiteturais, contratos de Web Push, manifesto, atalhos nem política de cache.

## Causas, decisão e riscos por issue

| Issue | Causa | Correção | Risco controlado |
| --- | --- | --- | --- |
| #321 | CTA `#contributions` imediatamente antes do próprio destino | Remover o parágrafo nas três homepages; manter seção, âncora e link GitHub | Espaço residual e links quebrados |
| #322 | Texto PT repete o idioma selecionado; eyebrow da biblioteca repete o título; serviços repetem “públicos” no eyebrow e no título; ajuda de instalação ocupa a página e repete o convite | Encurtar CTA e rótulos PT, remover eyebrow offline, trocar eyebrow dos serviços por “Evidências” e retirar o bloco permanente | Perda de aviso sobre idioma efetivo, armazenamento ou consentimento |
| #323 | Sugestão automática e instruções de quatro plataformas no fluxo principal | Acionador voluntário e `<dialog>` nativo com um guia contextual ou seleção manual; `beforeinstallprompt` continua de uso único | Detecção imperfeita, diferenças entre navegadores e foco |
| #324 | HTML de serviços/casos e gerador editorial iniciavam por EN; home, currículo e offline já iniciavam por PT | Ordem PT, EN, ES em HTML e no gerador, com contrato compartilhado em `.github/site-language-order.json` validado em todas as páginas | Divergência futura de template ou ordem de foco |
| #325 | Barra instalada dedicava quarta posição a Offline; currículo tinha shell próprio | Currículo ocupa quarta posição; Offline vai para Mais; barra contextual também na rota do currículo | Safe areas, duplicidade, rota offline e PDF |

## Inventário editorial

Foram revisados os tipos de página PT/EN/ES: home, currículo, serviços, casos, acervo editorial, biblioteca offline, fallback offline e interfaces de notificações/privacidade, além dos rótulos compartilhados de menu, instalação, worker e leitura offline. Correções efetivas:

| Contexto | Antes | Depois |
| --- | --- | --- |
| Home PT, editorial | “Gerenciar avisos de novos artigos em português brasileiro” | “Gerenciar avisos de novos artigos” |
| Menu/rodapé PT | Descrição longa do idioma das notificações | Rótulos curtos de avisos/artigos |
| Biblioteca PT/EN/ES | Eyebrow “PWA · leitura sem conexão/offline reading/lectura sin conexión” acima do mesmo título | Eyebrow removido |
| Serviços PT/EN/ES | “Trabalhos públicos/Public work/Trabajos públicos” acima de “Projetos públicos/Public projects/Proyectos públicos” | “Evidências/Evidence/Evidencias” |
| Home PT/EN/ES | CTA para a seção imediatamente seguinte e quatro instruções permanentes de instalação | CTA removido; instrução no modal contextual |

Mantidos de propósito: o idioma PT-BR nos CTAs EN/ES, rótulos acessíveis e página de consentimento, porque artigos e notificações não são traduzidos; termos de privacidade e revogação; distinção entre páginas institucionais preparadas e estudos salvos; aviso de evicção do navegador; títulos e dados profissionais; instruções necessárias para encontrar conteúdo offline; links de retorno em páginas sem barra convencional. Não houve alteração de regra de Web Push.

## Instalação e compatibilidade

O acionador fica no rodapé da homepage localizada. Links de ajuda de outras rotas apontam para ele. O modal nunca abre no carregamento e o prompt nativo só é acionado por clique. `display-mode: standalone`, `navigator.standalone` e `appinstalled` ocultam a oferta quando identificáveis; não existe detecção universal de instalação. O navegador detectado seleciona o guia, enquanto uma lista manual corrige User-Agent ambíguo. iPadOS com `MacIntel` e múltiplos pontos de toque é tratado como iPad. Browser não reconhecido recebe seleção manual. O evento `beforeinstallprompt` é detido somente quando elegível, armazenado para uso único e não é usado como teste de possibilidade de instalação.

Após a revisão do CodeRabbit, o acionador passou a iniciar oculto até o script estar pronto. Sem JavaScript, um `<noscript>` no rodapé oferece instruções em `<details>` separados por ambiente, abertos somente pelo visitante. O menu Mais conserva Currículo entre 701 e 900 px ou quando a barra inferior está oculta; Offline continua disponível em Mais. O padding lateral da barra superior do currículo considera os recortes de tela nas três traduções.

| Ambiente reconhecido | Orientação exibida |
| --- | --- |
| iPhone/iPad Safari | Compartilhar → Adicionar à Tela de Início; Abrir como app se oferecido |
| iPhone/iPad Chrome, Edge ou Firefox | Procurar a ação no compartilhamento em versões compatíveis; Safari se ausente |
| Android Chrome | Menu → Instalar aplicativo, se oferecido; atalho possível conforme dispositivo |
| Android Edge ou Firefox | Menu → Adicionar à tela inicial; possível atalho no navegador; Chrome para verificar instalação como app |
| Windows/macOS Chrome ou Edge | Instalação no menu ou barra de endereço, quando disponível |
| macOS Safari | Safari 17+ → Arquivo → Adicionar ao Dock |
| Windows/macOS Firefox | Sem instalação de PWA baseada em manifesto; favorito ou navegador compatível |
| Ambiente desconhecido | Seleção manual, sem promessa de suporte |

Referências oficiais consultadas em 06/12/2026: [Modern Web Guidance — Dialog](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/dialog), [Modern Web Guidance — HTML](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html), [Modern Web Guidance — Installing web applications](https://developer.chrome.com/docs/modern-web-guidance/guides/pwa/install-web-app), [MDN — Making PWAs installable](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable). O guia Chrome descreve Web Install API de suporte restrito; ela não foi adotada. A orientação para iOS e Android é condicional porque versão, navegador e SO determinam a ação real.

## Validação e limites

- Contratos estáticos: `test-site-i18n.cjs` verifica ordem em todo HTML que contém seletor, destino equivalente, guias localizados, manifesto e ausência do CTA redundante. `test-services.cjs` valida as páginas de serviços. SEO, WebMCP, revisão do shell, integridade de diff e testes PWA existentes são gates desta entrega.
- Emulação de Chromium, Firefox e WebKit em `test-pwa-installed.cjs`: barra e estados PT/EN/ES, Mais, currículo, offline, foco, rotação e larguras representativas; diálogo voluntário, fechamento por Escape, seleção manual e evento nativo sintético. Isto não comprova instalação de SO ou uso em aparelhos físicos.
- A revisão acrescentou regressão emulada para o Currículo em Mais a 800 px e instruções utilizáveis sem JavaScript em Chromium. O recorte lateral do currículo foi tratado em CSS; sua aparência em aparelho com notch permanece parte da homologação física.
- O teste responsivo Puppeteer da CI cobre 320, 360, 390, 768, 1024 e 1440 px. Localmente, sua execução depende de `puppeteer`, não disponível neste checkout; cobertura equivalente de barra e modal foi acrescentada em Playwright. A homologação física em iPhone/iPad, Android, Windows e Safari macOS permanece para o mantenedor.
- A baseline de `sitemap.xml` já registrava `2026-12-06` nas URLs indexáveis. O sincronizador foi executado com o diff detectável; como a granularidade de `<lastmod>` é diária, não há alteração textual do sitemap nesta mesma data. O ponto foi investigado, sem falsificar atualização inexistente.

Rollback: reverter os commits desta entrega, executar novamente sincronização SEO e revisão do worker e publicar somente pelo fluxo manual existente. O roadmap #281 permanece aberto.

## Ajuste de regressão — 07/12/2026 (PR #328, ref. #323)

Por solicitação do mantenedor, a abertura exclusivamente voluntária foi substituída pela oferta contextual automática nas homepages PT/EN/ES quando o ambiente reconhecido dispõe de orientação de instalação e não está em standalone detectável. O diálogo permanece fechável e acessível pelo acionador manual; a oferta automática ocorre uma vez por sessão da aba (sessionStorage, com fallback em memória), sem solicitar permissão de notificações nem acionar a instalação nativa. Ambientes desconhecidos e desktop Firefox preservam a ajuda manual. A instalação nativa continua restrita ao clique e ao evento disponibilizado pelo navegador. Revisão do shell: somente hash do script e versão gerada; sitemap: três homepages com lastmod 2026-12-07.

Referências consultadas em 07/12/2026: https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/dialog e https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeinstallprompt_event. Testes Playwright ampliados para oferta automática, guias por plataforma, supressão entre idiomas na sessão, standalone, reabertura manual e ausência de prompt nativo automático. Execução integral do checkout/CI e homologação física pendentes.
