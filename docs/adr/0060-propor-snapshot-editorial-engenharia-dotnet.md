# ADR 0060 · Propor snapshot editorial verificado para Engenharia .NET

## Status

Proposed

## Context

O [roadmap #549](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/549) apresenta o catálogo vivo e a edição digital da mesma obra. Cada um tem fonte e calendário próprios. O repositório do livro já oferece índices versionados, identificadores estáveis de capítulos e releases específicas com dois formatos e evidência de procedência. O portfólio mantém um artefato estático, revisa alterações por PR e condiciona a publicação e os efeitos pós-release à política vigente.

Um manifesto gerado no livro daria ao mantenedor controle explícito sobre campos, mudanças de formato, retiradas e datas. Exigiria coordenar dois pipelines e manter um contrato adicional na origem. Extrair os dados públicos no portfólio permite começar com as fontes atuais, ao custo de validar formatos Markdown e tratar mudanças incompatíveis como falha de ingestão. Consulta pelo navegador tornaria catálogo e disponibilidade dependentes de rede externa e dificultaria a leitura offline e a verificação antes de publicar.

## Decision

Propor coleta somente leitura em CI, com extração determinística no portfólio e snapshot versionado. Resolver a revisão do índice por SHA completo e a edição por tag `livro-<SHA>` e evidências de release. Verificar o conjunto antes de preparar um candidato para revisão. O build consome exclusivamente o snapshot aprovado no Git. Um erro preserva a versão anterior, e conteúdo editorial efetivamente idêntico termina sem atualização.

Manter catálogo, revisões e retiradas independentes da edição oficial. Datas públicas exigem evidência pertinente ao evento. Preservar o fluxo de PR, gates e aprovação de release. O candidato de metadados não aciona deploy nem distribuição. A [SDD #549](../specs/issue-549-engenharia-dotnet-livro-vivo.md) define o contrato, as fontes, a classificação do diff e a recuperação.

A coleta diária na `main` protegida usa uma etapa somente leitura para verificar a origem e gerar o candidato. Uma segunda etapa com o token integrado propõe o diff em um único PR da branch `editorial/sync-book`. O mesmo candidato na mesma base conserva a proposta anterior. A escrita limita-se ao snapshot e aos derivados gerados, com comparação da base e lease do ref. Essa opção elimina a promoção manual de artefatos e mantém a aprovação explícita dos checks e do merge.

Usar o campo `body` das releases oficiais como fonte canônica das novidades. A seção `Novidades desta edição` é opcional e independente das informações técnicas geradas na publicação. O snapshot v2 acrescenta o Markdown validado à própria edição. O coletor compara os dados originais do PDF e EPUB, da tag e da publicação antes de admitir uma correção editorial. Edições cujas notas mudaram passam novamente pela verificação dos arquivos. O HTML e o RSS reutilizam a mesma seção e as mesmas identidades de publicação. Um manifesto ou uma cópia editorial mantida no portfólio acrescentariam outra superfície para a mesma informação.

Centralizar os downloads vigentes nas páginas do livro e manter uma capa representativa derivada de edição oficial verificável. Propor que Pages exija homologação da CSP de borda antes de distribuir o shell. O worker verifica o cabeçalho HTTP da origem canônica no momento da instalação. A meta CSP permanece como proteção do HTML, inclusive na hospedagem direta do GitHub Pages. A [ADR 0029](0029-propor-integridade-e-leitura-offline-do-pwa.md) continua como fundamento da integridade do shell.

## Consequences

A página, a descoberta e o feed podem ser produzidos com os mesmos insumos, inclusive sem acesso à origem durante o build. A equipe do portfólio precisa manter testes que detectem mudanças incompatíveis no índice e revisar correções, retiradas e troca de edição. Se os documentos atuais deixarem de fornecer dados essenciais, reavaliar um manifesto de origem com o mantenedor do livro em PR complementar autorizado. O aceite desta proposta cabe à revisão humana.

O leitor aceita snapshots v1, migrados deterministicamente com `notesMarkdown` nulo. Releases anteriores e releases com seção vazia mantêm downloads e histórico. O Markdown das novidades tem subconjunto e tamanho explícitos. Uma edição de texto fora desse contrato interrompe a sincronização e é corrigida na fonte. O workflow do livro pode gerar os cabeçalhos automaticamente. A ingestão também aceita a seção criada manualmente na release oficial.
