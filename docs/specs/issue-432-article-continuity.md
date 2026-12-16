# Continuidade e próxima leitura · roadmap #432

Grupo 3 (#448 a #452), sobre a integração do PR #453 em 16/12/2026. Hoje a barra acompanha o corpo do artigo, a biblioteca verifica as cópias salvas e o fim da leitura oferece somente o título de outro artigo. A [ADR 0044](../adr/0044-adotar-fonte-markdown-para-artigos-autorais.md) e a [matriz autoral](authorial-homologation.md) seguem como referências.

| Issue | Comportamento esperado | Regressão |
| --- | --- | --- |
| #448 | A partir de 5% do percurso, guardar a seção da revisão atual, a fração percorrida nela e o percentual aproximado. O fim visível do corpo marca a conclusão. Artigo curto pode passar diretamente à conclusão quando o leitor percorre o conteúdo. Uma retomada depende da ação do leitor. | Alterar largura, recarregar offline, abrir fragmento, voltar pelo histórico, trocar idioma, usar registro inválido ou recusar armazenamento. |
| #449 | A listagem mostra o estado pessoal após o carregamento e ao retornar. A biblioteca confere a revisão e os recursos da cópia autoral ao voltar ao foco e ao acionar a retomada. | Leitura parcial sem download, download antes da leitura, duas abas, foco, remoção entre a exibição e o clique, cópia desatualizada, rascunho e estudos de caso. |
| #450 | Referências e origem ficam no corpo. Ações finais, recomendações com resumo e duração, convite e retorno seguem nessa ordem. As recomendações partem dos temas compartilhados, com desempate por data e URL. | Zero, uma e várias recomendações, teclado, 320 px, idioma e retorno com filtros. |
| #451 | O convite é um link localizado para a página já existente em português brasileiro, que recebe avisos sobre novas publicações em português. | HTML sem JS, navegação com teclado e ausência de chamadas de inscrição ou pedido de permissão ao ler. |
| #452 | Um único PR para a main com evidências por issue, revisão de sitemap, cache, política Site Only e checks do último SHA. | Matriz comum, build idempotente, revisões automatizadas e acompanhamento no roadmap. |

## Ciclo de vida local

O progresso usa uma chave versionada por idioma, caminho canônico e revisão do corpo renderizado em `localStorage`. Uma aba que permaneça aberta em uma revisão anterior grava em sua própria chave. Mudanças de largura e as recomendações editoriais podem mudar sem invalidar uma posição do corpo. Dados de outras revisões ou registros corrompidos deixam a interface neutra. Cada valor guarda percentual, número da seção e fração percorrida. O número zero representa a introdução. Um registro concluído guarda somente a conclusão. A leitura preserva a posição anterior quando a pessoa volta ao topo e ainda está abaixo do limiar.

A retomada abre por ação explícita. Âncoras e restauração do navegador têm prioridade nas visitas normais. A ação junto ao progresso redefine a posição da revisão aberta. Apagar os dados do site nas configurações do navegador também apaga os registros de outras revisões e pode apagar o cache offline. O botão de remover cópia na biblioteca afeta a cópia. O progresso permanece no navegador até redefinição, substituição ou expurgo pelo navegador. As gravações são limitadas e a última posição pendente pode ser gravada ao sair. O progresso fica na origem local, sem chamadas de rede ou alterações nos catálogos públicos com dados pessoais.

Para verificar sem rede, abra o índice com um filtro, acesse um artigo, percorra uma seção e use o botão de salvamento. Abra a biblioteca, desligue a rede, retome pela cópia e termine o corpo. Reconecte para abrir uma recomendação sem cópia e voltar ao índice do idioma. Para conferir o retorno filtrado, comece no índice, siga para um artigo e depois abra uma recomendação na mesma sequência de navegação. Testes em loopback verificam cache e layout instalado emulado. O sistema operacional e a instalação em aparelho físico têm verificação própria.

## Plataforma Web

Modern Web Guidance consultado em 16/12/2026 na revisão `v1.0.3` (`9eb7c2884b645e85d6da1731fcaa96f5146f01a6`). A retomada reutiliza a medida do corpo e os fragmentos do sumário. As recomendações usam links e uma lista que se adapta à largura disponível. Os estados são textuais e usam os tokens de contraste autorais. [Scrollspy](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-components/scrollspy.md) · [Card](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/ui-components/card.md) · [Color](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/visual-design/color.md)

O estado usa Web Storage e sincroniza abas com `storage` e restaurações com `pageshow`. Ambos os eventos são Baseline Widely Available. A lista sem JavaScript mantém títulos e links do acervo, e os artigos mantêm referências, recomendações e o link para notificações. [MDN · storage](https://developer.mozilla.org/en-US/docs/Web/API/Window/storage_event) · [MDN · pageshow](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event)

A biblioteca consulta o Cache Storage enquanto estiver visível e houver cópias autorais a verificar. A verificação é local, ocorre a cada cinco segundos e também antes de retomar na mesma aba. Se a lista mudar, o foco volta ao controle equivalente ou ao título do artigo. Se a linha tiver desaparecido, o foco vai para a lista. A orientação sobre foco foi consultada em 16/12/2026 na revisão `v1.0.3`. [Modern Web Guidance · Move DOM Element Without Losing State](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/move-dom-element-without-losing-state) · [MDN · visibilitychange](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event)

## Evidências

Capturas em português feitas em Chromium headless no Windows, em loopback e no modo navegador. Os exemplos claros usam 390 × 844 px. A biblioteca usa 1280 × 720 px em tema escuro, com rede indisponível na fixture. As capturas registram estados da interface. Os testes automatizados exercitam as traduções e os casos de falha.

| Issue | Verificação e evidência |
| --- | --- |
| #448 | Ao recarregar, a retomada oferece a posição sem deslocar a leitura automaticamente. A posição volta à seção após redimensionamento. [Controles de retomada](../evidence/issue-432/grupo-3-retomada-390.png) |
| #449 | A lista filtrada distingue leitura parcial. Com cópia utilizável e rede indisponível, a biblioteca oferece retomada. [Índice filtrado](../evidence/issue-432/grupo-3-lista-390.png) · [Biblioteca offline](../evidence/issue-432/grupo-3-biblioteca-offline.png) |
| #450 | O fim do artigo mostra origem, ações, resumo da próxima leitura e um retorno ao índice. Fixtures cobrem desempates, rascunhos e ausência de recomendação. [Encerramento](../evidence/issue-432/grupo-3-encerramento-390.png) |
| #451 | O convite tem foco visível e aponta para a página de gerenciamento em português. A leitura e a conclusão foram exercitadas com monitoramento das chamadas de permissão e rede. [Convite no encerramento](../evidence/issue-432/grupo-3-encerramento-390.png) |
| #452 | O PR registra o resultado das suítes, os checks do último SHA e os limites da emulação. A validação em aparelho físico e o aceite do mantenedor têm registro próprio no roadmap. |
