# Orientar compatibilidade frontend pela Web Platform Baseline

## Status

Proposed

## Context

O portfólio é HTML, CSS e JavaScript nativos no GitHub Pages, com PWA, Web Push e WebMCP progressivos. Novas APIs podem melhorar a implementação, mas a classificação Baseline não cobre todas as condições de execução de um aplicativo instalado, permissões ou WebViews. A issue #259 pede uma política verificável sem introduzir ferramentas de runtime nem substituir as decisões locais. O Modern Web Guidance publica guias e uma CLI que pode ser atualizada independentemente do projeto.

## Decision

Propõe-se usar **Baseline Widely Available** como preferência de engenharia para recursos novos. Em cada mudança material, verificar os navegadores principais, inclusive Safari no iOS, e registrar a fonte consultada. Recursos Newly Available, Limited Availability ou experimentais exigem benefício demonstrável, detecção de capacidade, degradação funcional e testes proporcionais. Novas APIs experimentais dependem de aprovação humana explícita. Recursos existentes permanecem quando sua ADR, sua detecção e seus fallbacks justificarem o uso.

Modern Web Guidance é uma referência contextual opcional, fixada por commit em `docs/agent-skills.md`. Consulta manual local ou online não exige instalar CLI. `AGENTS.md`, ADRs, requisitos, segurança, privacidade, evidências de testes e decisões humanas prevalecem sobre orientação externa. Nenhum agente ou CI aceita esta ADR automaticamente.

## Alternatives considered

- Usar a CLI e atualização automática: introduziria execução de código e mudanças não revisadas no projeto; não é necessário para a consulta.
- Tratar Baseline como garantia absoluta: ignoraria diferenças de iOS, WebViews, instalação e permissões.
- Proibir APIs fora de Widely Available: removeria recursos progressivos já justificados, como WebMCP e Badging, sem benefício comprovado.

## Consequences

A revisão de frontend registra compatibilidade e fallback de forma proporcional. O diagnóstico e a consulta manual demandam tempo, mas não adicionam dependências, custo recorrente ou alteração no site. A política permanece proposta até aprovação humana. A ADR 0029 e os controles PWA já implementados continuam com seu status e seus próprios critérios de validação.
