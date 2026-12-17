# Descoberta e identidade editorial dos artigos

Grupo 1 do roadmap #432, PR #431. A implementação usa a branch `fix/limitar-codigo-coluna-artigos` e preserva o commit `633272c`. O [contrato editorial](editorial-content-contract.md), a [homologação da plataforma](authorial-homologation.md) e a [ADR 0044](../adr/0044-adotar-fonte-markdown-para-artigos-autorais.md) continuam aplicáveis.

| Issue | Cenário atual | Comportamento esperado e regressão |
| --- | --- | --- |
| #433 | O commit inicial unificou as margens de texto e código. | Medir todos os blocos das seis leituras. Confirmar 52rem a partir de 901 px com ponteiro preciso no navegador e até 42rem no layout instalado. Exercitar rolagem interna, cópia e temas. |
| #434 | A 1363 × 936 px, o orçamento inicial era de 587 px até o primeiro título e a abertura era genérica. | Em PT-BR, medir o H1 entre 48 e 56 px e o primeiro H2 até 400 px. Manter breadcrumb, linha editorial e controles. Cobrir telas estreitas, ampliação, ausência de JavaScript e índice vazio. |
| #435 | A listagem só mostra texto. | Reutilizar capas locais em miniaturas decorativas com espaço reservado. Verificar capa ausente, falha de imagem, título e assunto extensos, sequência vertical e ordem de foco. |
| #436 | Identificadores brutos aparecem como texto inerte. | Um rótulo por assunto e idioma, compartilhado por seletor, cartão e leitura. Verificar codificação, rótulo de fallback e destino no índice local. |
| #437 | A busca depende da grafia e o retorno perde filtros. | Buscar título, descrição e temas publicados, com aliases explícitos e metadados editoriais. Verificar interseção, contagem, vazio, limpeza, histórico, retorno, recarga, acesso direto e nova aba. |
| #438 | Os dois acervos têm rótulos ambíguos e Artigos não indica localização. | Sinalizar a entrada atual nos menus e distinguir publicações externas. Conferir os três destinos, 900/901 px, navegação instalada e a ausência do retorno redundante no índice. |
| #439 | Em preferência clara, índice e leitura têm paletas diferentes. | Compartilhar tokens na raiz autoral e reutilizar a preferência existente. Verificar alteração em tempo real, alto contraste, texto, marca, controles, foco e sintaxe. |
| #440 | As evidências anteriores cobrem somente a largura. | Executar a matriz do roadmap, registrar capturas e limitações por issue, conferir artefatos, Site Only e os gates no head do PR. |

## Contratos da jornada

- As listagens e leituras são geradas em PT-BR, EN e ES-419. O conteúdo essencial, a navegação entre idiomas e os links de assunto funcionam em HTML estático. A filtragem é um aprimoramento do navegador.
- O índice combina `q` e `tag` por interseção. A URL guarda os filtros da listagem, sem alterar links permanentes, canonical, JSON-LD, RSS, sitemap ou WebMCP. Consultas são limitadas e tratadas como texto, e assuntos precisam existir no seletor local. Um idioma novo parte do seu próprio índice.
- A edição contínua de uma consulta atualiza uma única entrada do histórico. Mudanças discretas de assunto, limpeza e novas pesquisas criam entradas navegáveis. O índice recupera a ação e a posição da abertura ao voltar, quando disponíveis. O vínculo com a entrada anterior do histórico é efêmero, limitado à aba, ao permalink aberto e ao índice local de origem. A leitura por URL direta e o compartilhamento usam o permalink limpo. Em caso de armazenamento indisponível, a navegação continua funcional.
- Capas reutilizam os arquivos locais declarados nas fontes. O gerador reserva espaço para a miniatura decorativa e o cliente carrega a imagem sob demanda. Isso mantém as capas da listagem fora das dependências essenciais do app shell. Títulos, resumos e links estão no HTML inicial. A capa da leitura mantém seu texto alternativo.
- A revisão do CSS continua reconhecendo a classe de raiz das leituras salvas por versões anteriores do PWA. O shell novo pode servir seus estilos a uma leitura salva antiga durante a transição entre versões.
- A alteração visual se limita à experiência autoral. A execução não muda workflows, publicação, infraestrutura, backend ou código executável do service worker. Os grupos 2 e 3 ficam nos PRs previstos no roadmap.

## Matriz

Usar 320, 360, 390, 768, 900, 901, 1024, 1440 e 1920 px em Chromium, Firefox e WebKit, com layout instalado simulado. Medir o cabeçalho também a 1363 × 936 px. Exercitar teclado, foco, ampliação, temas do sistema, alto contraste e movimento reduzido. Cobrir a leitura sem JavaScript e a leitura explicitamente salva offline. Distinguir emulação de instalação e teste de dispositivo físico.

Conferir build autoral idempotente, SEO, sitemap e lastmod em UTC, revisão PWA, testes de conteúdo, i18n, contraste, acessibilidade, serviços, WebMCP, validação do site, Lighthouse, segurança, Sonar e ADR. Classificar o diff acumulado desde a última Full aplicável com o guard Site Only vigente.

## Referências da interface

Modern Web Guidance, revisão `f86bda736bdb4cf7391e097b74adb0c2c8b700d0`. A consulta orientou a escala e a proporção responsivas, a identificação do estado atual sem depender da cor e o carregamento das miniaturas abaixo da dobra. [Design responsivo](https://github.com/GoogleChrome/modern-web-guidance/blob/f86bda736bdb4cf7391e097b74adb0c2c8b700d0/skills/modern-web-guidance/guides/css/responsive-design.md) · [Cores e contraste](https://github.com/GoogleChrome/modern-web-guidance/blob/f86bda736bdb4cf7391e097b74adb0c2c8b700d0/skills/modern-web-guidance/guides/visual-design/color.md) · [Prioridade das imagens](https://developer.chrome.com/docs/modern-web-guidance/guides/performance/performance#largest_contentful_paint_lcp_resource_fetching)

A [captura inicial do índice PT-BR](../evidence/issue-432/pt-BR-1363-before.png) foi feita no commit `633272c`, com Chromium em 1363 × 936 px. O H1 tinha 92 px e o primeiro H2 iniciava a 586,55 px do topo.
