---
id: domain-events-architectural-perspective-en
translation_id: domain-events-architectural-perspective
title: "Domain Events from an Architectural Perspective"
description: "Explore how domain and integration events shape software architecture, from bounded contexts to distributed consistency and reliable publishing."
language: en
slug: domain-events-architectural-perspective
author: "Rodrigo de Oliveira"
tags:
  - ddd
  - domain-events
  - software-architecture
  - transactional-outbox
published_at: 2026-12-21
modified_at: 2026-12-26
status: published
cover_image: "/assets/images/articles/domain-events-architectural-perspective/cover-en.webp"
cover_alt: "Events from the lending context reach Contracts and Finance through a transactional outbox and an event broker. The diagram highlights eventual consistency, idempotency, and governance."
---

When we discuss domain events in software development, we usually talk about aggregates, entities, handlers, and how to decouple responsibilities.

Looking at domain events from the perspective of software architecture brings a different set of challenges into focus.

The discussion moves beyond how components within an application interact. We also need to consider how systems, teams, and business capabilities work together across a technology ecosystem.

That raises questions about autonomy, distributed consistency, reliability, contract governance, observability, and how the architecture evolves.

This is where Domain-Driven Design (DDD), domain events, integration events, and event-driven architecture (EDA) start to come together.

These concepts complement one another, but they serve different purposes. Understanding those differences helps us avoid architectural decisions that add more complexity than value.

Using a message broker alone does not make an architecture event-driven.

## Business events as elements of architecture

Imagine a financial institution with business capabilities that cover credit assessment, lending, contracts, disbursements, accounting, and customer communications.

A loan approval can trigger or prepare several processes.

A traditional approach might connect these systems through synchronous integrations. The lending service would call the contracts service, which might consult other components and trigger additional operations.

That can be a reasonable choice. Depending on the process, though, it can create a chain of temporal, operational, and technological dependencies.

If one component becomes unavailable, it can disrupt an operation that another context is primarily responsible for.

Modeling loan approval as a business event lets us rearrange some of those relationships.

The lending context announces that a particular loan was approved. Other contexts decide how to respond according to their own responsibilities and rules.

![The lending context publishes LoanApproved through messaging infrastructure to the contracts, communications, and audit contexts.](/assets/images/articles/domain-events-architectural-perspective/01-evento-de-negocio-en.webp)

This changes more than the technology. It changes how we assign responsibilities, define dependencies, and understand collaboration between business capabilities.

Receiving an event does not automatically require a consumer to act. Loan approval, for example, does not necessarily authorize an immediate disbursement.

Each context needs to interpret events according to its own rules.

## Using strategic DDD to identify boundaries

Before discussing Kafka, Pub/Sub, Azure Service Bus, or any other infrastructure, we need to understand the business boundaries.

Strategic DDD gives us tools for that analysis, especially bounded contexts, subdomains, and context mapping.

A bounded context defines the boundary within which a particular model has a consistent meaning.

A loan can have different representations in the contracts, finance, and accounting contexts.

The contracts context cares about commercial terms and the steps for formalizing an agreement. Accounting may be concerned with ledger entries, classifications, and regulatory obligations.

Each context can have its own model.

Integration events can give these contexts explicit ways to collaborate without requiring every system to share a domain model.

Techniques such as Event Storming can help identify significant events, the policies that respond to them, and the boundaries of responsibility.

The value of this work is in understanding how the business process works before we turn it into software components.

An event-driven architecture should follow from that understanding. The mere availability of a messaging service on the company platform is a poor starting point.

## How domain events and integration events preserve boundaries

The distinction between domain events and integration events is especially important for architects.

Both can represent the same business event, but their responsibilities and scope differ, and they evolve on different timelines.

**Domain events within the domain**

Domain events belong to the internal model of a bounded context. They express significant events and coordinate related domain behavior.

Their contracts reflect the language and needs of that context. They are often processed within the application itself, without network communication or messaging infrastructure.

Depending on the design, their handlers can participate in the same transaction that changes the aggregate.

Because these events are part of the internal model, they can evolve more freely as long as we account for their internal consumers.

**Integration events across contexts**

Integration events are contracts that other contexts or systems can use.

Their purpose is to communicate events that matter to others in the ecosystem while keeping the domain's internal workings private.

These events are often sent through distributed communication mechanisms, with asynchronous processing and strategies for eventual consistency.

Because their consumers may be independent, these contracts need stricter compatibility, versioning, security, and governance guarantees.

A domain event can give rise to an integration event, but there is no requirement for a one-to-one relationship.

A context can combine several internal events into a single external event. It can also decide that certain events should never cross its boundary.

![An aggregate records a domain event. It goes to internal handlers or is mapped to an integration event in the transactional outbox. The relay publishes the event through the broker to external contexts.](/assets/images/articles/domain-events-architectural-perspective/02-domain-integration-events-en.webp)

This separation protects the autonomy of the internal model.

Publishing our domain structures directly to a messaging platform turns implementation decisions into distributed contracts.

A seemingly simple change to an aggregate could then affect consumers maintained by other teams.

