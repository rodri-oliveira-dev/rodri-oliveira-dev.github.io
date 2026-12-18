# ADR 0025: Harmonizar releases e autorização operacional persistente

## Status

Accepted

### Decisão do proprietário em 01/12/2026

O proprietário decidiu prosseguir com a publicação do Web Push em produção e aceitou os riscos operacionais residuais documentados no PR #257. O registro versionado `owner-authorized-production-with-residual-risks` substitui, para o gate de governança interna, a exigência de um novo comentário GO e de novas rodadas manuais de evidência nas issues. O arquivo `operational-go.json`, protegido pela revisão da `main`, guarda a decisão; o script confere a identidade do repositório, a forma exata do registro e sua referência nesta ADR. As issues #155, #156 e #167 permanecem como histórico de decisão, sem transformar verificações não executadas em provas. O texto original abaixo registra a proposta anterior de comentários imutáveis.

O aceite cobre a exceção de 90 dias das tabelas administrativas nativas do Azure Monitor para auditoria, segurança, monitoramento e FinOps; os logs operacionais observados seguem configurados para 30 dias. O proprietário aceitou os metadados administrativos identificados na amostragem, o orçamento mensal configurado e o risco de ultrapassagem. Recebimento real de alertas, testes físicos de inscrição/cancelamento/entrega e maturidade operacional complementar seguem na [issue #258](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/258) pós-publicação. A busca por padrões nos logs não prova ausência de todo dado pessoal ou conteúdo codificado.

Para o fluxo de inscrição, a publicação passa a exigir dois consentimentos afirmativos e separados: receber notificações e autorizar a possível transferência internacional de dados técnicos para Azure e o serviço de entrega escolhido pelo navegador. O backend rejeita cadastro sem ambos, conserva o indicador da segunda escolha e aceita apenas o contrato versionado 1.2.0. Isso implementa uma via explícita para a hipótese do art. 33, VIII, da LGPD; não demonstra, por si, a adequação jurídica de todos os tratamentos de fornecedores, seus contratos ou transferências posteriores. O aviso informa essas limitações. Se uma obrigação legal indispensável for identificada sem mecanismo aplicável, o envio a titulares afetados deve ser desativado até correção.

Permanece obrigatória a release manual na `main`, com quality gates do SHA, aprovação do Environment por execução, OIDC/RBAC segregados, kill switches, checksum e revalidação do rollback, plano Terraform sem deleções/substituições, smoke, publicação do Pages antes do envio e integridade da tag/release. Esta decisão não executa Apply, deploy, merge ou envio por si só.

## Context

As duas releases manuais repetiam etapas de site, mas tinham interfaces diferentes. A release completa aceitava confirmações transitórias para bootstrap, destruição, primeiro deploy, Web Push e rollback escolhido pelo operador. A release exclusiva do site restringia Web Push a dry-run. Isso criava risco de desativar inscrições públicas em uma release posterior e de usar um pacote antigo sem demonstrar qual backend estava implantado. A ADR 0012 já aprovou a aprovação humana única do escopo em `release-dev`, mas não aprova um plano Terraform específico. A ADR 0022 distingue a decisão de produto das evidências operacionais da abertura pública.

## Decision

Propor apenas `bump` e `web_push_mode` opcionais nas duas releases, com padrões `patch` e `enqueue`. Enqueue continua bloqueado sem autorização persistente, estado operacional explícito e gates cumulativos. As quatro variables booleanas não secretas de repositório são a fonte única do estado desejado; variáveis e identidades específicas de Environment permanecem segregadas. A ausência ou valor inválido bloqueia o preflight. O GO público exige arquivo versionado em `main` com links para evidências nas issues #155/#156/#167 e comentário humano não editado na #167; o arquivo inicia desautorizado e não cria evidência retroativa.

O Full Deploy seleciona antes de Terraform o pacote associado ao deployment `functions-dev` mais recente, com run de origem, job, smoke, artefato não expirado, manifesto, checksum e ancestralidade. Revalida a seleção antes do deploy. Se a evidência estiver ausente ou ambígua, bloqueia. Bootstrap, primeiro deploy sem pacote, destruição e endpoint de teste saem da release normal e requerem procedimentos administrativos separados. Os manifestos Terraform proíbem delete/replacement; plans e State não são publicados. A chamada de diagnostics pela release usa o gate humano verificado, enquanto a manutenção independente conserva sua confirmação exata.

Os dois fluxos usam o mesmo pós-release. Site Only preserva baseline e caminhos protegidos e não acessa Terraform, backend ou suas identidades. Dry-run é somente leitura da publicação, sem login Azure. Enqueue usa somente as identidades OIDC de Web Push, verifica aprovação da tentativa atual, publicação efetiva, GO e kill switches antes das escritas, e reconcilia campanhas de modo limitado e idempotente. Os dois fluxos compartilham smoke público, artefato, PDFs e verificação dos metadados antes de tag/release.

Alternativas consideradas: manter os inputs de confirmação reduz mudanças mas preserva decisões redundantes e risco de divergência; usar strings fixas elimina a aprovação real; usar o último run completo com conclusão `success` perde releases parciais; transportar um plano Terraform entre jobs amplia exposição de State. Nenhuma dessas alternativas é adotada. Criar um workflow administrativo novo permanece pendente de necessidade concreta; os existentes são reutilizados quando aplicáveis.

## Consequences

A [ADR 0054](0054-propor-recuperacao-isolada-entre-tentativas.md) detalha a prova de publicação entre tentativas e o vínculo da nova aprovação ao despacho de recuperação. Os pareceres do run original continuam restritos à operação original.

A [ADR 0026](0026-reconciliar-publicacao-editorial-com-site-only.md) propõe solicitar automaticamente o Site Only para merges editoriais elegíveis. O despacho não substitui o preflight, a aprovação `release-dev`, a autorização operacional de Web Push nem os gates desta decisão.

Sem as quatro variables e o GO válido, o padrão `enqueue` falha antes da aprovação e de qualquer mutação. Isso é intencional; não há fallback silencioso. Um primeiro deploy ou ambiente sem rollback exige autorização e procedimento fora da release convencional. O deployment GitHub e o smoke não detectam uma mudança manual posterior na Azure; o operador deve conferir esse risco antes de aprovar. O rollback restaura apenas o pacote da Function, nunca Terraform ou dados. Falha após Pages deixa publicação parcial e requer recuperação por componente; o resultado final permanece falha.

O custo novo fixo é zero. Há chamadas adicionais à API do GitHub e minutos de Actions para verificações e o download temporário do artefato. Configurar variables, GO e eventuais políticas administrativas requer decisão humana separada. Esta ADR permanece Proposed até aprovação humana explícita; CI e implementação versionada não alteram seu status.
