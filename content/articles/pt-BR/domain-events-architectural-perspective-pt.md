---
id: domain-events-architectural-perspective-pt
translation_id: domain-events-architectural-perspective
title: "Eventos de domínio sob a perspectiva arquitetural"
description: "Explore o papel dos eventos de domínio e de integração na arquitetura de software, dos limites de contexto à consistência distribuída e à publicação confiável."
language: pt-BR
slug: eventos-de-dominio-perspectiva-arquitetural
author: "Rodrigo de Oliveira"
tags:
  - ddd
  - domain-events
  - software-architecture
  - transactional-outbox
published_at: 2026-12-21
modified_at: 2026-12-26
status: published
original_url: "https://www.linkedin.com/pulse/eventos-de-dom%C3%ADnio-sob-perspectiva-arquitetural-rodrigo-de-oliveira-exxxf/"
cover_image: "/assets/images/articles/domain-events-architectural-perspective/cover-pt.webp"
cover_alt: "O contexto de empréstimos usa uma Transactional Outbox e um broker de eventos para comunicar contratos e financeiro. A imagem destaca consistência eventual, idempotência e governança."
---

Quando discutimos eventos de domínio sob a perspectiva do desenvolvimento de software, normalmente abordamos agregados, entidades, handlers e desacoplamento de responsabilidades.

Entretanto, quando ampliamos essa discussão para a arquitetura de software, encontramos um conjunto bastante diferente de desafios.

Deixamos de analisar apenas como os componentes de uma aplicação se relacionam e passamos a considerar como diferentes sistemas, equipes e capacidades de negócio colaboram dentro de um ecossistema tecnológico.

Nesse cenário, surgem questões relacionadas à autonomia, consistência distribuída, confiabilidade, governança de contratos, observabilidade e evolução arquitetural.

É justamente nesse ponto que conceitos como Domain-Driven Design (DDD), Domain Events, Integration Events e Event-Driven Architecture (EDA) começam a se encontrar.

Embora sejam complementares, esses conceitos não são equivalentes. Compreender suas diferenças é fundamental para evitar decisões arquiteturais que introduzam mais complexidade do que valor.

Afinal, uma arquitetura não se torna orientada a eventos simplesmente porque utiliza um message broker.

## O acontecimento de negócio como elemento arquitetural

Imagine uma instituição financeira que possui capacidades de negócio relacionadas à análise de crédito, empréstimos, contratos, desembolsos, contabilidade e comunicação com clientes.

Quando um empréstimo é aprovado, diversos processos podem ser iniciados ou preparados.

Uma abordagem tradicional poderia estabelecer integrações síncronas entre esses sistemas. O serviço de empréstimos realizaria chamadas para o serviço de contratos, que eventualmente consultaria outros componentes e desencadearia novas operações.

Essa estratégia não é necessariamente inadequada. Entretanto, dependendo da natureza do processo, pode criar uma cadeia de dependências temporais, operacionais e tecnológicas.

Uma indisponibilidade em determinado componente pode comprometer a execução de uma operação cuja responsabilidade principal pertence a outro contexto.

Ao modelarmos a aprovação do empréstimo como um acontecimento de negócio, podemos reorganizar parte dessas relações.

O contexto de empréstimos passa a comunicar que determinada aprovação ocorreu. Outros contextos, respeitando suas próprias responsabilidades e regras, podem decidir como reagir a esse acontecimento.

![Fluxo do contexto de empréstimos, que publica LoanApproved na infraestrutura de mensageria para os contextos de contratos, comunicação e auditoria.](/assets/images/articles/domain-events-architectural-perspective/01-evento-de-negocio-pt.webp)

Essa mudança não é apenas tecnológica. Ela altera a maneira como distribuímos responsabilidades, definimos dependências e compreendemos a colaboração entre capacidades de negócio.

Contudo, nem todo consumidor deve executar uma ação simplesmente porque recebeu determinado evento. A aprovação do empréstimo, por exemplo, não implica necessariamente autorização imediata para realizar o desembolso.