We would have reduced temporal coupling while potentially increasing semantic coupling and making it harder for systems to evolve independently.

Defining that integration boundary is therefore an explicit architectural responsibility.

## Why messaging alone does not make an architecture event-driven

Event-driven architecture is a style in which producing and consuming events are central to how components communicate and coordinate behavior.

Messaging infrastructure provides mechanisms that make this communication possible. The infrastructure alone does not determine the architectural style.

We can use a broker to send commands.

A message named GenerateLoanContract, for example, asks a particular consumer to perform an action. Sending it asynchronously still leaves it a command.

A message named LoanApproved, by comparison, reports something that happened.

What distinguishes the two is the intent of the message. The transport can be the same.

We can also build applications that use domain events without a distributed architecture or a message broker.

A modular monolith can use internal events to connect modules while respecting their boundaries and responsibilities.

DDD, domain events, EDA, messaging, and microservices are distinct concepts that can be used together.

Treating them as interchangeable often leads to overly complex solutions for relatively simple problems.

## Distributed consistency and its consequences

One of the most significant consequences of asynchronous communication between systems is that they update state at different times.

When the lending context records an approval, the other contexts may learn about it later.

For a time, the information they show may appear inconsistent, even though each system is consistent with its local state.

This is where eventual consistency comes in.

Eventual consistency does not mean tolerating discrepancies indefinitely, and using messaging does not guarantee it.

Convergence depends on our ability to deliver and process events, recover from failures, handle duplicates, and reconcile state when necessary.

We also need to identify which operations can actually tolerate this model.

An analytics dashboard update might be a few minutes late without causing problems. A customer notification might allow for some processing delay.

Operations that move money, on the other hand, require explicit guarantees about authorization, uniqueness, and integrity.

Those invariants still apply in a distributed architecture. We have to decide where and how to enforce them.

The consistency model should follow from business needs and the required quality attributes. Technology preferences should not drive that decision.

## Reliable publishing with the Transactional Outbox

Consider a service that needs to persist a loan approval and publish an integration event.

A straightforward implementation would save the data and then publish the message.

That leaves a window for failure between the two operations.

If the application fails after persisting the approval but before publishing the message, the other systems may never learn that the loan was approved.

Reversing the order leaves a different failure window. The message could be published before the data is successfully persisted.

This is known as the dual-write problem.

The Transactional Outbox pattern addresses it by writing both the business change and the outgoing message record within the same transaction boundary.

![The unit of work saves aggregate state and the outbox record in the same transaction. The relay publishes the message through a broker to consumers.](/assets/images/articles/domain-events-architectural-perspective/03-transactional-outbox-en.webp)

After the commit, a separate process finds the pending records and publishes them.

That process can use polling or change data capture (CDC), depending on the platform.

The outbox makes publishing considerably more reliable, though other distributed communication problems remain.

Imagine the message is published successfully, but the publishing process fails before it can record that success in the outbox.

It may publish the message again.

Consumers therefore need to be idempotent.

