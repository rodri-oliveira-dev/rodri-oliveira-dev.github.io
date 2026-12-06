# 0036 — Gerar o acervo editorial estático a partir dos catálogos existentes

## Status

Accepted

## Context

Os importadores de LinkedIn, DEV Community e Hashnode já mantêm catálogos versionados e destaques nas três homepages. Não havia uma rota para consultar o acervo inteiro. O pipeline de publicação e a identificação de novos artigos para Web Push dependem dos contratos dos importadores; uma nova camada de apresentação não deve mudar esses eventos. A biblioteca offline da ADR 0035 salva apenas estudos de caso da mesma origem.

## Decision

Adotar três rotas indexáveis e localizadas: `/publicacoes/`, `/en/publications/` e `/es/publicaciones/`. Um gerador sem rede lê os três catálogos existentes, valida URLs por plataforma, escapa metadados e renderiza a lista cronológica e os destaques das homepages. A busca opcional filtra o HTML já presente, no navegador. Os importadores continuam responsáveis por descoberta, identidade operacional e Web Push; o gerador só produz HTML. A biblioteca editorial entra no shell institucional do PWA, mas os artigos externos permanecem links online e não são oferecidos como conteúdo salvo offline. O processo de geração é chamado antes de SEO e da revisão do shell nos quatro workflows editoriais.

## Consequences

- Cada nova publicação pode alterar as três páginas de biblioteca e a homepage da sua fonte. O sitemap e a revisão do shell precisam acompanhar o HTML gerado.
- Uma publicação em plataformas diferentes permanece como entrada distinta, com atribuição explícita. Somente a mesma URL validada é deduplicada na apresentação.
- Não há backend, chamada externa no navegador, taxonomia temática ou nova dependência. O volume do shell aumenta pelas três páginas e pelos dois recursos editoriais; o orçamento existente continua obrigatório.
- Decisão aceita explicitamente pelo mantenedor em 06/12/2026, após a integração do PR #315 e confirmação da implementação na `main`. O aceite arquitetural não equivale a nova homologação física, autorização de deploy ou aprovação automática de outras ADRs.
