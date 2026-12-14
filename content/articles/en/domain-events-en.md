---
id: domain-events-en
translation_id: domain-events
title: "Domain events: writing code that expresses the business"
description: "Model domain events in C#, define transaction boundaries, publish integration events with an outbox, and test aggregate behavior."
language: en
slug: domain-events
author: "Rodrigo de Oliveira"
tags:
  - ddd
  - domain-events
  - csharp
  - transactional-outbox
published_at: 2026-12-14
status: published
cover_image: "/assets/images/articles/domain-events/cover.webp"
cover_alt: "Abstract illustration of an aggregate changing state and raising an event that is routed to two components."
---

Imagine you're building a lending application. When a loan is approved, the system needs to generate a contract, record audit information, notify the customer, and prepare the next steps in the process.

Your first instinct might be to write a method that coordinates all of these operations. It works, the tests pass, and the application carries on.

Then a new rule comes along. Then another. And another.

Little by little, that relatively simple method starts taking on responsibilities that may belong elsewhere. Each new feature requires changes to code that was already working, which increases coupling and the risk of regressions.

This is where domain events start to make sense.

Beyond giving components a way to communicate, domain events change how we think about application behavior.

Instead of only asking what the system needs to do, we start asking what happened in the business and what behavior might follow.

## Understanding domain events

Domain events are a tactical modeling pattern in Domain-Driven Design (DDD).

A domain event represents something that has already happened within a particular context and matters to the business.

In a lending system, we could identify events such as these.

- `LoanRequested` — A loan was requested.
- `LoanApproved` — A loan was approved.
- `LoanRejected` — A loan was rejected.
- `ContractSigned` — A contract was signed.
- `InstallmentPaid` — An installment was paid.
- `LoanSettled` — A loan was paid off.

Notice that all of these names describe events in the past tense. The convention reflects what an event means.

An event tells us that something happened. A request for an action is a command.

That distinction helps explain two concepts often found in applications that use DDD, commands and events.

A command named `ApproveLoan` expresses the intent to approve a loan. The operation can be rejected if the business rules are unmet.

An event named `LoanApproved` represents the fact that the approval occurred in the domain model.

A command can fail. An event represents the outcome of a successful business operation, though final confirmation may still depend on the transaction committing.

The distinction may seem small, but it changes how we organize our applications.

## The problem with concentrating responsibilities

Consider a simplified implementation of a loan approval service.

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

There's nothing inherently wrong with this implementation. In a simple application with few responsibilities and a well-defined workflow, it may be a good fit.

The problem starts when those responsibilities have different reasons to change.

The approval service now knows about contract generation, customer communication, and audit mechanisms. We also need to consider what happens when one of those operations fails after the loan has been approved.

As requirements grow, the method tends to accumulate dependencies and behavior.

With domain events, approving the loan records something that happened, and other components can react to it.

![The ApproveLoan command invokes the Loan aggregate. The aggregate records LoanApproved, which can be dispatched to contract, notification, and audit handlers.](/assets/images/articles/domain-events/lifecycle-en.webp)

The aggregate no longer needs to know every consequence of approval. Its primary responsibility is still to ensure the loan can be approved under the business rules.

Coupling remains. Consumers still depend on the event's meaning and contract. The producer no longer needs to know each consumer directly.

## Modeling domain events in C\#

A domain event implementation can start without frameworks, messaging libraries, or sophisticated infrastructure.

We can begin with a simple contract.

```csharp
public interface IDomainEvent
{
    DateTimeOffset OccurredAt { get; }
}
```

Then we define a specific event.

```csharp
public sealed record LoanApproved(
    Guid LoanId,
    decimal Amount,
    DateTimeOffset OccurredAt
) : IDomainEvent;
```

A `record` with init-only properties is a convenient choice for this kind of object. If the event holds references to other objects, those objects' data also needs to meet the intended immutability guarantee.

After all, we're representing a fact. Changing the amount inside an event after it's created would misrepresent what was approved.

The event should carry only the information relevant to what happened. There's no need to carry the entire aggregate, its dependencies, or everything we know about the customer.

We can now create a base class for our aggregate roots.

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

This structure lets aggregates record events independently of the mechanism that dispatches them.

The `Loan` class is the root of the loan aggregate. The following excerpt shows the state transition and omits loan creation and rehydration, along with the `LoanStatus` enum definition.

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

Notice the order of operations.

First, we check whether approval is allowed. Then we change the aggregate's state. Finally, we record the event that represents what happened.

The aggregate leaves messaging and HTTP calls to other components and has no dependency on external services.

We also receive the approval time as a parameter. This avoids a direct dependency on the system clock and makes the behavior easier to test.

The resulting model expresses the business while leaving infrastructure responsibilities elsewhere.

## The role of event handlers

Recording an event inside an aggregate doesn't automatically process it.

We need a mechanism that finds recorded events and dispatches them to the components that are interested in them.

Those components are usually called event handlers.

We can define a simple contract.

```csharp
public interface IDomainEventHandler<TEvent>
    where TEvent : IDomainEvent
{
    Task HandleAsync(
        TEvent domainEvent,
        CancellationToken cancellationToken);
}
```

A handler can record a request to generate a contract. Here, `ContractRequest` and `IContractRequestRepository` stand for application types omitted for brevity.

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

