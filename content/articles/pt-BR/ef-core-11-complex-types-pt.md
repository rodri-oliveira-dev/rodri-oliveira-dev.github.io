---
id: ef-core-11-complex-types-pt
translation_id: ef-core-11-complex-types
title: "Entity Framework Core 11 e Complex Types"
description: "Veja como os Complex Types do EF Core 11 mapeiam Value Objects e suas propriedades para chaves, índices e documentos JSON."
language: pt-BR
slug: ef-core-11-tipos-complexos
author: "Rodrigo de Oliveira"
tags:
  - ef-core
  - ddd
  - csharp
  - complex-types
published_at: 2026-11-30
modified_at: 2026-12-15
status: published
original_url: "https://www.linkedin.com/pulse/entity-framework-core-11-e-complex-types-rodrigo-de-oliveira-bs7bf/"
cover_image: "/assets/images/articles/ef-core-11-complex-types/cover.webp"
cover_alt: "EF Core 11 e Complex Types: propriedades Street, City e PostalCode do objeto Address representadas pelas colunas Address_Street, Address_City e Address_PostalCode."
---

Um dos desafios mais interessantes no desenvolvimento de software é encontrar o equilíbrio entre uma modelagem de domínio expressiva e as limitações das tecnologias utilizadas para persistir os dados.

Quem trabalha há algum tempo com Domain-Driven Design (DDD) provavelmente já precisou adaptar um modelo de domínio para atender às particularidades de um ORM. Em algumas situações, criamos propriedades auxiliares, implementamos conversores personalizados ou modificamos a estrutura de uma classe simplesmente porque o mecanismo de persistência não conseguia representá-la adequadamente.

Embora essas soluções sejam perfeitamente legítimas, elas introduzem uma complexidade que nem sempre pertence ao problema que estamos tentando resolver.

Com a chegada do Entity Framework Core 11, parte dessa distância entre o modelo de domínio e o modelo de persistência diminuiu. Os Complex Types receberam melhorias significativas, incluindo a possibilidade de utilizar suas propriedades internas como chaves primárias, chaves alternativas e índices.

Mais do que conhecer uma nova funcionalidade do framework, vale compreender como essa evolução influencia nossas decisões de modelagem e arquitetura.

## Entidades e Value Objects: compreendendo a diferença

Antes de explorar os recursos do EF Core, precisamos revisitar dois conceitos fundamentais do DDD: Entity e Value Object.

Uma entidade é caracterizada por sua identidade. Um cliente continua sendo o mesmo cliente independentemente de alterar seu nome, endereço ou telefone. Seus atributos podem mudar ao longo do tempo, mas sua identidade permanece.

Um Value Object, por outro lado, é definido pelos valores que representa. Dois endereços com os mesmos atributos podem ser considerados equivalentes dentro de determinado contexto. Não precisamos necessariamente atribuir uma identidade individual a cada um deles.

O mesmo raciocínio pode ser aplicado a valores monetários, coordenadas geográficas, períodos de vigência e identificadores de documentos.

Considere a seguinte representação:

```csharp
public sealed record Address(
    string Street,
    string City,
    string State,
    string PostalCode);
```

Ao utilizar um record, obtemos uma implementação de igualdade estrutural oferecida pela linguagem C#.

```csharp
var first = new Address(
    "Rua das Flores", "Limeira", "SP", "13480-000");

var second = new Address(
    "Rua das Flores", "Limeira", "SP", "13480-000");

Console.WriteLine(first == second); // True
```

Naturalmente, utilizar um record não transforma automaticamente um objeto em um Value Object bem modelado. Ainda precisamos considerar suas invariantes, sua imutabilidade e o significado que ele possui dentro do domínio.

A linguagem oferece mecanismos para implementar o conceito, mas é o domínio que determina sua semântica.

Essa distinção é importante porque nem todo objeto estruturado precisa ser tratado como uma entidade pelo mecanismo de persistência.

