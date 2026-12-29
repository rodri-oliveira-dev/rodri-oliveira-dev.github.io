# Hardening integrado de segurança na borda

Proposta parcial da [issue #515](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/515), baseada na `main` com o [PR #514](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/514). A proposta cobre o contrato de headers e a auditoria do Worker. A recuperação do DAST permanece pendente.

## Rastreabilidade

| Requisito | Diagnóstico | Entrega e aceite pendente |
| --- | --- | --- |
| RF-01 | A remoção de ACAO enumerava 47 caminhos e omitia o acervo autoral. As regras CSP de caminho exato omitiam as variantes `index.html`. A política versionada do currículo estava atrás do HTTP observado. | Política candidata, gerador, testes Node e PowerShell e verificação em navegador. A comparação do painel, os smokes após aplicação e a retirada dos alertas 10098 dependem de homologação. |
| RF-02 | O DAST público ainda esperava HTTP 200 na origem Azure direta protegida. A issue registrou HTTP 401 nessa origem e HTTP 200 no gateway, de acordo com a separação de papéis. | Pendente. Os testes locais do Worker e da Function verificam contratos de código. A cobertura e a verificação do histórico do DAST ainda não foram reconciliadas. |
| RF-03 | A issue identificou uma dependência de validação de identidade sem registro no fixture e zero requisições no relatório ativo. A causa da interrupção não foi reproduzida. | Pendente. Sem execução do scanner ativo ou alteração do host de DAST. |
| RF-04 | O frontend teve `ALERTS` e o consolidado teve `ERROR`. O relatório sanitizado identifica a regra e a rota, com evidência textual retida. | Triagem registrada. Códigos fechados de fase e testes de diagnóstico do scanner seguem pendentes. |
| RF-05 | O Worker usava `npm ci --no-audit` e dependia do Dependabot para alertas de dependências. | Gate explícito após instalação pelo lockfile, com dependências de desenvolvimento, testes positivos e negativos e resumo sanitizado. Validação local concluída. A confirmação no CI deve usar o SHA do PR. |

## Contrato proposto de borda

As seis classes CSP e as dez posições existentes mantêm a distribuição do inventário histórico. Cada classe de caminho exato ganha os aliases `index.html` correspondentes quando status e MIME indicam HTML 200. As três classes editoriais de prefixo já cobriam aliases e continuam a proteger suas respostas, inclusive os feeds XML e 404. `csp-404` mantém a regra existente, incluindo a exclusão de APIs e desafios. O catálogo PT-BR aposentado passa ao fallback genérico. O artefato de verificação de propriedade do site fica fora das classes de navegação.

O filtro `cors-html` deriva os caminhos e prefixos das classes CSP de HTML 200. A condição de MIME impede a remoção de ACAO dos feeds e demais formatos sob os mesmos prefixos. Os controles positivos têm HTTP 200, o MIME esperado e ACAO `*`. O manifest, o Service Worker e os dois 404 do catálogo aposentado conservam o escopo exato já existente. CORS da API mantém seu próprio contrato. A CSP de currículo conserva analytics após consentimento, Trusted Types e a diretiva de upgrade observada em produção.

Revisão para a aplicação autorizada e rollback no [runbook Cloudflare](../security/cloudflare-final-runbook.md#candidato-515). O snapshot de literais é comparado com a saída de `node .github/scripts/print-security-edge-rules.cjs`. Consulte a [ADR 0033](../adr/0033-preparar-politicas-de-seguranca-por-classe-de-recurso.md) e a [matriz HTTP observada](../security/issue-515-public-header-baseline.md).

## Auditoria npm

A validação sem credenciais do Worker executa `npm ci --include=dev --ignore-scripts --no-audit --no-fund` e `npm run audit:deps` antes do check e dos dry-runs. O gate reprova `moderate`, `high` e `critical`. O resumo inclui severidade e nome de pacote validado no lockfile, inclusive para achados abaixo do limiar. Erro de npm, indisponibilidade do registry, timeout ou relatório inconsistente reprovam com código de erro operacional. Nenhum relatório bruto é publicado pelo gate.

O workflow cobre PRs e pushes que alteram o Worker ou os insumos declarados e a validação de toda solicitação de publicação do Worker. A preparação de LCOV para o Sonar usa a mesma instalação pelo lockfile. O job `publish` depende da autorização, que depende da validação no mesmo run. A coleta de cobertura e o job de publicação reutilizam o resultado do gate pelo escopo de revisão, sem fazer outra consulta ao registry de advisories. A aprovação do Environment permanece exigida. Há evidência pública de propostas do Dependabot para o Worker e para o sexto root Terraform, sem confirmação pública do ciclo do manifest de Motion. [Worker #517](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/517) · [Worker #518](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/518) · [Terraform #516](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/516)

## Verificação e homologação

A validação local em Windows passou no contrato Node (7 casos), no contrato PowerShell, na fixture CSP com 32 caminhos e redirect em Chromium, Firefox e WebKit nos modos de relatório e enforcement, nos testes .NET (199), nas suites Python de SEO, domínio e política de publicação (46), nos checks RSS e SEO autoral e no Worker (30 testes na primeira rodada, ESLint, TypeScript e dry-runs do Wrangler). O npm CLI reportou zero vulnerabilidades no lockfile. O teste adicional da CLI registrou 73 de 75 linhas cobertas em subprocessos e verificou que o gate suprime diagnósticos brutos. A indisponibilidade do registry foi validada com um destino local sem serviço. Actionlint, Zizmor offline com os limiares do CI e ADR Guard 1.12.0 (59 ADRs) também passaram. Os testes locais de CSP injetam os headers em um servidor local e exercitam a política em HTTP com a diretiva de upgrade desativada na fixture. O cotejo completo do valor com a diretiva de upgrade está na matriz HTTP e no teste de contrato.

- [x] Medir a situação anterior com GET e HEAD, sem seguir redirects, e registrar status, MIME, ACAO e CSP permitidos pela política de informação.
- [x] Confirmar localmente a auditoria do lockfile e provar, com dados sintéticos, a distinção entre ausência de achados, baixo risco, bloqueio por severidade e falha operacional.
- [ ] Confirmar os checks de CI no SHA do PR, incluindo o gate npm, SonarQube, PWA, acessibilidade e SEO. Confirmar o resultado do plano Lighthouse conforme o impacto detectado.
- [ ] Obter aprovação do operador para a alteração de cabeçalhos. Conferir as expressões salvas, quota e recursos disponíveis no plano, ordem e operações. Reter apenas evidência sanitizada fora do painel.
- [ ] Repetir GET e HEAD e validar, nos três idiomas, navegação, recursos locais, PDF, cache/offline, WebMCP, analytics com consentimento e Web Push com mocks. Registrar plataforma, navegador, revisão e resultado. A validação em dispositivos reais e os fluxos reais autorizados exigem homologação.
- [ ] Concluir RF-02, RF-03 e os diagnósticos de RF-04. Confirmar cobertura e disposição dos apontamentos antes de fechar a issue. [Triagem sanitizada](../security/owasp-zap-findings.md#revisão-do-inventário-da-515--24122026)

## Riscos e rollback

A expansão afeta consumidores cross-origin de HTML. O inventário publicado identifica controles positivos, mas consumidores externos de documentos podem exigir verificação após aplicação. A origem direta mantém os cabeçalhos próprios. Um registry indisponível impede a validação do Worker até a recuperação. Revisar a causa e reexecutar a mesma validação.

Para reverter a borda após aplicação autorizada, restaurar as expressões, operações, valores e ordem das regras afetadas a partir da cópia privada prévia. Repetir GET e HEAD nos três idiomas, nos controles legíveis por máquina, nos 404 e nos redirects. Reverter alterações versionadas pontuais por revisão, preservando a auditoria npm e a política de aprovação da publicação.

## Referências consultadas

- Cloudflare, regras de resposta e limites de expressão. [Transform Rules, revisão de 18/12/2026](https://developers.cloudflare.com/rules/transform/) · [Response Header Transform Rules, revisão de 18/12/2026](https://developers.cloudflare.com/rules/transform/response-header-modification/) · [Expressões, revisão de 01/10/2026](https://developers.cloudflare.com/ruleset-engine/rules-language/expressions/#maximum-rule-expression-length)
- npm CLI v11, nível de saída, formato JSON e dependências de desenvolvimento. [npm audit](https://docs.npmjs.com/cli/v11/commands/npm-audit/)
- Segurança de workflows, governança da origem e significado dos achados. [GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use) · [Azure Functions](https://learn.microsoft.com/en-us/azure/azure-functions/functions-how-to-use-azure-function-app-settings) · [ZAP 10098](https://www.zaproxy.org/docs/alerts/10098/)

## Complemento de implementação — 28/12/2026

A [matriz HTTP pós-ajuste Cloudflare](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/515#issuecomment-8167513299) registrou 288/288 respostas em 144 caminhos, 121/121 HTML navegáveis com CSP/baseline e ausência de ACAO e 18/18 controles positivos intactos. RF-01 ainda exige disposição do 10098 no DAST final. RF-05 permanece sustentado pela evidência histórica de CI já registrada.

| Requisito | Implementação complementar | Evidência / aceite restante |
| --- | --- | --- |
| RF-02 | Inventário por papel, contrato 200/403 gateway e 401 direto, orçamento máximo 16, histórico por papel/método/rota/status | Suite offline; nova execução passiva autorizada na main |
| RF-03 | Registro do validador real no fixture, identidade fabricada válida/inválida/ausente, sementes sintéticas, isolamento preservado | Suite offline; restore/publish e ZAP ativo somente na rede interna ainda não executados |
| RF-04 | Schema 3, fases e códigos fechados, falha de cleanup sem PASS, controles de consolidação e testes negativos | Suite offline; correlacionar novo run com a triagem histórica sem alterar aceites/severidades |

Validação local: 43 testes Python de segurança passaram; diff sem erros de whitespace. Ambiente de revisão parcial sem Docker/.NET/coverage.py: build .NET, CI completo, cobertura e execução real não foram comprovados. Não foi realizado deploy, mudança de infraestrutura, scan ativo público ou envio real. Rollback: reverter o complemento em PR, sem mudar o gateway, Easy Auth, regras Cloudflare ou gates. Manter a issue aberta até CI, execução autorizada e disposição de alertas.


### Recuperação após o run 52414909052

| Superfície | Evidência sanitizada | Aceite restante |
| --- | --- | --- |
| Frontend | 55 respostas 200; ERROR na fase history | Confirmar reconciliação integral, incluindo status e multiplicidade |
| Backend público | ERROR na fase probe, zero registros validados | Confirmar contrato HTTP/CORS/headers para todos os 12 casos padrão |
| Backend isolado | ERROR na fase preflight, zero registros preservados | Confirmar identidade, registro, cancelamento, isolamento e cobertura do scanner |

O complemento preserva as falhas parciais e a classificação fechada no schema 3, corrige a interpretação de controles negativos sem JSON e restringe releituras do histórico e novas tentativas de readiness. A causa exata das falhas anteriores é indeterminada com os artifacts existentes. O aceite RF-02/03/04 ainda requer CI integral, nova execução manual autorizada e disposição dos alertas; a issue segue aberta.


### Complemento após a execução 52490975128 (29/12/2026)

| Requisito | Evidência da execução | Aceite restante |
| --- | --- | --- |
| RF-02, backend passivo | PASS; 12 requisições, cobertura completa; dois Low e dois Informational | Regressão no próximo run e disposição dos alertas |
| RF-02, frontend passivo | 55 respostas HTTP 200; 59 placeholders ultrapassaram o limite anterior de 56 | Validar tipo temporário e árvore de nós derivados do inventário, com multiplicidade real exata |
| RF-03 | 401 no caso de identidade válida antes do registro; trigger exige Function Key | Provar chave descartável por função e controle negativo sem chave, além de todos os controles de negócio e scan isolado |
| RF-04 | Diagnóstico do complemento anterior identificou as fases e contadores exatos | Correlacionar nova evidência incluindo categorias da Function Key, sem material sensível |

A correção mantém os gates e o contrato produtivo íntegros. A árvore deriva do inventário; as chaves são geradas por execução apenas no host descartável e nas duas sementes fixas de scanner. A ausência de uma captura do tipo de histórico e da camada do 401 impede atribuir uma causa única comprovada antes do novo run. CI completa e homologação real permanecem obrigatórias; não fechar #515 automaticamente.

### Complemento após a execução 52503276922 (29/12/2026)

| Requisito | Evidência da execução | Aceite restante |
| --- | --- | --- |
| RF-02, backend passivo | PASS, 12 requisições, dois Low e dois Informational já conhecidos | Preservar regressão e disposição documental. |
| RF-02, frontend passivo | 55 HTTP 200, 59 placeholders, um não reconciliado | Aceitar somente a representação de raiz vazia comprovada no código ZAP 2.17.1, no mesmo slot da raiz, e revalidar. |
| RF-03 | ALERTS, 1.954 requisições, cobertura completa, isolamento e controles de identidade/chave/negócio demonstrados | 10106 Medium permanece não aceito no scanner; mantenedor reconfirmou a dispensa exclusivamente documental, sem mudança do gate. |
| RF-04 | Consolidado ERROR por falha no histórico do frontend | Preservar diagnóstico sanitizado e distinguir tipo, papel, método, caminho e duplicata; comprovar novo consolidado. |

A correção da raiz vazia não prova a causa exata do registro rejeitado no run anterior. Nenhuma exceção de scanner, política de produção, regra de isolamento, orçamento de tráfego ou gate de severidade é alterado. Exigir CI e nova execução manual autorizada; não fechar #515 automaticamente. O resultado estrito deve continuar ALERTS (ou ERROR se houver falha) enquanto existir 10106 sem exceção.
