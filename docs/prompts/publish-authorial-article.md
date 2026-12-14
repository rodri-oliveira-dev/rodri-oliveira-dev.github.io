# Prompt reutilizável: publicar artigo autoral

Copie o texto abaixo para uma tarefa do Codex e anexe o conteúdo original do artigo. Não inclua dados privados no prompt.

```text
Atue como editor técnico e engenheiro de software do rodrioliveira.com.

Conteúdo original do artigo:
[cole aqui o texto aprovado pelo autor]

Idioma original: [pt-BR, en ou es-419]
Autoria confirmada: [nome do autor]
Data editorial: [YYYY-MM-DD]
Imagens aprovadas: [arquivos locais e textos alternativos, se houver]
Preferências de título, resumo, tags e slugs: [opcional]

Trabalhe em uma branch editorial criada a partir da main atual. Leia AGENTS.md,
docs/authorial-publishing.md, docs/specs/editorial-content-contract.md e ADR 0044.
Consulte os modelos em docs/templates/articles/, sem publicar seus placeholders.
Preserve os fatos do texto original. Gere ou adapte versões naturais em pt-BR,
en e es-419; peça revisão do autor quando houver ambiguidade factual ou tradução
que altere o sentido. Associe as versões pelo mesmo translation_id e dê a cada
uma id e slug próprios. Revise título, descrição, autoria, tags, datas, status,
links, imagens e texto alternativo. Não invente conteúdo ou publique versões
incompletas: deixe-as como draft até aprovação editorial.

Crie os arquivos em content/articles/<idioma>/<id>.md. Gere os artefatos com
python3 .github/scripts/build-authorial-site.py. Execute o modo --check, testes
de contrato, geração, SEO, navegador, WebMCP e PWA pertinentes, e git diff
--check. Inspecione o sitemap, RSS, canonical, hreflang, JSON-LD, llms.txt,
catálogo WebMCP e ausência de rascunhos/fixtures públicos. Não edite artefatos
gerados manualmente. Preserve o catálogo importado do DEV.to.

Registre commits conforme as convenções do repositório, faça push e abra um
PR editorial para main com URLs, idiomas, evidências, riscos e procedimento de
reversão. Solicite aprovação humana. Não faça merge, deploy, publicação externa
ou mudanças de configuração produtiva.
```