Cada contexto precisa interpretar os acontecimentos de acordo com suas próprias regras.

## DDD estratégico e a identificação dos limites

Antes de discutir Kafka, Pub/Sub, Azure Service Bus ou qualquer outra infraestrutura, precisamos compreender os limites do negócio.

O DDD estratégico oferece instrumentos importantes para essa análise, particularmente os conceitos de Bounded Context, Subdomain e Context Mapping.

Um Bounded Context estabelece o limite dentro do qual determinado modelo possui significado consistente.

O conceito de empréstimo pode ter representações diferentes para o contexto de contratação, para o contexto financeiro e para o contexto contábil.

Enquanto a contratação está interessada nas condições comerciais e nas etapas de formalização, a contabilidade pode estar preocupada com lançamentos, classificações e obrigações regulatórias.

Esses modelos não precisam ser idênticos.

Os eventos de integração podem estabelecer pontos explícitos de colaboração entre esses contextos, evitando que todos os sistemas compartilhem o mesmo modelo de domínio.

Técnicas como Event Storming podem ajudar na identificação dos acontecimentos relevantes, das políticas que reagem a eles e dos limites de responsabilidade.

O valor dessa atividade está em compreender o fluxo do negócio antes de transformá-lo em componentes tecnológicos.

Uma arquitetura orientada a eventos deveria nascer dessa compreensão, não da disponibilidade de um serviço de mensageria na plataforma corporativa.

## Domain Events e Integration Events: preservando os limites

Uma distinção particularmente importante para arquitetos é aquela existente entre eventos de domínio e eventos de integração.

Embora ambos possam representar o mesmo acontecimento de negócio, possuem responsabilidades, escopos e ciclos de evolução diferentes.

**Domain Events: a perspectiva interna do domínio**

Os eventos de domínio pertencem ao modelo interno de um Bounded Context. São utilizados para expressar acontecimentos relevantes e coordenar comportamentos associados ao domínio.

Seus contratos estão relacionados à linguagem e às necessidades daquele contexto. Frequentemente são processados dentro da própria aplicação, sem exigir comunicação de rede ou infraestrutura de mensageria.

Dependendo da estratégia adotada, seus handlers podem participar da mesma transação responsável pela alteração do agregado.

Como fazem parte do modelo interno, esses eventos possuem maior liberdade de evolução, desde que seus consumidores internos sejam adequadamente considerados.

**Integration Events: a perspectiva da comunicação entre contextos**

Os eventos de integração constituem contratos disponibilizados para outros contextos ou sistemas.

Sua finalidade não é expor como determinado domínio funciona internamente, mas comunicar acontecimentos relevantes para outros participantes do ecossistema.

Esses eventos são frequentemente transmitidos por mecanismos de comunicação distribuída, com processamento assíncrono e estratégias de consistência eventual.

Por possuírem consumidores potencialmente independentes, precisam considerar requisitos mais rigorosos de compatibilidade, versionamento, segurança e governança.

Um evento de domínio pode originar um evento de integração, mas não existe a obrigação de que ambos possuam uma correspondência direta.

Um contexto pode combinar diferentes acontecimentos internos para produzir um único evento externo. Também pode decidir que determinados acontecimentos jamais deverão ultrapassar seus limites.

![O agregado registra um Domain Event, encaminhado a handlers internos ou mapeado para um evento de integração na Transactional Outbox, que é publicado pelo relay por meio do broker para contextos externos.](/assets/images/articles/domain-events-architectural-perspective/02-domain-integration-events-pt.webp)

Essa separação preserva a autonomia do modelo interno.

Se publicarmos diretamente nossas estruturas de domínio em uma plataforma de mensageria, estaremos transformando decisões de implementação em contratos distribuídos.

Uma alteração aparentemente simples em um agregado poderá produzir impactos em consumidores mantidos por outras equipes.

