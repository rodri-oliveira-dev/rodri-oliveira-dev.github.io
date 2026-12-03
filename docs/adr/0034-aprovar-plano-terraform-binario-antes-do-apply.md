# Aprovar o plano Terraform binário antes do Apply

## Status

Proposed

## Context

A release completa atualmente aprova o escopo em `release-dev` antes de calcular os planos de workload e diagnostics. Cada job aplica o arquivo que acabou de gerar, mas o revisor humano vê somente um manifesto sem valores. A Etapa 07 da issue #202 exige revisão privada do plano integral e aprovação vinculada aos bytes que serão aplicados. Planos, JSON e State podem conter informações confidenciais e não podem ir para artifacts ou logs de um repositório público.

O armazenamento de State e o de pacotes da Function já existem. O contêiner de pacotes é acessível por identidades de runtime/deploy, e o de State tem outro propósito e permissões. Reutilizar um desses contêineres para planos ampliaria acesso ou misturaria ciclos de retenção. Uma nova Storage Account isolaria ainda mais os dados, mas acrescentaria custo e operação sem necessidade demonstrada.

## Decision

Propõe-se reutilizar **a conta StorageV2 existente do workload**, cujo código já habilita versionamento de blobs e desabilita chave compartilhada e acesso público, com um **contêiner privado exclusivo para planos**. A criação desse contêiner, os papéis de dados e os Environments são uma intervenção administrativa separada, não executada pela release nem por este PR. Se a leitura administrativa mostrar incompatibilidade com o isolamento exigido, a operação falha fechado e a alternativa de conta dedicada volta para revisão humana.

O fluxo será Plan → revisão privada → aprovação humana independente → Apply do mesmo `.tfplan`. Identidades OIDC distintas planejam workload e diagnostics em Environments próprios; as identidades de Apply existentes continuam em seus Environments. O planificador recebe somente leituras necessárias dos recursos, acesso ao State para lock e escrita no contêiner de planos; o aplicador recebe leitura do contêiner de planos e as permissões de provisionamento já aprovadas. O revisor recebe leitura somente do contêiner, sem permissão de Apply. A proteção de cada Environment de revisão deve exigir revisor humano, impedir self-review e bypass administrativo, com reviewer distinto daquele que autorizou `release-dev`.

O binário e um manifesto privado são gravados em nomes únicos por run, tentativa e root. O manifesto registra SHA, versões dos blobs, SHA-256 do binário, identidade do State, digest da configuração e variáveis, versão Terraform e validade de duas horas. Somente digests, SHA, root, run/tentativa e prazo aparecem no resumo de aprovação. O Apply baixa versões exatas, confere digests, revisão humana da tentativa atual, HEAD, State, configuração e prazo; não recalcula plano. O processo que inicia o Terraform repete as validações após o download e a consulta de aprovação, imediatamente antes de chamar `terraform apply`. Qualquer divergência interrompe o Apply. Workload e diagnostics têm aprovações independentes; o manifesto existente continua bloqueando deletes, replacements e ações fora da allowlist. O Site Only não obtém permissões Azure.

## Consequences

- O revisor pode usar o procedimento PowerShell privado para baixar, conferir hashes e ler o plano integral fora do checkout. O plano pode conter segredos; não o copiar para issue, PR, artifact ou log.
- O Apply precisa começar com pelo menos cinco minutos restantes na validade de duas horas e não aguarda lock ocupado; um lock indisponível exige novo ciclo. Rerun, mudança de State/configuração ou blob indisponível exige novo plano e nova aprovação. O Terraform também rejeita planos salvos obsoletos quando o State muda após a última checagem. Operações já iniciadas podem terminar depois do prazo, pois interromper um Apply em curso não é um rollback seguro.
- O contêiner e as versões ocupam armazenamento e geram transações. A conta existente evita o custo fixo e a gestão de outra conta; uma política de retenção curta deve ser aprovada e validada antes da operação.
- A segregação depende da configuração administrativa de OIDC, RBAC e Environments; sem ela, o workflow bloqueia antes do Apply. Esta ADR não autoriza criar recursos, conceder permissões, alterar State ou executar Apply.

Alternativas rejeitadas nesta proposta: artifact público do GitHub Actions, pela confidencialidade; resumo redigido como substituto do plano integral, por não provar os valores revisados; replan após aprovação, por quebrar o vínculo com os bytes aceitos; nova Storage Account imediata, por custo e complexidade antes de demonstrar necessidade.
