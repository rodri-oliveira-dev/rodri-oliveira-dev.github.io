# ADR 0026: Reconciliar publicação editorial com Site Only

## Status

Proposed

### Refinamento proposto em 08/12/2026 — elegibilidade acumulada

A comparação do Site Only desde a última release Full bem-sucedida acumulou 63 caminhos de PRs diferentes e recusou 23 arquivos de rascunho, CSpell, testes e evidência do site. A baseline e a ancestralidade são controles necessários; o problema foi a classificação limitada por uma lista de arquivos. Propõe-se usar categorias explícitas do site, cadastro nominal de scripts revisados, precedência de backend, infraestrutura, workflows, operações de release e contratos Web Push protegidos, e bloqueio de desconhecidos. O reconciliador e o preflight usam o mesmo guard. A revisão gerada do Service Worker e o adaptador exato de CI da Full mantêm suas verificações especiais. A política declarativa de borda só é elegível enquanto permanecer proposta desabilitada. O diagnóstico deve mostrar SHA, baseline, categorias, caminhos e razões, sem dados sensíveis.

Alternativas: manter a lista original perpetua bloqueios editoriais acumulados; permitir todo arquivo desconhecido por denylist arrisca publicar mudanças operacionais sem backend/infraestrutura; ignorar PRs anteriores quebra a prova da baseline. A classificação explícita exige revisão quando surgir um novo tipo de arquivo, mas permite Site Only como fluxo habitual para conteúdo e ferramentas do frontend. Este refinamento não altera a aprovação humana, o workflow Full ou o envio Web Push e permanece `Proposed` até decisão humana.

## Context

A [ADR 0012](0012-controlar-publicacao-por-release-manual.md) separou merge e publicação: a `main` preserva CI, enquanto o Pages publica somente por GitHub Actions durante uma release aprovada. As quatro automações editoriais ainda pressupunham publicação por push ou por `POST repos/{repository}/pages/builds`, incompatível com o Pages configurado em modo `workflow`. Hashnode e a reconciliação manual da newsletter paravam no PR. O token dedicado propaga eventos de PR/push; `GITHUB_TOKEN` não propaga esses eventos após suas próprias escritas, embora permita `workflow_dispatch`.

Há arquivos compartilhados entre os três idiomas, especialmente homepages, sitemap e JSON-LD. A proteção da `main` exige checks atualizados; grupos de concorrência do Actions podem substituir uma execução pendente e não garantem FIFO. O escopo de Web Push da [ADR 0005](0005-notificar-artigos-apos-publicacao-confirmada.md) continua exclusivo de artigos LinkedIn/PT-BR já publicados.

## Decision

Propor um workflow reutilizável para validar e mesclar PRs das quatro origens editoriais. Com token dedicado, aguardar os checks nativos do SHA do PR. Sem ele, despachar e conferir no mesmo SHA os sete gates de proteção, Lighthouse e o CI do workflow completo em modo `validation_only`. Esse modo executa backend e build/PDF sem preflight, aprovação, deploy ou pós-release; a alteração no workflow completo fica restrita por comparação exata com a baseline da última release completa. Não relaxar branch protection, revisão de conversas ou checks.

Após a tentativa de merge, o workflow reutilizável despacha um reconciliador na `main`, que também responde ao fechamento de PR, a despacho manual e a uma verificação horária de recuperação. Ele comprova PR mesclado do próprio repositório, branch editorial reconhecida, commit ancestral da HEAD e arquivo editorial alterado desde a última release publicada. PR pendente, ausência de mudança e revisão já publicada não solicitam release. Um run pendente ou ativo de qualquer release de produção impede nova solicitação; uma falha anterior só é repetida por despacho manual do reconciliador. A verificação horária recupera merges tardios e eventos perdidos, inclusive substituição de run pendente, sem alterar os agendamentos das fontes nem criar reconciliação diária da newsletter.

O reconciliador revalida a HEAD, a baseline completa e os caminhos elegíveis pela política Site Only, aguarda os gates do SHA na `main` e despacha `deploy-site.yml` com `bump=patch` e SHA esperado. O preflight da release confirma novamente esse SHA; a fila global `production-release` permanece no workflow de release. A aprovação humana continua exclusivamente em `release-dev`. Candidatos inelegíveis informam a causa e exigem a release completa operada separadamente; a automação editorial nunca a despacha.

Cada PR gerado recompõe páginas e SEO a partir da `main` recém obtida e apenas do catálogo de sua origem. Antes do push da branch, confirma que essa base ainda é a HEAD remota; a proteção estrita da `main` bloqueia PR obsoleto. Nenhum arquivo de outro idioma é sobrescrito por um workspace antigo. Uma sincronização sem diff e uma importação duplicada não geram PR nem release.

Para revisão apenas EN/ES, solicitar `web_push_mode=dry-run`; para alteração do catálogo PT-BR, manter `enqueue` sujeito à autorização versionada, switches e processamento idempotente existentes. Nenhum modo muda consentimento ou elegibilidade: o backend admite campanhas somente LinkedIn/PT-BR. A release conserva PDFs, build, Pages, smoke, tag, GitHub Release, IndexNow e reconciliação Web Push.

Alternativas consideradas: voltar ao deploy por push ou ao rebuild legado conflita com a fonte `workflow`; lançar o pipeline completo para artigos introduz Terraform e backend sem necessidade; confiar apenas em eventos de push perde merges com `GITHUB_TOKEN`; usar só grupos de concorrência perde eventos pendentes substituídos. Um terceiro pipeline de deploy duplicaria controles de aprovação e publicação.

## Consequences

A publicação editorial pode agrupar vários merges elegíveis em uma única release patch. Ela continua dependente de uma aprovação humana por execução, da última baseline completa, dos gates do SHA e da configuração operacional vigente. O reconciliador usa `actions: write` apenas para despachar validações e Site Only; o workflow de PR concentra `contents`/`pull-requests: write` apenas nos jobs de escrita. Não há token, secret, identidade Azure ou política administrativa novos.

Falha antes de Pages permite solicitar nova tentativa pelo despacho manual do reconciliador, sem importar o artigo novamente. Falha após Pages exige conferir deployment, tag, GitHub Release e resultado de Web Push; se a release já existe, a recuperação do pós-release usa a reconciliação Web Push existente, sem republicar a mesma revisão. Um PR que permaneça pendente por conflito, revisão de conversa ou main avançada requer atualização e novos checks; nenhum bypass é automático. A verificação horária pode atrasar a recuperação de um evento perdido em até uma hora, além do tempo de execução dos gates e da aprovação.

Esta decisão altera o acionamento editorial previsto na ADR 0012, mas preserva a decisão central de separar CI e release e as garantias da ADR 0025. O status permanece `Proposed` até aprovação humana explícita na revisão deste PR; o ADR Guard valida apenas forma e vínculos.
