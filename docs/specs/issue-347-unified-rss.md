# #347 — Lote RSS consolidado

Registro histórico. A [ADR 0048](../adr/0048-concentrar-descoberta-editorial-em-artigos-autorais.md) propõe descontinuar o lote RSS externo.

## Contrato

Implementação da etapa 02 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345), baseada na [SDD #346](issue-346-editorial-deployment-optimization.md). A issue #347 prevalece sobre a hipótese anterior de bloqueio por falha parcial: uma fonte indisponível mantém seu catálogo intocado; a outra pode publicar com resultado degradado explícito. Ambas falham: erro. Nenhuma mudança: sem PR ou reconciliação. Não mudar LinkedIn, gates, release ou política de envio.

O workflow [Sync RSS articles](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/a998d4ed2e282ff5bd04346842edb6ed8a8490ea/.github/workflows/sync-rss-articles.yml) consulta os dois RSS em todo lote e mantém a API paginada DEV para histórico e metadados explícitos de idioma. Os parsers e catálogos permanecem distintos. Não inferir idioma pela plataforma; und continua em curadoria. Uma coleta sequencial e sem credenciais de escrita gera manifesto de dados (versão, SHA base, status e artigos por fonte), retido por um dia. Um segundo checkout, necessário para isolar a coleta da escrita e revalidar a main mais recente, aplica somente deltas de artigos; conflito na mesma URL falha fechado. Alterações concorrentes de outras URLs, fontes e PT-BR são preservadas. Nenhum artefato executável vem da coleta.

Renderizar homepages afetadas e biblioteca uma vez, SEO uma vez e SW uma vez, validando SW depois. Permitir alterações SEO determinísticas nas demais homepages, sem modificar newsletter/catalog/feed ou caminhos fora da allowlist. Um único PR para automation/sync-rss-articles e gates/reconciliação compartilhados. PR pendente idêntico é reutilizado; candidato pendente diferente bloqueia para não perder conteúdo ainda não mesclado. Push da branch editorial usa lease e verifica main; jamais force push da main. Branches editoriais legadas ainda são reconhecidas para recuperação de merges anteriores, mas seus workflows e agendamentos são removidos.

## Gatilhos durante a suspensão

O lote consolidado nasceu com cron diário às 10:45 UTC, despacho manual na `main` e push na `main` para mudanças em dependências relevantes. Durante a suspensão, o único gatilho é `workflow_dispatch`. Os jobs de coleta e de abertura do PR só executam na `main`, com checkout dessa branch. O processamento do lote, os importadores e os catálogos cumulativos permanecem disponíveis. A retomada dos gatilhos passa por PR no mesmo workflow, com revisão dos testes e do runbook. [ADR 0044](../adr/0044-adotar-fonte-markdown-para-artigos-autorais.md#suspensão-temporária-da-sincronização-automática-de-dev-community-e-hashnode)

## Validação

Fixtures RSS e mocks cobrem fontes saudáveis, falha parcial ou dupla, feed vazio ou malformado, item inválido, histórico cumulativo, classificação `und`, no-op, retry e colisão concorrente. Os testes do workflow cobrem o despacho exclusivamente manual na `main`, o processamento simulado do lote, a ausência de workflows antigos, o rebase e os gates.

```bash
python3 -m unittest discover -s .github/scripts -p 'test_sync*articles.py'
python3 -m unittest discover -s .github/scripts -p 'test_editorial_publication.py'
python3 .github/scripts/pwa_revision.py
git diff --check
actionlint
zizmor .github/workflows
```

Homologar os cenários do roadmap em fixtures equivalentes, incluindo ambos os idiomas, novo item em apenas uma fonte e PR pendente. Resultados efetivos e bloqueios do cutover original ficam na issue #347. Para reativar a automação, restaurar no workflow consolidado apenas os gatilhos revisados. Obter aprovação do mantenedor para a coleta real antes do merge que reativa os gatilhos. O filtro de `push` anterior incluía o próprio workflow e o merge que o restaurar pode iniciar a coleta.
