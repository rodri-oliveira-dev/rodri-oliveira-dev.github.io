# Aviso de privacidade do Web Push — histórico da versão 1.1.0

**Histórico:** este documento preserva a proposta 1.1.0. O aviso ativo 1.2.0 está em [`/privacidade-web-push/`](../../../privacidade-web-push/index.html), com a distinção de retenção administrativa e consentimento específico separado para possível transferência internacional. As condições de aprovação abaixo descrevem a política anterior à decisão de 01/12/2026 registrada na ADR 0025.

**Decisão humana de 29/11/2026:** a abertura pública PT-BR foi autorizada de forma condicionada em duas janelas, sem piloto individual independente. Controles de segurança, privacidade, infraestrutura, FinOps e obrigações aplicáveis precedem a release; evidências que dependem de uso real são produzidas imediatamente depois. Nenhum requisito legal é dispensado e esta autorização não constitui parecer jurídico ou declaração de conformidade.

A versão `1.1.0` reconcilia o aviso público, o frontend, o backend e o contrato de consentimento. O controlador a aprovou em 29/11/2026 para a abertura pública condicionada. Seu uso real continua bloqueado até o merge, a janela pré-abertura, os Environments protegidos e a release manual autorizada. A decisão não constitui parecer jurídico ou declaração de conformidade.

> **APROVADO PELO CONTROLADOR — USO REAL CONDICIONADO À VALIDAÇÃO OPERACIONAL**
>
> Versão documental: `1.1.0` · aprovada em 29/11/2026 · lacunas jurídicas são riscos registrados; evidências operacionais e release manual continuam bloqueantes.

O aviso público está disponível na página PT-BR `/privacidade-web-push/`, vinculada à homepage e ao fluxo de consentimento; o fragmento legado `#privacidade-web-push` aponta para o link de acesso. A disponibilidade de novas inscrições é informada na homepage, conforme os controles operacionais vigentes; o aviso público não presume que o recurso esteja habilitado ou desabilitado. A versão `1.0.0` nunca foi usada em inscrição real e permanece preservada como histórico; a mudança material para `1.1.0` é explícita. Se a revisão humana ou jurídica exigir nova mudança material, outra versão deve ser criada antes de qualquer inscrição.

## Quem controla os dados

Rodrigo de Oliveira, responsável pelo portfólio `rodri-oliveira-dev.github.io`, é o controlador dos dados tratados diretamente pelo projeto. O canal público existente para assuntos de privacidade é `rodrigodotnet@outlook.com`, já exibido na seção de contato do portfólio.

Os papéis dos fornecedores e os tratamentos próprios que realizam ainda dependem de revisão jurídica e contratual. O envio de e-mail envolve o provedor escolhido pelo remetente e o serviço Outlook/Microsoft usado pelo destinatário.

## Para que os dados serão usados

Usaremos a inscrição do titular exclusivamente para enviar uma notificação quando um novo artigo em português for efetivamente publicado no portfólio. Não haverá conta, publicidade, segmentação, venda de dados, perfil comportamental ou notificação sobre conteúdo em inglês ou espanhol.

### Teste manual restrito ao controlador

O Web Push Manual Test é uma operação administrativa separada. Somente uma inscrição pertencente ao próprio controlador pode ser designada por seu identificador opaco em Secret de um Environment protegido. Cada execução ainda exige aprovação administrativa, identidade OIDC, app role e três kill switches. A designação não altera a finalidade editorial da inscrição, não escolhe ou enumera outros titulares e não autoriza testes nos dispositivos de visitantes. O consentimento editorial `1.1.0` não será interpretado como autorização para esse teste.

A campanha de diagnóstico e seu status recebem TTL de 24 horas; depois disso deixam de ter utilidade operacional e a exclusão física ocorre de forma assíncrona. Uma cópia anterior ainda pode permanecer no backup periódico declarado por até oito horas. O payload expira em uma hora. O aceite pelo provedor não comprova exibição no dispositivo. Endpoint, chaves e capacidades não entram no workflow, nos inputs ou nos logs.

## Quais dados serão tratados

- endpoint de entrega criado pelo navegador;
- material criptográfico `p256dh` e `auth` necessário para proteger a mensagem;
- idioma `pt-BR`;
- finalidade, versão e instante UTC do consentimento;
- expiração absoluta e estado da inscrição;
- identificadores pseudonimizados, hashes das credenciais de cancelamento e metadados estritamente necessários à segurança, entrega, deduplicação e exclusão;
- logs operacionais sanitizados, que não devem conter endpoint, chaves ou credenciais.

