# Evidências da feature #282

Capturas reais de Chromium via Playwright, tema escuro padrão, densidade 1. `before/` usa a `main` em `2bf1e6b172d750022b3b51e17311aaf158b61e8a`, servida localmente; `after/` usa a branch da feature, também servida localmente. Os HTMLs das três homepages, três páginas de serviços, três currículos e os assets de navegação da baseline foram comparados com a produção em 04/12/2026 e coincidem após normalização de quebras de linha. O ambiente de captura foi mantido igual para a comparação. `docs/` não compõe o artefato Pages.

| Evidência | Antes | Depois |
| --- | --- | --- |
| Homepage PT, desktop 1440×900 | [Abrir](before/pt-desktop.jpg) | [Abrir](after/pt-desktop.jpg) |
| Homepage PT, mobile 390×844 | [Abrir](before/pt-mobile.jpg) | [Abrir](after/pt-mobile.jpg) |
| Homepage EN, desktop/mobile | [Desktop](before/en-desktop.jpg) · [Mobile](before/en-mobile.jpg) | [Desktop](after/en-desktop.jpg) · [Mobile](after/en-mobile.jpg) |
| Homepage ES, desktop/mobile | [Desktop](before/es-desktop.jpg) · [Mobile](before/es-mobile.jpg) | [Desktop](after/es-desktop.jpg) · [Mobile](after/es-mobile.jpg) |
| Hero PT, desktop/mobile | [Desktop](before/pt-desktop-hero.jpg) · [Mobile](before/pt-mobile-hero.jpg) | [Desktop](after/pt-desktop-hero.jpg) · [Mobile](after/pt-mobile-hero.jpg) |
| Projetos PT, desktop/mobile | [Desktop](before/pt-desktop-projects.jpg) · [Mobile](before/pt-mobile-projects.jpg) | [Desktop](after/pt-desktop-projects.jpg) · [Mobile](after/pt-mobile-projects.jpg) |
| Menu desktop/mobile aberto | [Desktop](before/pt-desktop-menu.jpg) · [Mobile](before/pt-mobile-menu-open.jpg) | [Desktop](after/pt-desktop-menu.jpg) · [Mobile](after/pt-mobile-menu-open.jpg) |
| Currículo PT, desktop/mobile | [Desktop](before/pt-desktop-resume.jpg) · [Mobile](before/pt-mobile-resume.jpg) | [Desktop](after/pt-desktop-resume.jpg) · [Mobile](after/pt-mobile-resume.jpg) |
| Serviços PT, desktop/mobile | [Desktop](before/pt-desktop-services.jpg) · [Mobile](before/pt-mobile-services.jpg) | [Desktop](after/pt-desktop-services.jpg) · [Mobile](after/pt-mobile-services.jpg) |
| CTA de serviços PT, desktop/mobile | [Desktop](before/pt-desktop-services-contact.jpg) · [Mobile](before/pt-mobile-services-contact.jpg) | [Desktop](after/pt-desktop-services-contact.jpg) · [Mobile](after/pt-mobile-services-contact.jpg) |
| Contato PT, desktop/mobile | [Desktop](before/pt-desktop-contact.jpg) · [Mobile](before/pt-mobile-contact.jpg) | [Desktop](after/pt-desktop-contact.jpg) · [Mobile](after/pt-mobile-contact.jpg) |

## Validação automatizada

- [Matriz de navegadores](browser-matrix.json): Chromium, Firefox e WebKit em 320, 360, 375, 390, 393, 768, 1024, 1440 e 1920 px; PT/EN/ES. São 81 homepages e nove jornadas mobile de serviços para currículo. Todas responderam 200; nas homepages não houve overflow horizontal nem exceções JavaScript. Menu mobile abriu e fechou com Escape nos sete viewports do pedido; nas duas larguras adicionais, abriu e exibiu o currículo. HTTPS local com certificado de teste foi necessário para carregar CSS/JS no WebKit sob a CSP existente. Navegadores são automatizados; nenhum dispositivo físico foi homologado.
- [Jornadas interativas](journeys.json): nos três motores em 390 px, teclado abre o menu, Escape fecha, âncora de projetos atualiza o histórico, voltar recupera a URL anterior, idioma muda para EN, preferência de contraste persiste e currículo localizado permanece acessível.
- [Lighthouse](lighthouse-summary.json): três execuções por versão na home PT, Chrome local, com a configuração de auditorias do projeto (`robots-txt` excluído). Medianas: desempenho 98→98; acessibilidade 100→100; boas práticas 96→96; SEO 100→100; LCP 2041→2042 ms; CLS 0,0648→0,0648; TBT 0→0 ms; peso transferido 196753→198020 bytes (+1267 bytes, 0,64%). Pequenas diferenças de timing sintético não indicam mudança de INP.
- Testes de conteúdo e contratos: `test-site-i18n.cjs`, `test-services.cjs`, `test-feature-282.cjs`, `test-webmcp.mjs`, `test-pwa.cjs` e os 26 testes de `test_sync_seo.py` passaram. A suíte responsiva aprovou 227 verificações em 25 páginas. `pwa_revision.py` validou hashes do app shell. O gate remoto ainda deve confirmar o resultado no CI.
- Pa11y: 29/29 URLs sem erros após a remoção da seta decorativa do vCard. `test-contrast-preference.cjs`: 32 aprovações. `test-accessibility-adaptations.cjs`: 465 aprovações e uma falha de recorte sob espaçamento de texto WCAG em `/es/servicios/`, na seção de experiência. O mesmo teste com `ACCESSIBILITY_URL_FILTER=/es/servicios/` falhou do mesmo modo na baseline da `main` (17 aprovações, uma falha); a seção não foi alterada pela feature.

## Homologação manual pendente

Em Safari iOS, Chrome Android e Edge/Windows: verificar primeiro bloco, foco, menu, links de currículo/projetos/artigos/serviços/contato, alternância de idioma, preferência de contraste e modo standalone; instalar PWA e navegar offline após pré-cache, com reconexão. O fixture local não concluiu o registro do Service Worker em teste de navegador sob CSP/certificado local; os testes unitários PWA passaram. Não foi enviado Web Push. A #202 segue aberta e a integração depende da estabilização manual da migração de domínio.
