# Seleção por impacto no workflow Accessibility

Refina a [ADR 0010](../adr/0010-tratar-acessibilidade-como-requisito-transversal.md) e usa a análise de dependências implantada no [Lighthouse #348](issue-348-lighthouse-incremental.md). O fluxo pós-merge conserva o contrato da [spec #349](issue-349-proportional-editorial-gates.md).

## Contrato

- O check `WCAG 2 AA accessibility` compara os SHAs do evento com o checkout efetivamente auditado. Documentação e scripts internos classificados podem concluir sem Pa11y, servidor ou navegador. Uma revisão inválida, impacto indeterminado, configuração de auditoria, shell global ou mudança funcional no service worker exige cobertura integral.
- Os dois seletores compartilham a análise Git, as regras de entradas geradas e o grafo de recursos. A acessibilidade usa seu próprio inventário Pa11y, com páginas noindex, bibliotecas offline, fallbacks offline e as três rotas simuladas de 404. A cobertura independente do sitemap continua usando o inventário completo.
- Pa11y/axe, adaptações de texto/AX e preferências de contraste recebem as URLs impactadas. O responsivo mantém suas larguras e cenários nas rotas que já cobre. Os fluxos de navegação das homepages também rodam quando mudam os destinos locais do menu. A suíte autoral mantém seus cenários completos quando há impacto sobre a leitura, os índices ou as homepages que exercita. A validação de tokens é integral quando o escopo inclui alteração global ou tooling.
- Push e despacho manual continuam integrais, salvo proporcionalidade editorial comprovada. Nesse modo a lista editorial abastece somente Pa11y/axe. Descoberta, sitemap, tokens e verificações comportamentais continuam integrais, com os nomes de passos usados na comprovação histórica. Sem evidência, o plano pós-merge permanece integral.
- WCAG 2 AA, runners axe e HTML_CodeSniffer e threshold zero permanecem. O resumo informa o modo, o motivo, as URLs e os resultados das suítes.

## Aceite e evidência

O [contrato #465](issue-465-contrast-preferences.md) cobre isolamento de preferências por rota, acionabilidade de mouse e atualização assíncrona nas páginas offline.

| Cenário | Antes | Plano esperado |
| --- | --- | --- |
| #461, documentação e scripts internos de verificação | 54 URLs Pa11y e suítes integrais | 0 URLs e zero suítes de navegador |
| #462, três páginas de estudo de caso e seis SVGs | 54 URLs Pa11y e suítes integrais | 3 URLs no Pa11y, responsivo e foco, texto/AX e preferências de contraste |
| Alteração global, desconhecida ou comparação sem prova | Integral | Integral |
| Pós-merge editorial com prova | Pa11y editorial e comportamento integral | Mesmo contrato |

### Avaliação do particionamento

Nos runs históricos #461 e #462 o job levou 7 min 05 s e 6 min 28 s, respectivamente. O responsivo concentrou 4 min 06 s e 3 min 53 s. As medições observadas deixam margem em relação ao limite de 20 minutos. Mantém-se o job único para preservar o contrato de evidência pós-merge. Se a duração completa se aproximar do limite, avaliar primeiro a divisão das verificações responsivas por rotas, com paralelismo limitado e prova de cobertura/resultado antes de consolidar o check. Dividir somente Pa11y atingiria a menor parte do tempo nos dois runs. [Execução #461](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50072043790) · [Execução #462](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/50073576839)

## Validação

Executar os testes de seleção de Accessibility e Lighthouse, o contrato Pa11y editorial, a suíte de validação editorial, `actionlint`, `zizmor` e `git diff --check`. Reproduzir os diffs históricos e conferir a execução integral do check no PR que altera sua configuração.

O replay do #461 resultou em zero URLs. No #462, Pa11y/axe e HTML_CodeSniffer passaram nas três URLs do estudo de caso no Chrome local. No mesmo recorte passaram 24 verificações responsivas e de foco, 51 de texto e árvore de acessibilidade e três de preferências de contraste.
