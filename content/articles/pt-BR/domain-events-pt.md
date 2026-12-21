---
id: domain-events-pt
translation_id: domain-events
title: "Eventos de domínio: escrevendo código que expressa o negócio"
description: "Veja como modelar eventos de domínio em C#, definir limites transacionais, publicar eventos de integração com Outbox e testar o comportamento do agregado."
language: pt-BR
slug: eventos-de-dominio
author: "Rodrigo de Oliveira"
tags:
  - ddd
  - domain-events
  - csharp
  - transactional-outbox
published_at: 2026-12-14
modified_at: 2026-12-21
status: published
original_url: "https://www.linkedin.com/pulse/eventos-de-dom%C3%ADnio-escrevendo-c%C3%B3digo-que-expressa-o-de-oliveira-trahf/"
cover_image: "/assets/images/articles/domain-events/cover.webp"
cover_alt: "Uma mão posiciona uma nota adesiva laranja em uma sequência de modelagem visual de eventos de negócio."
---

Imagine que você está desenvolvendo uma aplicação de empréstimos. Quando um empréstimo é aprovado, o sistema precisa gerar um contrato, registrar informações de auditoria, notificar o cliente e preparar as próximas etapas do processo.

A primeira abordagem que provavelmente vem à cabeça é criar um método responsável por coordenar todas essas operações. Funciona, os testes passam e a aplicação segue seu caminho.

Até que uma nova regra aparece. Depois outra. E mais outra.

Aos poucos, aquele método relativamente simples começa a conhecer responsabilidades que não deveriam necessariamente fazer parte dele. Cada nova funcionalidade exige alterações em um código que já estava funcionando, aumentando o acoplamento e o risco de regressões.

É nesse cenário que os eventos de domínio começam a fazer sentido.

Mais do que um mecanismo de comunicação entre componentes, eles representam uma maneira diferente de pensar sobre o comportamento das nossas aplicações.

Em vez de perguntarmos apenas o que o sistema precisa executar, passamos a perguntar: o que aconteceu no negócio e quais comportamentos podem decorrer desse acontecimento?

## Entendendo os eventos de domínio

Os eventos de domínio, ou Domain Events, são um dos padrões utilizados na modelagem tática do Domain-Driven Design (DDD).

Um evento de domínio representa um acontecimento relevante para o negócio que já ocorreu dentro de determinado contexto.

Em um sistema de empréstimos, poderíamos identificar acontecimentos como:

- `LoanRequested` — empréstimo solicitado.
- `LoanApproved` — empréstimo aprovado.
- `LoanRejected` — empréstimo recusado.
- `ContractSigned` — contrato assinado.
- `InstallmentPaid` — parcela paga.
- `LoanSettled` — empréstimo liquidado.

Observe que todos representam acontecimentos no passado. Isso não é apenas uma convenção de nomenclatura, mas uma característica semântica importante.

Um evento não solicita que alguma coisa aconteça. Ele informa que alguma coisa aconteceu.

Essa diferença ajuda a compreender dois conceitos frequentemente encontrados em aplicações que utilizam DDD: comandos e eventos.

Um comando chamado `ApproveLoan` expressa a intenção de aprovar um empréstimo. Essa operação pode ser recusada caso as regras de negócio não sejam atendidas.

Já um evento chamado `LoanApproved` representa o fato de que a aprovação ocorreu no modelo de domínio.

O comando pode falhar. O evento representa o resultado de uma operação de negócio bem-sucedida, embora sua confirmação definitiva ainda possa depender da conclusão da transação.

Essa distinção parece pequena, mas muda significativamente a maneira como organizamos nossas aplicações.

## O problema de concentrar responsabilidades

Considere uma implementação simplificada de um serviço de aprovação de empréstimos:

```csharp
public async Task ApproveLoanAsync(Guid loanId, DateTimeOffset occurredAt)
{
    var loan = await repository.GetByIdAsync(loanId);

    loan.Approve(occurredAt);

    await repository.SaveAsync(loan);

    await contractService.GenerateAsync(loan);
    await notificationService.NotifyAsync(loan);
    await auditService.RegisterAsync(loan);
}
```

Não existe nada inerentemente errado nessa implementação. Para uma aplicação simples, com poucas responsabilidades e um fluxo bem definido, essa abordagem pode ser perfeitamente adequada.

O problema começa quando essas responsabilidades possuem diferentes razões para mudar.

O serviço de aprovação passa a conhecer a geração de contratos, a comunicação com clientes e os mecanismos de auditoria. Além disso, precisamos considerar o que acontece quando uma dessas operações falha depois que o empréstimo já foi aprovado.

