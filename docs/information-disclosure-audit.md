# Auditoria de exposição de informação — 01/12/2026

## Escopo e método

Revisão somente leitura da `main` antes da branch de hardening: arquivos versionados de documentação, ADRs, READMEs, runbooks, privacidade, exemplos de configuração, JSON/YAML/HCL, Terraform, scripts, workflows e instruções para agentes. Os documentos prioritários da solicitação foram examinados. Foram verificados padrões de alta confiança em 1.690 blobs de texto do histórico Git, sem reescrever commits. Também foram examinados metadados e corpos acessíveis pela API do GitHub: 261 issues/PRs, 1.379 comentários de issues, 254 comentários de revisão, 16 releases, metadados de 469 artefatos e logs de duas execuções recentes. A análise de logs foi feita em memória, com saída somente agregada.

Issues abertas #228 e #255 tratam de hardening de release e DAST, respectivamente; não foi encontrada issue aberta dedicada a esta política. O PR aberto #261 trata da publicação editorial. Este trabalho não altera esses escopos.

## Achados classificados

| Classe | Achado | Impacto e possibilidade de exploração | Tratamento |
| --- | --- | --- | --- |
| INTERNAL | READMEs de Terraform e RBAC, runbook de CORS e ADRs continham nomes concretos de recursos, identidade e escopos do ambiente. | Auxiliam reconhecimento do ambiente; isoladamente não concedem acesso. | Substituição por placeholders semânticos nos textos revisados, preservando decisões e riscos. |
| INTERNAL | Auditoria pública do Web Push continha resultados administrativos detalhados, contagens, configuração financeira e custo efetivo. | Revela estado e padrões operacionais; exploração direta é baixa, mas o detalhe não é necessário ao relato arquitetural. | Resumo de método, conclusão e limites no documento atual. O registro anterior continua no histórico. |
| INTERNAL | Identificadores reais permanecem em Terraform, exemplos de backend, scripts, testes e configuração funcional do site. | Exposição residual de topologia. A remoção isolada quebraria contratos ou exigiria mudança funcional. | Decisão e trabalho separados; esta revisão não altera recursos, IaC, backend, URLs públicas nem contratos de release. |
| INTERNAL | Padrões de nomes de recursos apareceram em 17 comentários de issues, um comentário de revisão e sete descrições de issues/PRs. | Conteúdo histórico continua público e pode auxiliar reconhecimento. | Revisão humana contextual e eventual plano de correção próprio, sem editar registros históricos automaticamente. |
| CONFIDENTIAL | Nenhuma credencial de alta confiança foi identificada pelos padrões aplicados aos arquivos versionados, blobs históricos, corpos consultados e dois logs amostrados. | Resultado limitado aos padrões e superfícies examinados; não comprova ausência de outros segredos ou dados pessoais. | Manter secret scanning e push protection habilitados, revisão humana e resposta a incidente quando necessário. |
| PUBLIC | URLs do site, contratos de API, dados profissionais e contato publicados intencionalmente. | Publicação necessária ao portfólio. | Preservados. Eventual mudança de dados profissionais requer decisão separada do proprietário. |

## Controles e limites

O repositório continua público. GitHub Secret Scanning e Push Protection estavam habilitados na consulta; o gate existente usa zizmor para workflows. A revisão estática dos workflows não encontrou `pull_request_target`; jobs OIDC estão restritos a fluxos próprios, e o scanner novo não usa Azure nem secrets em PRs de forks. Não foi comprovado problema adicional que justificasse refatoração de CI.

O gate adicional detecta apenas padrões de alta confiança e detalhes operacionais em prosa versionada. Não interpreta contexto jurídico, não substitui revisão de PR, secret scanning nem análise de logs. Arquivos executáveis e exemplos de backend são verificados para credenciais conhecidas, mas os nomes reais usados por esses contratos são exceção de escopo, não uma autorização geral de publicação. Não há allowlist de valores; o código documenta a exclusão das skills importadas de terceiros. Falsos negativos são possíveis, inclusive valores codificados, novos formatos de token e nomes de recursos fora dos padrões conhecidos.

O conteúdo dos 469 artefatos não foi baixado nem inspecionado; somente metadados. A amostra de logs cobre duas execuções recentes, não todo o histórico do Actions. Comentários e descrições foram examinados por padrões, sem avaliação manual de cada registro. A API não oferece uma prova de ausência de cópias em forks, clones, caches e sistemas externos. A sanitização da versão atual não remove conteúdo de commits anteriores nem dessas superfícies.

## Evidências e próximos passos

O proprietário deve definir armazenamento privado, acesso mínimo, retenção e integridade para consultas administrativas, inventários, custos, amostragens de logs e registros de aprovação que precisem ser preservados. Antes de transferir ou remover a única cópia de qualquer evidência, apresentar plano de migração com relação de registros, destino, responsáveis, verificação de integridade e recuperação para aprovação. Nenhum armazenamento externo foi criado nesta revisão. As evidências de release versionadas e os registros históricos não foram excluídos.

Revisar manualmente os comentários e descrições sinalizados, além dos artefatos e logs fora da amostra, sem reproduzir valores em novos registros. Se aparecerem credenciais, chaves privadas ou dados pessoais confidenciais, comunicar tipo e localização de forma sanitizada, avaliar impacto, conter e revogar ou rotacionar conforme o caso. Preservar o histórico Git conforme decisão do proprietário; a simples edição documental não remedia uma credencial previamente exposta.
