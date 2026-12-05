# Feature #282 — posicionamento, navegação e jornadas

## Baseline e discovery (04/12/2026)

- `origin/main`: `2bf1e6b172d750022b3b51e17311aaf158b61e8a`; nenhum PR aberto na consulta. Dois scripts `homologacao-dominio*.ps1` não versionados preexistentes foram preservados.
- As três homepages, três páginas de serviços e três currículos publicados em `https://rodrioliveira.com/` responderam 200 e seu HTML corresponde ao da `main` após normalizar quebras de linha. CSS compartilhado, CSS mobile e JS de navegação publicados também correspondem à `main`. Assim, os problemas abaixo existem **na produção e no código local**.
- A #202 permanece aberta para estabilização e critérios manuais, embora a `main` e a produção já usem a origem canônica. A feature pode ser preparada em branch isolada; o PR permanece draft até a integração da migração ser julgada estável.
- Seções atuais em PT/EN/ES: hero, trajetória, projetos, contribuições, artigos, sobre/contato. O menu da home tem sete destinos textuais, além de notificações. O currículo só aparece no bloco de contato perto do fim da página; o hero abre projetos e e-mail. Há três CTAs de hero, de peso semelhante em mobile. A trajetória longa precede os projetos.
- Arquivos afetados: três homepages, três páginas de serviços, `assets/css/site.css`, `sitemap.xml` e `sw.js` (revisão do app shell). `assets/js/site.js` clona o menu para mobile; seletor de idioma e notificações permanecem. Currículos, estudos de caso, manifest, WebMCP, Push, redirects e infraestrutura não requerem alteração funcional.
- Evidência visual da baseline: capturas Playwright Chromium do checkout local da `main`, 1440×900 e 390×844, tema padrão, nos três idiomas. O conteúdo e os assets centrais desse checkout foram comparados com a produção como descrito acima. A baseline local apresentou `scrollWidth` igual ao viewport. Imagens selecionadas estão em `docs/evidence/feature-282/`; a pasta não integra o artefato Pages.
- Referências: ADRs 0001, 0002, 0010, 0011, 0029, 0030–0033; `docs/agent-skills.md`; Modern Web Guidance, guias *Responsive Site Navigation*, *Responsive design*, *Accessibility Coding Guidelines* e *Optimize image priority* consultados em 04/12/2026. A navegação e o hero usarão HTML/CSS/JS já adotados, sem API nova.

## Requisitos, jornadas e solução proposta

| ID | Requisito e jornada | Task | Aceite / evidência |
| --- | --- | --- | --- |
| R1 | Recrutador identifica nome, cargo, experiência e especialidades no primeiro bloco. | #287 | Hero PT/EN/ES e revisão visual. |
| R2 | Gestor e engenheiro chegam a projetos antes da trajetória extensa, mantendo âncoras antigas. | #287 | Ordem DOM, `#projects`, `#career`, links e screenshot. |
| R3 | Currículo correspondente ao idioma está no hero e no menu desktop/mobile. | #287, #288 | Links e teste de navegação em três idiomas. |
| R4 | Menu prioriza início, currículo, projetos, artigos, serviços e contato; trajetória e contribuições continuam acessíveis no conteúdo. | #288 | Teste de rotas/âncoras/teclado e visual. |
| R5 | Cliente encontra serviços e contato com uma ação dominante por contexto; recrutador encontra currículo e contato. | #289 | Preview de serviços, CTAs e teste de links. |
| R6 | Idiomas, SEO, CSP, PWA, WebMCP, Web Push, acessibilidade e desempenho não regridem. | Todas | Gates existentes, browsers e comparativo antes/depois. |

Jornada atual: hero → trajetória extensa → projetos → contribuições → artigos → sobre/contato; currículo no fim. Jornada proposta: hero com projetos e currículo → projetos/evidências → trajetória → contribuições → artigos → serviços/colaboração → sobre e contato. O menu leva diretamente a cada destino principal; trajetória e contribuições têm links contextuais, com IDs intactos.

Wireframe conceitual desktop:

```text
RO + nome       Início  Currículo  Projetos  Artigos  Serviços  Contato  sino  PT EN ES
Nome / Arquiteto de Software Sênior        [arte RO]
20+ anos · .NET · modernização
[Ver projetos] [Currículo]  Contato
Especialidades                         Projetos e estudos de caso
Trajetória → contribuições → artigos → serviços → sobre/contato
```

Wireframe conceitual mobile:

```text
[menu] RO + nome  PT EN ES
Nome / cargo / experiência
[Ver projetos]
[Currículo]   Contato
Especialidades
Projetos → trajetória → contribuições → artigos → serviços → contato
```

