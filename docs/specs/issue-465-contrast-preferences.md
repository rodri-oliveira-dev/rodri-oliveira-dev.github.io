# #465 — Acionabilidade e isolamento do teste de contraste

## Diagnóstico

O run [50141340176](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50141340176/job/154614279713#step:23:1), no commit `737c40d`, falhou ao clicar em Escuro após recarregar `/offline.html` a 390 × 844. A asserção das cinco rotas seguintes observou alto contraste herdado da falha. O script antigo inicializava a preferência uma vez e dependia da última interação para restaurá-la.

O checkout dessa revisão passou duas execuções locais de 55 cenários com Chrome 159.0.8154.59, Puppeteer 24.43.1 e Pa11y CI 4.1.1, usando o fixture CSP e a revisão PWA preparada pelo workflow. O runner local foi Windows. O primeiro clique intermitente ficou sem reprodução nessas condições. A lista de disponibilidade pode deslocar o painel depois da abertura em uma página offline, hipótese exercitada pelo fixture abaixo. A causa exata do clique histórico ficou indeterminada.

## Contrato e regressão

- Cada URL recebe um contexto descartável, com contraste inicial normal e a preferência de tema padrão. O contexto sobrevive ao reload da própria URL. Uma falha deliberada após gravar tema claro e contraste alto confirma que o próximo contexto começa limpo.
- O acionamento por mouse exige o painel aberto, alvo visível, habilitado, dentro da viewport, estável entre quadros e atingível por hit test. Cada interação despacha um único clique de mouse. Escape fecha o painel. Os cenários de teclado, foco, emulação de sistema e storage legado continuam usando suas asserções próprias.
- As três rotas offline e as três rotas 404 localizadas exercitam claro → alto contraste → reload → escuro → contraste normal. Nas offline, uma resposta assíncrona simulada ao protocolo do Service Worker preenche a lista com o painel já aberto após o reload. O teste observa as cinco rotas e verifica a preservação do foco antes de acionar Escuro.
- O inventário Pa11y, a matriz de larguras e o limiar de WCAG 2 AA seguem a [spec de seleção por impacto](accessibility-impact-selection.md). A alteração é exclusiva de teste e documentação.

Modern Web Guidance consultado na revisão `v1.0.3` (`9eb7c2884b645e85d6da1731fcaa96f5146f01a6`), com atenção a foco, teclado e alvos. [Guia de acessibilidade](https://developer.chrome.com/docs/modern-web-guidance/guides/accessibility/accessibility)
