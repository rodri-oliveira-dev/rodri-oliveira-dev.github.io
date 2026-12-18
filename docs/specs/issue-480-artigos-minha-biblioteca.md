# Ações dos artigos, busca e Minha biblioteca · #480

A [issue #480](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/480) define o aceite. A especificação complementa os contratos de [continuidade](issue-432-article-continuity.md) e [consulta offline](issue-467-consulta-leitura-offline.md).

| Fluxo | Contrato verificável |
| --- | --- |
| Leitura e catálogo | Controles nativos com ícones decorativos, nomes e dicas localizados. Favorito usa `aria-pressed` e estrela preenchida. O progresso continua legível, a retomada conserva o fragmento e o salvamento offline mantém feedback. Os ícones visíveis na impressão conservam tamanho e traço. |
| Títulos, temas e busca | Títulos acionáveis e chips conservam foco e sublinhado no hover. A busca mantém ranking e corpus. Os destaques usam a mesma normalização, incluindo acentos, aliases e substrings, e são removidos ao limpar a consulta. A marcação usa texto e elementos DOM. |
| Minha biblioteca | As rotas atuais oferecem contadores de artigos favoritos, em leitura e baixados no idioma atual, filtro, cartões com progresso e disponibilidade verificada. O contador de baixados e a seleção correspondente indicam indisponibilidade da verificação até o worker confirmar o resultado. A gestão de cópias, os avisos de armazenamento e a limpeza de favoritos continuam disponíveis. As páginas institucionais ficam em uma seção recolhível. |
| URLs | Biblioteca e catálogo aceitam `?status=favorites` e os demais valores oferecidos pelo filtro da página. O catálogo combina estado com `q` e `tag`. Valores repetidos ou inválidos voltam à seleção padrão. Os endereços de filtro mantêm apenas os parâmetros aceitos offline e preservam o fragmento. O histórico e a abertura offline restauram a seleção. |
| Cabeçalho | O botão de navegação aparece quando a navegação completa se recolhe. No PWA estreito, o botão Mais da barra inferior abre o painel. Ao recolher a navegação completa, o foco em um de seus links passa ao acionador que ficou visível. Na troca de acionador, o catálogo e o currículo fecham o painel e transferem o foco que estava no menu ou no acionador que deixou de aparecer. Escape devolve o foco ao acionador visível. |
| Dados e integridade | Preservar os bytes do HTML dos artigos, as revisões de leitura, as chaves locais e o manifesto de cópias. Aplicar os ajustes da leitura pelos recursos compartilhados do shell. As URLs filtradas consultam a representação verificada da rota sem gravar entradas de cache por consulta. Na biblioteca, o endereço com `index.html` usa a mesma entrada verificada no shell que o endereço com barra final. |

Matriz de verificação em PT-BR, EN e ES, nos quatro modos de cor e contraste, a 320, 360, 390, 768, 1024 e 1440 px. Cobrir teclado, foco, nomes acessíveis, favoritos, progresso anterior à atualização, conexão, offline, navegação instalada e fallback sem JavaScript.

A comparação de reflow usa a biblioteca com disponibilidade offline não verificada nas duas larguras. Os testes de PWA verificam as respostas do worker separadamente.
