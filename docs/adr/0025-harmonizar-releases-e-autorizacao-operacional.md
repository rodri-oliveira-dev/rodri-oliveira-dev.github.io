# ADR 0025: Harmonizar releases e autorização operacional persistente

## Status

Proposed

## Context

As duas releases manuais repetiam etapas de site, mas tinham interfaces diferentes. A release completa aceitava confirmações transitórias para bootstrap, destruição, primeiro deploy, Web Push e rollback escolhido pelo operador. A release exclusiva do site restringia Web Push a dry-run. Isso criava risco de desativar inscrições públicas em uma release posterior e de usar um pacote antigo sem demonstrar qual backend estava implantado. A ADR 0012 já aprovou a aprovação humana única do escopo em `release-dev`, mas não aprova um plano Terraform específico. A ADR 0022 distingue a decisão de produto das evidências operacionais da abertura pública.

## Decision

Propor apenas `bump` e `web_push_mode` opcionais nas duas releases, com padrões `patch` e `enqueue`. Enqueue continua bloqueado sem autorização persistente, estado operacional explícito e gates cumulativos. As quatro variables booleanas não secretas de repositório são a fonte única do estado desejado; variáveis e identidades específicas de Environment permanecem segregadas. A ausência ou valor inválido bloqueia o preflight. O GO público exige arquivo versionado em `main` com links para evidências nas issues #155/#156/#167 e comentário humano não editado na #167; o arquivo inicia desautorizado e não cria evidência retroativa.

O Full Deploy seleciona antes de Terraform o pacote associado ao deployment `functions-dev` mais recente, com run de origem, job, smoke, artefato não expirado, manifesto, checksum e ancestralidade. Revalida a seleção antes do deploy. Se a evidência estiver ausente ou ambígua, bloqueia. Bootstrap, primeiro deploy sem pacote, destruição e endpoint de teste saem da release normal e requerem procedimentos administrativos separados. Os manifestos Terraform proíbem delete/replacement; plans e State não são publicados. A chamada de diagnostics pela release usa o gate humano verificado, enquanto a manutenção independente conserva sua confirmação exata.

Os dois fluxos usam o mesmo pós-release. Site Only preserva baseline e caminhos protegidos e não acessa Terraform, backend ou suas identidades. Dry-run é somente leitura da publicação, sem login Azure. Enqueue usa somente as identidades OIDC de Web Push, verifica aprovação da tentativa atual, publicação efetiva, GO e kill switches antes das escritas, e reconcilia campanhas de modo limitado e idempotente. Os dois fluxos compartilham smoke público, artefato, PDFs e verificação dos metadados antes de tag/release.

Alternativas consideradas: manter os inputs de confirmação reduz mudanças mas preserva decisões redundantes e risco de divergência; usar strings fixas elimina a aprovação real; usar o último run completo com conclusão `success` perde releases parciais; transportar um plano Terraform entre jobs amplia exposição de State. Nenhuma dessas alternativas é adotada. Criar um workflow administrativo novo permanece pendente de necessidade concreta; os existentes são reutilizados quando aplicáveis.

## Consequences

Sem as quatro variables e o GO válido, o padrão `enqueue` falha antes da aprovação e de qualquer mutação. Isso é intencional; não há fallback silencioso. Um primeiro deploy ou ambiente sem rollback exige autorização e procedimento fora da release convencional. O deployment GitHub e o smoke não detectam uma mudança manual posterior na Azure; o operador deve conferir esse risco antes de aprovar. O rollback restaura apenas o pacote da Function, nunca Terraform ou dados. Falha após Pages deixa publicação parcial e requer recuperação por componente; o resultado final permanece falha.

O custo novo fixo é zero. Há chamadas adicionais à API do GitHub e minutos de Actions para verificações e o download temporário do artefato. Configurar variables, GO e eventuais políticas administrativas requer decisão humana separada. Esta ADR permanece Proposed até aprovação humana explícita; CI e implementação versionada não alteram seu status.
