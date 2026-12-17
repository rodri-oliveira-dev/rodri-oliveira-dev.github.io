# Revisão complementar de divulgação de informações — 17/12/2026

## Objetivo e escopo

Revisão **somente leitura do ambiente**, realizada contra a `main` no commit `7e20986f7e93787392736f495e1ed15f0aa36d2a`. Não houve consulta autenticada aos provedores, mudanças de cloud, execução de Terraform, envio Web Push ou operação produtiva.

O inventário Git recursivo identifica **928 blobs**, incluindo arquivos binários. Foram examinados integralmente os **48 ADRs**, **64 documentos Markdown** das árvores de especificações, segurança e privacidade, e **14 arquivos de configuração, implementação e workflows** priorizados pelo risco. Buscas de código foram usadas como apoio para localizar identificadores repetidos em outras áreas do repositório. O inventário não equivale à leitura do conteúdo de todos os 928 blobs, nem substitui a varredura histórica feita em 01/12/2026.

## Resultado e classificação

- **CONFIDENTIAL:** nenhum valor de credencial de alta confiança foi identificado no material examinado. Foram aplicados padrões para chaves privadas, tokens GitHub, chaves de armazenamento, SAS, GUIDs, endereços de origem e outros literais. A ausência de correspondência não comprova ausência de segredo em formato não reconhecido ou em histórico, issues, logs e artifacts não reexaminados.
- **INTERNAL:** ADRs e especificações traziam identificadores concretos de recursos, contêineres e ambientes de aprovação; uma especificação registrava identificador de versão de publicação. Alguns documentos continham pormenores operacionais e detalhes históricos de inscrições que não eram necessários para explicar a decisão arquitetural.
- **PUBLIC:** nomes de tecnologias, contratos HTTP públicos, padrões de segurança, ADRs, decisões e trade-offs devem continuar públicos. O nome de um serviço ou provedor, isoladamente, não é credencial nem vulnerabilidade.

## Tratamento proposto neste PR

1. Substituir identificadores internos em prosa dos ADRs 0040–0042 e das especificações diretamente relacionadas por placeholders semânticos, preservando a decisão, as consequências e os links técnicos.
2. Generalizar nos ADRs 0040 e 0043 alguns detalhes de inscritos e configuração administrativa, sem apagar o histórico dos aceites ou alterar os controles.
3. Remover da especificação pública o identificador concreto de uma versão de publicação, preservando a referência à execução.
4. Acrescentar ao gate de divulgação uma regra de regressão para identificadores operacionais de borda em Markdown sob `docs/`, com testes que permitem placeholders e preservam contratos executáveis.

Nenhuma dessas alterações modifica recursos, credenciais, IAM, infraestrutura, código de runtime ou o mecanismo de publicação. O PR exige os checks usuais antes de qualquer merge.

## Riscos residuais e limites

O repositório é público e os nomes necessários ao funcionamento ainda aparecem em arquivos executáveis, exemplos de infraestrutura, scripts e workflows. Alguns runbooks de operação também referenciam contratos exatos. A remoção unilateral desses valores poderia quebrar integrações ou prejudicar a recuperação; ela depende de avaliação técnica separada, conforme `docs/information-classification.md`.

As alterações editoriais na revisão atual não eliminam valores publicados em commits anteriores, issues, comentários, releases, logs, artifacts, forks e clones. O relatório de 01/12/2026 já identificou exposições históricas de categoria INTERNAL nesses meios. Não foi feita nova leitura completa de todas essas superfícies nesta revisão.

Antes de qualquer alteração funcional futura, classificar identificadores e contratos conforme a política vigente; preservar o registro privado necessário e comprovar testes de compatibilidade. Na identificação de uma credencial real, não reproduzir seu valor e seguir o processo de contenção e rotação definido na política.

## Referências

- [Política de classificação](information-classification.md)
- [Auditoria histórica de 01/12/2026](information-disclosure-audit.md)
- [Gate de divulgação](../.github/scripts/check-information-disclosure.py)
- [Testes do gate](../.github/scripts/test_information_disclosure.py)
