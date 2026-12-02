# OWASP ZAP DAST

O workflow [OWASP ZAP](../../.github/workflows/owasp-zap.yml) roda somente por `workflow_dispatch` ou domingo às 05:00 UTC. Não participa de release, deploy ou checks obrigatórios de PR. O disparo manual precisa escolher ao menos um alvo e usar a branch `main`; a execução semanal seleciona os três alvos e falha em High/Medium não aceitos. O modo manual padrão informa alertas, mas falhas operacionais e de cobertura sempre falham.

Os testes locais dos guardrails rodam no check existente **Site validation** em PRs, sem iniciar ZAP nem enviar tráfego aos alvos públicos.

| Alvo | Inventário e método | Limite | Efeito |
| --- | --- | ---: | --- |
| Frontend | 26 URLs indexáveis de `sitemap.xml`, `/site.webmanifest`, `/sw.js`; GET | 36 | Somente leitura no GitHub Pages |
| Backend público | `GET` e preflight `OPTIONS` para `/api/health` e `/api/web-push/config` | 12 | Somente leitura na Function publicada |
| Backend efêmero | Functions HTTP reais: health, config, registro e revogação; admin negado | 25 min de active scan, 1 thread | Dados fictícios em rede Docker interna |

O cliente passivo recusa esquema, host, porta, query, path ou método fora do inventário e não segue redirects. A origem da Function é extraída de `assets/js/web-push-config.mjs`, sem input livre, login Azure ou descoberta de recursos. A CA efêmera exportada pelo ZAP valida o certificado e o hostname da conexão interceptada pelo proxy; o arquivo fica apenas no diretório temporário. Os relatórios são gerados depois do sinal explícito de fim do probe e da drenagem da fila passiva; o runner confirma que ela está zerada. Depois da execução, a lista de requisições observadas no histórico do ZAP é comparada à lista enviada. O backend não recebe POST/DELETE público, cookies ou credenciais. Não há spider, AJAX spider nem execução de JavaScript. O frontend aceita até 34 páginas do sitemap mais dois assets PWA, no teto de 36 requisições; acima disso, o workflow falha antes do tráfego para exigir revisão do inventário.

O host DAST em `backend/notifications-functions/tests/Notifications.DastHost` recompila os handlers HTTP do projeto de produção, sem o consumidor de fila. Ele usa um repositório em memória que preserva a lógica de `CosmosSubscriptionRepository`, um double local para controle de abuso, o limitador de concorrência real, chave pública VAPID gerada em memória e negação administrativa. O Azurite atende apenas ao host de Functions na mesma pilha de rede. O preflight exige status 201 para criação e recriação após cancelamento, 202 para duplicata e cancelamento, 400 para entradas inválidas, 403 para origem negada, 401 para administração sem identidade e confirmação de egress bloqueado. A recriação comprova que o cancelamento alterou o estado em memória. O plano ZAP semeia a rota de cadastro com uma inscrição sintética válida e aplica as regras ativas com força baixa e limiar baixo, uma thread por host. As capacidades retornadas ficam somente na memória do processo de preflight; os artifacts registram apenas método, rota e status. Nenhum transporte Web Push é registrado.

As imagens ZAP, Functions e Azurite são fixadas por digest `linux/amd64` no runner. A rede `--internal` bloqueia saída dos containers após o preparo das dependências. No Linux, os containers ZAP usam o UID/GID do runner para acessar somente o diretório temporário privado. O perfil do ZAP também fica nesse diretório. Não há portas publicadas, Docker socket no scanner, volumes persistentes, Azure login, OIDC ou secrets. O contexto de trabalho remove containers e rede antes de apagar o diretório, inclusive em falha. O runner ainda precisa de Docker e .NET 10 para esse alvo; falha de preparo ou isolamento é `ERROR`.

O ZAP pode registrar tentativas sem resposta para outras origens durante suas regras ativas. O histórico conta essas entradas em `blockedExternalAttempts`, sem expor a origem. Qualquer resposta HTTP de uma origem externa gera `ERROR`; o preflight também exige que uma conexão direta a IP público falhe antes do scan. Isso preserva a evidência de tentativas enquanto verifica o bloqueio efetivo de egress.

## Relatórios e política

Cada alvo publica `manifest.json`, `requests.json`, `coverage.json`, `alerts.json`, `report.html` e `summary.md`; o consolidado publica JSON e Markdown. A retenção é de 7 dias. O ZAP produz HTML/JSON brutos apenas em diretório temporário fora do checkout, removido antes do upload. A saída é restrita a `artifacts/` no workspace ou ao diretório temporário do sistema. O sanitizador descarta corpos, headers, endpoints completos, query strings, evidência de ataque e identificadores. Os registros ativos distinguem `preflight` de `zap-active`, e o scan só conclui se o próprio ZAP obtiver 201 no cadastro sintético. Um artifact ausente, parser inválido ou cobertura incompleta gera `ERROR`. As categorias são `PASS`, `ALERTS`, `ERROR` e `SKIPPED` (apenas alvos não selecionados).

A allowlist inicial está vazia em [`owasp-zap-accepted-alerts.json`](../../scripts/security/owasp-zap-accepted-alerts.json). Cada exceção futura precisa de `ruleId`, `target`, `path` exato, `reason`, `reference`, `owner` e `expires` em UTC; wildcard, duplicata, entrada incompleta ou expirada falha. Low/Informational são sempre reportados, sem bloquear. Alertas de CSP merecem revisão manual: CSP em `<meta>` e CSP em header não são equivalentes, e as limitações do GitHub Pages não justificam supressão genérica.

## Execução e diagnóstico

1. Na `main`, abra **Actions → OWASP ZAP → Run workflow**. Selecione os alvos e opcionalmente `fail_on_alerts`. `active_scan` só ataca a pilha descartável.
2. Sem rede pública: `python3 -m unittest discover -s scripts/security -p 'test_zap_dast.py'`.
3. Para preparar o host, `dotnet restore backend/notifications-functions/tests/Notifications.DastHost/Notifications.DastHost.csproj --locked-mode` pode acessar o NuGet se o cache local estiver vazio.
4. Para o smoke local efêmero: `python3 scripts/security/zap_dast.py active --out <diretório-temporário> --sha local-check`. Revise somente artifacts sanitizados. Nunca passe uma URL pública ao subcomando ativo; ele não aceita argumento de URL.

Se o scan falhar, verifique o `status` e a mensagem segura no manifest. `ERROR` indica falta de cobertura, isolamento, ferramenta ou relatório. Não reclassifique como alerta aceito. Os relatórios são evidência inicial de DAST, não prova de ausência de falhas de autorização, SSRF, lógica de negócio, Easy Auth real ou envio Web Push.
