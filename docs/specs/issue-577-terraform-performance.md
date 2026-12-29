# #577 — Inicialização proporcional do Terraform em PR

[Roadmap #572](issue-572-ci-cd-performance.md) · [Baseline #573](issue-573-ci-cd-baseline.md) · [Prova editorial #349](issue-349-proportional-editorial-gates.md) · [ADR 0034 Proposed](../adr/0034-aprovar-plano-terraform-binario-antes-do-apply.md)

## Escopo e decisão

Na #573, `Terraform fmt and validate` teve P50/P95 de 88/95 s de runner em PR e de 97/100 s em push. Os checks de assinatura e lockfiles acumularam 261/270 s nas respectivas amostras de cinco runs. Init e validate acumularam 126/130 s. A fila inicial observável foi 0/0 s e a espera do job em PR teve P50/P95 de 6/8 s. A formatação ficou abaixo da resolução de segundos em vários runs.

A autorização desta etapa se limita a reutilizar downloads de provider durante o init de roots validados no mesmo job. A heurística identifica o primeiro attempt de PR com checkout limpo e commit de merge vinculado aos dois SHAs do evento. A decisão positiva exige somente modificações de arquivos regulares existentes em famílias estáticas reconhecidas ou em `docs/specs`. A árvore de infraestrutura e a configuração de suas dependências indiretas ficam fora da elegibilidade. Mudanças de modo, inclusão, exclusão, renome, módulos, lockfiles, backend, edge, políticas, scripts, workflows ou outros caminhos fora da lista levam à inicialização ordinária. O mesmo ocorre com diff vazio, comparação indisponível, rerun, push ou despacho manual.

Quando elegível, o init usa um cache novo e privado do job e ainda inicializa e valida todos os cinco roots originais. Cada root mantém `-backend=false`, `-input=false` e `-lockfile=readonly`. A etapa anterior continua verificando as assinaturas para quatro plataformas em todos os roots e exigindo diff zero dos locks. A indisponibilidade de cache antes do init seleciona o caminho ordinário. Falha do Terraform reprova o check. O cache não é salvo, restaurado ou transferido entre jobs, branches, tentativas ou execuções. Os testes nativos usam os providers resolvidos pelo init e continuam usando mocks.

O workflow mantém o check obrigatório, seus gatilhos e os comandos de formatação, assinatura, validação e teste. A prova editorial #349 conserva a política separada da main e o seu fallback. A validação de PR não reutiliza resultados históricos de outro SHA. Os jobs de OIDC, plano, diagnóstico e rejeição permanecem no fluxo original. O root Cloudflare conserva a validação própria. [Inicialização do Terraform](https://developer.hashicorp.com/terraform/cli/commands/init) · [Locks de providers](https://developer.hashicorp.com/terraform/cli/commands/providers/lock)

## Verificação da seleção

As fixtures usam commits e merges reais em repositórios temporários. Os sete casos incluem site/SDD, dependência JSON do root, lockfile, workflow, backend, mudança mista, adição, alteração de modo, checkout sujo, associação inválida de evento, falha Git e eventos fora do contrato. A comparação estrutural do YAML confirmou identidade dos jobs protegidos e do passo de verificação de assinaturas. Um teste Bash com executável Terraform de fixture confirmou os cinco pares de init/validate e o fallback quando o diretório de cache não pode ser criado.

No Windows, Terraform 1.17.2 apresentou a falha OTLP original com a configuração da sessão. Desativar os exportadores apenas nos subprocessos e usar um arquivo local vazio de configuração da CLI isolou a validação. O ambiente dos testes não recebeu credenciais Azure ou Cloudflare. Os exemplos operacionais da skill `terraform-test` ficaram como leitura.

O [run hospedado 52562892356](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/52562892356) passou em `cad0d05`, tentativa 1, com despacho `operation=validate` na branch de trabalho. Foi um controle integral do caminho ordinário. Wall-clock de 112 s e runner de 101 s, com 56 s de assinatura dos locks, 28 s de init/validate e 6 s de testes sem credenciais. Nenhuma operação autenticada foi executada. A variante com cache é exclusiva de PR elegível e é medida separadamente no teste local.

Passaram sete testes da seleção, onze de evidência editorial, 34 de release, 15 de autorização do workflow, 76 de contratos Terraform e 14 de isolamento de State. Actionlint 1.7.12 passou no checkout e na imagem da CI, zizmor 1.30.1 offline passou para o workflow e o scanner de classificação e o diff check passaram. O sitemap ficou sem diff.

## Comparação local com downloads reais

Três pares em Windows com Terraform 1.17.2, diretórios de dados novos, ordem alternada e os mesmos locks do workload e de runtime IAM. Cada condição executou `init -backend=false -input=false -lockfile=readonly` e `validate` nos dois roots. Os arquivos de lock ficaram byte a byte iguais em todas as execuções.

| Par | Inicialização ordinária (s) | Cache isolado (s) | Downloads no controle / candidato | Reaproveitamentos no candidato |
| --- | ---: | ---: | ---: | ---: |
| 1 | 81,94 | 60,13 | 4 / 2 | 2 |
| 2 | 73,18 | 67,13 | 4 / 2 | 2 |
| 3 | 62,18 | 61,25 | 4 / 2 | 2 |

P50/P95 do recorte passou de 73,18/81,94 s para 61,25/67,13 s. A mediana diminuiu 16,3%, com diferenças pareadas de 0,93 a 21,81 s e influência da rede. A redução de downloads de quatro para dois foi consistente nos três pares. O ganho local de tempo e transferência justifica a reutilização dentro do job; os segundos do recorte não são extrapolados para um ganho hospedado em PR. Diffs de infraestrutura ou incertos continuam no caminho ordinário, e despacho manual após a mudança executou o gate pleno.

No mesmo ambiente, `fmt -check -recursive`, init e validate dos cinco roots da CI passaram. A inicialização/validação integral local com cache isolado levou 118,82 s, com três downloads e sete reaproveitamentos. Os cinco lockfiles conservaram seus bytes. Os testes nativos em modo de plano com providers simulados passaram em workload (24), diagnostics (2) e notification IAM (1).
