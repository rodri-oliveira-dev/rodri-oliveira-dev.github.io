# Homologação local da plataforma editorial multilíngue

Escopo: branch `feat/multilingual-editorial-platform`, comparada com `main`; roadmap [#410](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/410), etapas [#411](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/411)–[#415](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/415), [ADR 0044](../adr/0044-adotar-fonte-markdown-para-artigos-autorais.md) (`Proposed`). Esta evidência é local e não representa aceite da ADR, merge, release ou validação produtiva.

| Etapa | Evidência versionada | Critérios demonstrados |
| --- | --- | --- |
| 01, #411 | `ced10d7` | ADR, contrato Markdown, validador, fonte separada e rascunhos excluídos da montagem Pages. |
| 02, #412 | `169acce`, `aff36da` | Gerador estático trilíngue, leitura sem JavaScript, sanitização, navegação, fixtures e proteção de mídia de rascunho. |
| 03, #413 | `c7a97d2` | Canonical por idioma, hreflang recíproco, JSON-LD, sitemap, RSS e descoberta. O escopo de SEO foi antecipado conforme a solicitação da etapa. |
| 04, #414 | `d76d23d`, `505434f` | Cache offline explícito, catálogo WebMCP, classificação Site Only, gates e segurança local. |
| 05, #415 | `54b278b` e este relatório | Homologação integrada, guia de operação e modelos Markdown. Evidências e estado dos gates constam no PR. |

## Matriz de homologação

As fixtures são temporárias, fora de `content/articles/` versionado. `test_authorial_seo.py` exercita PT-BR/EN/ES-419 publicados, canonical individual, sitemap, RSS, `llms.txt`, WebMCP, HTML malicioso, capa, bloco de código, atualização e rascunho. Seus testes negativos cobrem duplicidade, drift de feed, canonical, hreflang, JSON-LD, autoria e link interno. `test_render_authorial_articles.py` cobre validação, índices vazios, ordem cronológica, retirada de artigo, assets, integridade e determinismo. `test-authorial-browser.cjs` verifica menu, busca, tags, tradução presente e ausente, compartilhamento, legibilidade sem JavaScript e seis larguras. `test-pwa.cjs` e `test-webmcp.mjs` exercitam cache e pesquisa somente de itens publicados. O estado inicial versionado não contém Markdown publicado nem artigos fictícios; os três feeds vazios continuam válidos.

Comandos de verificação reproduzíveis:

```sh
python3 .github/scripts/build-authorial-site.py --check
python3 -B .github/scripts/editorial-validation.py validate
python3 -m unittest discover -s .github/scripts -p 'test_editorial_content.py'
python3 -m unittest discover -s .github/scripts -p 'test_render_authorial_articles.py'
python3 -m unittest discover -s .github/scripts -p 'test_authorial_seo.py'
python3 -m unittest discover -s .github/scripts -p 'test_sync_seo.py'
node .github/scripts/test-authorial-browser.cjs
node .github/scripts/test-pwa.cjs
node --test .github/scripts/test-webmcp.mjs
node .github/scripts/test-site-i18n.cjs
node .github/scripts/test-services.cjs
bash .github/scripts/product-coverage.sh
git diff --check
```

O build de conteúdo atualiza os artefatos derivados de um artigo aprovado. O [guia de operação](../authorial-publishing.md) descreve criação, revisão, PR e reversão; o contrato editorial define a fonte Markdown, os campos obrigatórios e a validação.

## Resultados locais observados em 13 e 14/12/2026

| Gate | Resultado |
| --- | --- |
| Contrato, gerador e SEO autoral | 4, 14 e 10 testes aprovados; build `--check`, RSS e validação cruzada de HTML/sitemap/`llms.txt` aprovados. |
| Sitemap e domínio | 29 testes de sincronização SEO e 9 de domínio aprovados; `sync-seo.py` não alterou o sitemap nesta etapa, restrita a testes e documentação. |
| Produto, PWA e WebMCP | 156 testes de produto, incluindo 4 do cliente autoral, e 26 do Worker aprovados com LCOV; 50 testes PWA e 14 WebMCP aprovados; bundle do Worker em dry-run, sem deploy. |
| Navegador e acessibilidade | Fixture autoral aprovada em seis larguras, com três traduções, fallback, compartilhamento, código/tabela focáveis e leitura sem JavaScript; navegação instalada simulada aprovada em Chromium, Firefox e WebKit; 296 verificações responsivas em 34 páginas; Pa11y 44/44 URLs sem erros; contraste (47 verificações), adaptações de texto e árvore de acessibilidade (706 verificações) e `html-validate` aprovados. |
| Preservação e segurança | 25 testes de sincronização de publicações externas, 7 de política edge e 40 testes locais de guardrails DAST aprovados. |
| Release e Pages | 30 testes Site Only, 15 de reconstrução editorial, 9 de revisão PWA e 6 da montagem Pages aprovados (2 skips já previstos); montagem real confirmou ausência da fonte Markdown e dos modelos no Pages. |

As fixtures de reconstrução Git dos testes de release exigiram, no host Windows, `python3` temporário no `PATH`, Git Bash, `commit.gpgsign=false` e `core.autocrlf=false` **somente nos subprocessos de teste**. A execução inicial sem esses ajustes falhou por alias da Microsoft Store, assinatura GPG e conversão de linhas; a reexecução com os ajustes passou. A CI Linux continua sendo a evidência decisiva para os gates de PR. `editorial-validation.py accessibility` e `seo` são planejadores de workflow que exigem variáveis de execução do GitHub Actions; `validate` foi executado localmente. O validador externo de links, Lighthouse CI e os cabeçalhos reais da borda serão verificados pelos gates e pelo procedimento pós-release, sem alegação de aprovação local.

A descoberta agregada `python -m unittest discover -s .github/scripts -p 'test_*.py'` executou **591 testes**, com **2 erros e 2 skips** no Windows. Os erros ocorreram apenas nas fixtures que chamam `os.symlink` em `test_resume_pdf_cache.py` e `test_web_push_build.py`: o host não concede o privilégio de criar links simbólicos (`WinError 1314`). Os testes pertinentes ao editorial, SEO, release, PWA e segurança listados acima passaram em execuções próprias. Não foi alterado código, threshold ou gate para ocultar a limitação; o `Site validation` no runner Linux precisa confirmar a suíte integral.

O primeiro ciclo de CI do [PR 416](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/416) confirmou Site validation, SEO, ADR Guard, segurança de Actions, acessibilidade, PWA em Chromium/Firefox/WebKit e Sonar Quality Gate. A revisão do CodeRabbit apontou casos de borda válidos de Markdown e cache offline; as correções foram incorporadas à branch. O Lighthouse falhou somente nas três listagens autorais vazias: o `noindex` exigido pelo contrato reduz a nota `is-crawlable` para 63%, enquanto todas as 35 páginas indexáveis avaliadas alcançaram ao menos 95% em SEO. O inventário do Lighthouse passou a excluir apenas índices autorais vazios com `noindex`, sem alterar thresholds; cada índice entra automaticamente quando recebe publicação. O validador SEO mantém a exigência de `noindex` no estado vazio, e Pa11y continua a avaliar essas páginas. O novo head precisa confirmar os checks. Nenhum deploy foi executado.

O ciclo de CI no head `15fdbd5` passou, inclusive o Lighthouse com 35 URLs, 70 execuções e nota mínima de SEO de 100%. A segunda revisão do CodeRabbit apontou uma disputa entre salvamento e invalidação offline, além de dois casos menores de validação; as correções foram reproduzidas em testes e aguardam CI no head subsequente.

## Pendências antes da publicação produtiva

- A [regra existente de CSP institucional no Cloudflare](authorial-infrastructure.md#segurança-e-pendência-operacional-cloudflare) deve abranger as três novas famílias de rotas, após revisão e aprovação operacional. A configuração efetiva, cabeçalhos HTTPS, cache e navegação offline precisam de verificação pós-release; a fixture local não comprova isso.
- O PR precisa de aprovação humana e checks obrigatórios concluídos. A ADR 0044 permanece `Proposed` até decisão humana explícita. Nenhuma issue que dependa de integração ou validação em produção deve ser encerrada apenas com estes testes.
- A primeira publicação real, prevista para 14/12/2026, depende de conteúdo aprovado, merge e release autorizada; esta branch não contém artigo demonstrativo.