## A evolução dos Complex Types no Entity Framework

Durante muito tempo, uma das principais alternativas para representar Value Objects no Entity Framework Core foi a utilização de Owned Entity Types, configurados por meio do método OwnsOne().

```csharp
builder.OwnsOne(customer => customer.Address);
```

Apesar de funcionar em diversos cenários, um Owned Type continua sendo tratado internamente pelo EF Core como um tipo de entidade dependente, com identidade e regras próprias de rastreamento.

Isso introduz uma diferença conceitual entre aquilo que desejamos representar no domínio e a maneira como o ORM interpreta o objeto.

Os Complex Types, introduzidos no EF Core 8, surgiram como uma alternativa mais alinhada à semântica de valor. Diferentemente dos Owned Types, eles não possuem uma identidade independente no modelo do Entity Framework.

O EF Core 10 ampliou esse suporte, incluindo o mapeamento para JSON e tipos complexos opcionais. O EF Core 11 deu continuidade a essa evolução, aprimorando o suporte a estratégias de herança, chaves, índices e configurações de propriedades aninhadas.

Podemos configurar nosso endereço como um Complex Type:

```csharp
builder.ComplexProperty(customer => customer.Address);
```

Em um banco relacional, utilizando o mapeamento convencional para colunas, o endereço pode ser persistido na própria tabela de clientes.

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

O SQL apresentado é ilustrativo, mas demonstra uma característica importante: podemos manter um modelo de domínio estruturado sem necessariamente aumentar a quantidade de tabelas ou relacionamentos do banco de dados.

A estrutura orientada a objetos e a estrutura relacional não precisam ser idênticas.

## Uma Fluent API mais expressiva

Uma das melhorias introduzidas no EF Core 11 está relacionada à configuração de propriedades internas de tipos complexos.

Anteriormente, poderíamos configurar o tamanho máximo de uma propriedade utilizando uma estrutura semelhante a esta:

```csharp
builder.ComplexProperty(customer => customer.Address)
    .Property(address => address.PostalCode)
    .HasMaxLength(9);
```

No EF Core 11, podemos acessar diretamente a propriedade aninhada por meio de uma expressão:

```csharp
builder.Property(customer => customer.Address.PostalCode)
    .HasMaxLength(9);
```

A configuração pressupõe que Address já tenha sido reconhecido ou configurado como um Complex Type.

À primeira vista, a mudança parece apenas sintática. Entretanto, em modelos de domínio extensos, com diferentes níveis de composição, ela torna as configurações de persistência mais legíveis.

A Fluent API passa a acompanhar de maneira mais natural a estrutura do objeto que estamos modelando.

Isso não elimina a necessidade de configurar os mapeamentos cuidadosamente, mas reduz parte da complexidade acidental presente na infraestrutura.

## Primitive Obsession: quando tipos primitivos dizem muito pouco

Imagine uma aplicação financeira que possui clientes, contas bancárias e contratos de empréstimo.

Uma implementação tradicional poderia representar todos os identificadores utilizando Guid:

```csharp
public Task TransferAsync(
    Guid sourceAccountId,
    Guid destinationAccountId,
    decimal amount);
```

O código funciona. Entretanto, para o compilador, o identificador de uma conta bancária possui exatamente o mesmo tipo de um identificador de cliente ou contrato.

Nada impede que alguém escreva:

```csharp
await TransferAsync(
    customerId,
    destinationAccountId,
    500m);
```

O compilador aceita a chamada, embora ela seja semanticamente incorreta.

Esse problema está relacionado a um code smell conhecido como Primitive Obsession, caracterizado pelo uso excessivo de tipos primitivos para representar conceitos que possuem um significado específico no domínio.

Uma alternativa é utilizar identificadores fortemente tipados, também conhecidos como Strongly Typed IDs.

```csharp
public readonly record struct CustomerId(Guid Value);

public readonly record struct BankAccountId(Guid Value);

public readonly record struct LoanId(Guid Value);
```

