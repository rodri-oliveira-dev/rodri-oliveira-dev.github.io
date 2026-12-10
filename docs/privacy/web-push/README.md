# Governança de privacidade do Web Push

O gateway proposto para a versão 1.3.0 respeita o único ambiente produtivo já existente; a [ADR 0040](../../adr/0040-propor-gateway-edge-para-web-push.md) registra o escopo e o [runbook #365](../../specs/issue-365-edge-gateway-integrated-audit-and-runbook.md) condiciona a migração e o cancelamento dos clientes legados. Nenhum teste simulado substitui a revisão de privacidade ou a validação real antes do cutover.

**Preparação de 09/12/2026:** a migração para o gateway adiciona o contrato `1.3.0` e o aviso público correspondente, ainda com a ativação do widget bloqueada até revisão operacional e de privacidade. O par legado `1.2.0` continua aceito durante a janela de migração dos clientes PWA. A autorização histórica da [ADR 0025](../../adr/0025-harmonizar-releases-e-autorizacao-operacional.md) não aprova automaticamente o novo tratamento Cloudflare nem executa Apply, deploy ou envio.

## Sequenciamento vigente

A abertura pública permanece condicionada aos controles técnicos de segurança, consentimento, autenticação, rollback, integridade e release manual. Evidências que dependem de uso real estão na [issue #258](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/258), sem serem presumidas por este documento.

Este diretório registra o gate documental da issue [#151](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/151). Ele complementa a [ADR 0006](../../adr/0006-proteger-dados-de-inscricoes-web-push.md), sem alterar seu status `Proposed`. A [ADR 0009](../../adr/0009-adotar-azure-para-web-push-por-custo.md) permanece a referência da plataforma Azure e a [ADR 0012](../../adr/0012-controlar-publicacao-por-release-manual.md), da publicação coordenada.

## Alcance do aceite humano

O responsável pelo projeto aprovou expressamente em 26/11/2026:

- finalidade exclusiva de avisar sobre novos artigos em português;
- consentimento explícito, livre, informado e versionado, reconciliado em `1.1.0` antes de qualquer uso real;
- validade de 365 dias desde o consentimento e renovação somente por nova manifestação explícita;
- retenção de logs operacionais por 30 dias;
- cancelamento por capacidade criptográfica e credencial de recuperação;
- ausência de cadastro, publicidade, segmentação e perfil comportamental;
- minimização dos dados e uso do canal de contato já publicado no portfólio;
- mapeamento e validação das transferências internacionais;
- revisão jurídica obrigatória do aviso antes da produção.

O aceite de 26/11/2026 acima é histórico. A decisão posterior de 01/12/2026 autoriza a preparação da release de produção sob o contrato `1.2.0` e os gates técnicos, sem executar a release por si só.

## Documentos canônicos

| Documento | Responsabilidade |
| --- | --- |
| [`privacy-notice-draft.md`](privacy-notice-draft.md) | Histórico do aviso `1.1.0`; o aviso preparado `1.3.0` está na página pública PT-BR. |
| [`consent/1.3.0.md`](consent/1.3.0.md) | Contrato preparado para Cloudflare, dois consentimentos e gateway; `1.2.0` permanece aceito durante a migração. |
| [`processing-inventory.md`](processing-inventory.md) | Inventário de operações, fornecedores, localização e transferências. |
| [`retention-rights-incidents.md`](retention-rights-incidents.md) | Retenção, exclusão, capacidades, concorrência, direitos e incidentes. |
| [`roadmap-traceability.md`](roadmap-traceability.md) | Divergências atuais e requisitos para #152–#167. |
| [`api-contract.md`](api-contract.md) | Contratos, idempotência, concorrência, antiabuso e riscos residuais implementados em #152–#154. |

## Classificação usada

- **Dados pessoais:** endpoint Web Push, IP eventualmente observado por infraestrutura ou fornecedor, dados enviados em pedido de direito e qualquer elemento associável a pessoa, navegador ou instalação.
- **Identificadores pseudonimizados:** hash do endpoint, ID/partition key derivados, ID de consentimento, ID de instalação ou canal. Não são classificados como anônimos.
- **Credenciais:** capacidades de cancelamento e recuperação. O servidor conserva apenas hashes; o valor em claro pertence ao titular.
- **Segredos:** chave privada VAPID e credenciais operacionais. Não são dados do assinante, mas exigem controles reforçados.
- **Metadados operacionais:** IDs de campanha, contagens, códigos de resposta, timestamps, ETags e telemetria sanitizada. Podem se tornar dados pessoais se associados a uma inscrição ou requisição.

## Bloqueios de produção

1. Revisão jurídica da minuta, da base legal proposta, dos papéis dos agentes e dos mecanismos de transferência.
2. Validação contratual da Microsoft, GitHub e provedores Web Push; nenhuma cláusula ou mecanismo está declarado válido por estes documentos.
3. Implementação e teste de consentimento, expiração absoluta, capacidades, revogação, antiabuso, sanitização e deduplicação.
4. Adequação verificável da retenção de logs a 30 dias, incluindo exceções de tabela e logs gerenciados.
5. Definição humana/jurídica da retenção de provas de consentimento, pedidos de titulares e registros de incidentes, quando ultrapassar a necessidade operacional aprovada.
6. Budget e alertas no escopo apropriado, identidade mínima de enqueue e deduplicação persistente antes da abertura.

## Referências oficiais consultadas

Consulta realizada em 26/11/2026. A legislação e os termos dos fornecedores devem ser revalidados na revisão jurídica e antes do go-live.

- [LGPD, Lei nº 13.709/2018](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm)
- [Resolução CD/ANPD nº 19/2024, com retificação indicada pela ANPD](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024)
- [Comunicação de incidente e Resolução CD/ANPD nº 15/2024](https://www.gov.br/anpd/pt-br/canais_atendimento/agente-de-tratamento/comunicado-de-incidente-de-seguranca-cis)
- [Direitos dos titulares, ANPD](https://www.gov.br/anpd/pt-br/assuntos/titular-de-dados/direito-dos-titulares)

Estes documentos são artefatos de arquitetura e governança, não parecer jurídico nem declaração de conformidade.
> **Direção vigente em 29/11/2026:** o responsável autorizou a abertura pública em duas janelas e retirou o piloto individual como etapa obrigatória. Registros operacionais, scripts, identificadores e procedimentos de execução são mantidos fora da documentação pública.
