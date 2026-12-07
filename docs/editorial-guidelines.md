# Diretrizes editoriais do portfólio

## Voz e fatos

- Escrever em primeira pessoa, com frases concretas e tom sóbrio. Descrever atividades, escolhas técnicas e entregáveis verificáveis; não inventar resultados, clientes, números, certificações ou promessas.
- Manter equivalência de significado entre PT-BR, inglês americano e espanhol internacional. Adaptar sintaxe e expressões ao idioma em vez de traduzir palavra por palavra. Nomes oficiais de produtos, plataformas e cargos podem permanecer quando a tradução alteraria o fato.
- Não usar duração que precisa de manutenção periódica para fatos pessoais. Preservar apenas os fatos já publicados.
- Revisar títulos, resumos, CTAs, metadados, rótulos acessíveis, estados vazios, mensagens do PWA e dados estruturados junto com o texto visível.

## Publicações

- A identidade de um artigo é a URL canônica validada da fonte. Diferentes edições por idioma permanecem entradas distintas. O catálogo versionado é cumulativo: uma janela vazia ou parcial da fonte não apaga o histórico. As quatro entradas da homepage são apenas destaque; a página de artigos contém todo o acervo classificado do idioma.
- Classificar pelo idioma real do artigo, com metadado explícito ou revisão editorial da publicação. O idioma da interface, do canal RSS ou da plataforma não comprova o idioma do texto. Normalizar `pt` para `pt-BR`, `en-*` para `en` e `es-*` para `es-419`. Usar `und` quando não houver evidência; manter o registro no catálogo e retirá-lo da apresentação até classificação manual.
- Cada página lista e pesquisa apenas artigos do seu idioma. Não traduzir automaticamente artigos externos nem preencher lacunas com artigos de outro idioma. Preservar título, autoria, URL e data da fonte; remover apenas marcas de Markdown indevidas, título repetido no início do resumo e cortes no meio de palavras.
- Rótulos: **Artigos / Articles / Artículos**; **Buscar artigos / Search articles / Buscar artículos**; **Ler artigo / Read article / Leer artículo**. O estado vazio deve ser uma frase natural no idioma selecionado. Links externos devem apontar à edição correta.
- A seção de artigos descreve a escrita, sem anunciar funcionalidade offline. A biblioteca offline continua acessível pelos seus outros pontos de navegação; artigos externos exigem conexão.

## Glossário mínimo

| Conceito | PT-BR | EN | ES |
| --- | --- | --- | --- |
| Revisão de arquitetura | revisão de arquitetura | architecture review | revisión de arquitectura |
| Modernização gradual | modernização gradual | incremental modernization | modernización gradual |
| Contrato de integração | contrato de integração | integration contract | contrato de integración |
| Decisão documentada | decisão documentada | documented decision | decisión documentada |
| Estudo de caso | estudo de caso | case study | estudio de caso |
| Biblioteca offline | biblioteca offline | offline library | biblioteca sin conexión |
| Aviso de artigo | aviso de novo artigo | new article notification | aviso de nuevo artículo |

Termos técnicos consolidados como webhook, payload, Outbox, Inbox e trade-off podem permanecer quando o contexto os torna claros. O nome da newsletter **Café com código** pertence ao conteúdo em português; na página inglesa, a fonte de artigos é **DEV Community**. Os avisos Web Push existentes são de artigos em português, inclusive quando o visitante navega em inglês ou espanhol.

## Revisão antes de publicar

Conferir as três rotas equivalentes, a origem e o idioma de cada artigo, os links e o `hreflang`, os títulos e resumos renderizados, os estados sem JavaScript e sem resultados, o sitemap e a revisão do PWA. Registrar as fontes e qualquer lacuna de histórico sem criar entradas presumidas.
