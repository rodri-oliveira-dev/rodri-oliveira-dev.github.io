# Validação editorial de Engenharia .NET

As capturas comparam o PR #563 integrado à `main` (`c826259`) com o refinamento deste PR, em uma cópia local do site no Windows. A preparação HTTP de localhost segue a prática do workflow PWA com a remoção de `upgrade-insecure-requests` na cópia de teste. A CSP do site publicado permanece conforme os arquivos gerados.

| Superfície | Idioma e condições | Antes | Depois |
| --- | --- | --- | --- |
| Apresentação e downloads | PT-BR, 1440 px, escuro, Chromium | [Apresentação anterior](before-pt-1440-downloads.png) | [Apresentação refinada](after-pt-1440-downloads.png) |
| Histórico editorial | PT-BR, 390 px, escuro, Chromium | [Histórico anterior](before-pt-390-history.png) | [Linha do tempo](after-pt-390-history.png) |
| Página completa | EN, 390 px, claro, Chromium | [Página anterior](before-en-390-light.png) | [Página refinada](after-en-390-light.png) |
| Página completa | ES-419, 390 px, claro com alto contraste, Chromium | [Página anterior](before-es-390-light-high.png) | [Página refinada](after-es-390-light-high.png) |

## Evidências de aceite

| Requisito | Evidência após o ajuste |
| --- | --- |
| RF01 · Áreas de estudo | O título e a contagem ficam no resumo nativo. Teclado abre duas áreas simultaneamente e recolhe uma delas de forma independente. Os capítulos permanecem na ordem e nos destinos do catálogo. |
| RF02 · Últimos capítulos | C36 continua visível no card. O evento segue sem uma data atribuída. O gerador agrupa separadamente os eventos datados e sem data e usa `time` somente quando o catálogo confirma a data. |
| RF03 · Histórico | Na edição vigente, a linha conecta a edição atual, C36 e a edição anterior. Os eventos sem data aparecem junto à edição atual como contexto editorial. As datas conhecidas mantêm ordem decrescente. As notas da edição atual aparecem uma vez, dentro de `#edition-changes`. Autenticidade e SHA-256 têm divulgação própria em cada edição disponível. As duas ações de rodapé têm 48 px de altura e compartilham a linha a 390 px em PT-BR. |
| RF04 · Licenciamento | O retrato, a apresentação profissional e a legenda da capa saem da página. A autoria aparece no texto de abertura e no JSON-LD. A seção Licenciamento reúne CC BY-NC 4.0 e MIT. |
| RF05 · Downloads | Em PT-BR a 1440 px, os dois cards medem 330 × 143,5 px e os botões 296 × 44 px. A 390 px, os cards empilham e ambos os botões medem 328 × 44 px. O aviso usa a detecção de conexão do PWA e tem uma mensagem estática quando o JavaScript está desativado. |
| RF06 · GitHub | Os links de navegação abrem um novo contexto com `noopener noreferrer` e uma descrição acessível. Os links de anexos conservam a navegação nativa de download. A verificação em navegador usa uma resposta local de anexo e as URLs públicas da edição foram consultadas separadamente. |

As rotas testadas atendem a leitores de engenharia de software que chegam para entender o livro, escolher um formato ou explorar capítulos. Os títulos dos capítulos e o livro permanecem em português brasileiro. A edição e o catálogo continuam separados como fontes de datas. As páginas preservam links contextuais para os índices e a trilha de estudo no GitHub. A remoção dos links da seção do autor integra o escopo do SDD.

As listas de capítulos aparecem também na impressão da página, inclusive quando as áreas estão recolhidas. A regra de mídia usa `::details-content` apenas na impressão e funciona sem JavaScript. Em navegadores sem suporte ao seletor, é possível expandir as áreas antes de imprimir. [Compatibilidade do seletor](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/::details-content)

Os recursos nativos de HTML mantêm a leitura e a navegação sem JavaScript. O sistema operacional e o navegador anfitrião decidem como entregar uma nova janela do PWA. A validação automatizada cobre o uso em navegador e o cache do Service Worker. A aprovação visual do mantenedor e o encaminhamento externo em instalações reais em Windows, Android e iOS permanecem pendentes.

## Referências

- Modern Web Guidance, tag `v1.0.3`, revisão `9eb7c2884b645e85d6da1731fcaa96f5146f01a6`. Aplicados HTML nativo, foco de teclado, iconografia decorativa e dimensionamento relativo de texto. [Acessibilidade](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/accessibility/accessibility.md), [Conteúdo gerado](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/accessibility/accessible-generated-content.md), [Escala do texto](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/accessibility/respect-os-text-scale.md)
- Abertura fora do escopo e comportamento de janelas no PWA. [web.dev](https://web.dev/learn/pwa/windows)
