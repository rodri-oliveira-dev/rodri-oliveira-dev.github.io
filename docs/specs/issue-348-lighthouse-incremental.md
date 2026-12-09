# #348 — Lighthouse incremental pós-merge

Etapa 04 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345), base da feature `436f99941b8bbae0e9dfd97f65e8ba9ba342e824`. Refinamento da [ADR 0038 Proposed](../adr/0038-propor-publicacao-editorial-incremental.md) e [SDD #346](issue-346-editorial-deployment-optimization.md), sem nova autorização operacional.

## Contrato

- `workflow_dispatch` aceita mode full (default) ou incremental, base_sha e head_sha. Cron permanece full com três medições por URL; PR mantém seleção por impacto e duas medições, incluindo fallback full quando indeterminado. Não aceitar input de URLs; sempre descobrir páginas no checkout.
- Incremental somente na main, head exato do evento e checkout e main remota atual. Baseline obtida independentemente da última release publicada pelo reconciliador e conferida com run histórico Lighthouse na main, SHA exato e job Lighthouse quality da tentativa correspondente; deve ser ancestral distinta. Base ausente, errada, evidência indisponível ou comparação incerta: full com três medições. Head/ref divergente: falha, sem scan de outra revisão. Reconciliador envia os dois SHAs e revalida HEAD antes do dispatch. Não modificar gating nem autorização da release.
- PR usa checkout real (merge do PR), confere ancestralidade dos dois SHAs do evento e usa a base de comparação do merge; alteração de checkout exige full em PR e bloqueia no pós-merge. O diff Git inclui adições, exclusões, renomes e ambos os lados.
- Mapear catálogos às homepages e bibliotecas da fonte e dos idiomas efetivamente alterados nos snapshots base/head; entradas desconhecidas ou consumidores ausentes forçam full. Feed PT-BR seleciona homepage/biblioteca; todo HTML realmente alterado entra na seleção. Dependências HTML/CSS/JS são percorridas antes/depois; recursos não mapeados, globais e tooling exigem full. Consumidores dinâmicos detectados no grafo forçam full para alteração de recurso compartilhado, mesmo havendo dependentes literais já mapeados. Somente paths internos explicitamente reconhecidos podem concluir none.
- Sitemap com apenas alteração de lastmod no formato gerado não amplia escopo; inventário/hreflang/estrutura alterados exigem full. O gate SEO independente continua obrigatório. Revisão SW só é ignorada quando o template base/head é idêntico, o worker coincide com HEAD e a validação pwa_revision.verify comprova hashes e política atuais; mudança funcional ou erro exige full.
- Check Lighthouse quality continua sempre presente, none tem sucesso explícito. Thresholds, collect, summarize, asserts bloqueantes e relatórios permanecem. Plano auditável por run/attempt, evento, SHA, URLs e razão (artifact um dia, como relatório existente). Não usar plano como substituto de resultado dos asserts. Runs de main têm grupos de concorrência por run_id; apenas PRs supersedidos cancelam. Sem garantia FIFO ou alteração de concorrência de produção.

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