Agora podemos alterar a assinatura da operação:

```csharp
public Task TransferAsync(
    BankAccountId sourceAccountId,
    BankAccountId destinationAccountId,
    decimal amount);
```

A tentativa de fornecer um CustomerId passa a produzir um erro de compilação.

Transferimos, portanto, uma categoria de erros que anteriormente poderia aparecer durante a execução para o momento da compilação.

Além da segurança de tipos, o código passa a comunicar melhor sua intenção. Não estamos manipulando identificadores genéricos, mas conceitos pertencentes ao negócio.

## Identificadores fortemente tipados antes do EF Core 11

Strongly Typed IDs não são uma novidade introduzida pelo EF Core 11. Já era possível utilizá-los em versões anteriores por meio de Value Converters.

Considere a seguinte configuração:

```csharp
builder.HasKey(customer => customer.Id);

builder.Property(customer => customer.Id)
    .HasConversion(
        id => id.Value,
        value => new CustomerId(value));
```

O Value Converter estabelece uma transformação entre o tipo utilizado pelo domínio e o tipo que será armazenado no banco de dados.

Para o domínio, a propriedade continua sendo um CustomerId. Para o banco, será armazenada como um Guid.

Essa abordagem é madura, relativamente simples e continua sendo uma excelente alternativa.

Entretanto, o conversor trata o objeto como um único valor do ponto de vista do mapeamento. Suas propriedades internas não são individualmente representadas no modelo de persistência.

Essa limitação torna-se mais relevante quando estamos trabalhando com objetos compostos, especialmente quando suas propriedades precisam participar de consultas, chaves ou índices.

É justamente nesse ponto que os novos recursos do EF Core 11 se tornam interessantes.

## Chaves primárias em propriedades de Complex Types

A partir do EF Core 11, podemos utilizar propriedades escalares internas de tipos complexos não pertencentes a coleções como parte da chave de uma entidade.

Considere nosso identificador:

```csharp
public readonly record struct CustomerId(Guid Value)
{
    public static CustomerId New()
        => new(Guid.NewGuid());
}
```

E uma entidade simplificada:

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

O mapeamento pode ser realizado da seguinte maneira:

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

A diferença fundamental está na declaração da chave:

```csharp
builder.HasKey(customer => customer.Id.Value);
```

O Entity Framework reconhece a propriedade interna Value como a chave primária da entidade.

É importante observar que não estamos atribuindo uma identidade ao Complex Type. A identidade continua pertencendo à entidade Customer. O tipo complexo apenas encapsula o valor utilizado para representá-la.

Como escolhemos gerar os identificadores na aplicação, utilizamos ValueGeneratedNever() para explicitar essa decisão.

Também é importante lembrar que um record struct pode ser inicializado com seu valor padrão. A segurança de tipos não substitui a validação das invariantes do domínio, razão pela qual o exemplo verifica explicitamente se o identificador é válido.

## Quando o próprio domínio possui uma identidade composta

Os benefícios dessa funcionalidade ficam ainda mais evidentes quando trabalhamos com identificadores compostos.

Imagine um sistema multi-tenant no qual um cliente é identificado pela combinação entre a organização à qual pertence e seu identificador individual.

Nesta variante, `Customer` usa `Identity` no lugar do `Id` do exemplo anterior.

```csharp
public readonly record struct CustomerIdentity(
    Guid TenantId,
    Guid CustomerId);

public sealed class Customer
{
    public CustomerIdentity Identity { get; init; }
}
```

Em vez de espalhar essas duas propriedades pela entidade, podemos encapsulá-las em um único conceito do domínio.

A configuração da chave composta passa a refletir essa estrutura:

```csharp
builder.ComplexProperty(customer => customer.Identity);

builder.HasKey(customer => new
{
    customer.Identity.TenantId,
    customer.Identity.CustomerId
});
```

