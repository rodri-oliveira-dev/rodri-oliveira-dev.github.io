# #350 — Elegibilidade Editorial Only

Etapa 06 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345). Base da feature `650654ff48f63e7e5050865bc7aacebfd865fb8e`. Refinamento da [ADR 0038 Proposed](../adr/0038-propor-publicacao-editorial-incremental.md) e [SDD #346](issue-346-editorial-deployment-optimization.md); usa provas e validações de conteúdo da #349. Esta classificação não autoriza release nem cria workflow de deploy, reservado às #353/#354.

## Entrada e baselines

`editorial-release.py` consome EXPECTED_SHA completo, GITHUB_SHA e ref main protegida, checkout limpo e HEAD remoto idêntico. Verifica Pages source workflow. Reutiliza resolve_publication (deployment e status de sucesso main/github-pages/deploy, tag e release não draft/prerelease); exige que a publicação seja a tentativa mais recente, sem nova tentativa pendente/falha/supersessão. Exige release semântica estável mais alta correspondente à publicação, com paginação limitada e completa; tag remota resolve ao mesmo SHA. Preserva latest_full_release e sua evidência integral de jobs/backend. Full ancestral da publicação, publicação ancestral do candidato; intervalo editorial na first-parent. Rechecar main e identidade de ambas as baselines ao final; consumidor deve repetir após aprovação e antes de mutações (#353). Falha de API, inconsistência, ausência ou concorrência bloqueia. Sem limite temporal arbitrário para release publicada; staleness é definida por supersessão e divergência de identidade/ancestralidade.

## Matriz de classificação

A conclusão lógica de uma baseline Full após recuperação isolada de Web Push é definida na [#378](issue-378-web-push-recovery.md). A prova da recuperação integra a validação da baseline. A classificação de caminhos e o replay editorial seguem a política abaixo.

| Resultado | Critério |
|---|---|
| editorial | Site Only elegível segundo Full + delta acumulado exclusivo dos catálogos e artefatos gerados; cada merge e reconstrução comprovados |
| site | Site Only elegível, mas mudança não exclusivamente editorial; currículo, CSS/JS ou homepage fora dos blocos são exemplos |
| full | Paths protegidos acumulados desde Full; worker funcional, backend, infra, workflows e política de release |
| blocked | Baseline ou proveniência insuficiente, SHA divergente, unknown, artefato adulterado, falha de reconstrução; também no_change=true se já publicado ou sem diff |

O componente `classify_changes` é compartilhado com Site Only e mantém as exceções exatas anteriores, inclusive proposta edge desabilitada e revisão gerada do worker. Worker com mesmo template e hashes inválidos é conteúdo inválido, não autorização Full. O script e sua política, o verificador #349 e cache #344 são protegidos. Não alterar os workflows de produção, checks, aprovações, rulesets ou autorização. Alterações do roadmap exigem nova Full aprovada antes de qualquer perfil reduzido.

## Política editorial v1

Allowlist exata de 12 arquivos em `.github/editorial-release-policy.json`, consistente com #349: três catálogos, seis homes/bibliotecas, feed, sitemap e sw.js. Somente arquivos regulares existentes (remoção/modo inválido em delta exclusivo com catálogo bloqueia), ao menos um catálogo efetivamente alterado, modos e blobs de todos os demais arquivos idênticos. Não aceitar apenas labels, prefixos de caminho, mensagem de commit ou branch.

Percorrer todos os merges first-parent desde Pages, até 30, inclusive mudanças intermediárias posteriormente revertidas. Cada commit deve estar associado a exatamente um PR GitHub fechado e merged, merge_commit_sha exato, head e base no mesmo repo, base main, branch de automação compatível com catálogos. PR head original é consultado por SHA; exige um pai exatamente igual à main anterior e árvore idêntica ao merge, inclusive squash; merge de dois pais somente se segundo pai for head original. PR stale, origem desconhecida, merge multi-commit não comprovado, associação ausente/ambígua bloqueiam Editorial Only. A restrição de um commit é compatível com os importadores atuais que rebaseiam e geram um commit; evita confiar em merges concorrentes não reconstruídos.

A reconstrução é feita num clone local descartável, sem fetch, push, API de escrita ou alteração do checkout original. O subprocesso de replay recebe somente variáveis de ambiente mínimas, sem GH_TOKEN ou credenciais cloud; Git sem configuração global/sistema. Partir do pai comprovado, restaurar somente os catálogos alterados, validar schema/URL/idioma/data/duplicidade e preservar histórico por identidade de URL. Executar a mesma orquestração editorial-rebase.py, com fonte(s) realmente alterada(s), seus renderers, feed, SEO e PWA; o único seam adicional é callback de SEO para fixar datetime.now na data UTC do commit de importação original, sem mudar o caminho padrão. Validar resultado com editorial-validation.py; comparar conjunto de paths e bytes dos 12 arquivos com o commit merged, sem extras. A homepage fora dos blocos não pode mudar; inventário/estrutura do sitemap não pode mudar; SEO, escaping, lastmod e worker devem reproduzir byte a byte, não apenas JSON/XML sintaticamente válidos. Se renderização cruzou meia-noite antes do commit, ou outra variação impedir replay exato, bloqueia até revisão; não escolher datas arbitrárias. Limite de 120 s por replay e 30 merges; não sacrificar integridade por latência.

## Contrato do consumidor (#353/#354)

JSON inclui classification/head/reason, policy_version/policy_sha256, published_sha/deployment_id/status_id/release_id/tag, full_sha/full_run_id/full_run_attempt, paths/full_paths, prs (número, SHA merge/head, fontes, data UTC). Em bloqueio, failed_phase sanitizada, sem alegação de autorização. Outputs classification/head e arquivo editorial-release-proof.json no RUNNER_TEMP; exit 1 para blocked, exceto no_change (exit 0 e classificação blocked). O consumidor deve verificar classification, no_change, igualdade de evidência, cache PDF, quality gates do SHA, aprovação humana e autorização separada; nunca tratar exit 0 como licença de deploy. Full é indicação para operação manual, não despacho automático. Não integrar roteamento nesta etapa.

## Validação

O subcomando `query --repo <owner/repo> [--sha <SHA>]` usa o mesmo classificador e confirma a revisão do checkout limpo contra a main protegida pela API. Ele emite JSON no terminal e não usa os outputs de workflow. O relatório inclui o diff da publicação e da Full, caminhos protegidos e não classificados, perfil e, quando a prova permite, um comando para revisão pelo operador. Se a prova falhar, a consulta retorna bloqueio. Editorial Only continua condicionado ao cache dos três PDFs e ao preflight. [Comando e operação](../release-workflows.md#escolha-do-fluxo-e-interface)

```bash
python3 -m unittest discover -s .github/scripts -p 'test_editorial_release.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_policy.py'
python3 -m unittest discover -s .github/scripts -p 'test_pwa_revision.py'
python3 -m unittest discover -s .github/scripts -p 'test_editorial_publication.py'
python3 -m unittest discover -s .github/scripts -p 'test_editorial_validation.py'
git diff --check
actionlint
zizmor .github/workflows
```

Fixtures Git e mocks de API são não produtivos. Homologação integrada deve executar o replay com os geradores reais no checkout completo e fixtures de PR/deployment/release, incluindo os três idiomas, RSS combinado, mudança mista, worker adulterado, corrida de main e associação de PR. Não usar publicação real como teste. Rollback por revert revisado; se classificador indisponível, manter fluxo existente sujeito a aprovação e política própria, nunca aceitar Editorial Only sem evidência.
