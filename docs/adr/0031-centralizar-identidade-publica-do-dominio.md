# Centralizar a identidade pública do domínio para a migração

## Status

Proposed

## Context

A issue #202 migra a identidade pública do portfólio para rodrioliveira.com sem trocar GitHub Pages, o endpoint Azure ou a identidade do repositório. Hoje, geradores de SEO, feed, vCards e Agent Readiness mantêm a origem pública em constantes ou em uma configuração específica. Durante a transição, a origem autorizada pelo backend pode conter o domínio antigo e o novo ao mesmo tempo. As variables SITE_PUBLIC_ORIGIN e SITE_ADDITIONAL_ORIGINS representam esse contrato de CORS e não são uma fonte apropriada para o canonical do build.

A ADR 0021 adotou uma configuração versionada para os contratos Agent Readiness. Esta proposta extrai somente os papéis de domínio para uma configuração compartilhada por geradores, preservando os metadados das skills e os artefatos publicados. As ADRs 0001, 0012 e 0025 continuam a governar hospedagem e releases.

## Decision

Propor .github/site-domain.json como fonte versionada dos papéis canonicalOrigin, legacyOrigin, hostingOrigin e migrationTargetOrigin, acompanhada de schema e validação sem dependências externas. Na preparação, os três primeiros apontam à origem GitHub Pages atual e o último ao domínio planejado. A mudança do canonical exigirá PR e validação próprios na etapa de migração SEO, sem fallback silencioso para variável de ambiente.

Os geradores Python e Node deverão ler e validar esse contrato antes de emitir URLs públicas. A configuração de Agent Readiness manterá a identidade pessoal não ligada ao host e os metadados específicos das skills; seus manifestos derivarão a origem e o domínio público do contrato comum. Os outputs atuais deverão permanecer idênticos na etapa preparatória. A identidade owner/repo, URLs históricas, plataformas editoriais externas, endpoint Azure e allowlist do backend permanecem em contratos separados.

Alternativas consideradas:

- Usar SITE_PUBLIC_ORIGIN como canonical: durante a coexistência, o valor operacional de CORS pode mudar em momento diferente do frontend e tornar o build dependente do Environment.
- Manter constantes independentes em cada gerador: perpetua drift e troca parcial de domínio.
- Publicar o destino como canonical desde a preparação: anunciaria uma origem ainda não disponível.
- Introduzir um serviço ou variável remota de identidade: acrescentaria mutabilidade e dependência sem benefício para site estático.

## Consequences

O build poderá reproduzir a identidade pública apenas a partir do commit. Uma configuração inválida ou divergente deverá falhar antes de gerar artefatos. A fase de cutover exigirá atualizar configuração, schema, artefatos e testes em conjunto; o domínio planejado não será anunciado por antecipação.

Haverá dois leitores pequenos, Python e Node, para o mesmo JSON/schema; testes de contrato em CI deverão detectar divergência. A configuração não concede autorização de redirect, destino Web Push, CORS ou alvo DAST por si só. Nenhum recurso Azure/Cloudflare, IAM, State, secret, custo recorrente, deploy ou mudança de domínio efetivo decorre desta proposta.

Esta ADR permanece Proposed até aprovação humana explícita. A integração do código e o ADR Guard não alteram seu status.

## Revisão da consolidação operacional — 04/12/2026

O domínio novo já está operacional no Pages. A identidade pública versionada em `.github/site-domain.json` passou a `https://rodrioliveira.com`; `legacyOrigin` e `hostingOrigin` identificam redirecionamento e hospedagem. A configuração efetiva do backend ainda tem origem principal legada e CORS dual. O alvo operacional é `SITE_PUBLIC_ORIGIN=https://rodrioliveira.com` e `SITE_ADDITIONAL_ORIGINS=[]`, sujeito a Plan protegido, homologação e aprovação humana. A fonte de identidade do build não substitui essas variables de segurança do runtime. Esta revisão preserva o status Proposed e o histórico preparatório acima.

## Disposição operacional — 06/12/2026

A migração foi concluída e a #202 encerrada. O mantenedor autorizou o encerramento do acompanhamento de indexação e mudança de endereço no Search Console como pendência da #311. O acompanhamento rotineiro de SEO permanece, sem afirmar indexação integral nem conclusão do processamento pelo Google sem evidência direta. A decisão não modifica os contratos de identidade e CORS nem equivale à aprovação arquitetural desta ADR, que permanece Proposed.