À medida que novos requisitos surgem, o método tende a se transformar em um ponto de concentração de dependências e comportamentos.

Com eventos de domínio, a aprovação do empréstimo registra um acontecimento ao qual outros componentes podem reagir.

![O comando ApproveLoan aciona o agregado Loan. O agregado registra LoanApproved, que pode ser encaminhado aos handlers de contrato, notificação e auditoria.](/assets/images/articles/domain-events/lifecycle-pt.webp)

O agregado deixa de conhecer diretamente todas as consequências da aprovação. Sua principal responsabilidade continua sendo garantir que o empréstimo possa ser aprovado de acordo com as regras do negócio.

É importante perceber que o acoplamento não desaparece completamente. Os consumidores continuam dependendo do significado e do contrato do evento. O que eliminamos é a necessidade de o produtor conhecer diretamente cada consumidor.

## Modelando eventos de domínio em C\#

Uma implementação de eventos de domínio não precisa começar com frameworks, bibliotecas de mensageria ou infraestrutura sofisticada.

Podemos começar com um contrato bastante simples.

```csharp
public interface IDomainEvent
{
    DateTimeOffset OccurredAt { get; }
}
```

Em seguida, definimos um evento específico.

```csharp
public sealed record LoanApproved(
    Guid LoanId,
    decimal Amount,
    DateTimeOffset OccurredAt
) : IDomainEvent;
```

Um `record` com propriedades com acessores `init` é uma escolha conveniente para esse tipo de objeto. Se o evento incluir objetos por referência, seus dados também precisam respeitar a imutabilidade esperada.

Afinal, estamos representando um fato. Não faria sentido alterar o valor de um empréstimo aprovado diretamente dentro do evento depois de sua criação.

O evento também deve carregar apenas as informações relevantes para representar aquele acontecimento. Não precisamos transportar o agregado inteiro, suas dependências ou todas as informações disponíveis sobre o cliente.

Agora podemos criar uma classe base para as raízes dos nossos agregados.

```csharp
public abstract class AggregateRoot
{
    private readonly List<IDomainEvent> _domainEvents = new();

    public IReadOnlyCollection<IDomainEvent> DomainEvents
        => _domainEvents.AsReadOnly();

    protected void RaiseDomainEvent(IDomainEvent domainEvent)
    {
        _domainEvents.Add(domainEvent);
    }

    public void ClearDomainEvents()
    {
        _domainEvents.Clear();
    }
}
```

Essa estrutura permite que os agregados registrem acontecimentos sem depender diretamente de um mecanismo de despacho.

A classe `Loan` é a raiz do agregado de empréstimo. O trecho a seguir mostra a transição de estado e omite a criação e a reconstituição do empréstimo, além da definição do enum `LoanStatus`.

```csharp
public sealed class Loan : AggregateRoot
{
    public Guid Id { get; private set; }

    public decimal Amount { get; private set; }

    public LoanStatus Status { get; private set; }

    public void Approve(DateTimeOffset occurredAt)
    {
        if (Status != LoanStatus.Pending)
        {
            throw new InvalidOperationException(
                "Loan cannot be approved in its current state."
            );
        }

        Status = LoanStatus.Approved;

        RaiseDomainEvent(
            new LoanApproved(Id, Amount, occurredAt)
        );
    }
}
```

Observe a ordem das operações.

Primeiro, verificamos se a aprovação é permitida. Depois, modificamos o estado do agregado. Finalmente, registramos o evento que representa o acontecimento.

O agregado não envia mensagens, não realiza chamadas HTTP e não precisa conhecer serviços externos.

Também recebemos o instante da aprovação como parâmetro, evitando uma dependência direta do relógio do sistema e tornando o comportamento mais facilmente testável.

O resultado é um modelo que expressa o negócio sem incorporar responsabilidades de infraestrutura.

## O papel dos event handlers

Registrar um evento dentro de um agregado não significa que ele será automaticamente processado.

Precisamos de algum mecanismo responsável por identificar os eventos registrados e encaminhá-los aos componentes interessados.

Esses componentes são normalmente chamados de event handlers.

Podemos definir um contrato simples.

```csharp
public interface IDomainEventHandler<TEvent>
    where TEvent : IDomainEvent
{
    Task HandleAsync(
        TEvent domainEvent,
        CancellationToken cancellationToken);
}
```

Um handler pode registrar a solicitação de geração de um contrato. Neste trecho, `ContractRequest` e `IContractRequestRepository` representam tipos da aplicação omitidos por brevidade.