Nesse cenário, teremos reduzido o acoplamento temporal, mas possivelmente aumentado o acoplamento semântico e evolutivo.

Por isso, a fronteira de integração deve ser tratada como uma responsabilidade arquitetural explícita.

## EDA não é sinônimo de mensageria

Event-Driven Architecture é um estilo arquitetural no qual a produção e o consumo de eventos desempenham um papel central na comunicação e na coordenação de comportamentos.

A infraestrutura de mensageria fornece mecanismos para viabilizar essa comunicação, mas não determina, por si só, o estilo arquitetural.

Podemos utilizar um broker para transmitir comandos.

Por exemplo, uma mensagem chamada GenerateLoanContract solicita que determinado consumidor execute uma ação. Mesmo sendo transmitida de maneira assíncrona, continua sendo um comando.

Já uma mensagem chamada LoanApproved comunica um acontecimento.

A diferença não está na tecnologia de transporte, mas na intenção semântica da comunicação.

Da mesma forma, podemos construir aplicações que utilizam eventos de domínio sem possuir uma arquitetura distribuída ou um broker de mensagens.

Um monólito modular pode utilizar eventos internamente para estabelecer relações entre módulos, respeitando seus limites e responsabilidades.

Isso evidencia que DDD, eventos de domínio, EDA, mensageria e microsserviços são conceitos independentes, embora possam ser combinados.

Confundi-los frequentemente leva à adoção de soluções excessivamente complexas para problemas relativamente simples.

## Consistência distribuída e seus impactos

Uma das consequências mais relevantes da comunicação assíncrona entre sistemas é a necessidade de lidar com diferentes momentos de atualização do estado.

Quando o contexto de empréstimos registra uma aprovação, os demais contextos podem não tomar conhecimento desse acontecimento imediatamente.

Durante determinado intervalo, diferentes sistemas podem apresentar informações aparentemente divergentes, embora cada um esteja consistente com seu próprio estado local.

Essa característica está associada ao conceito de consistência eventual.

Entretanto, consistência eventual não significa aceitar inconsistências indefinidamente. Tampouco é uma propriedade garantida automaticamente pela utilização de mensageria.

A convergência depende da capacidade de entregar e processar acontecimentos, recuperar falhas, tratar duplicidades e reconciliar estados quando necessário.

Também precisamos compreender quais operações realmente podem tolerar esse modelo.

Uma atualização em um dashboard analítico pode aceitar alguns minutos de atraso. Uma notificação ao cliente pode tolerar determinado intervalo de processamento.

Por outro lado, operações que envolvem movimentações financeiras exigem garantias explícitas sobre autorização, unicidade e integridade.

Uma arquitetura distribuída não elimina essas invariantes. Ela nos obriga a determinar onde e como serão garantidas.

A decisão sobre consistência deve nascer das necessidades do negócio e dos atributos de qualidade esperados, não de uma preferência tecnológica.

## Transactional Outbox e a publicação confiável

Considere um serviço que precisa persistir a aprovação de um empréstimo e publicar um evento de integração.

Uma implementação aparentemente natural seria salvar os dados e, em seguida, publicar a mensagem.

Entretanto, existe uma janela de falha entre essas duas operações.

Se a aplicação falhar depois de persistir a aprovação, mas antes de publicar a mensagem, os demais sistemas poderão nunca tomar conhecimento daquele acontecimento.

Inverter a ordem também não resolve o problema. Nesse caso, a mensagem poderia ser publicada antes que a persistência fosse concluída com sucesso.

Esse cenário é conhecido como problema de dual write.

O padrão Transactional Outbox busca resolvê-lo persistindo a alteração de negócio e o registro da mensagem de saída dentro do mesmo limite transacional.

![O Unit of Work persiste o estado do agregado e a Outbox na mesma transação; o relay publica a mensagem pelo broker para consumidores.](/assets/images/articles/domain-events-architectural-perspective/03-transactional-outbox-pt.webp)

Depois do commit, um processo independente identifica os registros pendentes e realiza a publicação.

