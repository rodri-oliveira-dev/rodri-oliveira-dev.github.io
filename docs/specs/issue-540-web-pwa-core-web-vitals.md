# #540 — Desempenho Web e PWA e Core Web Vitals

## Base e decisões

- Revisão de referência `6c8427c289893dc366ce0a278e27a6707ece92f1`, sincronizada com `origin/main` em 2026-12-30 UTC. Branch única `perf/web-pwa-core-web-vitals`. Última release `1.22.3`, SHA `4bb6709f782f54b2fe8ebf87db63ca5fa007873b`.
- A base incorpora #579 e #580. Preservar seleção de impacto, agrupamento Lighthouse, matriz PWA e diagnóstico de acessibilidade. #515 está encerrada e suas políticas de borda seguem como invariantes. #530 segue aberta. O escopo editorial dessa iniciativa permanece independente. A consulta inicial não encontrou PR aberto para `main`.
- A [ADR 0029](../adr/0029-propor-integridade-e-leitura-offline-do-pwa.md) rege integridade, revisão, frescor e leitura offline. Navigation Preload permanece desativado conforme decisão do mantenedor. As ADRs 0030 e 0055 seguem propostas. Preservar os contratos de release, de identidade do PWA e de consentimento referenciados no [índice de ADRs](../adr/README.md).
- O [histórico #538](seo-geo-governanca-desempenho.md) registra CLS 0,132 nas homes EN e ES, 0,001 em PT e LCP de 3,800–3,967 s nos artigos. O `fetchpriority="high"` nas capas piorou LCP no ensaio anterior. A revisão, o navegador e o ruído de cada execução entram na interpretação.
- O Lighthouse hospedado concluiu a auditoria integral de 53 URLs × 3 na revisão de referência. Plano, sete lotes e consolidação conferidos pelo evento e pela tentativa. Esse resultado identifica a cobertura de CI na base. As comparações abaixo usam as amostras locais do mesmo protocolo. [Run 52643265052, tentativa 1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52643265052/attempts/1)

## Protocolo e critérios definidos antes dos experimentos

1. Usar cópia descartável em loopback da revisão testada. Aplicar às rotas medidas os ajustes HTTP da fixture Lighthouse já versionada e recalcular a revisão PWA nessa cópia. Navegar com consentimento inicial ausente, sem coleta ou chamadas à API real. Testar os demais estados por fixture e mocks. Usar a mesma árvore, porta, navegador e política de servidor em cada par, variando uma hipótese de cada vez.
2. Coletar com `@lhci/cli@0.15.1`, `lighthouserc.cjs`, Chrome for Testing do Playwright 1.65.0 e perfis frios. Móvel usa os padrões simulados da configuração versionada. Desktop usa o preset Lighthouse `desktop` como controle explícito. Registrar modos, dimensões, perfis de CPU/rede e revisões a partir dos relatórios. Homologar instalação e comportamento do launcher na matriz física.
3. Medir três amostras por rota e condição. Manter a ordem das rotas nos pares e alternar a ordem das revisões se forem necessárias novas amostras. Registrar todas as amostras, mediana e mínimo/máximo. Usar pelo menos cinco amostras por condição se a dispersão esconder um efeito plausível e próximo da tolerância. Isolar CPU durante coleta e descartar amostra somente por falha registrada de fixture, navegador ou ferramenta.
4. Considerar ganho material quando a mediana melhorar mais que 100 ms **e** 5% em LCP/FCP, 0,02 em CLS, 50 ms **e** 10% em TBT/interação, ou 10 KiB e 5% em transferência. Usar os mesmos limites para piora em controles. Exigir que a maioria das amostras sustente a direção e que a diferença supere a dispersão típica de cada série, medida pelo desvio absoluto mediano. Aumento material isolado, falha funcional ou dados inconclusivos impedem manter o candidato. Mudanças em contagem de requests seriam explicadas pelo waterfall. Limiares de laboratório complementam os checks existentes e CLS ≤0,10 é objetivo nos casos reproduzíveis.
5. Medir LCP, fases, FCP, CLS e fontes, TBT, long tasks, bytes e requests. Usar waterfall e nós de shift do Lighthouse e observadores de navegação/interação locais. Registrar amostras sanitizadas e resumo dos traces. Usar visita quente com o mesmo perfil, nova navegação controlada pelo worker, rota offline salva/fallback e reconexão em condições distintas. Cobrir instalação quando disponível e documentar dispositivos indisponíveis.
6. Campo p75 tem referências LCP ≤2,5 s, CLS ≤0,10 e INP ≤200 ms. TBT, Event Timing em fixtures e tempos de ações são diagnósticos de laboratório. Registrar cobertura de CrUX, PageSpeed Insights e Search Console somente com acesso e amostra identificáveis. Sem instrumentação ou telemetria adicional.

### Matriz de cobertura

| Requisito | Verificação | Evidência e aceite |
| --- | --- | --- |
| RF-01 / #541 | Homes e artigo de eventos de domínio na perspectiva da arquitetura nos três idiomas em mobile e desktop. Amostra móvel inclui catálogos, currículo, serviços, estudo de caso, biblioteca, notificações e fallbacks. | Baseline, perfil de coleta, amostras e limitações. |
| RF-02 / #542 | Waterfall, fases LCP, cobertura CSS/JS e experimento isolado. | Ganho reproduzível com controles, ou rejeição, primeira pintura, tema, CSP e offline. |
| RF-03 / #543 | Homes nos três idiomas, larguras 320/360/390/768/1024/1440 CSS px, claro/escuro/alto contraste, reflow, teclado e movimento reduzido. | Fontes de CLS confirmadas ou inconclusivas, comparação de estabilidade e acessibilidade. |
| RF-04 / #544 | Home → catálogo → artigo → voltar, pesquisa/filtros, favorito, troca de idioma/tema, offline e reconexão. | Matriz de tempos, Chromium/Firefox/WebKit e integridade do cache, progresso, leitura e biblioteca. |
| RF-05 / #545 | Seletores, fixtures positivas e negativas, orçamentos, comparabilidade, evidência e gates. | Orçamentos demonstrados, limiares e cobertura existentes preservados. |
| RF-06 / #546 | Comparativo final, gates integrados, classificação de release, rollback e revisão. | PR único e resultados vinculados ao SHA. |
| NFR-01 | LCP/CLS/INP de campo e comparação laboratorial por superfície. | Tolerâncias e critérios deste protocolo. |
| NFR-02 | WCAG 2.2 AA como objetivo, temas, teclado, conteúdo, leitores de tela e PDFs. | Gates e avaliação proporcional, com limites físicos declarados. |
| NFR-03 | CSP, Trusted Types, Analytics com consentimento, Web Push, WebMCP e Agent Readiness. | Contratos estáticos e fixtures, sem efeitos produtivos. |
| NFR-04 | SEO/GEO, idiomas, sitemap, canonical/hreflang, RSS e JSON-LD. | Gate de SEO e `lastmod` apenas para superfícies publicadas realmente afetadas. |
| NFR-05 | Contratos PWA, revisão, atualização, operação offline e compatibilidade. | Matriz cross-browser e evidência por cenário. |
| NFR-06 | Proteção da `main`, qualidade e custos de CI, classificação da informação. | Uma branch, checkpoints remotos sequenciais e um PR para revisão. |

### Rollback

Antes do merge, reverter seletivamente o commit funcional que introduzir regressão e retestar o conjunto. Para mudança publicada, reconciliar os artefatos com o checkout revertido, validar a revisão determinística do PWA, determinar o perfil de release pelo diff desde a última publicação comprovada e seguir a aprovação correspondente. Confirmar conteúdo, frescor, condições de cache e leitura salva com a revisão corrigida.

### Referências de trabalho

Consulta em 2026-12-30. Aplicar as sugestões de prioridade e renderização apenas após medir a competição real por recursos. As recomendações de CSS/JS inline, carregamento assíncrono e priorização da imagem de LCP continuam subordinadas à CSP, ao fallback e ao resultado do experimento controlado. [Catálogo Modern Web Guidance](https://developer.chrome.com/docs/modern-web-guidance/guides) · [Guia de desempenho na revisão fixada pelo repositório](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/performance/performance.md) · [Prioridade de imagens na mesma revisão](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/performance/optimize-image-priority.md) · [LCP](https://web.dev/articles/optimize-lcp) · [CLS](https://web.dev/articles/optimize-cls) · [INP](https://web.dev/articles/optimize-inp)

## #541 — Fundação e baseline

Execução em Windows 11 Pro, Node 24.24.0, Python 3.14.5, Playwright 1.65.0, Google Chrome for Testing 158.0.8127.18, LHCI 0.15.1 e Lighthouse 12.6.1. Artefatos locais vêm de `git archive` da revisão de referência. Na coleta Lighthouse, o servidor HTTP escutou em `127.0.0.1:8840`. A tentativa inicial em 8080 terminou com intersticial de conexão e foi descartada sem amostras válidas. A repetição verificou HTTP 200 do servidor da fixture antes da coleta.

### Lighthouse móvel

19 rotas × 3 amostras. Emulação 412 × 823 CSS px, DPR 1,75, CPU 4×, modelo `simulate` com RTT 150 ms e 1.638,4 kbps. Transferência da fixture HTTP sem compressão. O diagnóstico por fases usa tempos observados do trace local, enquanto LCP/FCP/TBT principais usam o modelo simulado do Lighthouse. [Amostras, medianas, amplitude, MAD, cobertura e extratos de waterfall](../evidence/issue-540/baseline-mobile.json)

| Superfície | PT-BR mediana LCP / CLS | EN mediana LCP / CLS | ES-419 mediana LCP / CLS |
| --- | ---: | ---: | ---: |
| Home | 2.889,5 ms / 0,13923 | 2.974,9 ms / 0,00072 | 2.970,1 ms / 0,00072 |
| Artigo arquitetural | 3.832,8 ms / 0,09198 | 3.868,5 ms / 0,09198 | 4.095,1 ms / 0,09198 |
| Catálogo | 2.939,1 ms / 0,09063 | 2.985,8 ms / 0,00072 | 2.929,7 ms / 0,09063 |
| Biblioteca | 2.638,7 ms / 0,32468 | 2.708,7 ms / 0,32415 | 2.703,7 ms / 0,32442 |

O `lhci assert` aplicado ao inventário normal passou em 13 rotas, 39 relatórios, com a configuração versionada. Nas seis rotas diagnósticas fora do inventário, as bibliotecas e fallbacks usam `noindex` intencional e acumulam escores SEO de 0,63 e 0,50. Rodar a asserção também nessas rotas resultou no erro de indexabilidade esperado. As três bibliotecas tiveram aviso de desempenho. A cobertura complementar é diagnóstica e a configuração do gate continua vigente.

O padrão histórico de CLS por idioma mudou. Nesta revisão, PT-BR apresentou `0,13923` na home e EN/ES-419 ficaram em `0,00072`. O trace atribui `0,13851` ao deslocamento de `main` e propõe associação com a imagem da hero, que já tem dimensões HTML. A geometria renderizada e a ordem de mudanças ainda precisam isolar o gatilho. Currículo PT-BR teve `0,14580` e os três artigos arquiteturais ficaram em `0,09198`.

### Lighthouse desktop

6 rotas × 3 amostras. Emulação 1350 × 940 CSS px, DPR 1, CPU 1×, RTT 40 ms, 10.240 kbps, `simulate` e `--settings.preset=desktop`. O `lhci assert` passou em todas as rotas da amostra. [Amostras e extratos dos traces](../evidence/issue-540/baseline-desktop.json)

| Superfície | PT-BR mediana LCP / CLS | EN mediana LCP / CLS | ES-419 mediana LCP / CLS |
| --- | ---: | ---: | ---: |
| Home | 732,7 ms / 0,03803 | 642,8 ms / 0,05115 | 700,9 ms / 0,03426 |
| Artigo arquitetural | 932,0 ms / 0,03403 | 784,0 ms / 0,03403 | 842,7 ms / 0,03403 |

Para repetir o Lighthouse, aplicar a preparação local de `lighthouse.yml` na cópia da revisão identificada. Passar os caminhos do objeto `routes` do JSON selecionado em `LHCI_URLS`, como uma lista de URLs de loopback, e `LHCI_NUMBER_OF_RUNS=3`. Executar `lhci collect --config=lighthouserc.cjs` e resumir os relatórios com `node docs/evidence/issue-540/extract-lighthouse.mjs DIRETORIO_RELATORIOS SAIDA.json`. O extrator retém métricas, seletores e caminhos locais e omite HTML, screenshots, conteúdo textual dos nós e URLs externas. Aplicar `lhci assert --config=lighthouserc.cjs` com os relatórios das rotas do inventário versionado.

### Navegação Chromium

Três perfis novos por idioma, viewport 390 × 844 CSS px, rede local sem throttling. A fixture de `pwa.yml` preservou os bytes dos artigos salvos e foi servida com `serve-test-site.py` em `127.0.0.1:8841`. Executar `node docs/evidence/issue-540/measure-navigation.cjs http://127.0.0.1:8841`. Os números a seguir são medianas desde o início da ação até a navegação confirmada, em ms. O observador de Event Timing solicita entradas a partir de 16 ms e retém as que têm `interactionId`. O máximo de 32 ms apareceu na etapa do artigo, que acionou favorito e salvamento offline. As entradas registram o tipo de evento e a duração, sem identificar o botão acionado. Busca e filtro foram exercitados funcionalmente. `catalogInteraction` ficou sem entradas e o filtro automatizado por `selectOption` fica fora da medição de Event Timing. [Amostras com TTFB, SW, FCP, transferência, shifts e tarefas](../evidence/issue-540/baseline-navigation.json)

| Jornada | PT-BR | EN | ES-419 |
| --- | ---: | ---: | ---: |
| Home fria → home controlada | 229 → 139 | 264 → 137 | 238 → 133 |
| Catálogo inicial → acesso quente | 111 → 64 | 96 → 66 | 117 → 96 |
| Artigo inicial → acesso quente | 108 → 72 | 108 → 73 | 157 → 111 |
| Voltar ao catálogo com filtros | 88 | 72 | 64 |
| Artigo salvo / biblioteca / fallback offline | 86 / 46 / 45 | 80 / 52 / 40 | 76 / 47 / 39 |
| Catálogo após reconexão | 46 | 46 | 41 |

A primeira home recebeu HTTP 200 da rede e as navegações offline do artigo e da biblioteca receberam HTTP 200 via worker. Os nove perfis confirmaram cópia salva, favorito, restauração da URL com filtros e fallback para caminho inédito. Esses tempos descrevem o Chromium de laboratório. Os cenários de conexão lenta, outras engines e modo instalado ficam na #544. CrUX, Search Console e Analytics de produção ficaram sem avaliação.

### Verificações da #541

- Lighthouse móvel, 57 amostras completas e asserções nas 13 rotas do inventário. Lighthouse desktop, 18 amostras e asserções nas seis rotas. Navegação Chromium, nove jornadas.
- `pwa_revision.py` e 11 testes de revisão PWA aprovados. `test_assemble_site.py` teve quatro aprovações e dois skips de symlink no Windows. `test_sync_seo.py` teve 38 aprovações.
- Seleção Lighthouse, serviços, idiomas e WebMCP tiveram 57 aprovações em `node --test`. Scripts da evidência passaram em `node --check`. Classificação da informação e `git diff --check` passaram. O sitemap ficou sem diff porque a etapa documenta a revisão publicada e seus testes.
- Skills consultadas nesta etapa `portfolio-ci-automation`, `portfolio-design-governance`, `portfolio-accessibility`, `portfolio-seo-sitemap`, `portfolio-seo-audit` e `portfolio-localization`.

### Estado do checkpoint

Checkpoint 01/06 concluído. A assinatura foi confirmada e o SHA `daf91fb2b4875fda82d2675872c5f99bc79ad725` corresponde à branch local e remota. A revisão de referência da medição é `6c8427c289893dc366ce0a278e27a6707ece92f1`. As amostras da #541 foram reaproveitadas no ensaio da #542. [Registro na #541](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/541#issuecomment-8220625699) · [Registro no roadmap #540](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/540#issuecomment-8220626321)

### Hipóteses priorizadas

| Ordem | Hipótese e evidência inicial | Custo e risco |
| --- | --- | --- |
| 1 | Os diagramas editoriais disputam rede com a capa. Os quatro diagramas do artigo arquitetural foram baixados na navegação inicial, enquanto a capa mediu cerca de 108–109 kB. Avaliar uma intervenção nas imagens fora da primeira dobra e medir capa e transferência. | Moderado. Validar reserva de espaço, navegação sem JS, leitura salva e geração editorial. |
| 2 | A descoberta das folhas importadas por `contrast.css` aumenta a cadeia crítica. Nos relatórios da home, `navigation.css` e `design-tokens.css` estão entre os bloqueadores após a folha principal. Cobertura CSS por rota é diagnóstico de execução inicial. | Alto para alterar folhas compartilhadas. Ensaiar somente o encadeamento e verificar cascata, primeira pintura, tema, impressão e custo. |
| 3 | A inicialização do cabeçalho ou do conteúdo da biblioteca contribui para shifts. `main` cruza home, catálogo e currículo. O maior deslocamento nas bibliotecas envolve a sua seção interna. | Moderado. Isolar por trace e mutação controlada, sem inferir causa a partir do nó deslocado. |
| 4 | O custo da primeira abertura do catálogo pode estar nos recursos e na inicialização da página. Medianas de rede e interações serão separadas de instalação/revisão do worker. | Alto se houver mudança de estratégia de cache ou prefetch. Começar pela medição com cache e reconexão. |

Adiar o script de contraste tem risco direto na primeira pintura e exige demonstração de equivalência. O experimento de prioridade alta da capa já foi rejeitado em #538. Nenhum desses itens entra na baseline como alteração do site.

## #542 — Caminho crítico e recursos

Ensaio descartável com `loading="lazy"` nos quatro diagramas do corpo de cada edição do artigo arquitetural. A variável ficou restrita ao atributo das 12 imagens. As capas, a ordem do documento e os estilos permaneceram como na base. Foram três coletas móveis por rota sob o protocolo da #541, incluindo os controles PT-BR `/` e `/artigos/`. [Amostras e waterfall](../evidence/issue-540/542-lazy-diagrams-mobile.json) · [Carregamento nativo e dimensões de imagens](https://web.dev/articles/browser-level-image-lazy-loading)

| Rota | LCP mediano (ms) | Transferência mediana (bytes) | Requests medianos | CLS mediano |
| --- | ---: | ---: | ---: | ---: |
| Artigo PT-BR | 3.832,8 → 3.416,7 | 651.484 → 534.709 | 25 → 22 | 0,09198 |
| Artigo EN | 3.868,5 → 3.282,8 | 707.079 → 535.126 | 25 → 22 | 0,09198 |
| Artigo ES-419 | 4.095,1 → 3.427,9 | 737.956 → 543.321 | 25 → 22 | 0,09198 |
| Home PT-BR | 2.889,5 → 2.889,3 | 313.246 → 313.246 | 22 → 22 | 0,13923 |
| Catálogo PT-BR | 2.939,1 → 2.632,1 | 757.162 → 757.162 | 25 → 25 | 0,09063 |

O LCP dos artigos melhorou 10,9% a 16,3% e a transferência caiu 17,9% a 26,4% na janela da coleta. A capa permaneceu como LCP e três diagramas saíram da janela inicial em cada idioma. FCP variou até 12,9 ms e TBT ficou em 0 ms nos artigos. A queda de 307 ms no catálogo ocorreu sem alteração de HTML, bytes ou requisições dessa rota. É variação do controle entre baterias e limita a atribuição dos tempos absolutos. A redução de bytes e a retirada dos três diagramas sustentam o mecanismo proposto.

**Decisão.** A variante fica apenas como evidência. Ao regenerar o HTML, o gerador mudaria o digest e a revisão de cópia das três edições. A ativação do worker revalida revisões contra o catálogo publicado e pode apagar as cópias baixadas na revisão anterior. Manter a alteração exigiria tratar essa transição offline e reservar o espaço dos diagramas antes de carregá-los ao navegar até uma seção. O CLS desta coleta cobre a navegação inicial e deixa essa transição de rolagem sem avaliação. A entrega preserva a cobertura offline atual e os ganhos observados ficam limitados à fixture. [Contrato de revisão offline](../adr/0029-propor-integridade-e-leitura-offline-do-pwa.md)

O waterfall confirma que `design-tokens.css` e `navigation.css` foram requisitados depois de `contrast.css`. Em uma amostra da home PT-BR, o início observado foi 76,5 ms para `contrast.css`, 92,1 ms para tokens e 92,4 ms para navegação. `contrast.js` entrou antes e finalizou em 69,8 ms. Cobertura de primeira navegação sinaliza 22,6 kB de `site.css` e 14,3 kB de `navigation.css` sem uso no traço representativo da home. Preferências, outros breakpoints, navegação por teclado e modo instalado consomem regras fora daquela janela. Sem uma prova de que os recursos são dispensáveis nessas jornadas, a divisão e a remoção ficaram fora do candidato. Não foram identificados downloads de fonte no controle móvel da home.

O `lhci assert` passou nas cinco rotas e nos 15 relatórios. Passaram 177 testes Node de SW, Web Push simulado, consentimento, idiomas e WebMCP, incluindo invalidação de cópia obsoleta e recuperação após falha de substituição. A revisão do PWA, a validação de HTML autoral, sitemap, RSS e `llms.txt` e os 38 testes de sincronização SEO passaram. O sitemap ficou sem diff. `portfolio-editorial-ux`, `technical-article-localization`, `portfolio-seo-content-strategy` e `portfolio-geo-visibility` orientaram a revisão trilíngue e dos contratos de geração. A intenção, o texto e os links das páginas permanecem os da revisão de referência.

Em Chromium local, passaram 24 verificações nas três homes e nos três artigos, em claro/escuro com contraste normal/alto. Foi conferido o estado no aviso de primeira pintura de conteúdo e a aplicação de CSP/Trusted Types em contexto com movimento reduzido. Três verificações sem JavaScript confirmaram títulos, imagens, links e capa nas edições da referência. O processamento do aviso de pintura é uma observação do navegador em laboratório.

## #543 — Estabilidade visual, responsividade e acessibilidade

Os relatórios históricos da revisão `c2bf421` confirmam mediana móvel 0,00072 em PT-BR e 0,13194 em EN/ES-419. Os traces antigos associavam a maior parcela ao nó `main` e marcavam a imagem da hero como possível fonte. A baseline atual registra o deslocamento maior em PT-BR. A associação do Lighthouse foi testada com atrasos isolados no Chromium, a 390 × 823 CSS px, com UA Android, rede de loopback e movimentos reduzidos.

| Recurso atrasado em 500 ms | Soma dos shifts, três amostras por idioma com convite inédito | Geometria observada |
| --- | ---: | --- |
| `site.js` | 0,12947 em PT-BR, EN e ES-419 | Cabeçalho de 179 para 65 px. `main` deslocado de y=179 para y=65 quando o menu compactou. |
| Imagem da hero | 0,00643 nos três idiomas | Imagem com 362 px de altura e `main` em y=65 inclusive durante o atraso. |
| Script de instalação | 0,00869 nos três idiomas | Convite ganhou de 175 a 196 px abaixo da hero. `main` permaneceu em y=65. |

Foram 54 traces dirigidos, incluindo a condição em que o visitante já viu o convite. A transição do cabeçalho responsivo explica o deslocamento grande reproduzido nas três traduções. A imagem já reserva espaço em HTML e o atraso isolado não mudou a geometria nessa amostra. A diferença de idioma do histórico não estabelece causalidade. Nenhuma fonte web foi requisitada na matriz. [Amostras e geometria por quadro](../evidence/issue-540/543-shift-sources.json)

O ensaio seguinte manteve `defer` e antecipou apenas o ponto de descoberta de `site.js`, movendo a referência para o `head` nas três homes descartáveis. Três amostras Lighthouse móveis por rota, com o controle existente da #541. [Medições e waterfall do candidato](../evidence/issue-540/543-head-script-mobile.json)

| Home | CLS controle → candidato | LCP mediano controle → candidato |
| --- | ---: | ---: |
| PT-BR | 0,13923 → 0,13923 | 2.889,5 → 2.974,3 ms |
| EN | 0,00072 → 0,00072 | 2.974,9 → 3.018,5 ms |
| ES-419 | 0,00072 → 0,00072 | 2.970,1 → 3.028,1 ms |

**Decisão.** O candidato ficou restrito à fixture. O CLS permaneceu igual e as diferenças de LCP ficaram abaixo da tolerância material. O `lhci assert` passou nos nove relatórios. Reservar altura fixa para o estado anterior deixaria espaço após a compactação e poderia recortar navegação sob reflow. Ocultar o cabeçalho até o script rodar comprometeria o fallback sem JavaScript. Um cabeçalho compacto com navegação nativa desde o primeiro HTML requer revisão do componente e do contrato de foco, além de prova equivalente. O CLS de laboratório da home PT-BR permanece acima de 0,10. As bibliotecas e o currículo têm shifts próprios na baseline, sem correção inferida a partir do ensaio da hero.

A matriz visual da versão mantida cobriu três idiomas, seis larguras (320, 360, 390, 768, 1024 e 1440 px), estados claro, escuro e escuro de alto contraste, movimento reduzido e teclado desde o primeiro Tab. Três estados adicionais em 320 px dobraram o tamanho raiz do texto. Nos 57 cenários, a geometria registrada não excedeu a largura de `html` ou `main` e o primeiro foco chegou ao skip link. Ampliação por tamanho raiz cobre reflow de texto na fixture. Zoom nativo, tecnologias assistivas e launchers físicos permanecem pendentes. Como o candidato foi descartado, a matriz da versão mantida continua a da referência. Sitemap e bytes do site ficaram sem diff.

Pa11y com axe e HTML_CodeSniffer passou nas três homes. O teste responsivo executou 43 verificações de layout e teclado e a suíte de adaptações de texto e árvore executou 51. Passaram 20 testes Node de seleção, contexto de navegador, serviços e idiomas. `check-contrast.mjs` e `git diff --check` passaram. Em seis fixtures locais de preferência Analytics (`granted` e `denied`, por idioma), o cabeçalho final teve 65 px e a soma dos shifts foi 0,00265. O roteamento da fixture bloqueava saídas externas e não observou tentativas. A prova completa do consentimento com mocks fica na homologação integrada.

## #544 — Navegação, interatividade e cache

O diagnóstico mantém a jornada local limpa da #541 e acrescenta dois perfis ao mesmo script. `slow` usa CPU 4× e emulação CDP no alvo da página com latência 150 ms, 1.500 kbit/s de download e 750 kbit/s de upload. A emulação pode não alcançar os fetches internos do worker. `standalone` força o sinal `navigator.standalone` na fixture de viewport 390 × 844, com rede local. Em ambos houve três contextos independentes por idioma. A troca de tema foi confirmada no DOM, e a troca de idioma confirmou a resposta HTTP do catálogo localizado. [Condições de emulação](https://developer.chrome.com/docs/devtools/settings/throttling)

| Medianas no perfil `slow` (ms) | PT-BR | EN | ES-419 |
| --- | ---: | ---: | ---: |
| Primeira home / home controlada | 3.410 / 684 | 3.844 / 681 | 3.626 / 523 |
| Catálogo inicial / quente | 1.028 / 396 | 1.098 / 571 | 598 / 458 |
| Artigo inicial / quente | 1.041 / 517 | 970 / 494 | 870 / 342 |
| Voltar ao catálogo filtrado | 451 | 662 | 410 |
| Artigo salvo / biblioteca / fallback offline | 525 / 192 / 242 | 529 / 292 / 239 | 475 / 203 / 113 |
| Catálogo após reconexão | 394 | 557 | 330 |
| Troca de tema / idioma | 636 / 554 | 596 / 657 | 498 / 463 |

Os tempos por ação incluem automação e espera pelo DOM. A amostra guarda TTFB, `DOMContentLoaded`, FCP, recursos, indicação de resposta do SW, tarefas longas e Event Timing. Em `slow`, o máximo de 104 ms apareceu na etapa do artigo, durante o trecho que cobre favorito e salvamento offline. Busca e filtro foram exercitados funcionalmente e `catalogInteraction` ficou sem entradas nas amostras `slow`, `standalone` e da navegação final. O filtro via `selectOption` fica fora da cobertura de Event Timing nesta fixture. As durações observadas descrevem o laboratório. A amostra é insuficiente para avaliar INP de campo. O fluxo verificou nove cópias de artigo, favoritos, retorno à URL filtrada, biblioteca e fallback offline, além da retomada do catálogo na reconexão. A matriz hospedada verifica separadamente a resposta com HTML novo do servidor após a reconexão.

**Decisão sobre prefetch.** A hipótese foi aquecer o catálogo a partir da home com `fetch` da mesma origem para testar a abertura seguinte. A primeira tentativa em rede limitada abortou por CSP. Na prova dirigida, três tentativas por idioma retornaram uma violação `connect-src` antes de obter resposta. A preparação de Lighthouse remove essa diretiva em rotas selecionadas apenas na fixture de auditoria. A fixture desta etapa manteve a diretiva. Não houve comparativo válido do candidato para sustentar ganho. O prefetch foi descartado. A política `network-first` com busca de navegação `no-store` e Navigation Preload desativado seguem a ADR 0029.

A matriz hospedada em `74daa323f7523f786e45c6c25609450aa436653b` passou em Chromium, Firefox e WebKit. Exercitou instalação, revisões, 404, histórico e idioma no modo instalado emulado, leitura, biblioteca, cache e reconexão, Web Push e Analytics com fixtures. Os 17 testes Node de estado, cliente de artigos e animação passaram, assim como revisão PWA e sintaxe do script de medição. O produto e os workflows têm os mesmos bytes sob teste no checkpoint. [PWA cross-browser, run 52750963052, tentativa 1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52750963052/attempts/1)

Em `standalone`, as medianas de abertura do catálogo inicial e quente foram 211/57 ms, 182/91 ms e 199/89 ms em PT-BR, EN e ES-419. A abertura offline do artigo salvo foi 83/81/81 ms, e a retomada do catálogo após reconexão foi 41/56/41 ms. O ensaio começa pela navegação em janela emulada e usa a barra instalada para abrir o catálogo. Instalação e tempo de abertura pelo launcher permanecem pendentes em Windows, Android, iOS e iPadOS. Para reproduzir, executar o comando da #541 com o último argumento `slow` ou `standalone`. [Rede limitada](../evidence/issue-540/544-slow.json) · [Standalone emulado](../evidence/issue-540/544-standalone.json)

## #545 — Orçamento de regressão e governança

Os checks versionados já cobrem coleta proporcional, fallback integral, controle de revisão e asserções. `lighthouserc.cjs` mantém as medianas de desempenho ≥0,80 como aviso, acessibilidade ≥1,00, boas práticas ≥0,95 e SEO ≥0,95 como erros. `lighthouse.yml` mantém duas medições por URL afetada de PR e a auditoria programada/manual de três por URL. `lighthouse-impact.cjs` e `report-lastmod-impact.cjs` preservam o grafo de dependências, o inventário e a revisão de `lastmod` para mudanças compartilhadas. O workflow PWA mantém a matriz Chromium/Firefox/WebKit e as validações de #579/#580. O diff do roadmap preserva os workflows, seus pinos, permissões, política de release e asserções. O escopo documental e as fixtures fora da allowlist dispensam novo gate.

Os critérios comparativos da #541 continuam uma decisão de engenharia por rota e condição. Para reproduzir o exemplo de LCP, calcular a mediana em ambas as séries e a mediana dos desvios absolutos em relação à própria mediana (MAD). A diferença absoluta precisa passar 100 ms, 5% do controle e o maior MAD. A maioria das amostras candidatas precisa ficar do lado correspondente da mediana do controle. Com menos de três valores em uma série ou dispersão que esconda efeito material, o diagnóstico é inconclusivo. Os mesmos cálculos usam os limites em unidades próprias de CLS, TBT e transferência. Uma falha funcional bloqueia a adoção mesmo com efeito numérico e uma mudança em controle idêntico requer análise de ruído e atribuição. [Cinco fixtures de LCP](../evidence/issue-540/545-budget-fixtures.json)

| Caso exercitado | LCP mediano anterior → posterior | Resultado |
| --- | ---: | --- |
| Melhora com dispersão baixa | 3.300 → 2.800 ms | Ganho demonstrado |
| Piora com dispersão baixa | 2.180 → 2.460 ms | Regressão demonstrada |
| Dispersão elevada | 3.000 → 2.750 ms | Inconclusivo |
| Variação abaixo dos limites | 2.889,5 → 2.974,3 ms | Sem mudança material |
| Duas amostras candidatas | 3.200 → 2.150 ms | Inconclusivo |

Na #542, as amostras de transferência e requisições provaram o efeito da fixture. O contrato offline impediu adotar a variante e o catálogo idêntico expôs variação em LCP. Na #543, o ensaio manteve o CLS e a magnitude da variação de LCP ficou abaixo da tolerância. A #544 produziu diagnóstico de latência e precache. A tentativa de prefetch não atravessou a CSP da fixture, de modo que ficou sem amostra comparável. Nenhum resultado autoriza substituir thresholds dos gates.

O diff real foi executado no seletor Lighthouse e no relatório de `lastmod` e retornou `none` em ambos. Uma fixture de alteração direta da home selecionou uma URL e duas medições. Um ativo público desconhecido forçou as 53 URLs do inventário. Passaram 58 testes Node de seleção, consolidação, acessibilidade e Sonar, seis testes Python de prova de baseline e cinco casos de comparação. Essas provas reutilizam o CI existente. O sitemap ficou sem diff.

### Campo e acompanhamento

Após eventual publicação autorizada, observar p75 de LCP/CLS/INP por janela, tipo de dispositivo e nível de agregação. Consultar CrUX ou a seção de campo do PageSpeed Insights e anotar quando o dado vem da origem, da URL ou não está disponível. Usar Search Console somente com acesso autorizado, guardando dados de propriedade e exportações em contexto privado. Comparar janelas completas equivalentes de 28 dias, registrar SHAs e datas de release e esperar cobertura posterior à publicação para interpretar tendências. O relatório de laboratório e TBT/Event Timing continuam diagnósticos. Métricas de campo, tráfego e posição de busca ficaram sem avaliação neste roadmap. [Metodologia CrUX](https://developer.chrome.com/docs/crux/methodology) · [Core Web Vitals no Search Console](https://support.google.com/webmasters/answer/9205520)

## #546 — Homologação integrada

A revisão `6c8427c289893dc366ce0a278e27a6707ece92f1` de `origin/main` foi conferida novamente e é ancestral da branch. Foram revisados os registros sequenciais, as ADRs 0029, 0030, 0037, 0053 e 0055 e o diff acumulado. As intervenções em HTML e comportamento ficaram nas fixtures. O diff candidato contém esta especificação, amostras sanitizadas e os utilitários locais de evidência. Não há alteração de arquitetura a registrar.

| Checkpoint | Commit | Evidência pública |
| --- | --- | --- |
| #541 | `daf91fb2b4875fda82d2675872c5f99bc79ad725` | [Baseline](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/541#issuecomment-8220625699) |
| #542 | `b27f1d67855c112a40a5aff54911d60ed86e5bb8` | [Caminho crítico](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/542#issuecomment-8220765525) |
| #543 | `74daa323f7523f786e45c6c25609450aa436653b` | [Estabilidade e acessibilidade](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/543#issuecomment-8220997281) |
| #544 | `adf7304a9ecd534c12db2200aef5df07a4dcab33` | [Navegação e PWA](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/544#issuecomment-8221171321) |
| #545 | `b60ad30a28f70d17f3255778d5a27ca468fbf08f` | [Orçamentos e CI](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/545#issuecomment-8221231680) |
| #546 | Commit de homologação | Registro no PR único, na issue #546 e no roadmap #540 |

### Comparação final de laboratório

O checkout `b60ad30a28f70d17f3255778d5a27ca468fbf08f` foi exportado em cópia descartável. Repetição das seis rotas históricas, três amostras móveis por rota, com ambiente confirmado igual ao da #541. O `lhci assert` passou nos 18 relatórios. [Baseline](../evidence/issue-540/baseline-mobile.json) · [Candidato final](../evidence/issue-540/546-final-mobile.json)

| Superfície | LCP mediano baseline → candidato | CLS mediano baseline → candidato |
| --- | ---: | ---: |
| Home PT-BR | 2.889,5 → 3.118,9 ms | 0,13923 → 0,00072 |
| Home EN | 2.974,9 → 2.955,4 ms | 0,00072 → 0,00072 |
| Home ES-419 | 2.970,1 → 3.000,6 ms | 0,00072 → 0,00072 |
| Artigo PT-BR | 3.832,8 → 3.807,1 ms | 0,09198 → 0,09198 |
| Artigo EN | 3.868,5 → 3.866,3 ms | 0,09198 → 0,09198 |
| Artigo ES-419 | 4.095,1 → 4.098,1 ms | 0,09198 → 0,09198 |

As seis rotas tiveram medianas idênticas de bytes e requests. Na home PT-BR, LCP aumentou 229,4 ms e TBT passou de 0 para 154,8 ms, enquanto CLS caiu de 0,13923 para 0,00072. Essas diferenças excedem o orçamento em direções distintas apesar da identidade do produto. A reprodução de #543 mostrou que o shift depende do momento da hidratação em relação à primeira pintura. Resultado final das otimizações publicáveis: nenhum ganho causal demonstrado e nenhuma alteração funcional mantida. A variação entre baterias continua documentada para orientar um experimento futuro. Os ganhos em transferência da fixture #542 não entram no comparativo final como resultado do produto.

Nove jornadas Chromium finais em loopback confirmaram cache quente, histórico, artigo salvo, biblioteca, fallback e reconexão. A abertura inicial do catálogo passou de 111/96/117 ms para 105/104/112 ms em PT-BR/EN/ES-419. O artigo salvo offline passou de 86/80/76 ms para 86/82/77 ms. Reconexão passou de 46/46/41 ms para 46/42/44 ms. Os perfis `slow` e `standalone` da #544 também exercitam os mesmos bytes publicados. [Navegação final](../evidence/issue-540/546-final-navigation.json)

### Prova do artefato e dos derivados

`assemble-site.py` montou separadamente as revisões de referência e candidata antes de gerar PDFs. As allowlists produziram os mesmos 221 arquivos públicos e o mesmo SHA-256 de cada arquivo. O SHA-256 do manifesto ordenado `caminho<TAB>digest<LF>` foi `68b3f13a8d6a445c9d4b57a2027c6c298067fcc42df2dbc3aecb334ac0e2156e`. A montagem verificou a revisão PWA antes e depois da cópia. `.well-known` ficou presente e a SDD, as amostras e as skills internas ficaram fora da publicação. A sincronização de SEO deixou o sitemap e os documentos públicos sem diff.

`generate-resume-pdf.mjs` gerou os três currículos em um artefato local descartável. `test_resume_pdf_order.py`, com Poppler, confirmou três páginas A4 etiquetadas por idioma, ordem de extração e margens. A prova de igualdade byte a byte dos 221 fontes públicos antecedeu a geração dos três derivados.

### Matriz de regressões

| Contrato | Resultado e evidência |
| --- | --- |
| Site, idiomas, serviços, HTML e SEO | `html-validate` em 61 documentos, `sync-seo.py` sem drift, `build-authorial-site.py --check`, sitemap/JSON-LD/RSS/llms.txt e testes Node/Python. |
| Acessibilidade | Lighthouse final nas seis rotas e evidência Pa11y, responsiva, sem JS, temas, reflow e teclado das #542–#543. A matriz física e tecnologias assistivas seguem pendentes. |
| Offline e PWA | Matriz hospedada #544 em três engines, revisões de shell e montagem, teste PWA e navegações finais. A identidade dos arquivos e dos workflows permite vincular a matriz à candidata documental. |
| WebMCP/Agent Readiness | Testes Node WebMCP e de serviços, teste `test_agent_readiness.py`, geração `--check` e verificação da allowlist de Pages. |
| Consentimento, Web Push e CSP | Testes Node e matriz PWA com mocks. Nenhum evento real de analytics ou push foi enviado por esta homologação. |
| PDF e empacotamento | Três PDFs validados e 221 fontes públicos idênticos. A suíte de cache PDF encontrou falta de privilégio de symlink no Windows. Os 16 testes de cache e os seis de montagem passaram depois em container Linux existente, isolado de rede e com fonte somente leitura. |
| Automação, segurança e decisões | `zizmor` 1.30.1 offline com os limites do gate passou. A execução exploratória sem filtro reportou somente níveis abaixo do gate e achados suprimidos. Checks hospedados, Sonar e ADR Guard ficam vinculados à revisão do PR. |

Resumo local da #546: 216 testes Node e 147 Python aprovados (incluindo a reexecução Linux), 61 documentos HTML, classificação da informação e `git diff --check`. Os resultados remotos do PR complementam os ensaios locais e permanecem vinculados ao SHA do PR. As validações de Site, PDF, WebMCP e Agent Readiness seguiram `portfolio-resume-pages`, `portfolio-webmcp` e `portfolio-agent-readiness`.

### Revisão dos utilitários de evidência

O SonarQube identificou atribuições dentro de expressões (S1121), passagem direta de callback a `forEach` (S7727) e um erro genérico na validação de tipo (S7786). O extrator agora inicializa as coleções separadamente e usa `TypeError` para métricas obrigatórias inválidas. O observador de navegação entrega uma entrada por chamada. As regras de coleta, o formato dos relatórios e as amostras históricas foram preservados.

Os testes executam o CLI de extração com relatórios válidos e inválidos e usam um navegador simulado para verificar os perfis, o histórico, a sequência offline e a liberação de recursos. O job existente de testes publica a cobertura dos dois utilitários no mesmo `coverage/lcov.info` consumido pelo SonarQube. A exigência de confiabilidade A e o mínimo de 80% de cobertura de código novo seguem vigentes.

O roadmap concluiu a investigação de desempenho. Nenhum ganho funcional comprovado foi incorporado ao produto.

### Matriz física pendente

| Plataforma | Cobertura de laboratório | Prova física a registrar após alteração publicada e autorizada |
| --- | --- | --- |
| Windows | Chrome for Testing em Windows 11 e modo instalado emulado | Edge/Chrome instalado pelo launcher, janela estreita e larga, teclado, NVDA, retomada após suspensão e PDF. |
| Android | Viewports e UA emulados no Chromium | Chrome instalado, tema do sistema, retomada pelo launcher, navegação lenta, download e abertura offline. |
| iOS | WebKit automatizado e viewport emulado | Safari e app adicionado à tela inicial, VoiceOver, retorno, idioma aplicado, safe areas, leitura offline e reconexão. |
| iPadOS | WebKit automatizado e larguras tablet | Safari e app instalado, Split View, rotação, safe areas, teclado/VoiceOver e abertura/salvamento do PDF. |

Nenhum launcher físico ou leitor de tela foi exercitado. As capturas e traces cobrem fixtures locais. A automação não comprova conformidade WCAG 2.2 AA ou métricas de campo.

### Perfil de release e acompanhamento

O PR é documental. O classificador `classify_changes` marcou os caminhos desta branch como elegíveis no diff contra `origin/main`. No diff acumulado contra a última release `1.22.3` (`4bb6709f782f54b2fe8ebf87db63ca5fa007873b`), há seis caminhos protegidos, incluindo workflows de CI e validação Terraform, e quatro ferramentas ainda sem classificação explícita. Essa herança vem de mudanças anteriores. Uma eventual release acumulada exige perfil Full, resolução da classificação pendente no fluxo próprio e autorizações da política vigente. Este checkpoint não iniciou release.

Depois do merge documental, acompanhar conclusão dos checks e preservar a referência de baseline. Em uma publicação funcional posterior e aprovada, comparar a revisão efetivamente servida, status HTTP, redirecionamentos, cache, revisão ativa do worker e cópias salvas. Fazer a verificação física acima e acompanhar p75 quando houver cobertura. Se a evidência documental induzir interpretação errada, reverter seletivamente o commit correspondente. Como o site é idêntico na comparação, a reversão deste PR é documental. Para uma futura correção publicada, seguir a validação e a política de rollback no início da SDD.
