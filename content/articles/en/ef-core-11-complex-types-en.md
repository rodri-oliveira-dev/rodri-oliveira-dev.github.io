---
id: ef-core-11-complex-types-en
translation_id: ef-core-11-complex-types
title: "Entity Framework Core 11 and complex types"
description: "See how EF Core 11 maps value objects as complex types and uses their properties in keys, indexes, and JSON documents."
language: en
slug: ef-core-11-complex-types
author: "Rodrigo de Oliveira"
tags:
  - ef-core
  - ddd
  - csharp
  - complex-types
published_at: 2026-11-30
modified_at: 2026-12-21
status: published
cover_image: "/assets/images/articles/ef-core-11-complex-types/cover.webp"
cover_alt: "EF Core 11 and Complex Types: the Address object properties Street, City and PostalCode represented by the columns Address_Street, Address_City and Address_PostalCode."
---

One of the most interesting challenges in software development is balancing an expressive domain model with the limitations of the technology that stores its data.

If you’ve worked with Domain-Driven Design (DDD) for a while, you’ve probably had to adapt a domain model to an ORM’s requirements. Sometimes we add helper properties, write custom converters, or change the structure of a class simply because the persistence layer cannot represent it as designed.

These are legitimate solutions, but they can introduce complexity that has little to do with the problem we’re trying to solve.

Entity Framework Core 11 narrows some of the gap between the domain model and the persistence model. Complex types gained significant improvements, including support for using properties inside them as primary keys, alternate keys, and indexes.

The new framework feature is worth learning, especially for what it changes about our modeling and architecture decisions.

## Entities and value objects: understanding the difference

Before looking at EF Core’s features, let’s revisit two core concepts in DDD: entities and value objects.

An entity is defined by its identity. A customer remains the same customer after changing their name, address, or phone number. The attributes can change over time while the identity persists.

A value object is defined by the values it represents. Two addresses with the same attributes can be equivalent in a given context, without each address needing an identity of its own.

The same reasoning applies to monetary amounts, geographic coordinates, validity periods, and document identifiers.

Consider this representation:

```csharp
public sealed record Address(
    string Street,
    string City,
    string State,
    string PostalCode);
```

A record gives us the structural equality implementation provided by C#.

```csharp
var first = new Address(
    "Rua das Flores", "Limeira", "SP", "13480-000");

var second = new Address(
    "Rua das Flores", "Limeira", "SP", "13480-000");

Console.WriteLine(first == second); // True
```

Using a record alone does not give us a well-modeled value object. We still need to consider its invariants, its immutability, and what it means in the domain.

The language gives us ways to implement the concept. The domain determines its semantics.

The distinction matters because a persistence mechanism need not treat every structured object as an entity.

## How complex types evolved in Entity Framework

For a long time, one of the main ways to represent value objects in Entity Framework Core was to use owned entity types and configure them with `OwnsOne()`.

```csharp
builder.OwnsOne(customer => customer.Address);
```

Although this works in many scenarios, EF Core still treats an owned type internally as a dependent entity type, with its own identity and tracking rules.

That creates a conceptual gap between what we want to represent in the domain and how the ORM interprets the object.

Complex types, introduced in EF Core 8, offered a closer fit for value semantics. Unlike owned types, they have no independent identity in the Entity Framework model.

EF Core 10 expanded support with JSON mapping and optional complex types. EF Core 11 builds on that work with improvements to inheritance strategies, keys, indexes, and configuration for nested properties.

We can configure the address as a complex type:

```csharp
builder.ComplexProperty(customer => customer.Address);
```

With conventional column mapping in a relational database, the address can be stored in the customer table itself.

```sql
CREATE TABLE Customers (
    Id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
    Name NVARCHAR(150) NOT NULL,
    Address_Street NVARCHAR(200) NOT NULL,
    Address_City NVARCHAR(100) NOT NULL,
    Address_State NVARCHAR(2) NOT NULL,
    Address_PostalCode NVARCHAR(9) NOT NULL
);
```

This SQL is illustrative. It shows how we can keep a structured domain model without necessarily adding database tables or relationships.

The object structure and the relational structure can differ.

## A more expressive fluent API

One improvement in EF Core 11 concerns the configuration of properties inside complex types.

Previously, configuring a property’s maximum length could look like this:

```csharp
builder.ComplexProperty(customer => customer.Address)
    .Property(address => address.PostalCode)
    .HasMaxLength(9);
```

In EF Core 11, we can access the nested property directly through an expression:

```csharp
builder.Property(customer => customer.Address.PostalCode)
    .HasMaxLength(9);
```

This configuration assumes that `Address` has already been recognized or configured as a complex type.

The change looks syntactic at first. In large domain models with several levels of composition, it makes persistence configurations easier to read.

The fluent API follows the structure of the object we’re modeling more naturally.

We still need to configure the mappings carefully, but the shorter form removes some of the incidental complexity from the infrastructure.

## Primitive obsession: when primitive types say too little

Imagine a financial application with customers, bank accounts, and loan agreements.

