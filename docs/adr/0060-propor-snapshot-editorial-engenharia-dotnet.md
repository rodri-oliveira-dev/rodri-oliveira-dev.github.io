# ADR 0060 · Propor snapshot editorial verificado para Engenharia .NET

## Status

Proposed

## Context

O [roadmap #549](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/549) apresenta o catálogo vivo e a edição digital da mesma obra. Cada um tem fonte e calendário próprios. O repositório do livro já oferece índices versionados, identificadores estáveis de capítulos e releases específicas com dois formatos e evidência de procedência. O portfólio mantém um artefato estático, revisa alterações por PR e condiciona a publicação e os efeitos pós-release à política vigente.

Um manifesto gerado no livro daria ao mantenedor controle explícito sobre campos, mudanças de formato, retiradas e datas. Exigiria coordenar dois pipelines e manter um contrato adicional na origem. Extrair os dados públicos no portfólio permite começar com as fontes atuais, ao custo de validar formatos Markdown e tratar mudanças incompatíveis como falha de ingestão. Consulta pelo navegador tornaria catálogo e disponibilidade dependentes de rede externa e dificultaria a leitura offline e a verificação antes de publicar.

## Decision

Propor coleta somente leitura em CI, com extração determinística no portfólio e snapshot versionado. Resolver a revisão do índice por SHA completo e a edição por tag `livro-<SHA>` e evidências de release. Verificar o conjunto antes de preparar um candidato para revisão. O build consome exclusivamente o snapshot aprovado no Git. Um erro preserva a versão anterior, e conteúdo editorial efetivamente idêntico termina sem atualização.

Manter catálogo, revisões e retiradas independentes da edição oficial. Datas públicas exigem evidência pertinente ao evento. Preservar o fluxo de PR, gates e aprovação de release. O candidato de metadados não aciona deploy nem distribuição. A [SDD #549](../specs/issue-549-engenharia-dotnet-livro-vivo.md) define o contrato, as fontes, a classificação do diff e a recuperação.

## Consequences

A página, a descoberta e o feed podem ser produzidos com os mesmos insumos, inclusive sem acesso à origem durante o build. A equipe do portfólio precisa manter testes que detectem mudanças incompatíveis no índice e revisar correções, retiradas e troca de edição. Se os documentos atuais deixarem de fornecer dados essenciais, reavaliar um manifesto de origem com o mantenedor do livro em PR complementar autorizado. O aceite desta proposta cabe à revisão humana.
