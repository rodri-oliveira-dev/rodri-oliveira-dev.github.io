# #348 — Lighthouse incremental pós-merge

Etapa 04 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345), base da feature `436f99941b8bbae0e9dfd97f65e8ba9ba342e824`. Refinamento da [ADR 0038 Proposed](../adr/0038-propor-publicacao-editorial-incremental.md) e [SDD #346](issue-346-editorial-deployment-optimization.md), sem nova autorização operacional.

## Contrato

- `workflow_dispatch` aceita mode full (default) ou incremental, base_sha e head_sha. Cron permanece full com três medições por URL; PR mantém seleção por impacto e duas medições, incluindo fallback full quando indeterminado. Não aceitar input de URLs; sempre descobrir páginas no checkout.
- Incremental somente na main, head exato do evento e checkout e main remota atual. Baseline obtida independentemente da última release publicada pelo reconciliador e conferida com run histórico Lighthouse na main, SHA exato e job Lighthouse quality da tentativa correspondente; deve ser ancestral distinta. Base ausente, errada, evidência indisponível ou comparação incerta: full com três medições. Head/ref divergente: falha, sem scan de outra revisão. Reconciliador envia os dois SHAs e revalida HEAD antes do dispatch. Não modificar gating nem autorização da release.
- PR usa checkout real (merge do PR), confere ancestralidade dos dois SHAs do evento e usa a base de comparação do merge; alteração de checkout exige full em PR e bloqueia no pós-merge. O diff Git inclui adições, exclusões, renomes e ambos os lados.
- Percorrer consumidores de recursos estáticos nos snapshots base/head, inclusive referências de HTML, CSS, JS e SVG. Restringir carregadores dinâmicos aos destinos demonstráveis e exigir full quando um destino indeterminado puder alcançar o recurso alterado. Documentação, testes e scripts internos explicitamente reconhecidos podem concluir `none`. Tooling Lighthouse, shell global, mudanças de tipo de arquivo e recursos sem consumidor comprovado exigem full.
- Catálogos importados mantêm os consumidores por fonte e idioma. Artigos autorais incluem as páginas e índices alterados, capas e outros recursos referenciados. O catálogo autoral vincula registros às respectivas URLs. O módulo de dados WebMCP só recebe tratamento editorial quando equivale ao catálogo nos dois snapshots. Feeds conhecidos, o bloco autoral de `llms.txt` e o atributo de dados gerado das bibliotecas offline são tratados pelo seu contrato. Os gates de geração determinística, SEO, PWA e WebMCP continuam independentes.
- Mudanças de `lastmod` não ampliam o escopo. Alterações de inventário e `hreflang` esperadas em entradas autorais exigem a página correspondente alterada e a presença coerente no inventário. Outras alterações estruturais exigem full. Revisão SW só é ignorada quando o template base/head é idêntico, o worker coincide com HEAD e `pwa_revision.verify` comprova hashes e política atuais.
- O plano divide as URLs ordenadas em lotes de até 24 medições, mantendo todas as medições de uma URL no mesmo runner. A matriz permite quatro lotes simultâneos e deixa os demais concluírem após uma falha. A consolidação exige lote, SHA, run, tentativa, URL, número de medições e asserts válidos. Lote ausente, relatório inválido, URL repetida no plano, medição faltante ou extra e assert bloqueante impedem o check e o marcador. Uma nova tentativa que precise de evidência deve executar todos os jobs para produzir os artefatos da mesma tentativa.
- Check Lighthouse quality continua sempre presente, none tem sucesso explícito. Thresholds, collect, summarize, asserts bloqueantes e relatórios permanecem. Plano auditável por run/attempt, evento, SHA, URLs e razão (artifact um dia, como relatório existente). Não usar plano como substituto de resultado dos asserts. Runs de main têm grupos de concorrência por run_id; apenas PRs supersedidos cancelam. Sem garantia FIFO ou alteração de concorrência de produção.

### Cenários de regressão

| Diff | Comportamento observado antes | Aceite |
| --- | --- | --- |
| #461, documentação e scripts de divulgação | 45 páginas, 90 medições | `none`, zero medições |
| #462, estudo de arquitetura e SVGs nas três versões | 45 páginas, 90 medições | `incremental`, três páginas e seis medições |
| Publicação autoral trilíngue com artefatos gerados | Fallback full | Páginas, índices e destaques efetivamente afetados |
| Shell global, Worker funcional ou dependência incerta | Full | Inventário completo |
| Cron | Três medições por URL em um job | Três medições por URL, sem duplicação entre lotes |

O replay dos diffs dos dois PRs selecionou zero e três páginas, respectivamente. O replay da publicação autoral selecionou oito páginas e 16 medições planejadas, cobrindo três artigos, três índices e dois destaques nas homepages. A matriz diária para o inventário de 45 URLs planeja seis lotes e 135 medições. A coleta integral histórica levou 16 min 42 s no #461 e 16 min 17 s no #462. [Publicação autoral #456](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/456) · [Run do #461](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50072043759) · [Run do #462](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50073576970)

## Validação

```bash
node --test .github/scripts/test-select-lighthouse-pages.mjs
node --check .github/scripts/select-lighthouse-pages.cjs
node --check .github/scripts/lighthouse-impact.cjs
python3 -m unittest discover -s .github/scripts -p 'test_lighthouse_baseline.py'
python3 -m unittest discover -s .github/scripts -p 'test_editorial_publication.py'
git diff --check
actionlint
zizmor .github/workflows
```

Fixtures cobrem idioma, cross-language, sitemap, worker, recurso compartilhado, tooling e desconhecido, Git real e SHA inválido, baseline e dispatch. No runner não produtivo conferir plano e asserts em PR, full e incremental pós-merge simulado; benchmark comparável e evidência de CI ficam na #355/#356 quando não houver runner acessível. Nenhum deploy nesta etapa. Rollback por revert revisado ou despacho full default, sem enfraquecer gates.

Refinamento integrado #355: o sucesso histórico precisa conter o marcador `Record trusted main audit coverage` do job/tentativa/SHA exatos, produzido somente na main protegida após full (3 medições) ou comparação incremental/none cuja baseline já foi comprovada. Runs antigos sem marcador não são prova de cobertura; fallback full restabelece a cadeia. Nenhum threshold foi alterado.