```csharp
public sealed class CreateContractRequestHandler
    : IDomainEventHandler<LoanApproved>
{
    private readonly IContractRequestRepository _repository;

    public CreateContractRequestHandler(
        IContractRequestRepository repository)
    {
        _repository = repository;
    }

    public async Task HandleAsync(
        LoanApproved domainEvent,
        CancellationToken cancellationToken)
    {
        var request = new ContractRequest(
            domainEvent.LoanId,
            domainEvent.Amount);

        await _repository.AddAsync(
            request,
            cancellationToken);
    }
}
```

Esse handler conhece apenas o acontecimento que lhe interessa e a responsabilidade que precisa executar.

Caso seja necessário adicionar outro comportamento independente, podemos criar um novo handler sem modificar o agregado de empréstimos.

Bibliotecas como MediatR ou implementações próprias de dispatchers podem facilitar esse processo. Entretanto, vale lembrar que uma biblioteca não é o padrão arquitetural.

Os eventos de domínio existem independentemente da ferramenta utilizada para despachá-los.

## Quando devemos despachar os eventos?

Aqui encontramos um dos pontos mais importantes da implementação, frequentemente ignorado em exemplos introdutórios: os limites transacionais.

Imagine que um handler envie um e-mail informando que um empréstimo foi aprovado, mas a persistência do agregado falhe logo depois.

O cliente receberia uma informação sobre um empréstimo que, do ponto de vista dos dados persistidos, ainda não foi aprovado.

Também podemos imaginar o cenário inverso. A aprovação é persistida com sucesso, mas a aplicação falha antes de executar os handlers.

Nesse caso, o empréstimo existe como aprovado, mas determinadas consequências podem nunca acontecer.

Não basta, portanto, registrar e despachar eventos. Precisamos compreender as garantias necessárias para cada comportamento.

Quando os handlers realizam alterações internas que precisam participar da mesma transação do agregado, podemos despachá-los antes do commit, desde que compartilhem a unidade de trabalho e participem efetivamente da mesma transação.

Se alguma dessas operações falhar, a transação poderá ser revertida.

Já operações externas, como envio de e-mails, publicação de mensagens ou chamadas a outros sistemas, não deveriam ser tratadas como se participassem automaticamente dessa mesma transação.

Para esses casos, podemos persistir uma intenção de processamento juntamente com o estado do agregado e executá-la posteriormente.

Essa é uma das aplicações do padrão Transactional Outbox. O estado e a mensagem da Outbox são gravados na mesma transação. Após o commit, um processo separado lê as mensagens pendentes e as publica de forma assíncrona. Se o processo falhar após publicar e antes de registrar o envio, a mensagem poderá ser publicada novamente. Use um identificador estável de mensagem e consumidores idempotentes quando o processamento puder ser repetido.

![Dentro da mesma transação, a aplicação altera o agregado, registra o evento, executa handlers transacionais e grava o estado e a Outbox. Depois do commit, um publicador assíncrono envia a mensagem, que pode ser reenviada.](/assets/images/articles/domain-events/outbox-pt.webp)

Observe que não existe uma estratégia universal para todos os handlers.

A escolha depende das necessidades de consistência, dos recursos envolvidos e das consequências de uma eventual falha.

## Eventos de domínio e eventos de integração

À medida que nossas aplicações crescem, surge a necessidade de comunicar acontecimentos para outros sistemas.

Nesse momento, é importante não confundir eventos de domínio com eventos de integração.

Um Domain Event faz parte do modelo interno de um Bounded Context. Um Integration Event representa um contrato de comunicação disponibilizado para outros contextos ou sistemas.

Podemos ter um evento interno chamado `LoanApproved` e um contrato externo chamado `LoanApprovedIntegrationEventV1`.

Embora ambos representem um acontecimento relacionado, suas responsabilidades são diferentes.

O evento interno pode evoluir conforme o modelo de domínio. Já o evento de integração precisa considerar compatibilidade, versionamento, segurança e consumidores externos.

Não devemos publicar automaticamente todos os eventos de domínio em um broker de mensageria.

Essa prática pode expor detalhes internos da aplicação, informações desnecessárias e contratos que deveriam permanecer privados.

Uma abordagem mais cuidadosa consiste em transformar apenas os acontecimentos relevantes em eventos de integração explicitamente modelados e publicá-los após a confirmação da transação de origem.

![No contexto de empréstimos, LoanApproved pode acionar handlers internos e ser mapeado para LoanApprovedIntegrationEventV1. O contrato de integração cruza a fronteira após o commit e chega aos consumidores de outro contexto.](/assets/images/articles/domain-events/integration-pt.webp)

