# #576 — Reutilização de processo nos testes responsivos

[Roadmap #572](issue-572-ci-cd-performance.md) · [Baseline #573](issue-573-ci-cd-baseline.md) · [Contrato de seleção](accessibility-impact-selection.md) · [ADR 0010](../adr/0010-tratar-acessibilidade-como-requisito-transversal.md)

## Hipótese e invariantes

Na #573, layout e teclado responderam por 2.396 dos 4.792 s de job de Accessibility amostrados em PR e 1.463 dos 2.792 s em push. Pa11y somou 1.254 s em PR e 659 s em push. O workflow já compartilha a instalação do Pa11y e um servidor estático local. As suítes de árvore, adaptações e preferências mantêm seus processos e resultados próprios.

O recorte otimizado é o laço responsivo por rota e largura. O controle iniciava um processo Chromium para cada tentativa. O candidato reutiliza o processo nesse laço, cria um contexto Puppeteer novo por cenário, cria a página dentro dele e encerra o contexto ao terminar. Se uma tentativa falhar, o processo também é encerrado antes da próxima. A medição, inclusive o resultado do axe aplicável, só é usada após a conclusão do contexto. Permanecem seis larguras, os mesmos rótulos, três tentativas, verificações de overflow e imagens, os critérios axe, os fluxos de foco e a publicação de falhas.

A seleção por dependências preserva os caminhos atuais. Mudanças em página ou recurso compartilhado entram no plano se o grafo provar os consumidores. Entradas globais, dependência indeterminada ou revisão não comprovada exigem o inventário integral. O plano editorial comprovado continua a limitar apenas Pa11y. A mudança só afeta a execução do teste responsivo. O check, o limiar zero, os runners axe e HTML_CodeSniffer, a descoberta de rotas, a cobertura do sitemap e o objetivo WCAG 2.2 AA permanecem no workflow.

Compartilhar contexto entre cenários poderia reaproveitar cookies, armazenamento e service workers. Compartilhar processo entre as suítes do workflow teria impacto no diagnóstico, no ciclo de vida dos processos e na evidência histórica de passos. A alteração adota somente o reaproveitamento do processo dentro do laço responsivo. [Puppeteer Browser Management](https://pptr.dev/guides/browser-management) · [W3C WCAG 2.2, reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) · [Modern Web Guidance, revisão de 12/12/2026](https://developer.chrome.com/docs/modern-web-guidance/guides)

## Evidência de isolamento e cobertura

Um teste em servidor de loopback gravou cookie, localStorage, sessionStorage e Cache Storage, além de registrar um Service Worker no primeiro contexto. Depois de encerrar esse contexto, outro no mesmo Chromium carregou a mesma origem e encontrou todos esses estados vazios.

O primeiro diagnóstico local usou a preparação de fixture restrita às rotas testadas. Registrou 24 cenários equivalentes no primeiro par e uma falha de assert do axe no controle seguinte. A repetição aplicou a preparação integral do workflow e manteve as mesmas três rotas trilíngues de estudo de caso. O terceiro controle dessa repetição detectou um SVG não carregado na fixture Windows. O reteste do mesmo par passou sem mudar navegador, asserções ou escopo. As tentativas com falha ficam registradas e fora da distribuição de execuções válidas.

| Par válido | Controle (s) | Candidato (s) |
| --- | ---: | ---: |
| 1 | 81,366 | 44,496 |
| 2 | 68,202 | 42,732 |
| 3, repetido | 56,346 | 32,197 |

As três comparações usaram Node 24.24.0, Pa11y CI 4.1.1, Puppeteer 24.43.1 e Chrome 159.0.8154.59 no Windows, com ordem alternada. Todos os pares executaram os mesmos 24 rótulos de cenário, 18 de layout e 6 de foco. O controle iniciou 19 processos Chromium por execução e o candidato iniciou dois, um por grupo, com 18 contextos isolados no laço de layout. Wall P50/P95 local foi de 68,202/81,366 s para 42,732/44,496 s. A mediana diminuiu 37,3%. P95 é descritivo para três pares.

Uma execução adicional injetou falha na primeira abertura de página do candidato. O processo de layout foi recriado, o total chegou a três processos e 19 contextos, e os mesmos 24 cenários passaram em 33,814 s. A falha sintética exercita o caminho de retry sem alterar a fixture ou o resultado das asserções.

A seleção e os defaults passaram nas suítes `test-select-accessibility-impact.cjs` e `test-pa11y-editorial.cjs` (11 casos no total), incluindo mudança mista, dependência, incerteza e entradas inválidas. Passaram `test_editorial_validation.py` (11 casos), `test-services.cjs` (6 casos), `test-site-i18n.cjs`, Actionlint 1.7.12 e `git diff --check`. O arquivo alterado integra a lista que exige auditoria integral no PR. A alteração é de teste e o sitemap está sem diff.

## Referência hospedada

O controle `8212ae8` passou no [run 52557879158](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52557879158), despacho manual integral na branch de trabalho. O workflow descobriu 65 URLs, confirmou as 53 entradas do sitemap e executou as 37 rotas responsivas nas seis larguras. Foram 326 verificações de layout e teclado, 1.058 de adaptações e árvore e 67 de preferências de contraste, todas aprovadas. O check usou 584 s de runner e 594 s de wall-clock. O responsivo usou 303 s, Pa11y 112 s, leitura autoral 21 s, adaptações/árvore 71 s e preferências 62 s. A preparação da fixture e a inicialização do servidor mediram 1 s cada.

O candidato `6ea875a` passou no [run 52559814911](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52559814911), com o mesmo evento e modo, tentativa 1 e checkout com apenas o script responsivo alterado. O resumo hospedado registrou os mesmos 65 URLs, 53 entradas de sitemap, 326 verificações responsivas, 1.058 de adaptações/árvore e 67 de preferências, todas aprovadas. A fila inicial observável foi 0 s nos dois runs.

| Tempo (s) | Controle | Candidato |
| --- | ---: | ---: |
| Wall-clock | 594 | 489 |
| Job obrigatório | 584 | 481 |
| Pa11y | 112 | 106 |
| Layout e teclado | 303 | 239 |
| Leitura autoral | 21 | 18 |
| Adaptações e árvore | 71 | 58 |
| Preferências de contraste | 62 | 43 |

O par hospedado mediu redução de 64 s (21,1%) no passo modificado, 103 s (17,6%) de runner e 105 s (17,7%) de wall. Os passos sem mudança também variaram. Atribui-se ao candidato a economia observada no passo modificado, sustentada pelos pares locais e pelo número de processos. Um par hospedado não estabelece novo P50/P95 para o workflow integral.