O modelo comunica que os dois valores, juntos, representam uma identidade.

No banco de dados, continuamos utilizando uma chave primária composta convencional.

Essa abordagem pode ser útil em sistemas multi-tenant, plataformas financeiras e integrações com sistemas legados que possuem identificadores compostos.

Contudo, incluir o identificador do tenant na chave primária não garante, por si só, o isolamento entre organizações. Ainda precisamos de mecanismos adequados de autorização, filtragem, controle de acesso e, dependendo da arquitetura, políticas de segurança no próprio banco de dados.

Uma boa modelagem contribui para a segurança, mas não substitui uma arquitetura de segurança.

## Índices sobre propriedades de Value Objects

Outra evolução relevante é a possibilidade de criar índices diretamente sobre propriedades internas de Complex Types.

Imagine que precisamos consultar frequentemente clientes de determinado CEP:

```csharp
builder.HasIndex(customer => customer.Address.PostalCode);
```

Também podemos criar um índice composto sobre duas propriedades do mesmo Complex Type, `Address.State` e `Address.City`:

```csharp
builder.HasIndex(customer => new
{
    customer.Address.State,
    customer.Address.City
});
```

Isso permite que decisões de otimização do banco de dados sejam implementadas sem exigir que o modelo de domínio abandone sua estrutura.

Uma consulta LINQ pode continuar expressando naturalmente a intenção da aplicação:

```csharp
var customers = await context.Customers
    .AsNoTracking()
    .Where(customer =>
        customer.Address.State == "SP" &&
        customer.Address.City == "Limeira")
    .ToListAsync();
```

O Entity Framework traduz o acesso às propriedades internas para as colunas correspondentes.

Naturalmente, a existência de um índice não garante que ele será utilizado pelo banco. A seletividade, a distribuição dos dados, a ordem das colunas e as características da consulta continuam influenciando o plano de execução.

Um ORM mais expressivo não elimina a necessidade de conhecer bancos de dados relacionais.

## Complex Types, JSON e consultas LINQ

Outra possibilidade interessante é persistir um Value Object como um documento JSON.

```csharp
builder.ComplexProperty(
    customer => customer.Address,
    address => address.ToJson());
```

Esse recurso, introduzido para Complex Types no EF Core 10, recebeu novas possibilidades de configuração no EF Core 11, incluindo a declaração de índices sobre caminhos internos do documento. A criação desses índices exige suporte do provider do EF Core e do banco de dados. No SQL Server 2025, o exemplo da documentação utiliza uma coluna do tipo nativo `json`.

```csharp
builder.HasIndex("Address.PostalCode");
```

O domínio permanece praticamente inalterado, enquanto a infraestrutura pode adotar uma representação física diferente.

Isso pode ser interessante para estruturas altamente coesas, configurações, preferências ou informações complementares de um agregado.

As melhorias de tradução LINQ também complementam essa evolução. O EF Core 11 introduziu suporte a operações como MaxByAsync() e MinByAsync(), além de aprimorar a tradução de agrupamentos e eliminar determinadas conversões SQL redundantes.

Em conjunto, essas funcionalidades tornam mais natural consultar modelos estruturados sem recorrer desnecessariamente à materialização de dados em memória.

Entretanto, armazenar um objeto como JSON não é necessariamente melhor do que utilizar colunas relacionais. Devemos considerar os padrões de acesso, a necessidade de constraints, os recursos de indexação disponíveis, a portabilidade entre bancos e o custo de manutenção.

A decisão deve partir dos requisitos da aplicação, e não simplesmente da disponibilidade de uma nova API.

## Complex Types ou Value Converters?

Com as novidades do EF Core 11, seria razoável concluir que devemos substituir todos os Value Converters por Complex Types?

Não necessariamente.

Se um identificador encapsula apenas um Guid, um Value Converter pode continuar sendo a alternativa mais simples. Ele possui um histórico de utilização consolidado e representa adequadamente uma transformação entre dois tipos.

