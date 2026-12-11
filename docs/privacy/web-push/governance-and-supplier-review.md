# Governança de privacidade e revisão documental dos fornecedores Web Push

Este registro preserva a revisão histórica de 02/12/2026 para o contrato 1.2.0. A seção 9 registra a revisão documental complementar de 10/12/2026 para 1.3.0; a conclusão histórica não cobre automaticamente o novo fornecedor.

| Metadado | Valor |
| --- | --- |
| Data-base | 02/12/2026 |
| Projeto | Portfólio profissional — Web Push PT-BR |
| Referência | [Issue #258](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/258) |
| Contrato de consentimento | 1.2.0 |
| Natureza | Registro técnico de governança e revisão documental preliminar |
| Status | Revisão pública realizada; validação contratual específica parcial; encerramento operacional recomendado, condicionado ao registro das pendências |
| Responsável pelo acompanhamento | Controlador do projeto |

## 1. Objetivo e limites

Registrar a revisão inicial dos fornecedores, identificar as evidências disponíveis sobre tratamento de dados, explicitar lacunas contratuais e estabelecer a continuidade da governança após a publicação. O documento subsidia o encerramento da auditoria operacional inicial, sem declarar conformidade integral com a LGPD, substituir parecer jurídico ou dispensar obrigações legais.

Foram confrontados os documentos versionados do projeto, os resultados sanitizados da auditoria de 02/12/2026 e as referências oficiais públicas listadas ao final. Não foram examinados os instrumentos contratuais particulares aceitos na conta, os anexos privados dos fornecedores ou seus registros internos de tratamento. A identificação de uma família contratual não comprova a incorporação de uma versão específica de DPA.

## 2. Arquitetura e delimitação do tratamento

O controlador utiliza o Web Push exclusivamente para comunicar novos artigos em português. A inscrição não exige conta, nome, e-mail ou telefone, nem é destinada a publicidade, venda de dados ou perfil comportamental. O navegador cria o endpoint e as chaves de entrega. O backend registra esses dados, os consentimentos versionados, o estado e a expiração da inscrição e os metadados necessários à operação e segurança. O serviço push selecionado pelo navegador recebe a mensagem cifrada e os metadados necessários à entrega. A cifragem do payload não torna os metadados anônimos.

O workload Azure está em Brazil South. Essa configuração não demonstra que todos os acessos, operações de suporte, planos de controle ou subprocessadores permaneçam no Brasil. O GitHub Pages atende o frontend; GitHub Actions orquestra releases e campanhas. A fila carrega somente o identificador de campanha por desenho. O Outlook é o canal de atendimento de privacidade, distinto do cadastro de inscrições.

O teste administrativo é restrito à própria inscrição do controlador e permanece desabilitado na configuração auditada. O consentimento dos visitantes não abrange essa finalidade.

## 3. Evidências operacionais disponíveis

| Controle | Evidência em 02/12/2026 | Limite da evidência |
| --- | --- | --- |
| Consentimento e direitos | Contrato 1.2.0, controles separados, cancelamento e recuperação reportados pelo controlador | Não constitui validação jurídica de todas as finalidades |
| Retenção | Logs operacionais observados: 30 dias; exceção administrativa de até 90 dias; inscrições de até 365 dias previstas | Não comprova retenção de todos os fornecedores nem eliminação física imediata |
| Sanitização | Varredura heurística de aproximadamente 64,9 mil registros sem os padrões de credenciais/endpoints pesquisados | Não é demonstração de ausência absoluta de dados pessoais ou segredos |
| IAM | Cinco aplicações OIDC sem secrets/certificados cadastrados; Custom Roles conformes à baseline; App Role do Coordinator conforme | Atribuições transitivas não integralmente auditadas |
| Proteção de releases | Bypass administrativo desabilitado em `release-dev` e `terraform-dev`; somente `main`; reviewer central preservado | Não representa teste de bypass ou de falha em produção |
| Filas e processamento | Duas filas com contador aproximado zero; dois eventos de processamento, dois sucessos reportados, zero falhas/duplicidades contabilizadas | Amostra pequena; não comprova entrega a todos os dispositivos nem exatamente uma entrega |
| Testes e rollback | 20 testes CampaignProcessor e 15 testes de política aprovados; [release 46857803597](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46857803597) com resolução/download de candidato e smoke aprovados | Não foi realizada restauração real; rollback abrange apenas pacote do backend |
| FinOps | Budget de R$ 20/mês, thresholds de 25/50/80/100%, destinatários configurados; custo reportado de cerca de R$ 0,039 | Budget não é limite rígido; recebimento real de alertas não demonstrado e transferido para rotina por decisão do controlador |

Nenhum endpoint de inscrição, chave, token, identificador privado de conta, destinatário de alerta ou linha bruta de log integra este registro. As evidências acima são as saídas agregadas da sessão de auditoria, não anexos contratuais.

## 4. Matriz de fornecedores e revisão documental

| Fornecedor | Operação / dados | Evidência pública e avaliação | Lacuna a tratar |
| --- | --- | --- | --- |
| Microsoft Azure / Entra | Functions, Cosmos DB, Storage, Key Vault, Monitor, identidades e plano de controle; dados de inscrição e metadados conforme serviço | CLI retornou `MicrosoftCustomerAgreement`, `Individual`. Product Terms MCA e DPA público em português (novembro de 2026) identificados [1–3]. Papel de operador é hipótese para tratamentos sob instruções; tratamentos próprios devem ser distinguidos. | Confirmar contrato efetivamente aceito, entidade contratante, versões aplicáveis, DPA, subprocessadores, transferências posteriores, retenção e suporte a direitos/incidentes. Não presumir cláusulas ANPD incorporadas. |
| Apple | Serviço Web Push/APNs; endpoint, payload cifrado, metadados de entrega | A documentação do Web Push padrão dispensa adesão ao Apple Developer Program [4]. Há entrega física reportada no iPhone do controlador. | Identificar termos específicos do serviço de entrega, papel, países, prazos e medidas aplicáveis. Não importar automaticamente termos de APIs nativas ou do programa de desenvolvedores. |
| Google | FCM quando selecionado pelo navegador; identificadores e metadados de entrega | A documentação Firebase descreve FCM global e retenção de Firebase Installation IDs, com remoção dos sistemas ativos e backups em até 180 dias após solicitação de exclusão por API [5]. | A política documentada para clientes Firebase não comprova a mesma relação contratual nem a mesma regra de retenção para o Web Push padrão deste site. Confirmar alcance, papel e mecanismo. |
| Mozilla | Firefox Web Push; identificadores e metadados de rede | A Mozilla informa uso de serviço próprio, integração com mensageria Google no Android e conservação de IP por 90 dias [6]. | Confirmar países, termos, papéis, demais prazos e transferências subsequentes. A retenção do fornecedor é independente da retenção do projeto. |
| Microsoft WNS | Canal de entrega potencial em clientes compatíveis | A documentação WNS descreve canais e notificações de aplicações Windows [7]. | Confirmar uso real no contexto de navegadores, termos específicos, papel, retenção e mecanismo. Não presumir que WNS esteja coberto pelo MCA/DPA Azure. |
| GitHub | Pages e Actions; metadados de visita e operação de releases | Política de privacidade, DPA e lista de subprocessadores disponíveis [8–10]. A lista tem escopo vinculado aos serviços cobertos pelo DPA. | Confirmar plano contratado, cobertura efetiva de Pages/Actions, papéis, transferências, prazos e direitos. Não presumir cobertura empresarial no portfólio pessoal. |
| Microsoft Outlook | Atendimento de privacidade; endereço e conteúdo das solicitações | Termos públicos dos serviços de consumo Microsoft identificados [11]. | Confirmar modalidade da conta, termos efetivos, retenção de solicitações e procedimento de atendimento. Não presumir cobertura pelo DPA Azure. |

O inventário contempla fornecedores potenciais e efetivos. Não se afirma que todos tenham recebido notificações reais. A presença de um hostname na allowlist, a documentação de um navegador ou um serviço tecnicamente compatível não demonstram uso efetivo nem a aceitação de um contrato específico.

## 5. LGPD e mecanismo de transferência

A LGPD distingue a base legal do tratamento e a autorização para a transferência internacional. O art. 33, VIII, admite consentimento destacado e específico para a transferência, precedido de informação sobre sua natureza internacional e separado de outras finalidades [12]. O art. 9º do Regulamento aprovado pela Resolução CD/ANPD nº 19/2024 exige finalidade legítima e informada, hipótese legal de tratamento e mecanismo válido para a transferência, além da limitação ao necessário [13]. A coleta internacional direta e a transferência entre agentes devem ser analisadas separadamente (arts. 5º e 6º do Regulamento).

O projeto adota consentimento para a finalidade editorial e consentimento separado para a possível transferência iniciada pelo projeto. A escolha de consentimento específico não torna obrigatória, para essa mesma operação, a adoção cumulativa de cláusulas-padrão como mecanismo alternativo. Também não sana outros tratamentos ou transferências sem hipótese e mecanismo aplicáveis. Se cláusulas-padrão forem escolhidas para algum fluxo, sua adequação deverá ser verificada segundo a regulamentação vigente; não basta encontrar cláusulas estrangeiras no DPA.

| Aspecto | Avaliação |
| --- | --- |
| Especificidade e destaque | Dois controles afirmativos, desmarcados por padrão, no contrato 1.2.0 |
| Liberdade de escolha | O visitante pode utilizar o site sem receber notificações |
| Informação prévia | Aviso identifica serviços, dados, finalidade e possibilidade de tratamento fora do Brasil; detalhamento efetivo de destinos e papéis permanece parcial |
| Prova e revogação | Contrato prevê versões, instante e indicador persistido; cancelamento e recuperação reportados na auditoria |
| Transparência complementar | Necessário manter inventário, informações de compartilhamento, retenções e canal de direitos atualizados |
| Escopo não coberto automaticamente | Tratamentos próprios dos fornecedores, hospedagem, atendimento, logs administrativos e transferências posteriores exigem análise individual da base e do mecanismo quando aplicável |
| Conclusão jurídica | Controles documentais favoráveis; suficiência do consentimento e adequação de todos os fluxos não comprovadas |

## 6. Riscos residuais e plano de continuidade

As prioridades abaixo são propostas técnicas de acompanhamento, não classificação jurídica definitiva. O controlador é responsável por designar execução e aprovar as decisões. Recomenda-se iniciar a confirmação dos termos da conta e dos fluxos efetivos nos próximos 30 dias, com revisão trimestral posterior e extraordinária em caso de mudança material. Esses prazos são sugestões de governança, não prazos legais nem autorização para manter fluxo irregular.

| ID | Pendência | Prioridade | Critério de conclusão |
| --- | --- | --- | --- |
| PRIV-01 | Confirmar MCA Individual, Product Terms e DPA efetivamente aplicáveis | Alta | Registrar versão, entidade, abrangência, evidência privada e referência sanitizada |
| PRIV-02 | Mapear papéis, destinatários, países, subprocessadores e transferências posteriores por serviço e navegador | Alta | Inventário atualizado, com fluxo efetivo separado de possibilidade técnica e incertezas justificadas |
| PRIV-03 | Avaliar base legal e mecanismo por operação, inclusive logs, hospedagem e atendimento | Alta | Conclusão fundamentada por fluxo; validação especializada das lacunas relevantes |
| PRIV-04 | Reavaliar transparência, consentimento e retenções externas | Alta | Aviso e contrato coerentes com os tratamentos demonstrados; ajustes versionados quando necessários |
| PRIV-05 | Definir retenção e descarte de pedidos de direitos e evidências de consentimento após término | Média | Política fundamentada e procedimento restrito, sem coleta excessiva |
| PRIV-06 | Instituir revisão periódica, registro de incidentes e monitoramento dos termos | Média | Responsável, cadência e critérios de escalonamento definidos; registros de revisão mantidos |
| OPS-01 | Acompanhar recebimento real dos alertas de budget | Operacional | Registrar primeiro alerta legítimo recebido; investigar ausência quando evento de alerta esperado ocorrer; não produzir custo artificial |

### Condição de interrupção

Se houver evidência de obrigação indispensável não atendida, inexistência de base ou mecanismo aplicável a determinado fluxo, incidente material, ou mudança de finalidade incompatível com o consentimento, interromper o tratamento afetado até correção. Não limitar a resposta ao registro de risco. A ADR 0025 prevê a interrupção do envio aos titulares afetados quando uma obrigação legal essencial não estiver coberta. Se a segregação segura do fluxo não for demonstrável, suspender a funcionalidade afetada de forma abrangente, utilizando os controles apropriados e o procedimento de release autorizado. Kill switches de orquestração não substituem a interrupção efetiva das operações do runtime quando necessária.

### Critérios de revisão extraordinária

- Mudança de domínio/origem, fornecedor, região, arquitetura de entrega, escopo de dados ou finalidade.
- Atualização material dos contratos, regulamentação ou políticas de privacidade.
- Incidente, solicitação de titular, identificação de transferência não inventariada ou evidência de tratamento incompatível.

## 7. Disposição recomendada da issue #258

A revisão técnica e documental pública inicial foi realizada. Recomenda-se encerrar a #258 **somente como marco operacional inicial**, após registro das pendências de continuidade e decisão explícita do controlador. Não registrar como concluídas a confirmação dos instrumentos contratuais particulares, a suficiência jurídica de todos os mecanismos ou a entrega efetiva de alertas.

O fechamento administrativo não elimina a necessidade de tratar PRIV-01 a PRIV-06 e OPS-01. Recomenda-se uma issue própria de governança de privacidade com vínculo a este documento e à #258, mantendo o recebimento de alertas na rotina operacional. Se a avaliação de uma lacuna revelar obrigação legal indispensável, aplicar a condição de interrupção acima, independentemente do estado da issue.

Não foi identificada na revisão pública evidência conclusiva de infração específica; tampouco se demonstrou inexistência de infração. Não há recomendação de novo deploy apenas para registrar este documento. A decisão de continuidade não substitui validação jurídica nem autoriza descumprimento de obrigação legal.

**Registro de decisão:** proposta para aprovação do controlador. O documento não cria aprovação, altera a infraestrutura, encerra issues ou publica novas versões por si só.

## 8. Referências oficiais

Consultadas em 02/12/2026. As páginas públicas podem mudar; para prova contratual, preservar privadamente as versões efetivamente aceitas e registrar apenas referências sanitizadas no repositório.

1. Microsoft — [Microsoft Customer Agreement](https://www.microsoft.com/licensing/docs/view/Microsoft-Customer-Agreement-MCA).
2. Microsoft — [Product Terms: Azure / MCA](https://www.microsoft.com/licensing/terms/en-US/product/MicrosoftAzure/MCA).
3. Microsoft — [Data Protection Addendum, português do Brasil](https://www.microsoft.com/licensing/docs/view/Microsoft-Products-and-Services-Data-Protection-Addendum-DPA?lang=24), página de distribuição; [Service Trust Portal](https://servicetrust.microsoft.com/).
4. Apple — [Sending web push notifications in web apps and browsers](https://developer.apple.com/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers).
5. Google — [Privacy and Security in Firebase](https://firebase.google.com/support/privacy).
6. Mozilla — [Notificações Web Push no Firefox](https://support.mozilla.org/pt-BR/kb/notificacoes-web-push-firefox).
7. Microsoft — [Visão geral do WNS](https://learn.microsoft.com/pt-pt/windows/apps/develop/notifications/push-notifications/wns-overview).
8. GitHub — [General Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).
9. GitHub — [Data Protection Agreement](https://github.com/customer-terms/github-data-protection-agreement).
10. GitHub — [Subprocessors](https://docs.github.com/en/site-policy/privacy-policies/github-subprocessors).
11. Microsoft — [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement).
12. Brasil — [Lei nº 13.709/2018 (LGPD), texto compilado](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm).
13. ANPD — [Resolução CD/ANPD nº 19/2024](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024); [Transferência internacional de dados](https://www.gov.br/anpd/pt-br/assuntos/assuntos-internacionais/transferencia-internacional-de-dados).

## 9. Referências do projeto

- [ADR 0025 — Harmonizar releases e autorização operacional persistente](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0025-harmonizar-releases-e-autorizacao-operacional.md).
- [Inventário de tratamento e transferências](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/privacy/web-push/processing-inventory.md).
- [Consentimento 1.2.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/privacy/web-push/consent/1.2.0.md).
- [Aviso de privacidade Web Push](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/privacidade-web-push/index.html).
- [Política de releases e rollback](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/release-workflows.md).

## 9. Revisão complementar Cloudflare / Turnstile — 10/12/2026

Escopo: contrato 1.3.0, roadmap #357 e cutover #365. Revisão técnica de fontes públicas, não parecer jurídico nem aceite operacional. O proprietário aprovou a arquitetura e as SDDs, não a ativação pública nem a suficiência jurídica dos tratamentos.

| Aspecto | Evidência pública e limite |
| --- | --- |
| Turnstile | O adendo (18/06/2025) descreve IP, fingerprint TLS, User-Agent, Site Key e origem associada; a Cloudflare atua como operadora na proteção do site e controladora no aprimoramento da detecção de bots. Não assumir que os sinais sejam anônimos ou que o consentimento editorial legitime o tratamento próprio. |
| Workers / rede | Roteamento da API e processamento transitório de dados de inscrição/cancelamento; FAQ LGPD indica processamento de metadados de rede nos EUA e Europa. Não comprova países de todas as operações do Worker ou Turnstile. |
| Contrato | FAQ informa incorporação do DPA aos acordos Enterprise e Self-Serve. Não foram verificados os instrumentos efetivamente aplicáveis à conta Free, sua versão, entidade contratante ou anexos. |
| Retenção | O adendo não informa prazo específico para os sinais Turnstile; retenção de logs do projeto não equivale à retenção própria do fornecedor. Confirmar subprocessadores, transferências subsequentes, exclusão e direitos. |
| Transparência | Aviso 1.3.0 clarifica papéis, destinos possíveis, contato do fornecedor e incertezas. Como não há uso real demonstrado de 1.3.0 neste cutover, mantém-se o par de versões e os controles; reavaliar versionamento se houver evidência de uso anterior ou mudança material de finalidade/escopo. |

**Gate pendente antes da habilitação pública:** confirmar privadamente termos aplicáveis (incluindo DPA), papéis por operação, retenção e mecanismos/base legal de transferência e de tratamento, inclusive o processamento próprio. Registrar conclusão fundamentada e solicitar revisão especializada quando necessário; não considerar o DPA público, o consentimento específico ou o aceite arquitetural como prova suficiente. Se obrigação indispensável não puder ser comprovada, manter NO-GO para a ativação pública. Nenhum segredo, identificador privado ou contrato particular deve ser copiado para o Git.

Fontes oficiais consultadas em 10/12/2026: [Turnstile Privacy Addendum](https://www.cloudflare.com/pt-br/turnstile-privacy-policy/), [DPA Cloudflare](https://www.cloudflare.com/cloudflare-customer-dpa/), [FAQ LGPD Cloudflare](https://www.cloudflare.com/trust-hub/brazil-lgpd/) e [Resolução CD/ANPD 19/2024](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024).
