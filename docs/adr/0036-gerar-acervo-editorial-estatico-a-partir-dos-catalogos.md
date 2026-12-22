# 0036 — Gerar o acervo editorial estático a partir dos catálogos existentes

## Status

Accepted

## Context

Os importadores de LinkedIn, DEV Community e Hashnode já mantêm catálogos versionados e destaques nas três homepages. Não havia uma rota para consultar o acervo inteiro. O pipeline de publicação e a identificação de novos artigos para Web Push dependem dos contratos dos importadores; uma nova camada de apresentação não deve mudar esses eventos. A biblioteca offline da ADR 0035 salva apenas estudos de caso da mesma origem.

## Decision

Adotar três rotas indexáveis e localizadas: `/publicacoes/`, `/en/publications/` e `/es/publicaciones/`. Um gerador sem rede lê os três catálogos existentes, valida URLs por plataforma, escapa metadados e renderiza a lista cronológica e os destaques das homepages. A busca opcional filtra o HTML já presente, no navegador. Os importadores continuam responsáveis por descoberta, identidade operacional e Web Push; o gerador só produz HTML. A biblioteca editorial entra no shell institucional do PWA, mas os artigos externos permanecem links online e não são oferecidos como conteúdo salvo offline. O processo de geração é chamado antes de SEO e da revisão do shell nos quatro workflows editoriais.

Na revisão editorial da issue #330, a apresentação passou a selecionar artigos pelo idioma real registrado em cada entrada, independentemente da plataforma. Entradas sem idioma comprovado permanecem no catálogo como `und` e aguardam curadoria antes de aparecer no site. Os importadores acumulam histórico por URL estável; o limite de quatro entradas vale apenas para o destaque da homepage, sem teto de retenção ou de busca na biblioteca.

## Consequences

- Cada nova publicação classificada pode alterar a página de biblioteca do seu idioma e o destaque da homepage da sua fonte, quando os idiomas coincidirem. O sitemap e a revisão do shell precisam acompanhar o HTML gerado.
- Uma publicação em plataformas diferentes permanece como entrada distinta, com atribuição explícita. Somente a mesma URL validada é deduplicada na apresentação.
- Não há backend, chamada externa no navegador, taxonomia temática ou nova dependência. O volume do shell aumenta pelas três páginas e pelos dois recursos editoriais; o orçamento existente continua obrigatório.
- Decisão aceita explicitamente pelo mantenedor em 06/12/2026, após a integração do PR #315 e confirmação da implementação na `main`. O aceite arquitetural não equivale a nova homologação física, autorização de deploy ou aprovação automática de outras ADRs.
- A evolução da issue #330 preserva o status e o histórico desta ADR; ela especifica a classificação linguística e o acervo cumulativo da implementação, sem alterar a arquitetura estática nem o contrato de Web Push.

## Integração com os destaques autorais

A mudança registrada na [ADR 0044](0044-adotar-fonte-markdown-para-artigos-autorais.md#destaques-autorais-nas-homepages-em-inglês-e-espanhol) transfere a geração dos destaques de `/en/` e `/es/` ao build de Markdown. Os importadores continuam alimentando o acervo externo cumulativo e a newsletter continua gerando os destaques em português.

## Descontinuação da seção Publicações

A navegação editorial passa pelos índices autorais. O catálogo externo PT-BR é retirado e sua URL recebe o 404 do Pages, pois o acervo completo de várias plataformas não tem equivalente. As rotas EN e ES conservam os redirecionamentos para os respectivos índices autorais. Os importadores, feeds, catálogos históricos e destaques da newsletter continuam em uso. A [especificação de descontinuação](../specs/refinamentos-ux-pwa.md) registra a migração das instalações e a verificação dos contratos.