Não solicitaremos nome, e-mail, telefone ou localização para a inscrição. Provedores e infraestrutura podem observar IP, URL, data/hora, user agent e telemetria técnica mesmo quando a aplicação não os persiste intencionalmente. Pedidos enviados pelo canal de contato conterão os dados que o titular decidir fornecer.

## Base legal proposta

A base legal proposta para a inscrição e o envio editorial é o consentimento do titular, nos termos dos arts. 7º, I, e 8º da LGPD. A permissão nativa do navegador é um controle técnico adicional e não substitui o consentimento informado apresentado pelo portfólio. O teste manual depende de autorização administrativa do próprio controlador sobre seu dispositivo, não do consentimento dos demais titulares. A adequação dessas bases e de bases eventualmente aplicáveis a segurança, atendimento de direitos e obrigações legais depende de revisão jurídica.

## Fornecedores e compartilhamentos

- GitHub Pages hospeda o site estático e pode manter registros técnicos das visitas;
- Microsoft Azure hospeda Functions, Cosmos DB, Storage, Key Vault e Log Analytics;
- o navegador escolhe o serviço de entrega, que pode ser Google/Firebase Cloud Messaging, Mozilla Push, Apple Web Push/APNs ou Microsoft WNS;
- GitHub Actions participa da publicação, do enqueue editorial privado apenas com ID de campanha e do teste manual apenas com o identificador opaco do dispositivo do controlador em Secret protegido;
- Microsoft Outlook recebe pedidos encaminhados ao canal de contato.

Os papéis contratuais, termos efetivamente aplicáveis à conta, subprocessadores e compartilhamentos de cada fornecedor ainda serão validados. Documentação pública não comprova, sozinha, a incorporação de um DPA ou mecanismo de transferência ao contrato deste projeto. O [inventário interno](processing-inventory.md) registra as evidências e lacunas atuais.

## Transferências internacionais

Cosmos DB, Function, Storage, Key Vault e Log Analytics foram declarados em `brazilsouth`, mas isso não garante que todo tratamento permaneça no Brasil. Brazil South é pareada de forma assimétrica com South Central US; essa informação não prova que cada serviço usado replica dados para a região pareada. GitHub, plano de controle e suporte da Azure, fornecedores, subprocessadores e serviços Web Push podem tratar dados no exterior. A identificação de países, papéis e mecanismo jurídico conforme os arts. 33 a 36 da LGPD e a Resolução CD/ANPD nº 19/2024 é bloqueio de produção.

O consentimento para receber artigos não será tratado como autorização genérica para qualquer transferência internacional.

## Retenção e exclusão

A inscrição expira 365 dias depois do consentimento. Atualizações operacionais não prorrogam esse prazo; renovar exige novo consentimento explícito. Inscrições revogadas ou expiradas deixam imediatamente de ser elegíveis para novos envios iniciados pelo projeto. Respostas `404` ou `410` do serviço de entrega acionam remoção segura.

Logs operacionais sob controle do projeto têm retenção declarada de 30 dias, ainda sujeita à comprovação por workspace, tabela e categoria na #156. Exclusão da base ativa não significa remoção instantânea de backups, logs gerenciados ou filas do fornecedor. A configuração declarada do Cosmos DB usa backups periódicos a cada quatro horas, retidos por oito horas. Prazos de prova de consentimento, pedidos de titulares, incidentes e eventual conservação legal dependem de decisão jurídica, devem ser limitados ao necessário e não autorizam novos envios.

## Cancelamento e direitos

O titular poderá cancelar pelo site usando uma capacidade mantida no dispositivo ou uma credencial de recuperação entregue na inscrição. A revogação efetivada impede novas entregas iniciadas pelo projeto, mas não permite recolher mensagem já entregue ou em trânsito.

Pelo canal `rodrigodotnet@outlook.com`, o titular poderá pedir confirmação, acesso, correção quando aplicável, informação sobre compartilhamentos, revogação, bloqueio, anonimização ou eliminação e exercer os demais direitos aplicáveis. A verificação será proporcional aos riscos e usará o mínimo de dados. Respostas genéricas não confirmarão a terceiros se uma inscrição existe.

A perda do dispositivo e das duas credenciais não elimina direitos, mas pode impedir a identificação segura de um registro específico sem evidência adicional. O caso será tratado manualmente, sem exigir cadastro; se não houver prova proporcional suficiente, o controlador explicará a limitação e a expiração automática continuará aplicável.

O titular também pode peticionar perante a ANPD. Nenhuma coleta pode ser ativada com texto materialmente divergente do consentimento versionado.

> **Situação em 29/11/2026:** o controlador aprovou este aviso e aceitou a abertura pública condicionada. A checklist operacional, os Environments protegidos e as confirmações exatas permanecem obrigatórios; as lacunas contratuais e de transferência registradas não são apresentadas como conformidade jurídica.