Hierarquia de ações: projetos como primária do hero; currículo como secundária; contato como link de texto. Na página de serviços, e-mail é ação primária, LinkedIn secundária e retorno é link de texto. No contato, e-mail e perfis públicos permanecem; vCard é preservado. Nenhum dado novo é coletado.

Alternativas: manter trajetória antes dos projetos (rejeitada por retardar evidência); usar ordem visual CSS (rejeitada por divergência entre leitura, foco e DOM); criar novo menu/SPA (rejeitado por duplicar responsabilidades e ampliar custo de manutenção). A ordem DOM e os links existentes são alterados diretamente. Não há nova decisão arquitetural de infraestrutura, integração ou segurança; as ADRs aceitas seguem válidas. O trade-off é um diff HTML maior nas três traduções, compensado por estrutura e âncoras estáveis.

## Validação, rollback e limites

- Antes/depois com Playwright em condições equivalentes; Chromium, Firefox e WebKit em 320, 375, 393, 768, 1024, 1440 e 1920 px para navegação, overflow, links, foco, idioma, console e screenshots selecionadas. Isto é automação representativa, não homologação física.
- Gates: sync SEO e unit tests; i18n, serviços, WebMCP, PWA e revisão do app shell; site/responsividade/acessibilidade e Lighthouse conforme ferramentas disponíveis. Registrar falhas preexistentes separadamente. INP exige dados de uso real e não será inferido de teste sintético.
- Conferir sitemap apenas nas URLs realmente alteradas; revisar `sw.js` via `pwa_revision.py`; conferir diff, metadados e ausência de dados sensíveis. Comparar bytes transferidos e métricas Lighthouse no mesmo ambiente quando viável.
- Rollback: reverter os commits da feature em uma nova revisão, executar sincronizadores de SEO e PWA e repetir gates. Publicação requer processo manual separado; caches de versões anteriores seguem a política existente.
- Homologação física pendente: Safari iOS, Chrome Android, instalação standalone e Windows/Edge, com teclado, foco, menu, currículo, idioma, contraste, offline e notificações sem envio real.

## Resultado da implementação

- #287: cargo explícito e currículo/projetos no hero; projetos antes da trajetória sem alterar IDs. #288: seis destinos prioritários na home, currículo localizado na navegação de serviços, links contextuais para trajetória e contribuições. #289: preview de serviços, e-mail como contato primário, vCard no bloco de contato e retorno ao portfólio como link de texto nas páginas de serviços.
- O `sitemap.xml` foi sincronizado após cada alteração. Na baseline, as seis URLs afetadas (três homepages e três serviços) tinham `<lastmod>2026-12-04</lastmod>`; como a revisão final avançou para 05/12 UTC, os seis `<lastmod>` foram atualizados para `2026-12-05`. As demais URLs mantiveram suas datas. O `sw.js` foi regenerado com hashes do app shell.
- Matriz automatizada: 90 verificações em Chromium, Firefox e WebKit, incluindo 81 combinações de home/idioma/largura, mais nove fluxos mobile de serviços para currículo; sem overflow ou erro JavaScript nas homepages. A suíte responsiva aprovou 227 verificações em 25 páginas. Lighthouse configurado, mediana de três execuções no mesmo host local: desempenho 98→98, acessibilidade 100→100, boas práticas 96→96, SEO 100→100; LCP 2041→2042 ms, CLS 0,0648→0,0648, TBT 0→0 ms, recursos transferidos 196753→198020 bytes. Diferenças pequenas são ruído sintético; os thresholds existentes passaram. Ver `docs/evidence/feature-282/`.
- Testes de unidade do PWA (36) passaram. A instalação/offline em navegador real não pôde ser comprovada no fixture local: o registro do worker não terminou sob CSP e certificado/servidor de teste. Isso não demonstra falha em produção; exige gate PWA no PR e homologação física/host HTTPS confiável. INP e comportamento físico não foram inferidos.
- Pa11y passou nas 29 URLs; preferências de contraste passaram em 32 verificações. O teste de adaptação de texto teve 465 aprovações e uma falha de recorte sob espaçamento WCAG ampliado na seção de experiência de `/es/servicios/`. A mesma falha foi reproduzida no checkout limpo da baseline (`origin/main`) para essa URL; é preexistente e não deriva dos novos elementos de navegação ou contato. A correção exige trabalho próprio nessa seção, fora do escopo desta feature.
- Os três PDFs de currículo publicados responderam 200 e `application/pdf` em consulta HEAD; a geração futura pelo workflow e o download no artefato do PR ainda dependem dos gates remotos.
