# WebMCP do portfólio (pt-BR)

[English](webmcp.en.md) | **Português (Brasil)** | [Español (América Latina)](webmcp.es-419.md)

## Objetivo e escopo

O site oferece oito ferramentas gerais somente de leitura, cinco adicionais nas páginas de serviços e cinco nas páginas do livro Engenharia .NET. O registro ocorre na aba compatível por `document.modelContext.registerTool`. [API imperativa WebMCP](https://developer.chrome.com/docs/ai/webmcp/imperative-api)

- As descrições seguem o idioma da página em `pt-BR`, `en` ou `es-419`. As ferramentas gerais e de serviços aceitam outro idioma pelo parâmetro `language`.
- A integração cobre homepages, estudos de caso, currículos, serviços, livro e artigos autorais nos três idiomas.
- Os dados públicos são distribuídos com o site, incluindo o catálogo do livro e o índice autoral.
- Compatibilidade: sem WebMCP ou sem contexto seguro, o site funciona normalmente e não registra ferramentas.
- Currículo: HTML e PDF próprios em `pt-BR`, `en` e `es-419`; `getResume` devolve a versão correspondente ao parâmetro `language`.

O WebMCP é **experimental**. A integração complementa SEO, JSON-LD, sitemap e navegação HTML. As páginas que registram ferramentas fornecem a meta pública do Chrome Origin Trial para `https://rodrioliveira.com:443`. A disponibilidade depende do navegador, da versão e do estado do trial. [Roteiro do Origin Trial no Chrome sem flags](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/specs/webmcp-origin-trial.md#homologação-manual-no-chrome-devtools)

## Arquitetura

| Arquivo | Responsabilidade |
| --- | --- |
| [`assets/js/webmcp.js`](../assets/js/webmcp.js) | Detecta suporte/idioma, cancela registros em `pagehide` e restaura ferramentas após retorno pelo bfcache |
| [`assets/js/webmcp-tools.mjs`](../assets/js/webmcp-tools.mjs) | Definições, schemas de entrada e saída, validação e consultas somente de leitura |
| [`assets/js/webmcp-data.mjs`](../assets/js/webmcp-data.mjs) | Catálogo público de projetos, perfil e competências em português, inglês e espanhol |
| [`assets/js/webmcp-i18n.mjs`](../assets/js/webmcp-i18n.mjs) | Descrições, parâmetros, erros e seleção de idioma |
| [`assets/js/webmcp-services.mjs`](../assets/js/webmcp-services.mjs) | Consultas de serviço e geração local do rascunho |
| [`assets/js/webmcp-services-data.mjs`](../assets/js/webmcp-services-data.mjs) | Catálogo de serviços e abordagem nas três línguas, fiel ao HTML |
| [`docs/contracts/webmcp-services.v1.json`](contracts/webmcp-services.v1.json) | Contrato versionado JSON Schema v1.0.0 |
| [`docs/contracts/webmcp-contact-draft.v1.json`](contracts/webmcp-contact-draft.v1.json) | Esquemas de entrada e saída do rascunho de contato v1.0.0 |
| [`docs/webmcp-services-contract.md`](webmcp-services-contract.md) | Referência de semântica, versões, segurança e manutenção dos serviços |
| [`.github/scripts/test-webmcp-services.mjs`](../.github/scripts/test-webmcp-services.mjs) | Testes de paridade de contrato, HTML, locale e ciclo de vida em navegador simulado |
| [`.github/scripts/test-webmcp.mjs`](../.github/scripts/test-webmcp.mjs) | Testes de contrato, compatibilidade, segurança e consistência com o HTML |
| [`.github/workflows/site-validation.yml`](../.github/workflows/site-validation.yml) | Executa os testes WebMCP em PRs e pushes na `main` |
| [`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) | Confirma a inclusão dos módulos no artefato estático do Pages |

As páginas carregam `/assets/js/webmcp.js`. Nas rotas de serviços e do livro, o registrador carrega o módulo específico sob demanda, totalizando treze ferramentas por rota. As demais páginas cobertas oferecem as oito ferramentas gerais. Os módulos usam ES Modules nativos compatíveis com a CSP do site.

## Ferramentas publicadas

| Ferramenta | Entrada | Resposta |
| --- | --- | --- |
| `getProfile` | `language?` | Nome, cargo, resumo, cinco destaques da trajetória profissional (`careerHighlights`), tempo mínimo de experiência e URL do portfólio |
| `getSkills` | `language?` | Lista pública de competências técnicas |
| `searchProjects` | `query?`, `technology?`, `limit?`, `language?` | Total de resultados e projetos com descrições, tecnologias e URLs |
| `searchArticles` | `query?`, `tag?`, `limit?`, `language?` | Artigos autorais publicados no idioma solicitado, com busca por termos, tags localizadas, IDs estáveis e URLs canônicas |
| `getArticleDetails` | `articleId`, `language?` | Edição publicada com título, descrição, data, tags, idioma, URL canônica e resumo editorial |
| `getProjectDetails` | `projectId`, `language?` | Resumo do projeto, contexto, desafios, decisões arquiteturais e resultados documentados |
| `getResume` | `language?` | Links HTML/PDF, idiomas disponíveis, experiência, formação e competências do currículo público |
| `getContactInfo` | `language?` | E-mail, LinkedIn, GitHub e site públicos |

### Ferramentas adicionais disponíveis apenas nas páginas de serviços

| Ferramenta | Entrada | Resposta |
| --- | --- | --- |
| `getServices` | `language?` | Os quatro serviços, IDs estáveis e orientação sobre escopo |
| `getServiceDetails` | `serviceId`, `language?` | Detalhes de um serviço e possíveis entregáveis condicionados ao escopo |
| `getEngagementProcess` | `language?` | Introdução e três etapas da abordagem |
| `getConsultingContact` | `language?` | Contato por e-mail, LinkedIn e orientação para uma conversa inicial |
| `generateContactDraft` | `serviceId`, `summary`, `language?`, `name?`, `email?` | Destinatário público, assunto, corpo em texto simples e instrução para envio manual |

Essas ferramentas operam sem alterar estado externo. Os IDs são `architecture-review`, `dotnet-modernization`, `apis-distributed-systems` e `technical-decision-support`. IDs desconhecidos retornam `SERVICE_NOT_FOUND` e `availableIds`. Os schemas e exemplos estão no [contrato de serviços v1](webmcp-services-contract.md).

Todos os nomes das ferramentas e das propriedades JSON são estáveis em inglês; os textos apresentados ao agente são localizados.

A ferramenta monta o rascunho no navegador com o resumo e os dados opcionais que a pessoa fornece. Os dados ficam na chamada e no resultado. A página não registra, armazena nem envia esses dados, não abre aplicativos e não altera estado externo. Revise o rascunho antes de enviá-lo manualmente.

### Ferramentas do livro

As páginas `/livros/engenharia-dotnet/`, `/en/books/engenharia-dotnet/` e `/es/libros/engenharia-dotnet/` oferecem as ferramentas abaixo. A descrição, os rótulos e os erros usam o idioma da página. A obra, os títulos dos capítulos e os percursos oficiais estão em português brasileiro.

Expanda **Integração WebMCP**, abaixo dos cards de download, para ver as cinco capacidades e o link para este guia.

| Ferramenta | Entrada | Resposta |
| --- | --- | --- |
| `getBookDetails` | Vazia | Identidade, autoria, idioma da obra, licenças e URLs canônicas |
| `searchBookChapters` | `query?`, `limit?` | Capítulos publicados com ID, título, tema e URL. Limite padrão 10, máximo 20. `total` conta todas as correspondências |
| `getBookStudyPaths` | Vazia | Guia oficial e percursos com IDs de capítulos na ordem publicada |
| `getLatestBookRelease` | Vazia | ID, data e URL da edição vigente. `edition` é `null` quando indisponível |
| `getBookDownloadLinks` | Vazia | Links verificados de PDF e EPUB, tamanho e SHA-256 da edição vigente. A lista fica vazia se indisponível |

A projeção usa o snapshot validado que gera as páginas do livro. O leitor pode abrir os links devolvidos.

### Contrato de idioma e erros

- Nas ferramentas gerais e de serviços, `language` é opcional e assume o `lang` da página. Passe `pt-BR`, `en` ou `es-419` para selecionar o idioma da chamada. Qualquer outro idioma retorna `UNSUPPORTED_LANGUAGE`.
- As cinco ferramentas do livro sempre usam o idioma da página. Um campo adicional `language` na chamada de uma ferramenta do livro retorna `INVALID_INPUT`.
- Parâmetros não permitidos, tipos incorretos e limites violados retornam `INVALID_INPUT`.
- `getProjectDetails` retorna `PROJECT_NOT_FOUND` com `availableIds` quando o projeto não existe.
- `searchProjects` é case-insensitive e ignora acentos; reconhece termos nos três idiomas, mesmo que a saída esteja em outro idioma.
- `limit` varia de 1 a 7 (padrão 7); `query` tem no máximo 120 caracteres e `technology` 80.
- Os retornos são objetos JSON serializáveis. Ao chamar `executeTool()`, alguns navegadores retornam sua representação serializada como string.

Exemplo de entrada:

```json
{
  "tool": "searchProjects",
  "arguments": {
    "technology": ".NET",
    "language": "en",
    "limit": 3
  }
}
```

### Contratos e prontidão

- As ferramentas gerais anunciam títulos localizados, `inputSchema` e `outputSchema` com sucesso e erros. Uma falha interna retorna `INTERNAL_ERROR` com mensagem localizada.
- `searchArticles` combina termos em título, descrição, tags e texto indexado, sem diferenciar maiúsculas ou acentos. Uma busca textual carrega o índice do idioma consultado. Correspondências por metadados aparecem primeiro e seguem disponíveis quando o índice está ausente. Após uma falha, outra consulta pode tentar carregar o índice quando o navegador estiver online e tiverem decorrido pelo menos cinco segundos. O filtro `tag` aceita ID estável ou rótulo localizado. `query` tem até 120 caracteres, `tag` até 80 e `limit` vai de 1 a 20, com padrão 20. `total` conta as correspondências antes do limite. As tags devolvidas mantêm os IDs estáveis.
- `getArticleDetails` recebe o `articleId` retornado pela busca. A edição determina o idioma quando `language` é omitido. Um ID desconhecido, de rascunho ou incompatível com o idioma explícito retorna `ARTICLE_NOT_FOUND`. `publishedAt` usa `YYYY-MM-DD`. `summary` reutiliza a descrição editorial do índice.
- `getProjectDetails` acrescenta `context`, `challenges`, `architecturalDecisions` e `results` ao objeto `project`. No currículo, `period.start` e `period.end` preservam a precisão publicada em ano ou mês. `period.end: null` indica uma função ou vínculo em andamento.

Quando disponível, `document.modelContext.waitForToolsUntil()` sinaliza a conclusão do registro assíncrono. A restauração via bfcache usa um novo sinal de registro. O cancelamento de execução usa o `AbortSignal` do navegador. [Atualizações da API](https://developer.chrome.com/docs/ai/webmcp/updates)

Em páginas controladas pelo worker atual, os módulos WebMCP usam os hashes da revisão ativa. O registro prossegue enquanto os extratos carregam. Currículo e projetos retornam os campos originais durante a espera ou se o módulo falhar. As próximas consultas incluem os extratos assim que estiverem disponíveis. Se o catálogo ainda estiver na revisão anterior, a busca continua disponível e a consulta por ID aguarda os metadados de publicação.

## Validação automática

Na raiz do projeto:

```bash
node --test .github/scripts/test-webmcp.mjs
node --test .github/scripts/test-webmcp-services.mjs
node .github/scripts/test-site-i18n.cjs
```

O primeiro teste verifica as oito ferramentas gerais; o segundo cobre as cinco ferramentas de serviços, os contratos JSON Schema v1.0.0, os idiomas, os erros, o registro condicionado à rota, o ciclo de vida/bfcache e a consistência com os cartões e textos de serviços do HTML. Nenhum exige rede ou pacotes adicionais. O gate `Site validation` executa as suítes com Node.js 24.

O build do Pages garante a presença dos módulos WebMCP gerais e de serviços no artefato `_site`. **Testes com mocks não comprovam suporte em navegadores reais.** O smoke test manual abaixo complementa o CI.

## Verificação manual adicional das páginas de serviços

No Chrome compatível, com a flag experimental ativada, abra cada rota no servidor local: `http://localhost:8000/servicos/`, `http://localhost:8000/en/services/` e `http://localhost:8000/es/servicios/`.

No DevTools, após a página carregar, execute:

```javascript
const context = document.modelContext;
const registered = await context.getTools();
console.log(registered.map((tool) => tool.name).sort());
const details = registered.find((tool) => tool.name === "getServiceDetails");
const result = await context.executeTool(details, {
  serviceId: "architecture-review",
  language: "en"
});
console.log(result);
const draft = registered.find((tool) => tool.name === "generateContactDraft");
const preview = await context.executeTool(draft, {
  serviceId: "architecture-review",
  summary: "Revisar os limites entre dois serviços."
});
console.log(typeof preview === "string" ? JSON.parse(preview) : preview);
```

São esperadas **treze ferramentas** em cada página de serviços (oito gerais e cinco de serviços), com uma resposta sobre a revisão arquitetural em inglês. Em `/`, `/en/` e `/es/`, o conjunto esperado permanece com **oito ferramentas**. Teste também `getServices`, `getEngagementProcess`, `getConsultingContact`, `generateContactDraft` e o erro `SERVICE_NOT_FOUND` para um ID desconhecido. A navegação para fora da página deve cancelar os registros; o retorno via bfcache deve restaurá-los sem duplicação.

Este roteiro é **manual e dependente de um navegador com WebMCP nativo habilitado**. Ele não é executado nem comprovado pelo CI com mocks. A API, a flag e o inspector podem variar de acordo com a versão do Chrome; consulte a documentação oficial antes de testar.

## Smoke test local opcional com flag experimental

1. Abra uma versão do Chrome que disponibilize a API experimental, acesse `chrome://flags/#enable-webmcp-testing`, habilite a flag e reinicie. A disponibilidade da flag e os requisitos de versão podem mudar; consulte [Chrome Developers: WebMCP](https://developer.chrome.com/docs/ai/webmcp).
2. Faça checkout da branch do PR. Na raiz, execute `python3 -m http.server 8000` e abra `http://localhost:8000/` (origem local considerada contexto seguro). Para testar a versão em inglês, abra `http://localhost:8000/en/`. Não abra o HTML diretamente via `file://`.
3. No DevTools Console, verifique `"modelContext" in document`. Se for `false`, o navegador não habilitou WebMCP; isso não caracteriza falha do site.
4. Em uma página PT/EN/ES, execute:

```javascript
const ctx = document.modelContext;
const available = await ctx.getTools();
available.map((tool) => ({
  name: tool.name,
  outputSchema: tool.outputSchema ?? null,
  sameDocument: (tool.source ?? tool.window) === window,
}));
```

O Chrome 160 retorna instâncias nativas de `Tool`. Leia os atributos explicitamente, use `source` com fallback para `window` nas versões anteriores e passe a instância original a `executeTool()`. Schemas e anotações ausentes podem vir como `null`. Para reproduzir a homologação automatizada nativa, use Playwright com `SITE_ORIGIN` apontando para o preview local, `WEBMCP_CHROME` para o executável do Chrome e execute `node .github/scripts/test-webmcp-native.cjs`. Registre a versão, as capacidades e se o retorno ocorreu via bfcache.

Os registros esperados incluem `getProfile`, `getSkills`, `searchProjects`, `getProjectDetails`, `getResume`, `getContactInfo`, `searchArticles`, `getArticleDetails`.

5. Experimente busca e troca de idioma:

```javascript
const search = available.find((tool) => tool.name === "searchProjects");
const output = await ctx.executeTool(search, {
  technology: ".NET",
  language: "en",
  limit: 3
});
console.log(output);
```

6. Repita em `/en/` com `language: "pt-BR"` e em `/es/` com `language: "es-419"`. Valide também erros `UNSUPPORTED_LANGUAGE`, `INVALID_INPUT` e `PROJECT_NOT_FOUND`.
7. Confirme que as oito ferramentas aparecem nas três versões. Navegue para fora da página e verifique que `pagehide` cancela os registros. Ao voltar pelo histórico, caso a página seja restaurada do bfcache (`pageshow.persisted`), as oito ferramentas devem ser registradas novamente com um novo `AbortSignal`.

Se o navegador expuser o registro, mas reservar `getTools()` e `executeTool()` ao inspetor, use a ferramenta equivalente da versão instalada. A flag habilita apenas este teste local. [WebMCP no Chrome](https://developer.chrome.com/docs/ai/webmcp)

Em `/artigos/`, procure pela tag `Eventos de domínio` e passe um ID retornado a `getArticleDetails`. Confira data, URL e resumo no artigo. Inspecione `title` e `outputSchema` via `getTools()`. Registre a versão do Chrome e se `typeof ctx.waitForToolsUntil === "function"`.

## Manutenção

Ao modificar um cartão de projeto em `index.html`, `en/index.html` ou `es/index.html`, atualize `assets/js/webmcp-data.mjs` no mesmo PR. Os testes impedem a divergência de título, descrição, tecnologias ou URLs. Mudanças em competências/identidade também devem preservar consistência com o JSON-LD público. Qualquer mudança nas páginas de serviços deve atualizar também `assets/js/webmcp-services-data.mjs`, manter o contrato versionado e executar `node --test .github/scripts/test-webmcp-services.mjs`. Para alterações no conteúdo do site, mantenha o `lastmod` do sitemap sincronizado. Para novas ferramentas, preserve descrições PT-BR/EN/ES-419, schemas estritos e testes de saída/erro.

Execute `python3 .github/scripts/generate-webmcp-public-content.py` para regenerar os dados dos currículos e os trechos de estudos de caso marcados com `data-webmcp-excerpt`. Para alterações no Markdown publicado, use `python3 .github/scripts/build-authorial-site.py`. Valide o sitemap e regenere a revisão do PWA após alterar os módulos públicos. [SDD](specs/webmcp-modernization.md)

Referências: [WebMCP no Chrome](https://developer.chrome.com/docs/ai/webmcp), [API imperativa](https://developer.chrome.com/docs/ai/webmcp/imperative-api), [especificação comunitária](https://webmachinelearning.github.io/webmcp/).
