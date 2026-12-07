# Issue 330 — revisão editorial e acervo

## Inventário e método

Revisão dos arquivos públicos versionados e dos componentes dinâmicos. As alterações textuais ficaram nos pontos com evidência de erro ou redação artificial; as demais rotas foram conferidas contra os testes de idioma e navegação, preservando o escopo editorial da issue.

| Grupo de rotas | Inventário revisado | Resultado |
| --- | --- | --- |
| Homes | `/`, `/en/`, `/es/` | Publicações, serviços, trajetória e conteúdo pessoal revistos; navegação e CTAs preservados. |
| Artigos | `/publicacoes/`, `/en/publications/`, `/es/publicaciones/` | Listagem, busca, rótulos, estados vazios, idioma, links, metadados e HTML sem JavaScript revistos. |
| Serviços | `/servicos/`, `/en/services/`, `/es/servicios/` | Entregáveis e texto introdutório revistos; cards, processo, contato e links preservados. |
| Currículos | `/curriculo/`, `/en/resume/`, `/es/curriculo/` | Equivalência de cargo, fatos, navegação, `hreflang` e origem verificados; sem reestruturação narrativa. |
| Estudos de caso | `adr-guard`, `dapper-fluentmap`, `dotnet-observability-lab`, `reliable-webhooks`, `repo-control-center`, em PT/EN/ES | Nomes técnicos, links, idioma, navegação, imagens e acessibilidade cobertos pelos gates; conteúdo técnico fora do escopo de reescrita. |
| Offline | Três bibliotecas offline, fallbacks PT/EN/ES, instalação e estados do PWA | Acessos preservados fora da seção de artigos; avisos de disponibilidade mantidos. |
| Avisos e privacidade | `/notificacoes/`, `/privacidade-web-push/` | Linguagem real das notificações e consentimento preservados; nenhum envio real. |
| Rotas auxiliares | Redirecionamentos `/pt-br/`, fontes RSS e recursos compartilhados | Destinos, idioma e conteúdo dinâmico conferidos pelos testes existentes. |

Componentes e mensagens examinados: navegação e troca de idioma (`site.js`), busca (`editorial-search.js`), avisos e consentimento (`web-push*.mjs`), estados do PWA e instalação, biblioteca offline, WebMCP, metadados SEO, JSON-LD e os três importadores editoriais.

| Área | Antes | Depois e motivo |
| --- | --- | --- |
| Artigos | Cada página de artigos exibia entradas dos três idiomas; o inglês dizia “Read at source”. | A listagem, a busca e os estados sem JavaScript mostram apenas o idioma da rota; CTAs e estados vazios são locais. A fonte permanece identificada em cada cartão. |
| Home inglesa | O texto apresentava Café com código enquanto o link levava ao DEV Community. | O texto nomeia DEV Community, a fonte efetiva. O aviso Web Push informa que os novos artigos notificados são em português. |
| Metadados | Um título espanhol começava com `# `; um resumo português repetia o título. | Removidos os artefatos de apresentação, preservados URLs e datas. Resumos truncados evitam partir a última palavra. |
| Serviços | O texto descrevia colaboração sem explicitar todos os entregáveis. | As três versões citam recomendações priorizadas, alternativas avaliadas e decisões documentadas conforme escopo. As páginas iniciais também salientam riscos e contratos. |
| Conteúdo pessoal | A duração do casamento exigia atualização e havia repetição de “Também”. | Mantido o fato de ser casado e preservados família, gatos, café, leitura, filosofia e jogos retrô com transições mais naturais. |
| Cargo e trajetória | A página espanhola misturava o cargo português “Engenheiro de Software Pleno”; a inglesa usava “delivery indicators”. | Cargo espanhol alinhado ao currículo espanhol; a frase inglesa descreve acompanhamento de uso e métricas de entrega sem expressão artificial. |

## Acervo e fontes

| Fonte | Antes no catálogo | Após backfill | Idioma classificado | Limite externo observado |
| --- | ---: | ---: | --- | --- |
| LinkedIn | 12 | 12 | PT-BR | A página pública da newsletter não expôs URLs de todos os artigos ao coletor; sem registros adicionais verificáveis. A importação continua por URL pública e idioma declarado pelo editor. |
| DEV Community | 12 | 15 | EN | API pública paginada por `page` e `per_page`; 100 por requisição, com prazo operacional de cinco minutos por sincronização e sem teto de retenção. Três artigos acessíveis foram incorporados, inclusive dois antigos. |
| Hashnode | 6 | 6 | ES | O RSS público retornou seis registros. Registros novos sem idioma comprovado ficam `und` até curadoria; não se presume espanhol pelo idioma do feed. |

Antes, cada uma das três páginas de artigos renderizava os 30 registros disponíveis. Depois, as páginas PT, EN e ES renderizam respectivamente **12, 15 e 6** artigos, sem limite persistido. A homepage continua com no máximo quatro destaques por fonte. A busca atua sobre todo o HTML do idioma. O histórico acessível de LinkedIn e Hashnode pode ser maior que a janela pública verificada; não há registros inventados para cobrir essa lacuna.

Os importadores fazem merge por URL estável, preservam entradas ausentes da janela atual, atualizam registros existentes, ordenam por data decrescente e falham antes de gravar quando uma paginação da fonte não termina corretamente. O teste de catálogo cobre mais de 60 artigos, janelas disjuntas, sobrepostas e vazias, atualização, idempotência e idioma indefinido. A biblioteca não faz chamadas externas no navegador. A funcionalidade offline e seus outros acessos permanecem; o link offline foi removido somente da seção de artigos.

## Verificação

Verificações locais em 07/12/2026: 87 cenários de artigos e troca de idioma em Chromium, Firefox e WebKit, nas larguras de 320 a 1920 px; 27 testes de SEO, 31 editoriais, 15 dos sincronizadores e 11 do importador LinkedIn; 6 de serviços, 22 de WebMCP e 82 de PWA/Web Push; HTML das nove páginas alteradas validado; `git diff --check` sem erro. A suíte de responsividade completa registrou 247/248: uma imagem SVG de estudo de caso não alterado falhou em carregar uma vez. A URL retornou HTTP 200 e a imagem carregou com dimensões válidas em repetição isolada; o gate da CI deve decidir se a falha se reproduz. O teste de árvore acessível da homepage passou após fechar o convite modal de instalação antes da inspeção.

Capturas desktop/mobile representam emulação de viewport; instalação física do PWA, notificações e disponibilidade histórica de plataformas externas exigem homologação separada. Nenhum Web Push real foi enviado. Para a busca progressiva, a referência consultada foi [Modern Web Guidance — dialog](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/dialog), em 07/12/2026; não foi introduzida API Web nova ou experimental.