## Como testar eventos de domínio

Uma das vantagens de representar eventos explicitamente é a possibilidade de testar não apenas o estado de um objeto, mas também os acontecimentos que ele produz.

Com uma factory de testes que cria um empréstimo pendente, podemos escrever o seguinte teste em xUnit.

```csharp
[Fact]
public void Approve_ShouldRaiseLoanApprovedEvent()
{
    var loan = LoanTestFactory.CreatePending();

    var occurredAt = new DateTimeOffset(
        2026, 1, 1, 12, 0, 0, TimeSpan.Zero);

    loan.Approve(occurredAt);

    Assert.Equal(LoanStatus.Approved, loan.Status);

    var domainEvent = Assert.IsType<LoanApproved>(
        Assert.Single(loan.DomainEvents));

    Assert.Equal(loan.Id, domainEvent.LoanId);
    Assert.Equal(loan.Amount, domainEvent.Amount);
    Assert.Equal(occurredAt, domainEvent.OccurredAt);
}
```

Também é importante testar os cenários em que uma operação é rejeitada.

Um empréstimo já liquidado, por exemplo, não deveria produzir um novo evento de aprovação.

Esses testes não exigem banco de dados, message broker ou serviços externos.

Estamos validando o comportamento do modelo de domínio de forma isolada, enquanto os testes de integração ficam responsáveis por verificar persistência, despacho, atomicidade e outros aspectos da infraestrutura.

## Nem tudo precisa ser um evento

Depois de conhecer eventos de domínio, é bastante tentador começar a utilizá-los em praticamente todas as operações.

Esse entusiasmo precisa ser acompanhado de senso crítico.

Uma alteração de propriedade não representa necessariamente um acontecimento relevante para o negócio. Da mesma forma, uma operação CRUD não precisa produzir um evento apenas porque existe um registro sendo modificado.

Um evento chamado `LoanApproved` comunica algo significativo. Já um evento chamado `EntityPropertyUpdated` provavelmente está mais relacionado a uma necessidade técnica do que à linguagem do domínio.

Uma boa maneira de identificar potenciais eventos é prestar atenção à linguagem dos especialistas de negócio.

Quando alguém afirma que, após a aprovação do empréstimo, determinadas atividades precisam acontecer, existe uma oportunidade natural para modelar esse acontecimento.

Por outro lado, se uma chamada direta resolve um comportamento simples, previsível e obrigatório, talvez não exista motivo suficiente para introduzir eventos.

Abstrações precisam resolver problemas reais, não apenas tornar o código aparentemente mais sofisticado.

## Eventos de domínio não são Event Sourcing

Outra confusão relativamente comum é associar automaticamente Domain Events ao Event Sourcing.

Podemos utilizar eventos de domínio em aplicações tradicionais, nas quais persistimos o estado atual das entidades em um banco de dados relacional.

No Event Sourcing, a sequência de eventos persistidos constitui a fonte de verdade utilizada para reconstruir o estado dos agregados.

São abordagens diferentes.

Também não precisamos adotar CQRS, microsserviços, Kafka ou qualquer outra tecnologia específica para utilizar eventos de domínio.

Um monólito modular, com um banco de dados relacional e um dispatcher interno, pode obter excelentes resultados com esse padrão.

## Conclusão

Os eventos de domínio nos convidam a pensar menos em sequências de chamadas entre serviços e mais nos acontecimentos que possuem significado para o negócio.

Quando utilizados de maneira consciente, eles ajudam a preservar a coesão dos agregados, tornam comportamentos explícitos, facilitam os testes e permitem que novas funcionalidades sejam incorporadas com menor impacto sobre responsabilidades existentes.

Entretanto, não devemos confundir desacoplamento com ausência de dependências, nem ignorar as implicações transacionais introduzidas pelo processamento de eventos.

O objetivo não é criar uma aplicação em que tudo aconteça por meio de eventos. É construir um modelo que consiga expressar o negócio com clareza.

Antes de implementar seu próximo event handler, faça uma pergunta simples: estou representando um acontecimento importante para o negócio ou apenas substituindo uma chamada de método por uma indireção?

A resposta provavelmente indicará se um evento de domínio realmente faz sentido naquele contexto.

No final das contas, escrever um bom software não significa utilizar o maior número possível de padrões. Significa compreender os problemas que cada padrão resolve e saber quando aplicá-lo.

*Publicado originalmente no [LinkedIn](https://www.linkedin.com/pulse/eventos-de-dom%C3%ADnio-escrevendo-c%C3%B3digo-que-expressa-o-de-oliveira-trahf/).*
