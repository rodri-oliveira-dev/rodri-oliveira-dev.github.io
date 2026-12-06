# Feature #286 — experiência de gerenciamento de notificações

## Discovery e baseline

- Baseline da `main` após `git fetch origin --prune`: `3df19036383f0aa235bb57126d4dfe01b848ed83` em 05/12/2026. Os scripts locais não rastreados `homologacao-dominio*.ps1` foram preservados. A #285 já foi integrada pelo PR #315, e a #283 pelo PR #316. A #285 continua aberta administrativamente; uma segunda implementação da biblioteca editorial não é necessária.
- Produção observada em 05/12/2026: `/notificacoes/` respondeu HTTP 200 com `Last-Modified` de 04/12/2026. Isso não demonstra que a produção contenha os merges de 05/12. A comparação visual de produção com esta branch não equivale a uma comparação da mesma baseline.
- Código consultado: página `/notificacoes/`, `web-push-view.mjs`, `web-push-lifecycle.mjs`, `web-push-platform.mjs`, configuração pública, `site.js`, três homepages, testes Web Push/PWA e a especificação integrada #283/#286. ADRs pertinentes: 0002, 0005, 0006, 0007, 0022, 0029, 0030, 0032 e 0037. Os contratos de #247, consentimento 1.2.0, flags e comportamento fail-closed permanecem.
- Modern Web Guidance consultado em 05/12/2026: [HTML, disclosures](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html), [Accessibility](https://developer.chrome.com/docs/modern-web-guidance/guides/accessibility/accessibility), [Forms](https://developer.chrome.com/docs/modern-web-guidance/guides/forms/forms) e [Installing web applications](https://developer.chrome.com/docs/modern-web-guidance/guides/pwa/install-web-app). A API volátil de instalação não foi adotada. `details`/`summary` nativos são usados apenas para informação secundária; a ação de cancelamento não fica oculta por disclosure.

## Requisitos, decisões e rastreabilidade

| ID | Task | Requisito e critério de aceite | Evidência planejada |
| --- | --- | --- | --- |
| N1 | #298 | Estado e finalidade PT-BR aparecem antes da ação. Ativar exige os dois consentimentos separados e gesto. Cancelar permanece visível para inscrição gerenciável. | HTML, `test-pwa-web-push.mjs`, teste de navegador com mocks |
| N2 | #298 | Recuperação usa o contrato existente e fica acessível por resumo explícito, aberto automaticamente quando exigida. Credenciais não entram em URL, logs ou artefatos. | HTML, testes de view/lifecycle e privacidade |
| N3 | #299 | Mensagens distinguem permissão, inscrição, suporte, conectividade, disponibilidade e falhas de ativação/cancelamento/recuperação. Sucesso só após respostas e limpeza confirmadas. | Matriz abaixo, testes de estados e mocks |
| N4 | #299 | Entradas PT-BR, EN e ES identificam português brasileiro e levam à página PT-BR. Ajuda de instalação iOS aparece quando a capacidade exige app instalado. | `test-site-i18n.cjs`, Web Push e navegação |
| N5 | #286 | SEO, sitemap, revisão do shell, WebMCP, PWA e orçamentos permanecem consistentes. Nenhuma operação real ou mudança de backend/flags. | `sync-seo.py`, `pwa_revision.py`, gates locais/remotos |

Decisão: preservar a máquina de estados e o contrato da API; melhorar apenas a apresentação e passar a permissão já observada para a view. Usar disclosure HTML nativo para recuperação e ajuda secundária, mantendo cancelamento e exportação da credencial imediatamente visíveis quando aplicáveis. Alternativas rejeitadas: novo backend de status (fora de escopo), wizard de múltiplas etapas (ocultaria cancelamento), mostrar todos os campos sempre (aumenta carga visual), presumir inscrição após permissão concedida (falso sucesso), consulta automática após reconexão (pode sobrescrever estado mais recente). Nenhuma nova API Web experimental, dependência ou ADR é necessária: é uma decisão local de apresentação sob os contratos existentes.

## Matriz de estados e mensagens

| Estado observado | Mensagem principal | Ação contextual / limite |
| --- | --- | --- |
| Configuração em verificação | Verificando disponibilidade | Aguardar; sem pedido de permissão. |
| Serviço desabilitado por configuração válida | Notificações desabilitadas | Consultar privacidade; ativação fechada. |
| Configuração indisponível | Serviço temporariamente indisponível | Tentar novamente manualmente; sem ativação. |
| Dispositivo informa offline durante falha de configuração | Sem conexão para verificar | Reconectar e tentar novamente; não se afirma estado da inscrição. |
| iPhone/iPad com instalação exigida | Instalação necessária | Guia Safari/Adicionar à Tela de Início; sem prompt. |
| Navegador/contexto incompatível | Navegador incompatível | Continuar leitura sem Push. |
| Sem inscrição, permissão padrão | Você não está inscrito | Revisar dois consentimentos e ativar por gesto; navegador pode solicitar permissão. |
| Sem inscrição, permissão já concedida | Você não está inscrito | Explicar que permissão não é inscrição; ativação continua explícita. |
| Permissão negada | Permissão bloqueada | Rever ajustes do navegador/SO; nenhum prompt automático. |
| Inscrição confirmada | Inscrição confirmada | Mostrar validade; cancelar e salvar credencial de recuperação quando disponível. |
| Capacidade local perdida com registro válido | Notificações sem suporte neste contexto | Cancelar no serviço com a capacidade preservada. |
| Inscrição expirada | Consentimento expirado | Finalizar cancelamento; sem renovação automática. |
| Cancelamento remoto em curso | Cancelando notificações | Aguardar confirmação do serviço. |
| Cancelamento remoto não confirmado | Cancelamento não confirmado | Cancelar/tentar novamente com capacidade preservada; nenhum sucesso presumido. |
| Revogação remota aceita, limpeza local pendente | Revogação confirmada no serviço | Tentar limpeza local; não dizer que este navegador foi limpo. |
| Revogação e limpeza local concluídas | Cancelamento concluído | Exibir não inscrito após resposta 202 e remoção local. |
| Credencial de gerenciamento ausente | Recuperação necessária | Abrir formulário existente; exigir identificador e capacidade. |
| Falha de recuperação | Recuperação necessária | Informar novamente os dois campos; sem sucesso presumido. |
| Falha de inscrição ou de verificação | Não foi possível verificar a inscrição | Tentar verificar manualmente; sem reinscrição automática. |

O indicador `navigator.onLine === false` é apenas uma pista da plataforma. A mensagem não usa essa pista como prova de que o serviço esteja saudável ou de que a inscrição tenha sido cancelada. Estados transitórios e tardios continuam governados pela máquina de estados existente.

## Fluxos e testes

1. Sem inscrição: estado → consentimentos independentes → botão de ativação → pedido nativo somente pelo clique → resposta de registro 201 validada → gravação local → confirmação. Sem qualquer etapa confirmada, não exibir sucesso.
2. Inscrito: estado e validade → cancelar → revogação no serviço 202 → limpeza local → confirmação. Falhas preservam capacidade e ação de repetição/recuperação.
3. Sem registro gerenciável: abrir recuperação → informar dados → revogação 202 → limpeza local → confirmação. Campo de capacidade nunca é copiado para área de transferência por ação de copiar ID.
4. Validar nos testes locais e gates: SEO, i18n, Web Push com mocks, privacidade, PWA/shell, offline, WebMCP, acessibilidade, Lighthouse, segurança, responsividade e navegadores Chromium/Firefox/WebKit. Capturas antes/depois usam somente estados sintéticos. Homologação física de iOS, Android e Windows permanece separada e não exige inscrição real nesta feature.

Riscos: o serviço remoto pode não responder, e a view não pode inferir estado de assinatura a partir da permissão. `details` é funcional sem JavaScript, mas o formulário de recuperação só aparece após verificação da máquina de estados. Rollback: reverter os commits da feature, sincronizar SEO e revisão do shell, executar gates e publicar apenas pelo processo de release autorizado. O rollback não apaga inscrições ou consentimentos existentes.

## Evidência local da implementação

- `sync-seo.py` foi executado antes de cada commit que altera o site e `pwa_revision.py --write` gerou a revisão correspondente. A primeira task ocorreu em 05/12/2026 UTC, data já presente no sitemap da baseline. A segunda cruzou 00:00 UTC: `site.js` altera a entrada de notificações nas 29 URLs indexáveis, portanto todos os seus `lastmod` foram atualizados para 06/12/2026 UTC e preservados por nova execução do sincronizador. O manifest não recebeu alteração semântica.
- Testes concluídos localmente: 26 testes SEO, 41 Web Push com mocks, 4 contratos de privacidade, 41 PWA, 4 estados de cliente PWA, 8 testes de revisão do shell, 30 de release site, 6 de montagem do Pages (2 skips previstos), i18n, 6 de serviços, 13 WebMCP, 5 de política de segurança e navegação offline em Chromium. A auditoria da #285 repetiu 4 testes da biblioteca, 2 dos estudos de caso e 3 da busca, todos aprovados.
- O novo teste de navegador passou em Chromium, Firefox e WebKit: seis larguras (320, 360, 390, 768, 1024 e 1440 px), sem overflow, tecla Enter no disclosure, permissão concedida/negada, instalação exigida, ativação, cancelamento, erro remoto e recuperação com dados sintéticos. Os testes não criam inscrições reais. A navegação instalada existente passou em Chromium; os demais engines precisam do gate PWA remoto para esse cenário.
- Shell: 64 arquivos/949.664 bytes na SHA baseline e 64 arquivos/951.852 bytes nesta branch (+2.188 bytes), por contagem de bytes locais; permanece abaixo do limite de 5 MiB. Não é uma medição de transferência comprimida, LCP, CLS, TBT ou INP.
- Capturas comparáveis da SHA baseline e desta branch no Chromium headless, sem inscrição real: [`before/`](../evidence/feature-286/before/) e [`after/`](../evidence/feature-286/after/) em 390 e 1440 px. A captura `synthetic-active-390.png` usa exclusivamente fixture e resposta HTTP controlada. A produção consultada ainda servia HTML de 04/12/2026, portanto estas capturas não comprovam publicação.
- `test-responsive.cjs` e `test-accessibility-adaptations.cjs` não iniciaram no ambiente Windows por ausência de `puppeteer`; `actionlint`, `zizmor`, Lighthouse e Pa11y também não estão instalados localmente. Os gates remotos são necessários. Não houve homologação física de Safari iOS, Android, Chrome/Edge Windows ou PWA instalado.

Refs #281, #247, #286, #298 e #299.
