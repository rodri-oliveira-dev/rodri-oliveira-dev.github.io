# Features #283 e #286 — experiência instalada e notificações

## Discovery integrado (05/12/2026)

- Baseline da `main`: `7e1d55eb7cecdd54fea1b546786c0f8f6704f279`. Dois scripts locais `homologacao-dominio*.ps1` não rastreados foram preservados. #202 foi encerrada quanto ao cutover; #282, #284 e #300 foram integradas pelos PRs #313 e #314; #285 foi integrada pelo PR #315. #283 e #286 permanecem abertas. Não havia PR aberto para essas duas features.
- Consulta HTTP em 05/12/2026: `https://rodrioliveira.com/` e `/site.webmanifest` responderam 200, mas com `Last-Modified` de 04/12/2026. A produção observada ainda não comprova os merges de 05/12. O manifest servido conserva `id`, `scope` e `start_url` em `/`, `display: standalone` e quatro shortcuts com o mesmo ícone RO. Não há evidência física de launcher Windows, iPhone ou Retroid Pocket 6.
- Código existente: `site.js` constrói o menu mobile e pontos de entrada de notificações; `home-screen-install.js` apresenta sugestão Apple/Android na home, `beforeinstallprompt` apenas no Android e dispensa por sessão; `pwa-register.js` controla atualização; `pwa-startup.js` anima o símbolo somente no início elegível; `sw.js` usa shell verificado, `network-first` e biblioteca salva separada. `/notificacoes/` centraliza consentimento, status, cancelamento e recuperação, atrás dos gates remotos. Não há necessidade de alterar worker, backend ou consentimento na #283.
- ADRs consultadas: 0002, 0007, 0022, 0029, 0030 e 0032; `docs/pwa.md`, `docs/pwa-web-push-lifecycle.md`, política do shell e classificação da informação. A decisão de identidade/idioma foi registrada na ADR 0037 como `Proposed`. A ADR 0007 e a 0030 também permanecem `Proposed`; esta especificação não altera seus status.
- Referências oficiais consultadas em 05/12/2026: [Chrome Modern Web Guidance, instalação](https://developer.chrome.com/docs/modern-web-guidance/guides/pwa/install-web-app), [MDN, `beforeinstallprompt`](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeinstallprompt_event), [MDN, `display-mode`](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/display-mode), [MDN, shortcuts do manifesto](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/shortcuts), [WebKit, Web Push no iOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/). O guia Chrome descreve também Web Install API volátil; ela não integra esta solução, pois depende de suporte restrito e exigiria opt-in explícito. `beforeinstallprompt` e shortcuts são melhorias condicionais, não capacidades universais.

## #283 — histórias, requisitos e aceites

| ID | História e requisito | Task | Aceite |
| --- | --- | --- | --- |
| I1 | Como usuário instalado em tela pequena, acessar início, projetos, publicações e biblioteca sem depender do launcher. | #290 | Barra inferior apenas em `standalone`/Apple standalone e viewport adequada; links nativos, estado atual, menu Mais para destinos secundários, sem cobrir conteúdo ou teclado. |
| I2 | Como visitante, descobrir benefícios reais, ajuda permanente e instalação contextual. | #291 | `beforeinstallprompt` somente quando fornecido, consumido uma vez por gesto; manual por plataforma; dispensa preservada mesmo com storage bloqueado; sem solicitação Push. |
| I3 | Como usuário, reconhecer quatro atalhos e reabrir no idioma escolhido. | #292 | Ícones locais distintos; identidade do manifest intacta; escolha explícita PT/EN/ES persistida; redirecionamento apenas da abertura limpa da raiz em standalone, sem afetar deep links e com fallback offline. |

Fluxo desktop: cabeçalho existente → conteúdo → rodapé com ajuda de instalação. Fluxo mobile no navegador: menu existente → conteúdo → rodapé. Fluxo mobile standalone: cabeçalho → conteúdo → barra `Início | Projetos | Artigos | Offline | Mais`; Mais abre o menu existente, onde currículo, serviços, contato, idioma e notificações continuam acessíveis. `Artigos` leva à biblioteca editorial localizada; o link para a seção de artigos da home continua no menu existente. Links externos continuam no navegador conforme a plataforma. Não se cria roteador SPA.

```text
Desktop/navegador: [RO] [menu principal] [PT EN ES]
                   [conteúdo e CTAs]
                   [rodapé: biblioteca · notificações · instalação]

Standalone estreito: [menu] [PT EN ES]
                    [conteúdo e CTAs]
                    [Início | Projetos | Artigos | Offline | Mais]
```

Estados de instalação: inicialização; oferta contextual manual; evento nativo elegível; gesto em andamento; escolha dispensada; aceite do prompt ainda não comprovado como instalação; `appinstalled` recebido; apresentação standalone; falha com ajuda manual; storage indisponível. Ausência de evento não significa instalação nem impossibilidade universal. Dispensa oculta somente o convite, nunca a ajuda permanente. iOS/iPadOS usa ação de compartilhamento/Adicionar à Tela de Início quando disponível; Chrome/Edge Android e desktop podem expor instalação pelo menu ou `beforeinstallprompt`; Safari macOS e Firefox variam por versão e oferecem apenas instruções condicionais. Atalho simples não garante modo standalone, Push ou shortcuts do manifest.

A preferência de idioma é escrita somente ao ativar um link explícito do seletor. O `start_url` fica em `/`: uma abertura de `/` sem hash/query em standalone pode ir para `/en/` ou `/es/` se houver preferência válida e home localizada no Cache Storage. O shell instalado inclui as três homes, mas a remoção do cache pelo navegador mantém a raiz PT-BR mesmo com rede disponível; o script não consulta a rede, conforme a CSP restritiva. Um shortcut `/curriculo/`, `/servicos/` ou `/#projects` mantém o destino e seu idioma de URL. Sem storage ou preferência válida, usa a raiz PT-BR. A preferência nunca deriva de `navigator.language`.

Alternativas: três manifests mudariam a identidade; reescrever shortcuts por usuário é impossível no manifest estático; SPA duplicaria navegação; barra em todo desktop reduziria espaço e duplicaria controles; redirecionar todos os links quebraria deep links. A solução conserva links nativos e identidade única. Limites: o SO decide se mostra, quantos mostra e quando atualiza shortcuts; detecção de instalação em outra aba não é confiável; armazenamento offline pode ser removido.

## #286 — especificação e checkpoint de integração

**Dependência:** implementar somente após o PR #283 estar integrado à `main` por autorização humana. Criar então branch própria a partir da nova SHA, sem cherry-pick de componentes concorrentes.

| ID | História e requisito | Task | Aceite |
| --- | --- | --- | --- |
| N1 | Como visitante, ver estado e próxima ação antes dos detalhes. | #298 | Status confirmado, finalidade PT-BR e ação contextual primeiro; consentimentos separados e versão vigente intactos; cancelamento e recuperação encontráveis. |
| N2 | Como visitante, compreender impedimento e ajuda. | #299 | Mensagem distingue incompatibilidade, instalação exigida, permissão negada, offline, gate fechado, falha temporária e inscrição ausente/expirada; entradas PT/EN/ES levam à página PT-BR sem prometer avisos traduzidos. |

```text
/notificacoes/ desktop: [estado confirmado] [ação contextual]
                        [finalidade PT-BR] [consentimentos quando elegível]
                        [cancelar/recuperar] [ajuda e privacidade]
mobile/standalone:       mesma ordem DOM; acesso via menu/Mais e rodapé
```

Matriz de estados da #286: `unsupported` → explicar limitação sem botão; `needs-installation` → guia da #283; `permission-default` → consentimento e ação apenas com gates válidos; `permission-denied` → orientação sobre navegador/SO sem novo prompt; `unsubscribed` → ativar somente com consentimento completo; `subscribed` → estado confirmado e cancelar; `expired` → recuperar conforme contrato atual; `offline`/`config-error`/`disabled`/`unknown` → fail-closed, motivo e próxima ação segura. Respostas tardias não podem substituir estado mais novo; cliques repetidos são bloqueados durante operação. Não alterar API, idempotência, versão do consentimento, retenção, flags, fila ou processamento editorial.

| Estado Web Push | Informação prioritária | Próxima ação segura |
| --- | --- | --- |
| Incompatível ou instalação Apple necessária | Requisito do navegador ou da instalação, sem prometer suporte universal | Abrir ajuda da #283 ou usar navegador compatível. |
| Permissão padrão, sem inscrição | Avisos apenas para novos artigos PT-BR; serviço e configuração confirmados | Revisar consentimentos separados e ativar por gesto. |
| Permissão negada | Bloqueio do navegador ou SO | Rever ajustes da plataforma; não repetir prompt automaticamente. |
| Inscrição confirmada | Estado real, sem expor endpoint ou capability | Cancelar ou revisar privacidade. |
| Ausente ou expirada | Estado não confirmado ou recuperação necessária | Usar mecanismo de recuperação existente. |
| Offline, falha, flag fechada ou resposta desconhecida | Estado indisponível, sem sucesso presumido | Tentar novamente manualmente quando aplicável; controles sensíveis fechados. |

## Validação, compatibilidade e rollback

- #283: testes unitários de estados/contexto, manifesto/ícones e idioma; Playwright Chromium e WebKit disponível para browser/standalone simulado, teclado, 320/360/375/390/393/430/768/1024/1440/1920 px, paisagem, offline, storage bloqueado e screenshots reais do fixture. Emulação não é homologação física. Rodar i18n, serviços, WebMCP, PWA, SEO, revisão do shell, acessibilidade e Lighthouse conforme gates.
- #286: mocks das APIs de Push, configuração e falhas; testar consentimento, cancelamento, recuperação, corrida e fail-closed sem endpoints de produção. Repetir regressão da #283 e gates. Capturas devem usar dados fictícios, sem subscription ou credenciais.
- Homologação física pendente: iPhone 14 Pro (Safari, instalar, startup, safe areas, idioma, offline e entradas Push), Retroid Pocket 6 (Chrome, instalação/atalho, paisagem, shortcut e idioma), Windows Chrome/Edge (instalação, janela, menu contextual do SO, idioma e notificações). Permissões ou inscrições reais exigem autorização separada; não executá-las nesta entrega.
- Matriz de compatibilidade: Chromium desktop em navegador/standalone simulado, online e offline teve teste Playwright; Firefox e WebKit automatizados tiveram navegação instalada simulada, sem instalação física nem Service Worker offline; Safari macOS, Edge, iPhone/iPadOS, Android e Windows instalado permanecem comportamento documentado ou homologação física pendente. `beforeinstallprompt` e shortcuts são condicionais; Web Push Apple exige app adicionado à tela inicial em versões compatíveis. O teste físico deve registrar navegador/versão, SO/versão, modo de abertura, instalação real versus atalho, disponibilidade dos shortcuts e capturas sem dados privados.
- Roteiro físico: (1) iPhone 14 Pro: abrir no Safari, usar Compartilhar/Adicionar à Tela de Início, verificar abertura própria, splash, barra, safe areas, teclado, rotação, EN/ES, biblioteca offline e entrada de notificações sem solicitar permissão; (2) Retroid Pocket 6: verificar menu de instalação ou atalho, janela em paisagem, barra somente quando há espaço, quatro shortcuts se o launcher os oferecer, idioma e biblioteca; (3) Windows Chrome/Edge: instalar pela opção real, abrir janela e redimensionar, verificar menu desktop, shortcuts do menu de contexto/fixação quando oferecidos, deep links, idioma e acesso às notificações. Registrar ausências como limitação do navegador/SO, configuração ou defeito reproduzido, com versão e passos.
- Comparar bytes locais de JS/CSS e shell antes/depois; Lighthouse, LCP, CLS e TBT são sintéticos e só devem ser declarados se medidos. INP requer dados próprios. Rollback: reverter feature, sincronizar SEO e revisão do PWA, passar gates e publicar pelo processo de release manual. Uma reversão da #286 não pode apagar consentimento ou inscrições existentes.

### Evidência local da #283 (05/12/2026)

- `test-pwa-installed.cjs` passou em Chromium, Firefox e WebKit simulados: rotas PT-BR, EN e ES; navegador convencional; barra standalone; menu Mais e foco ao fechar com Escape; serviço e âncoras com estado ativo; back/deep link; escolha EN; fallback quando a home preferida não está no cache; 320, 360, 375, 390, 393, 430, 768, 1024, 1440 e 1920 px e paisagem curta sem rolagem horizontal. O redirecionamento para a home EN em cache foi validado em Chromium e Firefox; a abertura offline da raiz com EN no shell, em Chromium. O WebKit headless descarta uma resposta sintética do Cache Storage ao navegar, de modo que o redirecionamento instalado em Safari permanece para homologação física. O fixture WebKit altera somente o HTML HTTP local para remover `upgrade-insecure-requests`, sem mudar a CSP de produção.
- `test-site-i18n.cjs` cobre evento nativo Android/desktop, consumo único, dispensa, falha, armazenamento bloqueado, identidade do manifest, URLs e dimensões reais 192×192 dos quatro PNGs. `test-pwa-experience.cjs` passou em Chromium com biblioteca/fallback offline. Unitários de SEO (26), revisão PWA (8), serviços (6), WebMCP (13), PWA/Web Push, montagem do site (6, dois skips previstos) e `git diff --check` passaram. `test-responsive.cjs` e `test-accessibility-adaptations.cjs` não iniciaram localmente por ausência do módulo `puppeteer`; os cenários de largura foram cobertos pelo teste Playwright novo, e os gates remotos de acessibilidade ainda são necessários.
- Shell: 60 caminhos e 896.924 bytes na `main` inicial, 64 caminhos e 949.664 bytes após a #283; aumento de 52.740 bytes, abaixo do orçamento de 5 MiB. `site.js`: 9.691 → 16.498 bytes; `home-screen-install.js`: 5.440 → 5.752; `mobile-enhancements.css`: 4.275 → 6.000; `home-screen-install.css`: 2.323 → 2.953. Os quatro PNGs somam 37.932 bytes. São bytes locais, não transferência comprimida, LCP, CLS, TBT ou INP.
- `sync-seo.py` foi executado antes da revisão do shell. As 29 URLs indexáveis do sitemap já tinham `<lastmod>2026-12-05</lastmod>` na baseline; todas as URLs afetadas mantêm a data real UTC desta alteração. `git diff -- sitemap.xml` é vazio por granularidade diária, sem data futura ou atualização artificial de conteúdo. `pwa_revision.py --write` e a verificação sem `--write` passaram.
- Capturas de Chromium 390×844 em `docs/evidence/feature-283/`: `before/production-home-mobile.png` mostra a produção consultada, que ainda servia HTML de 04/12; `after/` mostra a branch local com barra, Mais e ajuda. Ambas usam `navigator.standalone` simulado, não um dispositivo físico. O conteúdo editorial das duas capturas não é baseline idêntica, pois produção e `main` divergiam; elas demonstram apenas o contraste de navegação.
- A primeira revisão do CodeRabbitAI apontou quatro itens: termo Sonoma no cspell, estado ativo após `pushState`, foco do botão Mais após Escape e garantia de disponibilidade na retomada do idioma. Todos foram corrigidos. O serviço limitou uma nova revisão por aproximadamente 52 minutos; portanto, os commits posteriores à primeira revisão ainda não têm nova avaliação do bot.
- Pendentes: homologação física no iPhone 14 Pro, Retroid Pocket 6 e Windows Chrome/Edge; comportamento do launcher e atualização dos shortcuts; resultado final dos gates remotos de Lighthouse e acessibilidade; nova revisão do CodeRabbitAI quando disponível. `Site validation`, SonarQube, Product tests, SEO, ADR Guard, PWA Chromium/Firefox/WebKit e zizmor passaram na revisão `11b9bf05`. Nenhuma inscrição, cancelamento ou envio real foi executado.
