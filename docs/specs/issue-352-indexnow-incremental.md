# #352 — IndexNow incremental por publicação efetiva

Etapa 08 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345). Base feature `0436690655fde375eb76ec17034178b552e08c41`; [baseline #346](issue-346-editorial-deployment-optimization.md), [ADR 0038 Proposed](../adr/0038-propor-publicacao-editorial-incremental.md). Refinamento do contrato de elegibilidade #350; não ativa o perfil Editorial Only, reservado às #353/#354.

## Contrato e invariantes

`mode=submit` permanece único modo autorizado. `scope=full` é default compatível com Full/Site Only, envia sitemap atual + feed. `scope=incremental` exige base_sha e base_deployment_id da publicação confirmada antes do deploy (outputs de #350), e revision/release_tag da nova publicação. fallback=block por padrão; fallback=full é ampliação explícita do escopo de notificação, não autorização de novo deploy. Inputs são dados em env; não aceitar URLs ou endpoints arbitrários.

Checkout exato, limpo, main protegida, workflow_dispatch e SHA do evento; gate central de autorização humana por run/attempt; permissões contents/actions/deployments read, sem OIDC/escrita. Reutilizar web-push-release.py para resolver Pages sucesso, main/github-pages/deploy, tag e release estável com SHA exato. A publicação atual deve ser a tentativa mais recente; não ignorar deploy mais novo pendente ou falho. Base deve ser deployment imediatamente anterior no inventário, mesmo ref/task/environment, SHA ancestral, status histórico success (latest success/inactive), timestamp UTC não posterior ao atual e release estável correspondente. IDs de deployments/status/releases e tags compõem a prova revalidada antes do envio e de cada retry. Ausência, ambiguidade, histórico truncado de status, tentativa intermediária, domínio migrado, divergência de SHA, falha de leitura ou aprovação => bloqueio, inclusive com fallback full. Decisão conservadora: não pular tentativa intermediária de publicação, mesmo falha, nem aceitar uma base adivinhada; reconciliação manual autorizada. Full não exige base histórica e conserva o contrato dos consumidores existentes.

## Seleção

- Comparar os dois snapshots Git com diff acumulado `--no-renames`, sem depender do último commit, datas ou labels. Validar as duas listas de sitemap e os feeds RSS; somente loc canônico HTTPS em rodrioliveira.com, rota normalizada sem query/fragment/credenciais/porta/traversal/percent encoding. Rejeitar XML inválido, DTD, entidades e URLs duplicadas ou externas. Deduplicar e ordenar resultado.
- Inclusão/remoção/alteração semântica de entrada sitemap (inclusive lastmod/hreflang): notificar a própria URL. Remoção usa a URL válida do sitemap anterior, não precisa existir no novo. HTML alterado de rota presente em qualquer snapshot: notificar mesmo se lastmod não mudar (ex.: importações no mesmo dia).
- Catálogo: comparar linhas por identidade URL e metadados; biblioteca do idioma anterior/novo e homepage quando a fonte/idioma correspondem, ignorando linhas em und. Esta é uma aproximação conservadora do impacto: pode incluir home mesmo se artigo não está entre os quatro visíveis; HTML/sitemap realmente alterados também ampliam o conjunto. Nunca copiar link de artigo externo para o payload. Feed alterado => incluir /newsletter/feed.xml. Feed ausente/inválido bloqueia porque é artefato obrigatório do site.
- Revisão exclusivamente gerada de sw.js, com template idêntico e verificador PWA real, não amplia escopo; mudanças em código, shared assets ou paths sem mapeamento exigem fallback full explicitamente autorizado ou bloqueio. Docs internos exatos (README/AGENTS/ACCESSIBILITY/LICENSE) não alteram escopo. Não assumir qualquer prefixo interno como seguro. Fallback com base comprovada inclui união de sitemap anterior e atual, mais feed, preservando remoções. Não usar fallback para dados malformados.
- Sem URLs selecionadas: sucesso explícito no-change, sem GET da chave nem POST. Prova de publicação continua necessária. Não implica indexação ou entrega de notificação anterior.

## Transporte e observabilidade

Validar o conteúdo exato da chave pública por HTTPS no host canônico, com TLS padrão e sem redirecionamentos. O GET tem até seis tentativas, timeout de 10 s e backoff de 5 a 80 s para falha transitória ou propagação com 404. O POST usa endpoint fixo, JSON determinístico e até 10 mil URLs. HTTP 200/202 comprova aceite do pedido. Somente o 429 explicitamente recusado permite até três tentativas automáticas com prova revalidada, respeitando a espera informada de até 30 s quando o cabeçalho estiver em segundos. HTTP 400/403/422 exige corrigir a causa. Após transporte interrompido, 408, 5xx ou resposta inconclusiva, interromper e investigar antes de novo envio. Logs contêm status e classificação. [Contrato de recuperação](release-operational-resilience.md) · [Protocolo IndexNow](https://www.indexnow.org/documentation)

Summary separado: identidade durável da publicação, escopo/base/URLs planejadas, resultado no-change/HTTP aceito/falha. Falhas de notificação continuam falhando o job, não alteram deployment/tag/release já concluídos e não simulam indexação bem-sucedida. Repetição autorizada da notificação para revisão ainda atual pode reaproveitar a mesma base; se falha de publicação anterior deixou notificações pendentes, executar Full autorizado de notificação (não afirmar que o diff seguinte recupera automaticamente URLs omitidas). Integração de recuperação e política de roteamento reservadas às #353/#354. Não desabilitar checks nem mudar release_result existente.

## Contrato para #353

O novo caller deve manter needs release success e aprovação release-dev por execução; permissions actions/contents/deployments read; chamar workflow reutilizável com mode submit, revision e release_tag do SHA publicado, scope incremental, base_sha e base_deployment_id do preflight #350, fallback block (ou full somente com autorização explícita registrada). Converter ID em string na chamada. Não recalcular a base a partir de HEAD após publicação. A prova é independente do caller. Full/Site Only mantêm o default full, agora passando tag exata e permissões somente leitura para prova. A mudança de workflow é protegida, exige Full aprovada para baseline futura.

## Validação e métrica

Inventário atual: 35 loc + feed = 36 URLs no Full. Cenários isolados: EN 2, ES 2, RSS EN+ES 4, PT-BR + feed 3; outros HTMLs/metadados podem ampliar. Contagens estruturais, não latência ou custo faturado. Baseline #346: job 5–8 s em runs 47951689136, 48151422886 e 48109460022. Consultas de prova adicionam custo; medir no CI comparável sem POST real, não afirmar economia líquida.

```bash
python3 -m unittest discover -s .github/scripts -p 'test_indexnow*.py'
python3 -m unittest discover -s .github/scripts -p 'test_web_push_release.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_authorization.py'
python3 -m unittest discover -s .github/scripts -p 'test_release_policy.py'
git diff --check
actionlint
zizmor .github/workflows
```

Testes locais usam mocks HTTP/GitHub e snapshots XML/JSON; sem chamadas reais. Homologar com checkout completo e fixtures de publicação, prior status inactive, autorização, main desprotegida, sitemap/feed reais, remoção, timeout, retry e corrida; CI não produtiva. Nunca usar a execução de deploy como teste. Política SEO do site preservada: mudança exclusivamente interna não muda sitemap/lastmod.
