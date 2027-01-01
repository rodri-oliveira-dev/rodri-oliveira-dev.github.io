# Publicar contratos estáticos de Agent Readiness

## Status

Accepted

A evolução para ARD 1.0 e a inclusão da skill do livro estão propostas na [ADR 0062](0062-propor-evolucao-da-descoberta-agentica.md).

## Context

O portfólio já oferece HTML trilíngue, SEO, sitemap, PWA e ferramentas WebMCP experimentais somente de leitura, mas agentes externos não possuem contratos padronizados para descobrir esse conteúdo. A solução precisa preservar a hospedagem no GitHub Pages, evitar exposição das skills operacionais do repositório e manter custo recorrente adicional zero.

As especificações relevantes evoluem de forma independente e alguns auditores ainda verificam nomes anteriores. Em 27 de novembro de 2026, as referências vigentes são o formato Agent Skills, o Agent Skills Discovery RFC draft v0.2.0, ARD v0.91 com status Proposal e Personal Agent Protocol v1.0. Content Signals permanece uma política declarativa que terceiros podem ignorar.

## Decision

Publicar `robots.txt` com a política aprovada e manter em `.well-known` cinco skills públicas, o índice Agent Skills, o manifesto ARD e o documento Poppy website-only. A descoberta será inteiramente estática e somente de leitura. Não serão anunciados MCP, APIs privadas, Azure, Web Push, autenticação ou capacidades inexistentes.

Uma configuração versionada concentra origem canônica, domínio futuro, identidade e metadados compartilhados. Um script Python sem dependências gera deterministicamente os JSONs e calcula SHA-256 sobre os bytes publicados dos `SKILL.md`. Testes locais verificam contratos, referências, digests e o allowlist do Pages; o gate `Site validation` detecta drift. A decisão foi aceita para implantação por aprovação humana no PR que introduz os contratos.

ARD mantém `/.well-known/ard.json` como manifesto canônico, conforme v0.91. Em 28 de novembro de 2026, após o relatório de Agent Readiness da Cloudflare identificar a ausência do caminho predecessor, foi aprovada a publicação complementar de `/.well-known/ai-catalog.json` no formato AI Catalog 1.0. A projeção será gerada deterministicamente a partir das mesmas entradas, omitindo apenas o `@context` específico do ARD e acrescentando o envelope próprio (`specVersion`, `host`, `entries`). Não há downgrade do ARD, novas capacidades ou duplicação de fontes de verdade. A especificação v0.91 admite a consulta ao caminho predecessor; a compatibilidade do scanner será verificada após a publicação. Poppy declarará somente `organization` e `web`, sem OAuth, sessões, APIs ou agente de conversa. O domínio planejado `rodrioliveira.com` não será emitido antes de uma migração aprovada.

A CI fixa LHCI 0.15.1, que declara Lighthouse 12.6.1. Em 23/12/2026 UTC, o audit oficial dessa versão rejeitou a linha Content-Signal da fixture versionada. O Lighthouse adicionou suporte em 13.0.2, que passou na mesma fixture. Manter apenas a exclusão de robots-txt enquanto o executor da CI usar 12.6.1, junto com a validação dedicada bloqueante. Quando houver proposta de atualização focada do executor, restaurar o audit somente após validar a coleta de robots.txt no LHCI e a matriz de qualidade com os thresholds atuais. [Evidência e critérios](../specs/governanca-final-pwa.md#lighthouse-e-content-signal) · [Release do Lighthouse 13.0.2](https://github.com/GoogleChrome/lighthouse/releases/tag/v13.0.2)

### Alternativas consideradas

Manifestos manuais foram rejeitados pelo risco de drift e digests inconsistentes. Publicar as skills internas foi rejeitado por expor procedimentos operacionais. Adicionar Cloudflare, Worker ou backend para controlar cabeçalhos foi rejeitado por ampliar infraestrutura, segurança operacional e custo; na decisão inicial, `ai-catalog.json` foi rejeitado por ser opcional. A revisão de 28 de novembro de 2026 aceita uma projeção estática de compatibilidade, sem manutenção manual independente e sem anunciar recursos inexistentes. Manter apenas o caminho predecessor ou substituir o manifesto ARD canônico continua rejeitado.

## Consequences

Agentes podem descobrir conteúdo público nos três idiomas e verificar a integridade das skills sem backend, banco de dados, modelos, embeddings ou serviços pagos. O custo recorrente adicional previsto é zero e a superfície de ataque permanece composta por arquivos estáticos sem credenciais ou operações de escrita.

### Segurança e privacidade

Os contratos expõem somente conteúdo profissional já público. Eles não contêm credenciais, dados privados, endpoints autenticados, instruções de infraestrutura ou operações de escrita. Content Signals declara preferência, mas não constitui controle técnico nem garantia de cumprimento.

### FinOps

A geração usa a biblioteca padrão do Python no CI existente e a hospedagem estática já adotada. Não há recurso provisionado, serviço pago ou custo recorrente adicional previsto.

### Limitações

O GitHub Pages deve servir os media types adequados, aceitar `GET` e `HEAD` e incluir os arquivos no artefato; isso só pode ser comprovado nos novos caminhos após publicação. O repositório não controla cabeçalhos CORS por arquivo. A publicação atual retorna media types adequados e `Access-Control-Allow-Origin: *` para arquivos JSON e Markdown existentes, mas os novos caminhos exigem verificação pós-publicação.

### Manutenção e evolução

A geração e os testes acrescentam manutenção ao CI. As duas representações devem permanecer semanticamente equivalentes quanto às entradas e aos identificadores, e o catálogo de compatibilidade deve seguir seu próprio schema. Mudanças nas especificações exigirão revisão explícita da configuração, gerador, testes e desta ADR. Uma migração de domínio deve alterar a fonte canônica e regenerar os contratos em mudança própria, sem anunciar simultaneamente duas origens.
