# #344 — Cache exato de PDFs

## Escopo

Etapa 03 do [roadmap #345](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/345). Base da branch: `3e701c14cc87bebf9411cb6b941355553707151d` (RSS #347); evidências e limitações anteriores permanecem. [ADR 0039](../adr/0039-propor-cache-exato-dos-pdfs.md) Proposed. Uma action local compartilhada por Full e Site Only preserva geração automática, preview e montagem integral do Pages. Nenhuma alteração HTML/CSS, sitemap, backend, autorização, smoke, release ou PWA.

## Inventário e fingerprint

Os três HTMLs referenciam CSS de currículo e favicon relativos; CSS atual usa fontes do sistema, sem imports. Referências absolutas /assets e /site.webmanifest resolvem no filesystem Linux quando usadas com file://, não no checkout. A implementação inclui bytes dos arquivos de referência no repositório conservadoramente, prova inexistência do caminho absoluto no runner e não considera JS desse caminho ativo. Navegação, links de download e metadados sociais/canonical não são carregamentos de renderização. SVG inline consta dos HTMLs. CSS imports/URLs literais são seguidos transitivamente; imagens/fontes locais são hashed; SVG externo de subconjunto simples é auditado. HTML/atributos, JS ativo, recursos remotos, dependências dinâmicas/escapadas ou não suportadas, symlinks e ambiente desconhecido fazem bypass, não falso hit. Gerador bloqueia downloads HTTP(S) durante renderização.

A chave resume-pdfs-v1 + SHA-256 usa JSON canônico ordenado com caminhos relativos e hashes de conteúdo, ferramentas e ambiente. Inclui action, cache, gerador, validador, versão efetiva Node/npm/Python/Poppler, Playwright 1.65.0 e Chromium 158.0.8127.18, revisão 1254, conforme [browsers.json do commit upstream a1f35e1](https://github.com/microsoft/playwright/blob/a1f35e1955976e84411f9c10358228a80b763ebe/packages/playwright-core/browsers.json), arquitetura, imagem identificada do runner, OS, versões de pacotes nativos, arquivos de fontes, configuração Fontconfig e locale/timezone. Configuração de fontes customizada desabilita o cache. No miss, conferir versão Playwright, playwright-core, versão/revisão bundled no browsers.json instalado e browser.version() observado; registrar versão Chromium no manifesto e comparar com a constante esperada no hit. Não instalar Chromium no hit. Sem imagem GitHub-hosted identificável, bypass. Se instalação mudar pacotes/fontes/fingerprint, não salvar sob chave antiga. Artigos e catálogos não referenciados não entram no fingerprint. A unidade é o conjunto dos três PDFs, como exigido pela #344; não reutilizar subconjunto.

## Confiança e fallback

Restaurar/salvar apenas em main protegida, push ou workflow_dispatch, checkout igual ao SHA do evento. PRs, inclusive internos, geram integralmente e conservam prévias. A action não solicita restore/save em PRs; o serviço GitHub permite leitura de caches da default branch a PRs em geral, logo isso não é fronteira de confidencialidade. Apenas PDFs públicos são cacheados. O escopo de gravação de cache de PR não é o da main; não usar pull_request_target para executar código de PR. Actions de cache restore/save fixadas em SHA, caminho fixo sob RUNNER_TEMP, somente três PDFs planos e manifesto. Sem restore-keys; exigir cache-hit=true e sucesso; validar conjunto exato, tipos de arquivo/links, tamanho de 10 kB a 20 MB, assinatura, hash, esquema e fingerprint. Conteúdo restaurado é tratado como não confiável; o validador Poppler existente verifica ordem em dois modos e paginação 1–3. Cache inválido elimina os três destinos e regenera. Gerar, validar, verificar tamanho/assinatura e somente então salvar. Falha de geração ou validação final bloqueia; falha exclusiva de cache gera localmente ou omite persistência. Cache imutável rejeitado não é sobrescrito; remover chave específica somente com autorização ou rotacionar versão em PR revisado. Retenção nativa GitHub e eviction, sem nova configuração. Manter main protegida: hashes não autenticam um cache criado por código malicioso com acesso à mesma ref. Sem ampliar permissões.

## Validação

CA01/02/05/06: fixtures de cache completo, miss, extra, ausente, adulterado, fingerprint divergente, link, tamanho inválido e falha semântica. CA03/04: estabilidade editorial, HTML/gerador/validador/action, recursos transitivos, adição/remoção/rename, ambiente e dependência desconhecida. CA07/08/10: contratos de workflows, escopo, preview, classificação Site Only e ausência de diff público. CA09: medir hit/miss de builds equivalentes sem publicar na #355/#356; summaries mostram preparação, restore/validação, geração e tamanho. Não alegar redução comprovada sem execução real no runner.

```bash
python3 -m unittest discover -s .github/scripts -p 'test_resume_pdf_cache.py'
python3 -m unittest discover -s .github/scripts -p 'test_site_release.py'
python3 -m unittest discover -s .github/scripts -p 'test_assemble_site.py'
node --check .github/scripts/generate-resume-pdf.mjs
git diff --check
actionlint
zizmor .github/workflows
```

Testes de integração real com cache GitHub, Poppler, Chromium e assemble-site devem usar cenário de CI não produtivo, sem PR intermediário nem deploy. A action não é elegível ao Site Only pelo classificador existente (path desconhecido); não alterar política para contornar. Rollback por revert revisado ou desabilitar cache mantendo geração integral; primeira release após mudanças de workflow requer baseline Full válida.
