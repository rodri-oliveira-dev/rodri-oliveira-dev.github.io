# SDD · Web Push para edições oficiais de Engenharia .NET

[Issue #561](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/561) · [ADR 0061, Proposed](../adr/0061-propor-web-push-para-edicoes-do-livro.md) · [Snapshot editorial #549](issue-549-engenharia-dotnet-livro-vivo.md)

## Escopo e baseline

O público é quem escolhe receber, neste navegador, avisos de edições oficiais do livro em PT-BR. A interface e o aviso existentes também atendem EN e ES-419. A notificação chega em português e abre `https://rodrioliveira.com/livros/engenharia-dotnet/`. A proposta usa a permissão de navegador já existente e acrescenta uma finalidade independente da de artigos e do Analytics.

Os PRs [#556](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/556) e [#557](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/557) já integram a baseline da main. As evidências de [#552](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/552), [#554](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/554) e [#555](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/555) cobrem extração, histórico, integração de RSS, CSP e PWA. A sincronização valida tag, ancestralidade, PDF/EPUB, hashes, somas e atestações oficiais antes do PR de conteúdo. O orquestrador consome o snapshot aprovado no Git e o contrato público do mesmo SHA. O fluxo de artigos segue o [contrato autoral](authorial-web-push.md).

```mermaid
flowchart LR
  Livro["Release oficial do livro"] --> Snapshot["Snapshot aprovado em PR"]
  Snapshot --> Pages["Pages e GitHub Release comprovados"]
  Pages --> Evidence["Verificador pós-release"]
  Edge["Gateway canônico e worker comprovados"] --> Evidence
  Evidence --> Coordinator["Orquestrador .NET"]
  Coordinator --> Cosmos["Baseline, campanhas e claims no Cosmos DB"]
  Cosmos --> Queue["Fila existente"]
  Queue --> Function["Function sender"]
  Preference["Preferências do navegador"] --> Edge
  Edge --> Cosmos
  Cosmos --> Function
  Function --> Push["Provedor Web Push"]
  Push --> PWA["Service Worker e página do livro"]
```

## Identidade, prova e estados

- RF-01. O snapshot `assets/data/engenharia-dotnet.v2.json` identifica o livro por `bookId` e idioma. Cada edição carrega `tag`, `sourceCommit`, `publishedAt` UTC, `status`, ativos PDF/EPUB com nome, tamanho e SHA-256, além de notas opcionais. O leitor mantém a compatibilidade v1 versionada. Eventos de publicação e retirada precisam referenciar a mesma tag e SHA. A fonte oficial é o repositório `engenharia-dotnet`. O importador aceita apenas a edição estável `livro-<SHA completo>` e verifica a procedência antes de versioná-la. O pós-release reconfirma os bytes do snapshot e do HTML por SHA, Content-Type, CSP e origem sem redirecionamento. Ele não depende da disponibilidade posterior da API do livro para reexecutar o mesmo snapshot.
- A evidência carrega apenas ID fixo, tags, instantes de publicação, disponibilidade e limite de autorização. Um capítulo ou nota não cria outro evento. A chave deriva do namespace de livro, do identificador imutável e da tag. O envelope `campaign_` mantém o formato existente da fila. A descrição, os downloads e o título não participam do cálculo. A campanha guarda título fixo e URL canônica. O histórico conserva tags inclusive após remoção, retirada, reimportação e rollback.
- A primeira observação com evidência de livro inicializa a baseline sem criar campanhas, inclusive ao migrar uma baseline de artigos no mesmo SHA/deployment. Nas rodadas posteriores uma edição disponível, ainda desconhecida, precisa ter sido publicada estritamente após a formação inicial da baseline e após o limite UTC explícito da janela autorizada. Uma publicação intermediária do portfólio com o snapshot anterior não elimina edições lançadas na origem e ainda em sincronização. A igualdade fica fora. Só entram opt-ins registrados estritamente antes da publicação oficial da edição. A edição vence sete dias depois de sua publicação oficial. Essa janela editorial vale para filas e recuperação e é diferente do TTL do payload, de até 24 horas.
- Tags observadas durante pausa tornam-se históricas. Se a pausa ocorreu durante dry-run ou sem pós-release, o limite UTC da retomada deve começar depois da pausa. Campanhas já criadas continuam pendentes até reconciliação, respeitando disponibilidade e validade, independentemente do limite de novas campanhas. Uma versão antiga sem snapshot remove a disponibilidade conhecida sem liberar reenvio. Antes de enfileirar, uma edição retirada, ausente, expirada ou com instante divergente vai para encerramento da tentativa. Antes de enviar, a Function consulta a baseline persistida.
- A criação condicional e o ETag da baseline permitem repetição após falha parcial. O livro guarda seu histórico em outro documento do mesmo container. Um orquestrador anterior pode reescrever a baseline de artigos sem afetar esse histórico. O documento usa o tipo `book-campaign`, fora da consulta do orquestrador anterior. Se uma mensagem alcançar um sender anterior, a origem desconhecida bloqueia seu processamento e a fila mantém as retentativas e o encaminhamento para a poison queue. A fila contém somente ID e, quando necessário, continuação de consulta. O fluxo existente cuida de claims, leases, backoff, desduplicação por geração, resultados incertos e recuperação. Os IDs do histórico e das campanhas permanecem como evidência não pessoal de deduplicação, sem TTL de campanha. Entregas por inscrição continuam sob a retenção existente. Campanha lógica única não implica entrega visual exatamente uma vez.

## Preferências e transporte

- RF-02. O contrato [1.0.0 do livro](../privacy/web-push/consent/book-1.0.0.md) usa `new-book-editions-pt-br` e aviso `1.4.0`. A escolha e a aceitação de possível transferência internacional são explícitas. O cadastro pode ativar artigos, livro ou ambos. A preferência do livro ausente significa desativada, inclusive em todos os documentos legados. O fluxo novo não solicita outro aceite de artigos quando o usuário acrescenta o livro.
- O cadastro inicial continua com Turnstile. As alterações na mesma inscrição usam `PATCH /api/subscriptions`, credencial local de cancelamento, Entra, chave existente da Function, rate limits e ETag. `DELETE` mantém o cancelamento global e a recuperação. A ativação de um canal não substitui nem renova o registro de entrega. A revogação remove a autorização daquele canal. Sem artigos, a inscrição usa um tipo de documento fora da consulta do sender antigo e conserva o estado que a API anterior consegue cancelar. Um opt-in concorrente com mutação não se reaplica automaticamente. O frontend nunca lê a preferência de armazenamento local como prova de consentimento.
- RF-03. O header `X-Web-Push-Book-Preferences: 1` anuncia gestão, inclusive durante pausa do livro quando a API pública está disponível. O header `X-Web-Push-Book-Click: 1` exige a flag de livro no backend. A versão 1 só é declarada após resposta do worker ativo na origem canônica. Gateway antigo omite os headers. Backend antigo rejeita o corpo novo. Worker antigo rejeita o payload com `kind: "book-edition"`.
- Antes do transporte, além dos switches de processamento, o sender verifica a finalidade, versões, revogação, instante do opt-in, capability, expiração e geração da inscrição. O ETag do documento deve sobreviver a uma atualização condicional com TTL remanescente. Isso impede que uma leitura antiga aceite revogação já persistida na fronteira do envio. Depois da verificação, ainda existe uma janela antes da aceitação do provedor. Conflitos de escrita são limitados e indisponibilidade do armazenamento impede a entrega.
- O payload v1 usa `kind: "book-edition"`, `lang: "pt-BR"`, título e corpo fixos e destino exato, sem parâmetros, fragmento ou origem alternativa. O worker valida apresentação e clique separadamente, foca uma janela que já exibe o livro ou navega uma janela da mesma origem. Na ausência, abre o destino permitido. Usa tag própria e o badge editorial existente. Nenhum download é prometido, e a PWA conserva o tratamento offline da página do livro. Artigos e mensagens administrativas mantêm seus formatos e destinos.

## Publicação, operação e rollback

O build de enqueue usa a revisão imutável do workflow também no pós-release ordinário e na reconciliação sem vínculo com uma tentativa anterior. Assim, um rollback de Pages conserva a leitura de todas as campanhas persistidas. O manifesto sela a revisão do workflow e o SHA publicado. A evidência e todos os catálogos continuam sendo lidos do SHA publicado.

- RF-04. Full, Site Only e Editorial Only chamam o mesmo pós-release. O classificador do repositório exige Full para esta alteração de backend, worker, infraestrutura e autorização. Uma sincronização futura de conteúdo segue as regras já existentes. Dry-run lê somente evidência GitHub e checkout, sem credenciais Azure, baseline, inscrições ou fila. Enqueue exige gates existentes, autorização da tentativa, release e deployment efetivos, igualdade da evidência recomputada antes de escrita e de enqueue e headers do gateway. A ausência de novo evento não autoriza `no-work` se houver trabalho durável pendente, inclusive pausado.
- NFR. A proposta reutiliza a mesma infraestrutura, identidade OIDC, fila, dados e gates. Não acrescenta RBAC, Functions, chaves, segredos, CSP, telemetria de titular, tráfego frontend ao GitHub ou automação de publicação. O custo incremental em execução vem de consultas públicas no pós-release e da confirmação condicional de consentimento, a medir quando autorizado. Logs e evidências são agregados e sanitizados conforme a [política de informação](../information-classification.md). Os artefatos de execução usam os prazos e acessos existentes.
- Seguir [o procedimento de homologação e pausa](../release-workflows.md#web-push-de-edições-oficiais-de-engenharia-net). Manter backend e gateway compatíveis durante rollback de frontend para permitir revogação. Desativar envio antes de reverter um worker capaz e respeitar expiração do provedor. Se for necessário voltar a uma API antiga, suspender o transporte do livro até restaurar a gestão por finalidade. O cancelamento global continua no fluxo compatível. A restauração de dados não deve voltar a autorizar consentimento revogado. Aplicar a epoch e o procedimento auditável de recuperação existentes quando houver incerteza.
- A primeira reconciliação autorizada em modo `enqueue` com o snapshot vigente, gate do livro desligado e corte vazio grava a baseline antes da abertura da janela. Com o livro pausado, a recuperação vinculada pode comprovar a drenagem dos artigos e registrar separadamente as pendências do livro. A prova global de ausência de trabalho continua exigindo que ambas as finalidades estejam sem pendências. Os headers do gateway do livro são exigidos antes do enqueue autorizado. A confirmação durável reaproveita a evidência revalidada antes do envio à fila.

## Matriz de aceite

| Critério | Evidência esperada em ambiente isolado |
| --- | --- |
| Identidade e primeira baseline | Testes Python do contrato e provas públicas simuladas. Fixtures .NET de primeira observação, publicação nova, reexecução, concorrência, retirada, rollback e reimportação. |
| Consentimentos independentes | Fixtures de autorização, versões, capacidade, prazo, ETag e revogação entre claim e envio. Testes de interface com livro apenas, artigos legados e escolha posterior. |
| Destino, badge e regressão | Testes do Service Worker com destino exato, URL inválida, worker da origem legada, clique e foco. Cobertura de artigos e mensagens administrativas nas suítes existentes. |
| Perfis e recuperação | Testes dos contratos dos três workflows, divergência de SHA/tag, headers e flags, dry-run, claims, no-work e confirmação de enqueue em fixtures. |
| Entrega e homologação | Gates de SEO, PWA, acessibilidade, .NET, Worker, Terraform e workflows. A CI comprova comportamento com mocks. O mantenedor homologa a plataforma e os dispositivos separadamente, mediante autorização específica. |