The handler knows only about the event it responds to and the work it needs to perform.

If we need to add another independent behavior, we can add a handler without changing the loan aggregate.

A library such as MediatR or a custom dispatcher can help with dispatch. The architectural pattern itself is independent of the library.

Domain events can be modeled before choosing how to dispatch them.

## When should we dispatch events?

This brings us to one of the most important implementation details, one that's often overlooked in introductory examples. Where are the transaction boundaries?

Imagine a handler sends an email saying that a loan was approved, but saving the aggregate fails immediately afterward.

The customer would hear that the loan was approved, even though the database still shows otherwise.

Now imagine the reverse. The approval is saved successfully, but the application fails before running the handlers.

In that case, the loan is recorded as approved, but some of the follow-up work might never happen.

Recording and dispatching events is only part of the job. We need to understand the guarantees each behavior requires.

If handlers make internal changes that must participate in the same transaction as the aggregate, we can dispatch them before commit as long as they share the unit of work and actually participate in the same transaction.

If one of those operations fails, the transaction can be rolled back.

External operations such as sending emails, publishing messages, and calling other systems sit outside that transaction.

For those operations, we can persist a record of the work to do alongside the aggregate state, then process it later.

This is one use of the Transactional Outbox pattern. The aggregate state and the outbox message are saved in the same transaction. After commit, a separate process reads pending messages and publishes them asynchronously. If it fails after publishing a message and before marking it as sent, the message can be published again. Use a stable message ID and idempotent consumers where processing can be repeated.

![In one transaction, the application changes the aggregate, records the event, runs transactional handlers, and saves the state and outbox. After commit, an asynchronous publisher sends the message, which can be sent again.](/assets/images/articles/domain-events/outbox-en.webp)

A single dispatch strategy rarely fits every handler.

The choice depends on consistency requirements, the resources involved, and what happens if something fails.

## Domain events and integration events

As our applications grow, we need to communicate what happened to other systems.

This is where the distinction between domain events and integration events matters.

A domain event belongs to the internal model of a bounded context. An integration event is a communication contract for other contexts or systems.

We might have an internal event named `LoanApproved` and an external contract named `LoanApprovedIntegrationEventV1`.

Both relate to the same business occurrence, but each serves a different purpose.

The internal event can evolve with the domain model. The integration event needs to account for compatibility, versioning, security, and external consumers.

Publishing every domain event to a message broker by default is risky.

It can expose internal implementation details, unnecessary information, and contracts that should stay private.

A more deliberate approach is to map only the relevant occurrences to explicitly modeled integration events and publish them after the originating transaction commits.

![In the lending context, LoanApproved can trigger internal handlers and be mapped to LoanApprovedIntegrationEventV1. The integration contract crosses the boundary after commit and reaches consumers in another context.](/assets/images/articles/domain-events/integration-en.webp)

## How to test domain events

Representing events explicitly lets us test both an object's state and the events it produces.

With a test factory that creates a pending loan, we can write the following xUnit test.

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

We should also test what happens when an operation is rejected.

For example, trying to approve a loan that has already been paid off should produce no new approval event.

These tests can run without a database, message broker, or external services.

We're testing domain behavior in isolation. Integration tests can then cover persistence, dispatch, atomicity, and other infrastructure concerns.

## When a direct call is enough

Once you learn about domain events, it's tempting to use them for almost every operation.

It's worth being selective.

Changing a property may have no particular significance to the business. A CRUD operation can update a record without producing an event.

An event named `LoanApproved` says something meaningful about the business. A name like `EntityPropertyUpdated` is more likely to reflect a technical concern.

One way to spot potential events is to listen to how domain experts talk.

When someone says certain activities must happen after a loan is approved, there's a natural opportunity to model the approval as an event.

If a direct call takes care of simple, predictable, mandatory behavior, introducing an event may add little value.

Abstractions should solve real problems. Making the code look more sophisticated isn't a good enough reason.

## Domain events and Event Sourcing

Another common point of confusion is assuming that domain events imply Event Sourcing.

We can use domain events in a traditional application that stores the current state of its entities in a relational database.

With Event Sourcing, the sequence of stored events is the source of truth for reconstructing aggregate state.

The difference is in what the application stores as its authoritative record.

Domain events also don't require CQRS, microservices, Kafka, or any other particular technology.

A modular monolith with a relational database and an in-process dispatcher can use this pattern effectively.

## Conclusion

Domain events invite us to think less about the sequence of calls between services and more about what happens in the business.

Used deliberately, they help keep aggregates cohesive, make behavior explicit, simplify testing, and let us add features with less impact on existing responsibilities.

Dependencies remain even when we decouple producers from consumers, and processing events still has transactional consequences.

The goal is a model that expresses the business clearly. That takes judgment about which operations deserve an event.

Before implementing your next event handler, ask yourself whether you're representing something that matters to the business or adding a layer of indirection to a method call.

Your answer will probably tell you whether a domain event makes sense in that context.

Ultimately, writing good software means understanding which problems a pattern solves and knowing when to apply it. Counting the patterns we use tells us little about the result.

*Originally published on [LinkedIn](https://www.linkedin.com/pulse/eventos-de-dom%C3%ADnio-escrevendo-c%C3%B3digo-que-expressa-o-de-oliveira-trahf/).*
