# #574 — Lighthouse por impacto comprovado

[Roadmap #572](issue-572-ci-cd-performance.md) · [Baseline #573](issue-573-ci-cd-baseline.md) · [Contrato Lighthouse #348](issue-348-lighthouse-incremental.md)

## Hipótese testada

O fallback completo tratava a manutenção dos diagnósticos DAST e a atualização do workflow isolado como impacto desconhecido. A revisão do checkout comprovou que os caminhos nominais selecionados estão fora da allowlist do Pages e da preparação do Lighthouse. Os scripts DAST são usados pelos respectivos diagnósticos e testes do Site validation. O script de medição da #573 apenas consulta dados históricos. A classificação adicional fica no seletor Lighthouse e se aplica a PRs. A lista é nominal, e o workflow DAST conserva seus próprios gatilhos e controles.

O fallback integral continua para novos caminhos não mapeados, comparação inválida, tipo de arquivo ambíguo, ferramentas de publicação e recursos globais. Uma mudança mista mantém a seleção das páginas afetadas. Renomes consideram os dois caminhos. Cron, despacho integral e prova histórica do incremental editorial preservam os contratos. Configuração, budgets, relatórios e execução das medições continuam sob os mesmos workflows.

## Pares de replay

Controle e candidato receberam o mesmo diff do primeiro pai ao commit integrado, o mesmo checkout em cada par e a mesma versão de Node. Para os quatro casos internos, a contagem mudou de 53 URLs × 2 medições para o plano vazio explícito. Para os controles #565 (fixture de backend fora da lista) e #567 (entradas globais), ambos escolheram exatamente as mesmas 53 URLs e 106 medições. Testes adicionaram comparação mista, arquivo desconhecido, mudança de tipo, renome para asset, tooling global e despacho incremental.

| PR e run histórico | Wall observado (s) | Runner total observado (s) | Coleta / instalação / fixture / upload (s) | Lotes de coleta controle → candidato |
| --- | ---: | ---: | ---: | ---: |
| [#568](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52421831856) | 490 | 1.417 | 1.275 / 46 / 3 / 14 | 5 → 0 |
| [#569](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52498653823) | 469 | 1.321 | 1.204 / 38 / 4 / 12 | 5 → 0 |
| [#570](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52512043872) | 472 | 1.352 | 1.216 / 39 / 3 / 12 | 5 → 0 |
| [#571](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52546338178) | 484 | 1.341 | 1.215 / 42 / 2 / 11 | 5 → 0 |

Os quatro runs hospedados tiveram sucesso. Wall P50/P95 de 478/490 s e runner P50/P95 de 1.346,5/1.417 s são descritivos. A medição local do seletor nos quatro pares internos teve mediana de 21,58 s no controle e 1,08 s no candidato. Os cinco jobs de coleta por PR acumularam **89,2 min observados**. O replay confirma a retirada desses jobs nos quatro diffs sem impacto. **89,2 min é a oportunidade localmente comprovada de trabalho evitado para essa amostra, usando tempos históricos**, com execução hospedada do candidato e seu custo de plano/consolidação ainda pendentes. Os quatro PRs são do dia 29/12, fora da janela da #573. Não somar esses minutos à redução semanal medida. O check estável continua a publicar resultado explícito.

No cron, a baseline #573 registrou wall P50/P95 de 643/672 s e runner P50/P95 de 1.882/1.921 s na amostra, distribuídos em sete lotes de três medições por página. A espera P95 de job de 319 s inclui ondas do paralelismo atual. A execução manual do histórico teve 648 s de wall e 1.912 s de runner. Os PRs sucessivos mantêm cancelamento só no contexto existente. Reutilizar evidência entre commits com revisões diferentes ou cancelar runs independentes da main violaria o contrato.

## Alternativas avaliadas

- Cache de instalação. A instalação somou 718 s dos 22.412 s de runner observado do Lighthouse na #573, aproximadamente 3,2%. Mesmo a eliminação hipotética de toda instalação fica abaixo do limiar de 5% pré-definido para consumo. A coleta dos quatro PRs examinados representou cerca de 90% dos segundos dos jobs. Sem um ganho comparável e sem lockfile próprio, não se introduz cache.
- Aumentar lote e redistribuir ondas. Com 53 páginas, aumentar de 24 para 36 medições por lote reduziria cinco para três lotes em PR e sete para cinco no cron. O modelo preserva o trabalho de auditoria e elimina apenas o setup excedente. Os segundos históricos de instalação, checkout, fixture e upload por lote não demonstram redução de 5% no cron, e os lotes mais longos mudam a espera por onda. Mantém-se o particionamento.
- Ajustar o próprio Lighthouse. Os budgets e a coleta com a versão do runner entram na comparação. A orientação de variabilidade do Chrome desaconselha atribuir mudanças de desempenho a condições diferentes. Não se alteraram throttling, auditorias, número de medições ou settings. [Performance scoring](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring) · [Modern Web Guidance, revisão publicada em 12/12/2026](https://developer.chrome.com/docs/modern-web-guidance/guides)

## Verificações

- `node --test .github/scripts/test-select-lighthouse-pages.mjs` (29) e `node --test .github/scripts/test-select-accessibility-impact.cjs` (9) passaram. O teste de integridade de lote cobre relatórios ausentes, incorretos e de outra tentativa.
- `python -B -m unittest discover -s .github/scripts -p test_lighthouse_baseline.py` (6) e a suíte `test_editorial_publication.py` (21) passaram.
- `lhci collect` e `lhci assert` com `@lhci/cli@0.15.1`, Lighthouse efetivo 12.6.1 e Chrome 159.0.8154.59 passaram nas homes PT-BR, EN e ES-419 da base `27f3a5e`, em fixture local. Seis relatórios em 110,1 s, acessibilidade e SEO 1,00, boas práticas 0,96 e performance 0,85–0,89. A tentativa inicial atingiu uma porta já ocupada e foi descartada após erro de navegação. A repetição usou porta exclusiva de loopback e verificou os bytes da home antes da coleta. Esse recorte confirma os budgets do controle, sem substituir uma auditoria completa hospedada.
- Actionlint 1.7.12 e `git diff --check` passaram. O diff de sitemap está vazio por se tratar de lógica de diagnóstico de CI.
