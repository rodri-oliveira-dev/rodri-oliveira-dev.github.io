# ADR 0027: Classificar informações do repositório público

## Status

Proposed

Registro proposto em 01/12/2026. A aceitação depende de aprovação humana explícita.

## Context

O portfólio e seu histórico permanecem públicos. A documentação de Azure, Terraform, RBAC, OIDC, Web Push e releases passou a conter resultados de consultas e identificadores do ambiente real. Esses identificadores não são necessariamente credenciais, mas sua publicação integral não é necessária para explicar as decisões. Parte dos valores também integra contratos executáveis e não pode ser substituída apenas por uma edição editorial.

## Decision

Adotar os níveis PUBLIC, INTERNAL e CONFIDENTIAL definidos em [Classificação da informação](../information-classification.md). Publicar arquitetura, contratos e riscos relevantes; guardar evidências operacionais detalhadas em contexto privado e sanitizar resumos públicos antes da publicação. Um gate de padrões de alta confiança valida o conteúdo versionado, enquanto a revisão humana trata contexto, falsos negativos e exceções. A política não altera comportamento do site, backend ou infraestrutura.

## Alternatives considered

- Manter todos os detalhes operacionais públicos: facilita consulta, mas amplia exposição sem necessidade editorial.
- Tornar o repositório privado ou reescrever o histórico: contraria a decisão do proprietário e não elimina cópias já distribuídas.
- Remover toda a documentação operacional: prejudica rastreabilidade, auditoria e análise de riscos.

## Consequences

Exemplos públicos passam a usar placeholders ou variáveis existentes, preservando instruções reproduzíveis. Evidências obrigatórias continuam preservadas; a transferência de uma cópia única exige plano e aprovação. O gate automatizado pode ter falsos negativos e precisa de testes e revisão humana. Configurações executáveis que expõem nomes reais permanecem como risco residual até decisão separada. O histórico Git, forks, clones e caches continuam acessíveis e a sanitização atual não é resposta suficiente a credenciais previamente expostas.