The [dotnet-observability-lab case study](/en/case-studies/dotnet-observability-lab/#decisions) shows where the Outbox sits alongside the business write and how the Inbox protects the consumer when the broker redelivers a message.

## Idempotency and delivery guarantees

In distributed systems, we have to account for duplicate, delayed, out-of-order, or temporarily unavailable messages.

The architecture should treat these as expected operating conditions.

With *at-least-once* delivery, a consumer must be ready to receive the same message more than once.

An idempotent operation ensures that processing the same intent again does not produce unintended additional effects.

In the loan example, receiving a disbursement authorization message twice must never result in two transfers.

The Inbox pattern is one way to record which messages have already been processed. Recording message processing and applying the business effect in the same transaction can prevent certain local changes from being repeated.

External operations may need additional guarantees, such as idempotency keys, uniqueness constraints, confirmation protocols, and reconciliation.

Ordering matters, too. Events for the same aggregate can arrive in a different order from the one in which they were produced. Partitioning, aggregate versioning, and handling late events can help keep processing consistent.

We also need to be careful about promises of *exactly-once* processing.

A platform may offer that guarantee within specific technical boundaries. It does not automatically protect the entire business operation from duplicates when databases and external systems are involved.

Architects need to assess end-to-end guarantees and look beyond what the broker advertises.

In the [ReliableWebhooks case study](/en/case-studies/reliable-webhooks/#tradeoffs), a stable identifier helps the recipient recognize duplicates. The system receiving the webhook decides how to prevent a second effect.

## Choreography or orchestration?

Two approaches often come up when several contexts take part in a distributed process: choreography and orchestration.

In choreography, participants respond to events and produce new ones. There may be no central coordinator for the whole process.

In orchestration, one component is explicitly responsible for coordinating the steps of the process.

![In orchestration, the Process Manager sends commands to contracts, finance, and accounting. Contracts and finance return ContractSigned and LoanDisbursed. In choreography, lending publishes LoanApproved to contracts, which publishes ContractSigned to finance. Finance publishes LoanDisbursed to accounting.](/assets/images/articles/domain-events-architectural-perspective/04-coreografia-orquestracao-en.webp)

Choreography can work well when behaviors are relatively independent and participant autonomy matters.

Long processes with multiple dependencies, compensating actions, and timing rules can become hard to understand and operate when the whole flow is spread across consumers.

Orchestration gives us more visibility into the state of the process and makes some steps easier to control, while adding a responsibility for coordination.

Patterns such as Saga and Process Manager can help organize this work.

A compensating action is not necessarily a rollback. For example, reversing a completed transfer may require a new transaction governed by specific business rules.

Neither approach is universally better. The choice depends on how critical the process is, what traceability it needs, where organizational boundaries fall, and how complex it is to operate.

In many ecosystems, it makes sense to combine the two approaches.

## Governing and evolving event contracts

In a distributed architecture, integration events should be treated as communication contracts.

That means thinking through schema evolution, compatibility, ownership of publishing, consumption policies, and data security.

A simplified envelope might look like this:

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

The example separates communication metadata from the data associated with the event.

Standards such as CloudEvents can help standardize event envelopes. Specifications such as AsyncAPI help document asynchronous contracts, and schema registries can support governance and compatibility checks.

These tools complement one another. Producers and consumers still need to define who is responsible for what.

A breaking change needs to account for existing consumers, how they will migrate, and whether versions must coexist.

We should also avoid publishing unnecessary personal or financial information.

Events can be replicated, stored, reprocessed, and forwarded to different environments. Exposing information through them can have wider consequences than in a conventional integration.

Data minimization, consumer authorization, retention, and regulatory compliance need to be part of the architectural design.

Access to a topic alone is insufficient. Consumers must also be authorized to receive the information in the contract, given their business purpose.

## Observability in event-driven architectures

In a traditional application, we can often follow an operation through a relatively predictable sequence of calls.

In an event-driven architecture, one event can trigger multiple independent flows that run at different times across several components.

That makes observability essential.

Correlation IDs, causality, and distributed tracing help us reconstruct how events relate to one another.

Monitoring technical errors alone is insufficient.

CPU, memory, and availability metrics can all look healthy while thousands of messages are still waiting to be processed.

We also need to track the age of pending messages, consumer lag, processing attempts, messages sent to dead-letter queues, and the growth of the outbox.

A dead-letter queue, for example, isolates messages that could not be processed successfully. The processing failure still needs to be addressed.

We still need to assign operational responsibilities and define investigation procedures, criteria for reprocessing, and reconciliation strategies.

More importantly, we should track what is happening in the business itself.

How many approved loans are still waiting to be formalized? How many authorized disbursements are still pending? How long should each step take?

These questions can shape metrics and service-level objectives for the business processes themselves, beyond the availability of individual components.

A technically available architecture may still fall short of its business objectives.

## When to avoid event-driven architecture

A recurring risk in software architecture is turning useful patterns into universal answers.

Using microservices or having a particular broker available on the platform is not enough reason to adopt EDA.

Direct calls or local transactions may be a better fit for queries that need immediate answers, synchronous validation, simple operations, and processes with closely related invariants.

Distributed events also bring costs.

We need to account for infrastructure, storage, retention, observability, operational support, reprocessing, schema evolution, security, and team training.

Those are part of evaluating the trade-offs.

From a FinOps perspective, for example, we need to account for the cost of publishing messages as well as distributing and storing them, processing them on the consumer side, and generating telemetry.

One business event can trigger several distributed operations, each with its own computing and operational costs.

In some cases, a modular monolith with internal events can provide the benefits we need without the complexity of a distributed architecture.

In others, selectively adopting integration events may be enough.

We can also combine synchronous and asynchronous communication, using each where its characteristics suit the work.

Architectural maturity comes from recognizing those differences.

## Conclusion

Domain events link our understanding of the business to the design of technical solutions.

At the tactical level, they help us express significant events and keep models cohesive.

At the strategic level, identifying these events helps us understand context boundaries and relationships between business capabilities.

When certain facts need to cross those boundaries, integration events provide explicit communication contracts.

Event-driven architecture offers a way to organize that collaboration, and messaging infrastructure provides the mechanisms to implement it.

Distributing events also distributes responsibilities, state, and opportunities for failure.

We should judge an event-driven architecture by how well it preserves business rules, gives participants appropriate autonomy, lets contracts evolve safely, and recovers from foreseeable failures. Counts of topics, queues, and consumers tell us little about those qualities.

An architect's role is to decide where communicating through events makes sense.

That means understanding which events deserve to be represented, which need to be shared, what guarantees must be offered, and what costs the organization is prepared to take on.

Decoupling comes at a cost. We are often replacing explicit dependencies with contracts, coordination mechanisms, and distributed operational responsibilities.

The aim is to find a form of coupling that supports the business's needs for change, autonomy, and reliability. Simply reducing coupling is insufficient.

Technology is only part of the solution. A genuinely event-driven architecture begins with an understanding of the events that drive the business.

Perhaps one of an architect's most important responsibilities is making sure business needs continue to drive technological decisions.
