# 0047 — Propor Origin Trial do WebMCP no HTML estático

## Status

Proposed

## Context

O portfólio registra ferramentas WebMCP de leitura em páginas PT-BR, EN e ES-419. O registro depende de `document.modelContext.registerTool` em contexto seguro. O domínio canônico foi inscrito no Origin Trial do Chrome para que versões participantes exponham a API com suas configurações padrão. O critério P2 do Test WebMCP verifica a participação oficial no trial. [Relatório Test WebMCP](https://testwebmcp.com/scan/cmxoxfjoj000yqf4nxkmli9sz) · [WebMCP Origin Trial](https://developer.chrome.com/blog/ai-webmcp-origin-trial)

## Decision

Propor a meta `http-equiv="origin-trial"` no `<head>` das páginas que carregam o registrador, antes dos scripts. Os geradores de HTML usam a mesma configuração versionada do token público. A configuração vincula o token ao trial `WebMCP`, à origem canônica HTTPS na porta 443 e à expiração UTC declarada. A detecção existente continua decidindo se é possível registrar as ferramentas.

O cabeçalho `Origin-Trial` exigiria configuração de hospedagem ou de borda. A injeção via JavaScript acrescentaria uma etapa à inicialização e dificultaria inspecionar o token na resposta original. A meta estática integra-se ao pipeline atual do GitHub Pages e fica disponível assim que o Chrome interpreta o HTML.

## Consequences

- A configuração é editada em um lugar. Renovação e remoção regeneram as páginas, os digests de artigos, o sitemap e a revisão do PWA.
- A disponibilidade continua dependente da versão do Chrome, da origem, do estado do trial e da validade do token. Navegadores sem a API continuam a exibir o site e os recursos offline conforme a detecção existente.
- A homologação registra separadamente a validação do HTML, a ativação nativa do Chrome e o resultado de P2 após publicação. O [roteiro operacional](../specs/webmcp-origin-trial.md) descreve as verificações e a rotação.
