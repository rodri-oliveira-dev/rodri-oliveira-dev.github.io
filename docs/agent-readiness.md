# Contratos públicos de Agent Readiness

O portfólio publica contratos estáticos de descoberta para agentes sem adicionar backend, autenticação, telemetria ou execução remota. A identidade de domínio público fica em `.github/site-domain.json`; os metadados das skills ficam em `.github/agent-readiness.json`. Os JSONs em `.well-known` são gerados por `.github/scripts/sync-agent-readiness.py`.

## Contratos adotados

- Content Signals em `robots.txt`: `search=yes, ai-input=yes, ai-train=no`. A diretiva declara uma preferência do publicador; não impede tecnicamente a coleta nem garante cumprimento por terceiros.
- Agent Skills: formato de `SKILL.md` vigente e Discovery RFC draft v0.2.0. O índice publica seis skills somente de leitura, com SHA-256 calculado sobre os bytes versionados.
- ARD 1.0 usa o modelo de entradas de AI Catalog. `/.well-known/ai-catalog.json` é o caminho preferencial para publicação e `/.well-known/ard.json` conserva o formato legado. Ambos anunciam as mesmas skills, com identificadores, URLs, capacidades e consultas equivalentes. O catálogo inclui `specVersion`, `host` e `entries`; o manifesto legado inclui `entries` e o contexto explícito em cada entrada. [ARD 1.0](https://agenticresourcediscovery.org/spec/) · [Revisões fixadas e comparação](specs/issue-591-agentic-webmcp-evolution.md#rf-01--diferenças-verificadas)
- Personal Agent Protocol (Poppy) v1.0 no perfil website-only. O documento declara apenas identidade, domínio e navegação pública, sem OAuth, OIDC, sessões, registro de agentes, APIs ou autorização.

As skills públicas orientam a descoberta do portfólio, projetos, serviços, artigos, currículo e livro em pt-BR, inglês e es-419. A skill `discover-book` aponta para as páginas localizadas de Engenharia .NET e informa que os capítulos, o guia de estudo e as edições estão em português brasileiro. O artefato público inclui as skills de `.well-known/agent-skills/`.

O audit `robots-txt` do Lighthouse 13.0.3 rejeita `Content-Signal` como diretiva desconhecida e reduz artificialmente o score SEO de todas as páginas. Enquanto o auditor não implementar a especificação, somente esse audit é excluído do Lighthouse; o threshold SEO de 95% e todos os demais audits permanecem bloqueantes. A política, o `Allow` e o sitemap são validados pelo gate dedicado de Agent Readiness.

## Geração e validação

Execute `python3 .github/scripts/sync-agent-readiness.py` após mudar a configuração ou uma skill pública. O modo `--check` detecta drift sem escrever. `test_agent_readiness.py` valida frontmatter, nomes, digests, URLs HTTPS, referências locais, consistência entre índice, ARD e AI Catalog, perfil Poppy e a política única em `robots.txt`. O assembly do Pages inclui `.well-known` por allowlist e continua excluindo os diretórios internos.

Na migração da issue #202, a configuração e os contratos derivados anunciam `rodrioliveira.com` como domínio canônico. O GitHub Pages já atende esse domínio por HTTPS; a publicação do artefato canônico depende da release protegida. Esta mudança de código não altera DNS, Cloudflare ou deploy.

## Limites de validação

Localmente é possível validar conteúdo, schemas estruturais, digests, referências e presença no artefato. Após uma publicação autorizada, verificar `GET`, `HEAD`, CORS e os tipos entregues. ARD recomenda `application/ai-catalog+json` para ambos os caminhos e exige que o consumidor aceite o documento com `entries` mesmo se o tipo entregue diferir. O índice Agent Skills e Poppy são JSON. As skills são Markdown e podem ser entregues como `text/markdown` ou `text/plain`.

Em 27 de novembro de 2026, verificações `HEAD` em um JSON e um Markdown já publicados neste mesmo GitHub Pages retornaram, respectivamente, `application/json` e `text/markdown`, além de `Access-Control-Allow-Origin: *`. Isso indica compatibilidade da plataforma com os requisitos, mas não comprova os novos caminhos antes da publicação. O repositório não controla esses cabeçalhos por arquivo; qualquer divergência observada depois do deploy deve permanecer documentada até uma decisão de hospedagem ou edge aprovada. Esta implementação não modifica Cloudflare nem adiciona serviço intermediário.