A conventional implementation could use `Guid` for all of its identifiers:

```csharp
public Task TransferAsync(
    Guid sourceAccountId,
    Guid destinationAccountId,
    decimal amount);
```

The code works. As far as the compiler is concerned, though, a bank account ID has exactly the same type as a customer or agreement ID.

Nothing stops someone from writing:

```csharp
await TransferAsync(
    customerId,
    destinationAccountId,
    500m);
```

The compiler accepts the call even though its meaning is wrong.

This is related to the code smell known as primitive obsession, where primitive types are overused to represent concepts with a specific meaning in the domain.

One alternative is to use strongly typed IDs.

```csharp
public readonly record struct CustomerId(Guid Value);

public readonly record struct BankAccountId(Guid Value);

public readonly record struct LoanId(Guid Value);
```

We can now change the operation’s signature:

```csharp
public Task TransferAsync(
    BankAccountId sourceAccountId,
    BankAccountId destinationAccountId,
    decimal amount);
```

Passing a `CustomerId` now causes a compilation error.

That moves a class of errors that could have occurred at runtime to compile time.

Along with type safety, the code communicates its intent more clearly. Each identifier now represents a specific business concept.

## Strongly typed IDs before EF Core 11

Strongly typed IDs predate EF Core 11. Previous releases already supported them through value converters.

Consider this configuration:

```csharp
builder.HasKey(customer => customer.Id);

builder.Property(customer => customer.Id)
    .HasConversion(
        id => id.Value,
        value => new CustomerId(value));
```

The value converter defines a transformation between the domain type and the type stored in the database.

The domain property remains a `CustomerId`, while the database representation is a `Guid`.

This is a mature, relatively simple approach and still an excellent option.

The converter, however, maps the object as a single value. Its internal properties are not represented individually in the persistence model.

This limitation matters more for composite objects, especially when their properties need to participate in queries, keys, or indexes.

This is where the new capabilities in EF Core 11 become useful.

## Primary keys on properties of complex types

Starting with EF Core 11, scalar properties inside non-collection complex types can participate in an entity’s key.

Consider our identifier:

```csharp
public readonly record struct CustomerId(Guid Value)
{
    public static CustomerId New()
        => new(Guid.NewGuid());
}
```

And a simplified entity:

```csharp
public sealed class Customer
{
    public CustomerId Id { get; private set; }

    public string Name { get; private set; } = null!;

    public Address Address { get; private set; } = null!;

    private Customer() { }

    public Customer(
        CustomerId id,
        string name,
        Address address)
    {
        if (id.Value == Guid.Empty)
            throw new ArgumentException("Invalid customer ID.");

        Id = id;
        Name = name;
        Address = address;
    }
}
```

The mapping can be configured as follows:

```csharp
public sealed class CustomerConfiguration
    : IEntityTypeConfiguration<Customer>
{
    public void Configure(
        EntityTypeBuilder<Customer> builder)
    {
        builder.ComplexProperty(customer => customer.Id);

        builder.HasKey(customer => customer.Id.Value);

        builder.Property(customer => customer.Id.Value)
            .HasColumnName("Id")
            .ValueGeneratedNever();

        builder.Property(customer => customer.Name)
            .HasMaxLength(150)
            .IsRequired();

        builder.ComplexProperty(customer => customer.Address);
    }
}
```

The key declaration is where the main difference lies:

```csharp
builder.HasKey(customer => customer.Id.Value);
```

Entity Framework recognizes the nested `Value` property as the entity’s primary key.

The identity still belongs to the `Customer` entity. The complex type encapsulates the value that represents it.

Since the application generates the identifiers, we use `ValueGeneratedNever()` to make that decision explicit.

A `record struct` can still be initialized to its default value. Type safety does not take the place of validating domain invariants, so the example explicitly checks that the identifier is valid.

## When the domain has a composite identity

The benefits become clearer when we work with composite identifiers.

Imagine a multitenant system in which a customer is identified by the combination of their organization and their individual ID.

In this variant, `Customer` uses `Identity` in place of the earlier example's `Id`.

```csharp
public readonly record struct CustomerIdentity(
    Guid TenantId,
    Guid CustomerId);

public sealed class Customer
{
    public CustomerIdentity Identity { get; init; }
}
```

We can encapsulate those two properties under one domain concept instead of scattering them across the entity.

The composite key configuration mirrors that structure:

```csharp
builder.ComplexProperty(customer => customer.Identity);

builder.HasKey(customer => new
{
    customer.Identity.TenantId,
    customer.Identity.CustomerId
});
```

The model expresses that the two values together represent an identity.

The database still uses a conventional composite primary key.

This can be useful in multitenant systems, financial platforms, and integrations with legacy systems that use composite identifiers.

Adding the tenant ID to the primary key is insufficient to isolate organizations. We still need appropriate authorization, filtering, access controls, and, depending on the architecture, security policies in the database itself.

Good modeling supports security, which still requires a security architecture of its own.

## Indexes on value object properties

