# Modern Web Governance & Security Hardening

## Contexto, baseline e objetivo

As issues [#259](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/259) e [#269](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/269) têm critérios de aceite independentes. Baseline de código: `main`/`origin/main` em `3913a12275c03b5b12a98ed9c55cf2d58e5d982b`, consultada em 2026-12-02 (UTC), com PRs #266, #268 e #270 integrados. Branch única: `feat/modern-web-security-hardening`. A homepage pública retornou bytes iguais à baseline após o merge do PR #270; a verificação foi pontual e não substitui smoke de publicação. O último build retornado pela API de Pages era anterior, portanto não foi tomado como revisão pública.

Objetivo: adotar orientação Web contextual e política de compatibilidade, diagnosticar o frontend sem refatoração ampla, corrigir a compatibilidade PWA das homepages e triar os alertas ZAP com evidência sanitizada. Preservar HTML/CSS/JS estáticos, GitHub Pages, três idiomas, SEO, acessibilidade, WebMCP e contratos Web Push.

Fora do escopo: DNS e issue #202, Azure/Terraform/RBAC/OIDC, deploy/merge, scanners ou active scan público, dados reais, mudanças de release, alteração de thresholds, aceitação automática de risco/ADR, modernização cosmética e backend sem vulnerabilidade comprovada e correção de código isolada. Nenhum serviço ou custo recorrente novo.

## Requisitos, estratégia e rastreabilidade SDD

Estados usados: **validado na baseline**, **corrigido no candidato**, **parcial**, **pendente**, **não aplicável**, **depende de decisão humana** ou **depende de publicação/ambiente**. A evidência de PR anterior não comprova automaticamente o candidato ou o ambiente publicado.

| Requisito e origem | Evidência reutilizada / PR #270 | Estado, lacuna e mudança necessária | Aceite e teste |
| --- | --- | --- | --- |
| #259 RF01: origem e integração | PR #73 do `angular-template`; árvore oficial `GoogleChrome/modern-web-guidance@9eb7c2884b645e85d6da1731fcaa96f5146f01a6` | Documentação opcional no candidato. CLI 1.0.3 não instalada; pacote executável e dependências não auditados para execução. | Procedência/licenças/limitações em `docs/agent-skills.md`; build sem dependência externa; revisão humana. |
| #259 RF02: política Baseline e precedência | `AGENTS.md`, ADRs 0002/0029; PR #270 usa detecção progressiva para Badging/Trusted Types | Proposta ADR 0030, sem autoaceite. | Revisar política, fallback e aprovação de nova API experimental; ADR Guard e revisão humana. |
| #259 RF03: uso reproduzível | Guias oficiais e política de skills já existente | Documentado uso manual fixado e fallback sem rede/CLI. | Conferir links, SHA, licenças e exclusão do artefato Pages. |
| #259 RF04: diagnóstico frontend | PR #266 (55 critérios WCAG); PR #270 (PWA, CSP, cache, manifest, testes cross-browser) | Relatório manual no candidato; `legacy-scan` não executado após revisão de supply chain incompleta. | `docs/modern-web-guidance-audit.md` com achados, limites, comandos e backlog; nenhuma alegação de WCAG/CWV sem medição. |
| #259 RF05: metas PWA | PR #270 preservou `display: standalone`; três homepages ainda tinham apenas tag Apple | Corrigido no candidato em PT/EN/ES; revisão SHA-256 do shell gerada pelo script existente. | Uma tag genérica e uma Apple em cada homepage; teste i18n/PWA, manifest, SEO e revisão determinística; iOS/Android físicos pendentes. |
| #259 RNF01-05: supply chain, segurança, isolamento, CI e rastreabilidade | PR #270 passou 15 gates, sem backend/infra; allowlist Pages existente | Nenhum instalador ou dependência nova; validação desta branch necessária. | `git diff --check`, montagem, CI aplicável, PR draft único. |
| #269: baseline e 19 Medium | PR #268 implementou DAST; run 46795933203 em `ce81ad80` com 47 alertas; PR #270 não tria esses alertas | Artefatos sanitizados disponíveis e analisados; confiança, subregra, headers e método por ocorrência não preservados. Matriz em `docs/security/owasp-zap-findings.md`. | Cada ocorrência rastreada; decisões de risco sem supressão. Nova evidência necessária para confirmação completa. |
| #269: Low/Info e correções | PR #270 já entregou Trusted Types e DOM seguro; sem alteração de headers no Pages | Low/Info avaliados por regra; nenhuma vulnerabilidade de código adicional confirmada na evidência disponível. | Reproduzir achados com detalhe suficiente em execução autorizada; corrigir somente causa confirmada e testar. |
| #269: execução estrita nos três alvos | PR #268 mantém workflow manual/semanal, escopo e isolamento | **Depende de publicação/ambiente e de decisão humana**; execução histórica foi informativa no SHA anterior ao PR #270. | Nova execução em `main`, `fail_on_alerts=true`, cobertura completa, sem High/Medium não aceitos nem `ERROR`; manter issue aberta até cumprir. |
| #269: exceções e #202 | ADR 0028 `Proposed`; allowlist vazia | **Depende de decisão humana/infraestrutura** para headers HTTP e eventual aceitação específica; nenhuma exceção aprovada. | Registro exato e temporário com responsável/prazo, aprovação explícita; critérios futuros ligados à #202. |

## Requisitos não funcionais e riscos

- A segurança existente permanece: CSP restritiva via meta, Trusted Types, DOM seguro, contratos de Web Push, isolamento e limites do ZAP. Uma CSP via meta não equivale ao header HTTP e não suporta `frame-ancestors`.
- A plataforma Pages controla os headers HTTP observados; alterações de edge ou domínio exigem iniciativa e aprovação próprias. Uma dependência da #202 não aceita nem encerra alerta.
- O PWA usa revisão determinística do shell: alterações de HTML exigem `pwa_revision.py --write` após `sync-seo.py`; o novo worker não pode instalar shell com hash misto. PR #270 decidiu não usar Navigation Preload.
- A retenção do artifact DAST é de sete dias. O relatório por ocorrência não contém confiança, subregra, método exato nem headers; não inferir esses campos. Verificar novamente quando houver execução autorizada, sem publicar dados brutos.
- Nenhum ganho de desempenho foi atribuído à mudança das meta tags. Lighthouse do PR #270 é evidência histórica, não comparação desta branch. Dispositivos físicos, leitores de tela e WebViews continuam pendentes.

## Ordem e critérios de aceite

1. Revalidar SHA, issues/PRs, ADRs, publicação, testes e artefatos; conservar evidência sanitizada.
2. Documentar procedência/compatibilidade, propor ADR 0030 e produzir diagnóstico manual.
3. Corrigir as três metas, sincronizar SEO, regenerar/verificar a revisão do PWA e testar o candidato.
4. Triar as 47 ocorrências por alvo/regra/rota, registrar risco residual e dependências sem aprovar exceções.
5. Abrir um PR draft com `Refs #259` e `Refs #269`, sem merge/deploy/fechamento automático.

Aceite da #259 requer revisão da integração documental, diagnóstico, três metas sem duplicação, sitemap consistente e gates aplicáveis, mais aprovação humana da política quando exigida. Aceite da #269 é independente: evidência suficiente para as 19 Medium e novos alertas, tratamento das vulnerabilidades confirmadas ou exceções aprovadas e **nova execução estrita dos três alvos** após publicação apropriada. Até lá, a #269 permanece aberta. A matriz de ocorrências e a decisão por regra estão em `docs/security/owasp-zap-findings.md`; os resultados efetivamente executados e o impacto no artefato serão registrados no PR.
