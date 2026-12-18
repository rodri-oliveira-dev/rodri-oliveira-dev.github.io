# SDD #353 — Editorial Only: publicação autorizada

Status: implementação na branch do roadmap #345; homologação integrada pendente. ADR 0038 permanece Proposed. Dependências: #344, #349, #350, #351 e #352. Não altera regras de proteção, ambientes, secrets ou identidades; não substitui Full/Site Only. Roteamento automático pertence à #354.

## Contrato e fluxo

`deploy-editorial.yml` é exclusivamente workflow_dispatch. expected_sha é obrigatório e deve corresponder ao SHA da main protegida e do checkout. bump aceita apenas patch. web_push_mode admite auto (default), dry-run ou enqueue, mas não permite contrariar o modo derivado do diff validado: alteração do catálogo newsletter exige enqueue; DEV/Hashnode isolados usam dry-run. O enqueue continua sujeito à seleção de elegíveis LinkedIn PT-BR e à reconciliação de pendências da #351. O modo explícito divergente bloqueia. operation aceita release (default) e recover-post-release; recovery_run_id só é permitido na recuperação e é obrigatório nela.

Cinco etapas lógicas, jobs separados por privilégio:
1. Preflight e aprovação: classificação editorial estrita da #350, baseline Full e publicação anterior, prova do diff acumulado, nove checks do SHA exato, próxima versão patch sem tag existente no candidato, configuração e autorização de Web Push, prova registrada por sete dias, aprovação humana release-dev vinculada a run/attempt/SHA.
2. Build: checkout imutável; verificar aprovação; Composite Action resume-pdfs com cache-only true, validação semântica e fingerprint exato dos três PDFs; assemble-site.py e allowlist integral, PWA verificado, arquivos essenciais presentes, backend/infra excluídos. Hashes SHA-256 dos PDFs montados para smoke. Cache miss, falha de restore ou conteúdo inválido bloqueia antes de Pages; operador poderá iniciar Site Only aprovado se elegível. Não instalar Chromium, gerar PDFs ou salvar cache nesse modo. Default false mantém Full/Site Only.
3. Pages e smoke: repetir aprovação, reclassificar e comparar plano, gates, baselines e main antes da mutação. Apenas o registro de deployment pendente do próprio job pode ser excluído da baseline, mediante identidade comprovada por API (app, SHA, run, attempt, job, status e log_url); qualquer concorrente ou ambiguidade bloqueia. Publicar artefato completo. Smoke via HTTPS canônico sem redirects, com revision=SHA e retries limitados, compara bytes exatos de conteúdo afetado e contratos essenciais/PWA, mais os hashes dos três PDFs, tipo de conteúdo e assinatura PDF.
4. Tag e GitHub Release: dependem do smoke e da tag, respectivamente. Verificar autorização, publicação atual, baseline anterior e Full, main e gates. Reusar operações imutáveis existentes, sem mover tag.
5. Pós-publicação: post_guard confirma novamente a publicação e autorização; IndexNow incremental com tag, base_sha, base_deployment_id e fallback block; Web Push reutilizável com modo e flags do preflight. Jobs independentes e resultado agregado explícito. O estado de Pages/release publicada não é revertido por falha de pós-processamento.

Grupo de concorrência de produção compartilhado com os dois perfis existentes, cancel-in-progress false; não implica fila FIFO nem garantia de execução de todos os pedidos pendentes. Job de aprovação sem permissões. pages: write apenas no deploy; contents: write apenas na tag/release; id-token: write apenas no Pages e na chamada segregada de Web Push. Sem Terraform, deploy Function ou login Azure direto. Preflight/recheck limitados a 75 minutos para o replay de até 30 merges da #350; medir custo real na #355.

## Recuperação

Falhas isoladas de IndexNow e Web Push seguem os fluxos específicos [#367](../release-workflows.md#recuperação-isolada-indexnow-367) e [#378](issue-378-web-push-recovery.md). A recuperação geral abaixo cobre os demais casos elegíveis.

Se Pages, smoke, tag e GitHub Release concluíram com sucesso, mas o run falhou no pós-processamento, uma nova execução autorizada pode usar operation=recover-post-release, recovery_run_id do run original, expected_sha da publicação e main ainda idênticas. Verificar por API o workflow, repositório, evento, SHA, tentativa e jobs exatos, publicação/release atual e anterior, Full baseline, escopo editorial e gates. Nova aprovação release-dev. Pular build, Pages, smoke, tag e release; repetir somente pós-processamento idempotente. Falha antes da conclusão da release, SHA superado ou evidência ambígua bloqueiam; investigar antes de nova operação. Não reutilizar aprovação de tentativa anterior.

Resultado distingue release não confirmada, Pages publicado com metadata/smoke incompletos e publicação confirmada com pós-processamento incompleto. IndexNow e Web Push continuam com falhas observáveis.

## Verificação e aceite

Testes locais: `python3 -B -m unittest discover -s .github/scripts -p 'test_editorial_deploy*.py'`, `python3 -B -m unittest discover -s .github/scripts -p 'test_release_authorization.py'`. Regressão: suites de classificação, assemble-site, smoke Site Only, PDF cache, PWA revision, IndexNow e Web Push. Validar com actionlint, zizmor e git diff --check no checkout integral; CI não produtivo precisa simular cache hit/miss/corrompido, aprovação ausente/divergente, mudanças protegidas, concorrência dos três perfis, drift de main/baselines, smoke e pós-processamento. Nenhum deploy real para homologar esta issue.

Confirmar em ambiente controlado os metadados reais do deployment pendente de Environment, cache nativo e bytes servidos pelo CDN; contrato estrito bloqueia quando não verificáveis. Ganho de latência/custo não é inferido do desenho. A nova baseline Full será estabelecida por release aprovada após integração; ativação e homologação somente com autorização do proprietário. Abertura de PR reservada à #356.