Another important improvement is the ability to create indexes directly on properties inside complex types.

Suppose we frequently need to look up customers by postal code:

```csharp
builder.HasIndex(customer => customer.Address.PostalCode);
```

We can also create a composite index on two properties of the same complex type, `Address.State` and `Address.City`:

```csharp
builder.HasIndex(customer => new
{
    customer.Address.State,
    customer.Address.City
});
```

This lets us optimize the database while keeping the structure of the domain model.

A LINQ query can still express the application’s intent naturally:

```csharp
var customers = await context.Customers
    .AsNoTracking()
    .Where(customer =>
        customer.Address.State == "SP" &&
        customer.Address.City == "Limeira")
    .ToListAsync();
```

Entity Framework translates access to the nested properties into access to the corresponding columns.

The database may or may not use the index. Selectivity, data distribution, column order, and the shape of the query still affect the execution plan.

A more expressive ORM still calls for an understanding of relational databases.

## Complex types, JSON, and LINQ queries

Another option is to persist a value object as a JSON document.

```csharp
builder.ComplexProperty(
    customer => customer.Address,
    address => address.ToJson());
```

JSON mapping for complex types arrived in EF Core 10. EF Core 11 expands the configuration options to include indexes on paths within the document. Creating such an index requires support from both the EF Core provider and the database. For SQL Server 2025, the documented example uses a column of the native `json` type.

```csharp
builder.HasIndex("Address.PostalCode");
```

The domain remains largely the same while the infrastructure can use a different physical representation.

This can be useful for cohesive structures, settings, preferences, or supplementary aggregate information.

Improvements to LINQ translation complement this work. EF Core 11 adds support for operations such as `MaxByAsync()` and `MinByAsync()`, improves grouping translation, and removes certain redundant SQL conversions.

Together, these changes make it easier to query structured models without unnecessarily materializing data in memory.

JSON storage is not necessarily better than relational columns. We need to consider access patterns, constraint requirements, available indexing features, database portability, and maintenance costs.

Application requirements should guide the decision. A new API is only one factor.

## Complex types or value converters?

With these additions to EF Core 11, should we replace every value converter with a complex type?

Not necessarily.

If an identifier wraps only a `Guid`, a value converter can still be the simplest option. It has a proven track record and expresses a transformation between two types well.

Complex types offer a more expressive representation for composite objects, properties that must be queried on their own, or components that participate in keys and indexes.

Owned types also remain useful, especially when modeling dependents that require an identity or relationships of their own in the persistence model.

The choice depends on the object’s semantics, the persistence requirements, and the capabilities of the provider in use.

In existing applications, moving between these strategies calls for reviewing the generated migrations, validating the schema, and running integration tests against the actual database.

An unchanged domain model is no guarantee that a mapping change will be transparent.

## The impact on software architecture

The most interesting part of these changes goes beyond the new APIs.

We can build models that better express business rules and concepts and avoid adjustments made solely to satisfy the persistence mechanism.

In a domain-oriented architecture, value objects, entities, invariants, and strongly typed IDs can stay in the domain layer, while decisions about Entity Framework live in the infrastructure.

That separation helps reduce coupling, makes testing easier, and lets the model evolve more readily.

The domain still feels the consequences of persistence. Decisions about consistency, concurrency, transactions, and aggregate boundaries require knowledge of the infrastructure.

Technology independence is an architectural direction. It has practical limits.

The goal is to keep the business problem at the center of the design when making implementation decisions.

## Final thoughts

The changes to complex types in Entity Framework Core 11 bring domain modeling and data persistence closer together.

Using nested properties in keys and indexes, simplifying configuration, and working with strongly typed IDs gives us more implementation options while preserving the core concepts of DDD.

Good modeling remains essential in every case.

A domain-oriented application grows out of understanding the problem, representing its concepts, protecting its invariants, and assigning responsibilities coherently. `ComplexProperty()`, records, and strongly typed IDs are tools that can support that work.

Frameworks evolve. Databases evolve. Languages evolve.

The fundamentals of software engineering endure.

That may be one of the most interesting contributions of EF Core 11. It lets us spend less time adapting the domain to the technology and more time understanding what we actually need to model.

## References and further reading

To explore the concepts in more depth, I recommend *Domain-Driven Design: Tackling Complexity in the Heart of Software* by Eric Evans, *Implementing Domain-Driven Design* and *Domain-Driven Design Distilled* by Vaughn Vernon, and *Refactoring: Improving the Design of Existing Code* by Martin Fowler.

For implementation, the official Microsoft documentation is a good starting point:

[What's New in EF Core 11](https://learn.microsoft.com/en-us/ef/core/what-is-new/ef-core-11.0/whatsnew)

[Complex Types in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/complex-types)

[Keys in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/keys)

[Indexes in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/indexes)

[Value Conversions in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/value-conversions)

*Originally published in Portuguese on [LinkedIn](https://www.linkedin.com/pulse/entity-framework-core-11-e-complex-types-rodrigo-de-oliveira-bs7bf/), in the Café com código newsletter.*