Quando estamos trabalhando com objetos compostos, propriedades que precisam ser consultadas individualmente ou componentes que participam de chaves e índices, os Complex Types oferecem uma representação mais expressiva.

Os Owned Types também continuam tendo sua utilidade, especialmente quando estamos modelando elementos dependentes que necessitam de identidade ou de relacionamentos próprios no modelo de persistência.

A escolha deve considerar a semântica do objeto, os requisitos de persistência e o suporte oferecido pelo provider utilizado.

Em aplicações existentes, qualquer migração entre essas estratégias deve ser acompanhada pela revisão das migrations geradas, pela validação do schema e por testes de integração contra o banco de dados real.

Não devemos presumir que uma mudança no mapeamento será transparente apenas porque o modelo de domínio permaneceu igual.

## O impacto na arquitetura de software

O aspecto mais interessante dessas evoluções não está exclusivamente nas novas APIs.

Está na possibilidade de construir modelos que expressem melhor as regras e os conceitos do negócio, sem introduzir adaptações desnecessárias para satisfazer o mecanismo de persistência.

Em uma arquitetura orientada ao domínio, podemos manter os Value Objects, as entidades, as invariantes e os identificadores fortemente tipados na camada de domínio, enquanto a infraestrutura concentra as decisões relacionadas ao Entity Framework.

Essa separação contribui para a redução do acoplamento, melhora a testabilidade e facilita a evolução do modelo.

Isso não significa que o domínio esteja completamente isolado de todas as consequências da persistência. Decisões sobre consistência, concorrência, transações e limites dos agregados continuam exigindo conhecimento das características da infraestrutura.

A independência tecnológica é uma direção arquitetural, não uma garantia absoluta.

O objetivo é evitar que detalhes de implementação assumam um protagonismo maior do que o próprio problema de negócio.

## Considerações finais

A evolução dos Complex Types no Entity Framework Core 11 representa um passo importante na aproximação entre a modelagem de domínio e a persistência de dados.

A possibilidade de utilizar propriedades internas como chaves e índices, simplificar configurações e trabalhar com identificadores fortemente tipados amplia nossas alternativas de implementação sem exigir que abandonemos conceitos fundamentais do DDD.

Entretanto, nenhuma dessas funcionalidades substitui uma boa modelagem.

Não é a utilização de ComplexProperty(), de records ou de identificadores fortemente tipados que torna uma aplicação orientada ao domínio. É a capacidade de compreender o problema, representar seus conceitos, proteger suas invariantes e estabelecer responsabilidades coerentes.

Frameworks evoluem. Bancos de dados evoluem. Linguagens evoluem.

Os fundamentos da engenharia de software permanecem.

E talvez essa seja uma das contribuições mais interessantes do EF Core 11: permitir que dediquemos menos esforço adaptando nosso domínio à tecnologia e mais esforço compreendendo aquilo que realmente precisamos modelar.

## Referências e sugestões de estudo

Para aprofundar os aspectos conceituais, recomendo Domain-Driven Design: Tackling Complexity in the Heart of Software, de Eric Evans; Implementing Domain-Driven Design e Domain-Driven Design Distilled, de Vaughn Vernon; e Refactoring: Improving the Design of Existing Code, de Martin Fowler.

Para os aspectos relacionados à implementação, a documentação oficial da Microsoft é um excelente ponto de partida:

[What's New in EF Core 11](https://learn.microsoft.com/en-us/ef/core/what-is-new/ef-core-11.0/whatsnew)

[Complex Types in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/complex-types)

[Keys in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/keys)

[Indexes in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/indexes)

[Value Conversions in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/value-conversions)

*Publicado originalmente no [LinkedIn](https://www.linkedin.com/pulse/entity-framework-core-11-e-complex-types-rodrigo-de-oliveira-bs7bf/), na newsletter Café com código.*
