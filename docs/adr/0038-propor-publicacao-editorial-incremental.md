# 0038 — Propor publicação editorial incremental com evidência por revisão

## Status

Proposed

## Context

O import editorial atualmente atravessa os mesmos gates de CI e a release Site Only mesmo quando apenas catálogos e HTML derivado mudam. A baseline da [#346](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/346) identifica a espera de quality gates, Lighthouse e geração repetida de PDFs, sem demonstrar ainda ganhos causais. As ADRs [0025](0025-harmonizar-releases-e-autorizacao-operacional.md), [0026](0026-reconciliar-publicacao-editorial-com-site-only.md) e [0036](0036-gerar-acervo-editorial-estatico-a-partir-dos-catalogos.md) preservam publicação confirmada, classificação acumulada e geração estática; a especialização editorial não pode enfraquecer essas garantias.

## Decision

Propõe-se um terceiro perfil, Editorial Only, estritamente subordinado à elegibilidade Site Only e ao diff editorial comprovado, usando componentes e contratos comuns em vez de duplicar controles. Full permanece manual; Site Only atende demais mudanças estáticas elegíveis. Escopo indeterminado bloqueia publicação; impacto de teste indeterminado amplia a cobertura. Checks obrigatórios mantêm nomes, thresholds e prova por SHA; aprovação humana, concorrência, montagem completa, integridade PWA, smoke, tag/release e pós-release autorizado permanecem. RSS consolidado, PDFs por fingerprint e seleção incremental de testes/IndexNow são propostas sujeitas aos testes e critérios da [spec](../specs/issue-346-editorial-deployment-optimization.md). Nenhuma aprovação anterior é reinterpretada como aprovação desta decisão.

Na [#584](../specs/issue-584-required-quality-gates.md), a evidência de CI passa a ser selecionada pelo workflow, evento, SHA e tentativa. O inventário é comum ao merge editorial e aos perfis de publicação. Push da `main` tem precedência. Lighthouse pode usar cobertura oficial do cron ou despacho da revisão exata, inclusive incremental quando a baseline publicada e o diff forem verificados. PWA e Edge admitem no-op com prova de impacto. O Sonar exige análise da revisão candidata. As validações por despacho são exclusivamente as modalidades de CI.

Alternativas: manter dois perfis e executar todo trabalho preserva simplicidade mas repete etapas; pipeline independente duplicando aprovação e publicação amplia divergência; relaxar checks ou publicar somente arquivos alterados viola os contratos vigentes e é rejeitado.

## Consequences

A iniciativa exige classificação explícita, evidências verificáveis por revisão, testes negativos, benchmark comparável, política de cache e recuperação de falhas parciais. A implantação de workflows alterados pode exigir Full aprovada para estabelecer baseline nova. O roadmap [#345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345) controla a sequência e reserva a abertura do PR à #356. Nenhuma mudança operacional, aceite arquitetural, deploy ou merge é autorizado por esta ADR. Status permanece Proposed até decisão humana explícita.

### Refinamento proposto #354 — roteamento e recuperação

O reconciliador seleciona Editorial Only apenas após prova de escopo, gates e cache exato validado em job somente leitura; Site Only para escopo elegível mais amplo ou miss. Requisição protegida por SHA/lock/histórico e receipt do dispatch; nenhuma requisição constitui autorização. Full continua manual. Retry requer SHA explícito, evidência de ausência de mutação ou recuperação pós-release com nova aprovação; publicação parcial, supersessão ou pendências anteriores sem prova bloqueiam. Alternativa de fallback automático após falha foi rejeitada para evitar loops e transferir aprovação entre perfis. Ver [spec #354](../specs/issue-354-editorial-routing.md). Status permanece Proposed.

### Refinamento proposto #355 — homologação integrada

O marcador de cobertura Lighthouse exige evidência exata do job/tentativa da main protegida e cadeia de cobertura validada; job verde isolado não é suficiente. O [runbook #355](../specs/issue-355-integrated-validation.md) consolida evidências de fixtures, limitações, benchmark e rollback. A homologação integral e a decisão humana permanecem pendentes. Status Proposed.

### Refinamento proposto para a seleção e execução do Lighthouse

Os PRs #461 e #462 mediram as 45 páginas por causa de um fallback que combinava qualquer consumidor dinâmico com qualquer arquivo não classificado. A [spec Lighthouse](../specs/issue-348-lighthouse-incremental.md) delimita consumidores por recurso e formato, classifica artefatos editoriais e preserva o fallback para impacto indeterminado. A auditoria integral usa lotes por URL com paralelismo limitado, e o check existente consolida apenas as medições que comprovam o plano da mesma tentativa. Manter um job único evita a consolidação distribuída, mas concentra o tempo de coleta. Dividir as medições de uma mesma URL entre runners aumentaria a complexidade de reproduzir as medianas e os asserts. Os lotes por URL mantêm esses cálculos locais, com custo adicional de inicialização e transferência de artefatos. O status permanece Proposed e os contratos de publicação continuam vigentes.

As páginas que carregam o módulo de dados WebMCP entram no plano quando o módulo muda, inclusive quando seus próprios HTMLs permanecem idênticos. A reconciliação pode aguardar ondas adicionais de lotes quando apenas o Lighthouse estiver ativo. Se a auditoria exceder a janela, a próxima reconciliação volta a verificar o mesmo SHA e as demais condições de publicação.
