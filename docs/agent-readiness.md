# Contratos públicos de Agent Readiness

O portfólio publica contratos estáticos de descoberta para agentes sem adicionar backend, autenticação, telemetria ou execução remota. A identidade de domínio público fica em `.github/site-domain.json`; os metadados das skills ficam em `.github/agent-readiness.json`. Os JSONs em `.well-known` são gerados por `.github/scripts/sync-agent-readiness.py`.

## Contratos adotados

- Content Signals em `robots.txt`: `search=yes, ai-input=yes, ai-train=no`. A diretiva declara uma preferência do publicador; não impede tecnicamente a coleta nem garante cumprimento por terceiros.
- Agent Skills: formato de `SKILL.md` vigente e Discovery RFC draft v0.2.0. O índice publica cinco skills somente de leitura, com SHA-256 calculado sobre os bytes versionados.
- ARD v0.91, status Proposal, de 26 de agosto de 2026. O manifesto canônico usa `/.well-known/ard.json`. Para consumidores que ainda consultam o caminho predecessor, também é publicada a projeção `/.well-known/ai-catalog.json` no formato AI Catalog 1.0. Ambos anunciam as mesmas cinco skills públicas, com os mesmos identificadores, URLs e capacidades; o catálogo omite o `@context` específico do ARD e inclui seu próprio envelope (`specVersion`, `host`, `entries`). Referências: [ARD v0.91](https://agenticresourcediscovery.org/spec/) e [schema AI Catalog](https://github.com/ards-project/ard-spec/blob/main/spec/schemas/ai-catalog.schema.json).
- Personal Agent Protocol (Poppy) v1.0 no perfil website-only. O documento declara apenas identidade, domínio e navegação pública, sem OAuth, OIDC, sessões, registro de agentes, APIs ou autorização.

As skills públicas orientam a descoberta do portfólio, projetos, serviços, artigos e currículo em pt-BR, inglês e es-419. Skills operacionais de `.agents/skills/` e `.github/skills/` não integram o artefato público.

O audit `robots-txt` do Lighthouse 13.0.3 rejeita `Content-Signal` como diretiva desconhecida e reduz artificialmente o score SEO de todas as páginas. Enquanto o auditor não implementar a especificação, somente esse audit é excluído do Lighthouse; o threshold SEO de 95% e todos os demais audits permanecem bloqueantes. A política, o `Allow` e o sitemap são validados pelo gate dedicado de Agent Readiness.

## Geração e validação

Execute `python3 .github/scripts/sync-agent-readiness.py` após mudar a configuração ou uma skill pública. O modo `--check` detecta drift sem escrever. `test_agent_readiness.py` valida frontmatter, nomes, digests, URLs HTTPS, referências locais, consistência entre índice, ARD e AI Catalog, perfil Poppy e a política única em `robots.txt`. O assembly do Pages inclui `.well-known` por allowlist e continua excluindo os diretórios internos.

Neste checkpoint preparatório da issue #202, a configuração e os contratos derivados continuam anunciando `rodri-oliveira-dev.github.io` como domínio canônico. `rodrioliveira.com` permanece o destino planejado; sua promoção depende do cutover operacional aprovado. Este PR não altera DNS, Cloudflare ou deploy.

## Limites de validação

Localmente é possível validar conteúdo, schemas estruturais, digests, referências e presença no artefato. Após uma publicação autorizada, ainda é necessário verificar por `GET` e `HEAD` os quatro manifestos e os cinco `SKILL.md`, incluindo os Content-Types exigidos (`application/json` para os manifestos JSON e `text/markdown` ou `text/plain` para as skills). Verificar também CORS no AI Catalog e repetir o scanner da Cloudflare; a pontuação não constitui prova de conformidade.

Em 27 de novembro de 2026, verificações `HEAD` em um JSON e um Markdown já publicados neste mesmo GitHub Pages retornaram, respectivamente, `application/json` e `text/markdown`, além de `Access-Control-Allow-Origin: *`. Isso indica compatibilidade da plataforma com os requisitos, mas não comprova os novos caminhos antes da publicação. O repositório não controla esses cabeçalhos por arquivo; qualquer divergência observada depois do deploy deve permanecer documentada até uma decisão de hospedagem ou edge aprovada. Esta implementação não modifica Cloudflare nem adiciona serviço intermediário.