Esse processo pode utilizar polling ou mecanismos de Change Data Capture (CDC), dependendo das características da plataforma.

O Outbox melhora significativamente a confiabilidade da publicação, mas não elimina todos os problemas associados à comunicação distribuída.

Imagine que uma mensagem seja publicada com sucesso, mas o processo responsável pela publicação falhe antes de registrar sua conclusão na Outbox.

A mensagem poderá ser publicada novamente.

Essa possibilidade nos conduz diretamente à necessidade de consumidores idempotentes.

O [estudo de caso do dotnet-observability-lab](/case-studies/dotnet-observability-lab/#decisions) mostra a Outbox junto à escrita de negócio e como a Inbox protege o consumidor quando o broker entrega a mesma mensagem novamente.

## Idempotência e garantias de entrega

Em sistemas distribuídos, precisamos considerar a possibilidade de mensagens duplicadas, atrasadas, entregues fora de ordem ou temporariamente indisponíveis.

Esses cenários não deveriam ser tratados como exceções improváveis, mas como condições operacionais previstas pela arquitetura.

Em modelos de entrega *at-least-once*, o consumidor deve estar preparado para receber a mesma mensagem mais de uma vez.

Uma operação idempotente garante que processamentos repetidos de uma mesma intenção não produzam efeitos adicionais indevidos.

No caso de um empréstimo, receber duas vezes uma mensagem relacionada à autorização de desembolso não pode resultar em duas transferências financeiras.

O padrão Inbox é uma alternativa para registrar mensagens já processadas. Quando o registro de processamento e o efeito de negócio compartilham a mesma transação, podemos evitar a repetição de determinadas alterações locais.

Para operações externas, outras garantias podem ser necessárias, como chaves de idempotência, restrições de unicidade, protocolos de confirmação e reconciliação.

A ordenação também merece atenção. Eventos relacionados ao mesmo agregado podem chegar em momentos diferentes daqueles em que foram produzidos. Estratégias de particionamento, versionamento do agregado e tratamento de eventos atrasados podem ajudar a preservar a coerência do processamento.

Também precisamos ter cuidado com promessas de processamento *exactly-once*.

Uma plataforma pode oferecer essa garantia dentro de determinado limite tecnológico, mas isso não significa que toda a operação de negócio, envolvendo bancos de dados e sistemas externos, esteja automaticamente protegida contra duplicidades.

O arquiteto precisa avaliar as garantias de ponta a ponta, não apenas as características anunciadas pelo broker.

No [estudo de caso do ReliableWebhooks](/case-studies/reliable-webhooks/#tradeoffs), um identificador estável ajuda o destinatário a reconhecer duplicatas. A decisão sobre como evitar um segundo efeito permanece no sistema que recebe o webhook.

## Coreografia ou orquestração?

Quando diferentes contextos participam de um processo distribuído, duas estratégias frequentemente aparecem: coreografia e orquestração.

Na coreografia, os participantes reagem aos acontecimentos e produzem novos eventos, sem necessariamente existir um coordenador central responsável pelo fluxo completo.

Na orquestração, um componente possui a responsabilidade explícita de coordenar as etapas do processo.

![Na orquestração, o Process Manager envia comandos para contratos, financeiro e contabilidade. Contratos e financeiro retornam ContractSigned e LoanDisbursed. Na coreografia, empréstimos publica LoanApproved para contratos, que publica ContractSigned para financeiro. Financeiro publica LoanDisbursed para contabilidade.](/assets/images/articles/domain-events-architectural-perspective/04-coreografia-orquestracao-pt.webp)

A coreografia pode ser interessante quando os comportamentos são relativamente independentes e a autonomia dos participantes possui grande relevância.

Entretanto, processos extensos, com múltiplas dependências, compensações e regras temporais, podem se tornar difíceis de compreender e operar quando totalmente distribuídos entre consumidores.

A orquestração oferece maior visibilidade sobre o estado do processo e facilita o controle de determinadas etapas, embora introduza uma responsabilidade adicional de coordenação.

Padrões como Saga e Process Manager podem ajudar nessa organização.

Vale lembrar que uma compensação não equivale necessariamente a um rollback. Uma transferência financeira realizada, por exemplo, pode exigir uma nova operação de estorno, respeitando regras específicas do negócio.

Não existe uma estratégia universalmente superior. A escolha depende da criticidade do processo, das necessidades de rastreabilidade, dos limites organizacionais e da complexidade operacional.

Em muitos ecossistemas, uma combinação das duas abordagens é perfeitamente adequada.

## Governança e evolução dos contratos

Em uma arquitetura distribuída, os eventos de integração devem ser tratados como contratos de comunicação.

Isso significa considerar evolução de schemas, compatibilidade, responsabilidades de publicação, políticas de consumo e segurança das informações.

Um envelope simplificado poderia ser representado da seguinte maneira:

```json
{
  "eventId": "9e3885a1-cf0b-44b1-8096-14db4d99c9d5",
  "eventType": "loan.approved",
  "schemaVersion": 1,
  "source": "loan-management",
  "occurredAt": "2026-01-01T12:00:00Z",
  "correlationId": "loan-process-123",
  "data": {
    "loanId": "loan-456",
    "amount": 15000.00,
    "currency": "BRL"
  }
}
```

Esse exemplo diferencia os metadados de comunicação dos dados associados ao acontecimento.

Padrões como CloudEvents podem contribuir para a padronização dos envelopes. Especificações como AsyncAPI podem auxiliar na documentação dos contratos assíncronos, enquanto Schema Registries podem apoiar a governança e a validação de compatibilidade.

Essas ferramentas são complementares, mas não substituem a definição de responsabilidades entre produtores e consumidores.

Uma mudança incompatível precisa considerar os consumidores existentes, a estratégia de migração e a eventual coexistência entre versões.

Também devemos evitar publicar informações pessoais ou financeiras desnecessárias.

Eventos podem ser replicados, armazenados, reprocessados e encaminhados para diferentes ambientes. Dessa forma, sua exposição pode produzir consequências mais amplas do que aquelas associadas a uma integração convencional.

A minimização de dados, a autorização de consumidores, a retenção e a conformidade regulatória precisam fazer parte do desenho arquitetural.

Não basta que um consumidor consiga acessar determinado tópico. Ele também precisa estar autorizado a receber as informações contidas naquele contrato, considerando sua finalidade de negócio.

## Observabilidade em arquiteturas orientadas a eventos

Em uma aplicação tradicional, frequentemente conseguimos acompanhar uma operação por meio de uma sequência relativamente previsível de chamadas.

Em uma arquitetura orientada a eventos, determinado acontecimento pode produzir múltiplos fluxos independentes, executados em momentos diferentes e distribuídos entre diversos componentes.

Isso torna a observabilidade uma capacidade fundamental.

Identificadores de correlação, causalidade e mecanismos de tracing distribuído ajudam a reconstruir as relações entre os acontecimentos.

Entretanto, observar apenas erros técnicos não é suficiente.

Uma arquitetura pode apresentar indicadores saudáveis de CPU, memória e disponibilidade enquanto milhares de mensagens permanecem aguardando processamento.

Precisamos observar também a idade das mensagens pendentes, o atraso dos consumidores, as tentativas de processamento, as mensagens encaminhadas para Dead Letter Queues e o crescimento da Outbox.

Uma Dead Letter Queue, por exemplo, não resolve uma falha de processamento. Ela apenas oferece um mecanismo para isolar mensagens que não puderam ser processadas adequadamente.

Ainda precisamos definir responsabilidades operacionais, procedimentos de investigação, critérios de reprocessamento e estratégias de reconciliação.

Mais importante ainda, devemos acompanhar indicadores relacionados ao próprio negócio.

Quantos empréstimos aprovados ainda aguardam formalização? Quantos desembolsos autorizados permanecem pendentes? Qual é o tempo esperado para conclusão de cada etapa?

Essas perguntas podem orientar a definição de indicadores e objetivos de nível de serviço associados aos processos de negócio, e não apenas à disponibilidade individual dos componentes.

Uma arquitetura tecnicamente disponível não é necessariamente uma arquitetura que está cumprindo seus objetivos de negócio.

## Quando não utilizar uma arquitetura orientada a eventos

Existe um risco recorrente na arquitetura de software: transformar padrões úteis em respostas universais.

EDA não deveria ser adotada apenas porque a organização utiliza microsserviços ou porque determinado broker está disponível na plataforma.

Consultas que exigem respostas imediatas, validações síncronas, operações simples e processos com invariantes fortemente relacionadas podem ser mais adequadamente atendidos por chamadas diretas ou transações locais.

A introdução de eventos distribuídos também possui custos.

Precisamos considerar infraestrutura, armazenamento, retenção, observabilidade, suporte operacional, reprocessamento, evolução de schemas, segurança e capacitação das equipes.

Esses aspectos fazem parte da análise de trade-offs.

Sob a perspectiva de FinOps, por exemplo, devemos considerar não apenas o custo de publicação das mensagens, mas também sua distribuição, armazenamento, processamento pelos consumidores e geração de telemetria.

Um único acontecimento de negócio pode desencadear diversas operações distribuídas, cada uma com seu próprio custo computacional e operacional.

Em determinados cenários, um monólito modular com eventos internos pode oferecer os benefícios necessários sem introduzir a complexidade de uma arquitetura distribuída.

Em outros, a adoção seletiva de eventos de integração pode ser suficiente.

Também não precisamos escolher exclusivamente entre comunicação síncrona e assíncrona. Uma arquitetura pode combinar ambas, utilizando cada abordagem onde suas características sejam mais adequadas.

A maturidade arquitetural está justamente na capacidade de reconhecer essas diferenças.

## Conclusão

Os eventos de domínio representam uma conexão importante entre a compreensão do negócio e o desenho das soluções tecnológicas.

No nível tático, ajudam a expressar acontecimentos relevantes e preservar a coesão dos modelos.

No nível estratégico, a identificação desses acontecimentos contribui para compreender limites de contexto e relações entre capacidades de negócio.

Quando determinados fatos precisam ultrapassar essas fronteiras, os eventos de integração oferecem contratos explícitos de comunicação.

A Event-Driven Architecture fornece uma maneira de organizar essa colaboração, enquanto a infraestrutura de mensageria disponibiliza os mecanismos necessários para sua implementação.

Entretanto, distribuir eventos significa também distribuir responsabilidades, estados e possibilidades de falha.

Por isso, uma boa arquitetura orientada a eventos não deve ser avaliada pela quantidade de tópicos, filas ou consumidores existentes. Deve ser avaliada pela capacidade de preservar as regras do negócio, oferecer autonomia adequada aos participantes, evoluir contratos com segurança e recuperar-se de falhas previsíveis.

O papel do arquiteto não é fazer com que tudo se comunique por eventos.

É compreender quais acontecimentos merecem ser representados, quais precisam ser compartilhados, quais garantias devem ser oferecidas e quais custos a organização está preparada para assumir.

Precisamos lembrar que o desacoplamento não é gratuito. Frequentemente, estamos substituindo dependências explícitas por contratos, mecanismos de coordenação e responsabilidades operacionais distribuídas.

A questão não é simplesmente reduzir o acoplamento, mas encontrar uma forma de acoplamento compatível com as necessidades de evolução, autonomia e confiabilidade do negócio.

No final, a tecnologia é apenas parte da solução. Uma arquitetura realmente orientada a eventos começa pela compreensão dos acontecimentos que movimentam o negócio.

E talvez essa seja uma das responsabilidades mais importantes de um arquiteto de software: garantir que as decisões tecnológicas continuem sendo consequências das necessidades do negócio, e não o contrário.
