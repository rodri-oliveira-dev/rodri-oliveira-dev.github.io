# Auditoria da autorização operacional persistente do Web Push

**Registro histórico da política anterior, superado pela decisão direta do proprietário em 01/12/2026.** A ADR 0025 e `operational-go.json` registram a nova autorização versionada. Os comentários GO e as evidências adicionais solicitadas abaixo não são mais gates internos. As leituras técnicas e suas limitações permanecem válidas no instante em que foram feitas; esta auditoria não atesta conformidade jurídica nem testes físicos não realizados.

## Decisão humana e execução anterior

| Registro | O que demonstra | Limite |
| --- | --- | --- |
| [#155, comentário do proprietário](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/155#issuecomment-7254005737) e [PR #235](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/235) | Decisão do controlador sobre o aviso e o contrato `1.1.0`; a issue está fechada como `completed`. | O comentário não relata verificações operacionais. O arquivo de evidência citado nele não existe mais na `main`; consultar o PR histórico e confirmar que o aviso publicado ainda corresponde à decisão. |
| [#156, comentário de 29/11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/156#issuecomment-7254006128) | Registra que o fechamento da issue não dispensava a checklist. A issue está fechada como `completed`. | Declara expressamente que consultas reais de retenção, dispositivos, custos e segurança não foram executadas naquele PR. Não serve como prova de conclusão dessas verificações. O [comentário anterior](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/156#issuecomment-7207454681) também exige prova futura. |
| [#167, comentário de 29/11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/167#issuecomment-7254006489) | GO de produto condicionado, sem declaração de conformidade jurídica; a issue está fechada como `completed`. | Não é o GO operacional exigido pelo script: não contém `PRE-LAUNCH-VALIDATIONS-CONFIRMED` nem links para as três evidências. O [comentário anterior](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/167#issuecomment-7207455366) também é uma condição futura. |
| [#156, evidência parcial de 01/12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/156#issuecomment-7311961216) e [#167, revisão parcial de 01/12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/167#issuecomment-7311964625) | Comentários novos do proprietário, com links exatos, autoria e timestamps de criação/atualização iguais, registram as leituras técnicas e seus limites. | Ambos declaram expressamente que não concluem o gate nem constituem GO operacional. Não devem ser usados como únicas provas para `PRE-LAUNCH-VALIDATIONS-CONFIRMED`. |
| [Release 1.8.5, execução 46499523545](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46499523545) | O job [Authorize public Web Push activation](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46499523545/job/142133565675) passou com `ENABLE-PUBLIC-WEB-PUSH`, `PRE-LAUNCH-VALIDATIONS-CONFIRMED`, `enqueue` e `ENQUEUE`. A API registra aprovação do proprietário em `release-dev`. Terraform, diagnostics, backend, Pages, tag/release e jobs de enqueue tiveram sucesso. | Confirma a declaração e o resultado da execução anterior, não expõe as consultas ou pareceres que deram suporte à declaração. Não comprova por si só retenção efetiva, obrigações jurídicas, entrega no dispositivo nem estado atual da Azure. |
| [Release técnica 46298358048](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/actions/runs/46298358048) | Terraform, diagnostics, backend, Pages, tag/release, smoke e Easy Auth tiveram sucesso. | Web Push real ainda estava desabilitado; não demonstra abertura pública. |

O contrato de `.github/scripts/web-push-authorization.py` exige um comentário **não editado** do proprietário em cada uma das issues #155, #156 e #167, mais um comentário GO **distinto e não editado** na #167. O GO deve conter `GO`, `PRE-LAUNCH-VALIDATIONS-CONFIRMED` e as três URLs exatas em ordem no JSON. O script confere autor, URL, edição e fechamento `completed`; a revisão humana do conteúdo continua necessária. O comentário atual da #155 pode ser usado como referência documental se o proprietário reconfirmar sua correspondência com o aviso vigente. Os comentários atuais da #156 e da #167 não fornecem a comprovação operacional necessária.

## Pré-requisitos adicionais auditados

A revisão da `main` confirmou os gates de release e uma execução anterior aprovada. O preflight da próxima release precisa repetir as consultas no SHA efetivo; a execução histórica não comprova o estado atual da Azure. A aprovação humana do Environment foi registrada, mas a possibilidade de bypass administrativo exige revisão do proprietário antes de afirmar que toda execução requer aprovação.

A matriz de rastreabilidade e o inventário de tratamento registram lacunas de retenção, logs, VAPID/runtime, custos, fornecedores e transferências. As leituras abaixo foram realizadas em 01/12/2026 e representam apenas aquele instante. O resultado detalhado das consultas administrativas, inventários, configurações de alerta, custos efetivos e amostragens deve ser preservado em armazenamento privado sob controle do proprietário, com prazo de retenção aplicável. O registro histórico permanece acessível nos commits anteriores; esta sanitização não o elimina.

### Resultado agregado das leituras de 01/12/2026

- A configuração de retenção observada continha exceções em tabelas administrativas do Azure Monitor. O proprietário aceitou a exceção descrita na ADR 0025; a busca por padrões não prova ausência de todo dado pessoal ou conteúdo codificado.
- Diagnósticos e acesso da identidade de runtime foram verificados nos escopos consultados. A verificação não comprova permissões herdadas, obtenção futura de tokens, leitura atual de segredos, entrega a dispositivo ou sanitização integral dos logs.
- A configuração de Web Push e o endpoint de saúde responderam às consultas realizadas. Um preflight CORS falhou na versão então publicada; a correção presente na `main` dependia de novo deploy e homologação no navegador.
- Foram consultados orçamento, alertas e consumo. O responsável ainda precisa avaliar adequação financeira e custos após a abertura. Valores efetivos e configurações específicas permanecem em evidência restrita.
- A execução anterior de pós-release não demonstrou entrega visual. Testes físicos, cancelamento, recuperação e dispositivos efetivamente disponíveis pertencem à janela pós-abertura.

Esses resultados não substituem a revisão humana das obrigações aplicáveis. As limitações permanecem materiais para a decisão de operar o Web Push.

## Comentários a preparar pelo proprietário

Publicar somente após conferir provas reais e remover os campos entre colchetes. Não incluir identificadores de inscritos, endpoints, capacidades, chaves, IPs ou dados do State. Comentários não devem ser editados depois de publicados; se houver correção, publicar outro comentário e referenciar a versão válida.

### Evidência na #156

> Revisei a janela pré-abertura para a configuração pública vigente. Evidências sanitizadas: [links para resultados reais de retenção por workspace/tabela/categoria, logs e exceções]; [VAPID/runtime, identidades/RBAC/OIDC, antiabuso, fila e kill switches]; [custos, alertas, rollback e testes pertinentes]. Registrei as limitações e a avaliação das obrigações aplicáveis em [links]. As verificações que dependem de uso real permanecem na janela 2: [limites e plano]. Confirmo apenas os itens efetivamente verificados, sem declaração genérica de conformidade jurídica.

### Evidência separada na #167

> Revisei a decisão do aviso/consentimento `1.1.0` da #155 e as provas operacionais da #156: [URLs exatas dos comentários e demais registros]. A execução 46499523545 confirma a abertura anterior e as quatro confirmações de preflight, mas não substitui as provas detalhadas. Reavaliei [obrigações aplicáveis e resultado], [riscos residuais] e [plano da janela 2]. Esta é a evidência da revisão final; o GO operacional será publicado em comentário separado.

### GO operacional separado na #167

> GO operacional para a janela 1. PRE-LAUNCH-VALIDATIONS-CONFIRMED. Revisei as evidências abaixo, os limites registrados e o estado atual antes de manter a abertura pública. Esta confirmação não atesta os testes físicos da janela 2 nem constitui declaração genérica de conformidade jurídica. Evidências: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/155#issuecomment-7254005737 ; [URL do novo comentário #156] ; [URL do novo comentário de evidência #167].

Se a decisão da #155 tiver mudado, o proprietário deve publicar nova evidência nessa issue e substituir a primeira URL no GO e no JSON. O GO só deve ser publicado depois dos três comentários de evidência. Em seguida, preencher `operational-go.json` com `authorized: true`, `issue: 167`, `go_comment_id` e `evidence` com as três URLs, executar o script com `GITHUB_REPOSITORY` definido e revisar o PR antes de qualquer release.

Depois de salvar cada texto revisado em um arquivo local, o proprietário pode publicar os comentários nesta ordem:

```powershell
gh issue comment 156 --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --body-file .\156-evidencia.md
gh issue comment 167 --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --body-file .\167-evidencia.md
gh issue comment 167 --repo rodri-oliveira-dev/rodri-oliveira-dev.github.io --body-file .\167-go.md
```

O terceiro arquivo deve conter as URLs exatas retornadas pelos dois primeiros comandos. Antes de publicar o GO, conferir que os comentários de evidência permanecem não editados e que o estado do Environment foi revisado. Para conferir o bypass administrativo sem modificá-lo:

```powershell
gh api repos/rodri-oliveira-dev/rodri-oliveira-dev.github.io/environments/release-dev --jq .can_admins_bypass
```
