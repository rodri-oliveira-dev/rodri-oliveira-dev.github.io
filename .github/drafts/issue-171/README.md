# Pré-publicação da issue #171

Este diretório contém as fontes editoriais e visuais do estudo de caso em revisão. A allowlist de `.github/scripts/assemble-site.py` não inclui `.github/drafts`; nenhuma página, diagrama ou matriz desta pasta entra no artefato GitHub Pages. A integração nas rotas, homepages, sitemap, WebMCP e fluxo offline depende da conclusão ou disposição formal das pendências impeditivas de #269 e #311, revisão humana e autorização de publicação. Não copiar estes arquivos para caminhos públicos apenas porque um gate local passou.

## Estado e manutenção

- Fonte factual: `docs/adr/README.md`, `docs/pwa.md`, `docs/release-workflows.md`, `docs/security/owasp-zap-findings.md`, `docs/security/domain-edge-hardening.md`, código e histórico versionado. O texto é uma síntese, não substitui ADRs ou runbooks.
- As seis imagens SVG são saídas estáticas do modelo localizado em `render_diagrams.py`; execute `python3 .github/drafts/issue-171/render_diagrams.py` após alterar o modelo. Cada imagem tem título, descrição e equivalente textual na versão editorial correspondente.
- `render_previews.py` gera três páginas HTML locais com o estilo existente de estudos de caso e `noindex`. Elas servem para revisão visual; também ficam fora da allowlist pública. As estimativas de leitura usam o contador de palavras visíveis de `render-case-study-reading.py`, a 200 palavras/minuto.
- Revisar as três versões quando mudar a topologia, o provedor cloud, um componente, controle de segurança, contrato de integração, política PWA ou decisão arquitetural relevante. Releases rotineiras, dependências e ajustes visuais isolados não exigem revisão.
- Antes de promover, conferir o estado publicado e a topologia novamente. As três rotas preferenciais são `/arquitetura/`, `/en/architecture/` e `/es/arquitectura/`. O fluxo atual de leitura offline aceita apenas `/case-studies/.../`; a promoção exige ampliar esse contrato de forma específica, testar o Service Worker e preservar os caches salvos. Os diagramas locais devem ser incluídos como assets da página salva. Não colocá-la no app shell.

## Evidências principais, revisão de 07/12/2026

| Afirmação | Evidência e estado |
| --- | --- |
| GitHub Pages estático com backend especializado | ADR 0001 Accepted; `assemble-site.py`; release 1.13.1 e `origin/main` em `94371b2` no discovery. |
| PWA e leitura offline explícita | ADRs 0002 e 0029 Accepted; `docs/pwa.md`; `sw.js`; #271 fechada. Limites de quota e suporte de plataforma permanecem. |
| GCP foi proposta, Azure adotada | ADRs 0004 e 0008 Superseded por 0009 Accepted. A ADR 0009 registra que não houve migração de dados/serviços GCP em produção. |
| Web Push público e backend Azure | #136 fechada com aceite limitado; #258 fechada com acompanhamento recorrente; código `backend/notifications-functions`, `infra/terraform`, `docs/pwa-web-push-lifecycle.md`. Não inferir entrega universal nem conformidade jurídica. |
| Domínio, Cloudflare e hardening | #202 fechada para cutover; #311 aberta com CSP Report-Only e homologação pendente; #269 aberta, 10 alertas Medium no frontend da última execução documentada. Não declarar enforcement geral nem DAST estrito aprovado. |
| Releases e governança | ADRs 0003, 0012 e 0025 Accepted; `.github/workflows`, `docs/release-workflows.md`. ADR 0034 sobre aprovação de plano binário continua Proposed. |
| Agent Readiness e WebMCP | ADR 0021 Accepted, `.well-known` e `assets/js/webmcp*.mjs`; WebMCP experimental, opcional e somente leitura. |
| Estudo Engenharia .NET | Commits `4ee191f` e `2f019dc` da branch da #336; PR #337 em rascunho. A homepage e o catálogo WebMCP ainda não incluem esse projeto, conforme descrição atual do PR. |

Não publicar dados brutos de cloud, State, IDs de inscritos, logs ou evidências de segurança não sanitizadas. A matriz acima usa apenas fontes públicas e estados verificáveis.
