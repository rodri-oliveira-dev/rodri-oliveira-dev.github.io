---
id: ef-core-11-complex-types-es
translation_id: ef-core-11-complex-types
title: "Entity Framework Core 11 y los tipos complejos"
description: "Conoce cómo EF Core 11 mapea objetos de valor como tipos complejos y usa sus propiedades en claves, índices y documentos JSON."
language: es-419
slug: ef-core-11-tipos-complejos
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
cover_alt: "EF Core 11 y tipos complejos: las propiedades Street, City y PostalCode del objeto Address representadas por las columnas Address_Street, Address_City y Address_PostalCode."
---

Uno de los retos más interesantes del desarrollo de software es encontrar un equilibrio entre un modelo de dominio expresivo y las limitaciones de la tecnología con la que persistimos los datos.

Si llevas tiempo trabajando con Domain-Driven Design (DDD), probablemente hayas tenido que adaptar un modelo de dominio a las particularidades de un ORM. A veces agregamos propiedades auxiliares, implementamos convertidores personalizados o cambiamos la estructura de una clase porque el mecanismo de persistencia no puede representarla tal como la diseñamos.

Son soluciones válidas, pero pueden introducir una complejidad ajena al problema que queremos resolver.

Entity Framework Core 11 acorta parte de la distancia entre el modelo de dominio y el de persistencia. Los tipos complejos incorporaron mejoras importantes, entre ellas la posibilidad de usar sus propiedades internas en claves primarias, claves alternativas e índices.

Además de conocer esta novedad del framework, vale la pena entender cómo influye en nuestras decisiones de modelado y arquitectura.

## Entidades y objetos de valor: en qué se diferencian

Antes de explorar las capacidades de EF Core, conviene repasar dos conceptos fundamentales del DDD: las entidades y los objetos de valor.

Una entidad se caracteriza por su identidad. Un cliente sigue siendo el mismo aunque cambie de nombre, dirección o teléfono. Sus atributos pueden cambiar con el tiempo y su identidad permanece.

Un objeto de valor se define por los valores que representa. Dos direcciones con los mismos atributos pueden considerarse equivalentes en un contexto determinado, sin tener que asignarles una identidad individual.

El mismo razonamiento se aplica a montos monetarios, coordenadas geográficas, períodos de vigencia e identificadores de documentos.

Consideremos esta representación:

```csharp
public sealed record Address(
    string Street,
    string City,
    string State,
    string PostalCode);
```

Un `record` nos da la implementación de igualdad estructural que ofrece C#.

```csharp
var first = new Address(
    "Rua das Flores", "Limeira", "SP", "13480-000");

var second = new Address(
    "Rua das Flores", "Limeira", "SP", "13480-000");

Console.WriteLine(first == second); // True
```

Usar un `record` por sí solo no garantiza un objeto de valor bien modelado. También hay que considerar sus invariantes, su inmutabilidad y el significado que tiene en el dominio.

El lenguaje ofrece mecanismos para implementar el concepto. El dominio determina su semántica.

La distinción importa porque el mecanismo de persistencia no tiene que tratar todos los objetos estructurados como entidades.

## La evolución de los tipos complejos en Entity Framework

Durante mucho tiempo, una de las principales formas de representar objetos de valor en Entity Framework Core fue usar tipos de entidad de propiedad (*owned entity types*) configurados con `OwnsOne()`.

```csharp
builder.OwnsOne(customer => customer.Address);
```

Aunque funciona en muchos escenarios, EF Core sigue tratando internamente un tipo de entidad de propiedad como una entidad dependiente, con identidad y reglas de seguimiento propias.

Esto genera una diferencia conceptual entre lo que queremos representar en el dominio y la forma en que el ORM interpreta el objeto.

Los tipos complejos, introducidos en EF Core 8, se ajustan mejor a la semántica de valor. A diferencia de los tipos de entidad de propiedad, carecen de identidad independiente en el modelo de Entity Framework.

EF Core 10 amplió la compatibilidad para incluir el mapeo a JSON y los tipos complejos opcionales. EF Core 11 continúa ese trabajo con mejoras en las estrategias de herencia, las claves, los índices y la configuración de propiedades anidadas.

Podemos configurar la dirección como un tipo complejo:

```csharp
builder.ComplexProperty(customer => customer.Address);
```

Con el mapeo convencional a columnas en una base de datos relacional, la dirección puede persistirse en la misma tabla de clientes.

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

El SQL es ilustrativo. Muestra cómo mantener un modelo de dominio estructurado sin tener que agregar tablas o relaciones a la base de datos.

La estructura de los objetos y la estructura relacional pueden ser distintas.

## Una API fluida más expresiva

Una de las mejoras de EF Core 11 tiene que ver con la configuración de propiedades internas de los tipos complejos.

Antes, podíamos configurar la longitud máxima de una propiedad con una estructura como esta:

```csharp
builder.ComplexProperty(customer => customer.Address)
    .Property(address => address.PostalCode)
    .HasMaxLength(9);
```

En EF Core 11 podemos acceder directamente a la propiedad anidada mediante una expresión:

```csharp
builder.Property(customer => customer.Address.PostalCode)
    .HasMaxLength(9);
```

Esta configuración supone que `Address` ya se reconoció o se configuró como un tipo complejo.

A primera vista, el cambio parece sintáctico. En modelos de dominio grandes, con varios niveles de composición, facilita la lectura de las configuraciones de persistencia.

La API fluida sigue de manera más natural la estructura del objeto que estamos modelando.

Los mapeos todavía requieren cuidado, pero esta forma reduce parte de la complejidad accidental de la infraestructura.

## Obsesión por los tipos primitivos: cuando dicen demasiado poco

Imagina una aplicación financiera con clientes, cuentas bancarias y contratos de préstamo.

Una implementación convencional podría representar todos los identificadores con `Guid`:

```csharp
public Task TransferAsync(
    Guid sourceAccountId,
    Guid destinationAccountId,
    decimal amount);
```

El código funciona. Sin embargo, para el compilador, el identificador de una cuenta bancaria tiene exactamente el mismo tipo que el de un cliente o un contrato.

Nada impide que alguien escriba:

```csharp
await TransferAsync(
    customerId,
    destinationAccountId,
    500m);
```

El compilador acepta la llamada, aunque su significado sea incorrecto.

El problema se relaciona con un indicio de mal diseño conocido como *Primitive Obsession*, que consiste en recurrir demasiado a tipos primitivos para representar conceptos con un significado específico en el dominio.

Una alternativa son los identificadores fuertemente tipados, también conocidos como *strongly typed IDs*.

```csharp
public readonly record struct CustomerId(Guid Value);

public readonly record struct BankAccountId(Guid Value);

public readonly record struct LoanId(Guid Value);
```

Ahora podemos cambiar la firma de la operación:

```csharp
public Task TransferAsync(
    BankAccountId sourceAccountId,
    BankAccountId destinationAccountId,
    decimal amount);
```

Pasar un `CustomerId` produce ahora un error de compilación.

Así, una categoría de errores que antes podía aparecer durante la ejecución se detecta al compilar.

Además de aportar seguridad de tipos, el código comunica mejor su intención. Cada identificador pasa a representar un concepto específico del negocio.

## Identificadores fuertemente tipados antes de EF Core 11

Los identificadores fuertemente tipados ya existían antes de EF Core 11. En versiones anteriores podían usarse mediante convertidores de valor.

Consideremos la siguiente configuración:

```csharp
builder.HasKey(customer => customer.Id);

builder.Property(customer => customer.Id)
    .HasConversion(
        id => id.Value,
        value => new CustomerId(value));
```

El convertidor de valor establece una transformación entre el tipo que usa el dominio y el que se almacena en la base de datos.

Para el dominio, la propiedad sigue siendo un `CustomerId`. En la base de datos se almacena como un `Guid`.

Es un enfoque consolidado, relativamente sencillo y que sigue siendo una excelente alternativa.

Sin embargo, el convertidor mapea el objeto como un solo valor. Sus propiedades internas carecen de representación individual en el modelo de persistencia.

Esta limitación cobra importancia con los objetos compuestos, sobre todo si sus propiedades deben participar en consultas, claves o índices.

Aquí es donde resultan útiles las nuevas capacidades de EF Core 11.

## Claves primarias en propiedades de tipos complejos

A partir de EF Core 11, las propiedades escalares internas de tipos complejos que no son colecciones pueden formar parte de la clave de una entidad.

Consideremos nuestro identificador:

```csharp
public readonly record struct CustomerId(Guid Value)
{
    public static CustomerId New()
        => new(Guid.NewGuid());
}
```

Y una entidad simplificada:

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

El mapeo puede configurarse así:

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

La diferencia fundamental está en la declaración de la clave:

```csharp
builder.HasKey(customer => customer.Id.Value);
```

Entity Framework reconoce la propiedad interna `Value` como la clave primaria de la entidad.

La identidad sigue perteneciendo a la entidad `Customer`. El tipo complejo encapsula el valor que la representa.

Como elegimos generar los identificadores en la aplicación, usamos `ValueGeneratedNever()` para dejar explícita esa decisión.

Un `record struct` puede inicializarse con su valor predeterminado. La seguridad de tipos no reemplaza la validación de las invariantes del dominio. Por eso, el ejemplo verifica de forma explícita que el identificador sea válido.

## Cuando el propio dominio tiene una identidad compuesta

Las ventajas se ven con mayor claridad al trabajar con identificadores compuestos.

Imagina un sistema multiinquilino en el que un cliente se identifica con la combinación de la organización a la que pertenece y su identificador individual.

En esta variante, `Customer` usa `Identity` en lugar del `Id` del ejemplo anterior.

```csharp
public readonly record struct CustomerIdentity(
    Guid TenantId,
    Guid CustomerId);

public sealed class Customer
{
    public CustomerIdentity Identity { get; init; }
}
```

Podemos encapsular las dos propiedades bajo un único concepto del dominio y evitar que queden dispersas en la entidad.

La configuración de la clave compuesta refleja esa estructura:

```csharp
builder.ComplexProperty(customer => customer.Identity);

builder.HasKey(customer => new
{
    customer.Identity.TenantId,
    customer.Identity.CustomerId
});
```

El modelo comunica que los dos valores, juntos, representan una identidad.

En la base de datos seguimos usando una clave primaria compuesta convencional.

Este enfoque puede ser útil en sistemas multiinquilino, plataformas financieras e integraciones con sistemas heredados que usan identificadores compuestos.

Incluir el identificador del inquilino en la clave primaria no basta para aislar a las organizaciones. Seguimos necesitando mecanismos apropiados de autorización, filtrado y control de acceso y, según la arquitectura, políticas de seguridad en la propia base de datos.

Un buen modelado contribuye a la seguridad, que sigue requiriendo una arquitectura propia.

## Índices sobre propiedades de objetos de valor

Otra mejora importante es la posibilidad de crear índices directamente sobre propiedades internas de tipos complejos.

Supongamos que consultamos con frecuencia los clientes de determinado código postal:

```csharp
builder.HasIndex(customer => customer.Address.PostalCode);
```

También podemos crear un índice compuesto sobre dos propiedades del mismo tipo complejo, `Address.State` y `Address.City`:

```csharp
builder.HasIndex(customer => new
{
    customer.Address.State,
    customer.Address.City
});
```

Así podemos optimizar la base de datos y conservar la estructura del modelo de dominio.

Una consulta LINQ puede seguir expresando de manera natural la intención de la aplicación:

```csharp
var customers = await context.Customers
    .AsNoTracking()
    .Where(customer =>
        customer.Address.State == "SP" &&
        customer.Address.City == "Limeira")
    .ToListAsync();
```

Entity Framework traduce el acceso a las propiedades internas en acceso a las columnas correspondientes.

La base de datos puede usar o ignorar el índice. La selectividad, la distribución de los datos, el orden de las columnas y las características de la consulta siguen influyendo en el plan de ejecución.

Incluso con un ORM más expresivo, sigue siendo necesario conocer las bases de datos relacionales.

## Tipos complejos, JSON y consultas LINQ

Otra posibilidad es persistir un objeto de valor como un documento JSON.

```csharp
builder.ComplexProperty(
    customer => customer.Address,
    address => address.ToJson());
```

El mapeo a JSON de los tipos complejos se incorporó en EF Core 10. EF Core 11 amplía las opciones de configuración y permite declarar índices sobre rutas internas del documento. Para crear uno de esos índices, tanto el proveedor de EF Core como la base de datos deben admitirlo. En SQL Server 2025, el ejemplo de la documentación usa una columna del tipo nativo `json`.

```csharp
builder.HasIndex("Address.PostalCode");
```

El dominio permanece prácticamente igual, mientras que la infraestructura puede adoptar una representación física diferente.

Esto puede ser útil para estructuras con alta cohesión, configuraciones, preferencias o información complementaria de un agregado.

Las mejoras en la traducción de LINQ complementan esta evolución. EF Core 11 incorporó compatibilidad con operaciones como `MaxByAsync()` y `MinByAsync()`, mejoró la traducción de agrupaciones y eliminó ciertas conversiones SQL redundantes.

En conjunto, estos cambios facilitan las consultas sobre modelos estructurados sin materializar datos en memoria de forma innecesaria.

Almacenar un objeto como JSON no es necesariamente mejor que usar columnas relacionales. Hay que considerar los patrones de acceso, las restricciones necesarias, las opciones de indexación disponibles, la portabilidad entre bases de datos y el costo de mantenimiento.

Los requisitos de la aplicación deben guiar la decisión. La disponibilidad de una API nueva es solo un factor.

## ¿Tipos complejos o convertidores de valor?

Con las novedades de EF Core 11, ¿conviene reemplazar todos los convertidores de valor por tipos complejos?

No necesariamente.

Si un identificador encapsula únicamente un `Guid`, un convertidor de valor puede seguir siendo la opción más sencilla. Es una técnica consolidada y representa bien la transformación entre dos tipos.

Los tipos complejos permiten una representación más expresiva para objetos compuestos, propiedades que se necesitan consultar de manera individual o componentes que participan en claves e índices.

Los tipos de entidad de propiedad también siguen siendo útiles, especialmente al modelar elementos dependientes que necesitan identidad o relaciones propias en el modelo de persistencia.

La elección depende de la semántica del objeto, los requisitos de persistencia y las capacidades del proveedor que se esté usando.

En una aplicación existente, cambiar de estrategia exige revisar las migraciones generadas, validar el esquema y ejecutar pruebas de integración contra la base de datos real.

Que el modelo de dominio permanezca igual no garantiza que el cambio de mapeo sea transparente.

## El impacto en la arquitectura de software

El aspecto más interesante de esta evolución va más allá de las nuevas API.

Podemos construir modelos que expresen mejor los conceptos y las reglas del negocio sin introducir adaptaciones innecesarias para satisfacer al mecanismo de persistencia.

En una arquitectura orientada al dominio, podemos mantener los objetos de valor, las entidades, las invariantes y los identificadores fuertemente tipados en la capa de dominio, mientras que la infraestructura concentra las decisiones relacionadas con Entity Framework.

Esa separación ayuda a reducir el acoplamiento, facilita las pruebas y permite que el modelo evolucione con mayor facilidad.

El dominio sigue sujeto a las consecuencias de la persistencia. Las decisiones sobre consistencia, concurrencia, transacciones y límites de los agregados requieren conocer las características de la infraestructura.

La independencia tecnológica es una orientación arquitectónica que tiene límites prácticos.

El objetivo es mantener el problema de negocio en el centro del diseño al tomar decisiones de implementación.

## Consideraciones finales

La evolución de los tipos complejos en Entity Framework Core 11 acerca el modelado de dominio a la persistencia de los datos.

Usar propiedades internas en claves e índices, simplificar configuraciones y trabajar con identificadores fuertemente tipados amplía las opciones de implementación y permite conservar los conceptos fundamentales del DDD.

En todos los casos, un buen modelado sigue siendo esencial.

Una aplicación orientada al dominio surge de entender el problema, representar sus conceptos, proteger sus invariantes y asignar responsabilidades coherentes. `ComplexProperty()`, los `record` y los identificadores fuertemente tipados son herramientas que pueden contribuir a ese trabajo.

Los frameworks evolucionan. Las bases de datos evolucionan. Los lenguajes evolucionan.

Los fundamentos de la ingeniería de software permanecen.

Tal vez esa sea una de las contribuciones más interesantes de EF Core 11. Podemos dedicar menos esfuerzo a adaptar nuestro dominio a la tecnología y más a entender lo que realmente tenemos que modelar.

## Referencias y lecturas recomendadas

Para profundizar en los conceptos, recomiendo *Domain-Driven Design: Tackling Complexity in the Heart of Software*, de Eric Evans, *Implementing Domain-Driven Design* y *Domain-Driven Design Distilled*, de Vaughn Vernon, y *Refactoring: Improving the Design of Existing Code*, de Martin Fowler.

Para la implementación, la documentación oficial de Microsoft es un excelente punto de partida:

[What's New in EF Core 11](https://learn.microsoft.com/en-us/ef/core/what-is-new/ef-core-11.0/whatsnew)

[Complex Types in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/complex-types)

[Keys in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/keys)

[Indexes in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/indexes)

[Value Conversions in Entity Framework Core](https://learn.microsoft.com/en-us/ef/core/modeling/value-conversions)

*Publicado originalmente en portugués en [LinkedIn](https://www.linkedin.com/pulse/entity-framework-core-11-e-complex-types-rodrigo-de-oliveira-bs7bf/), en el boletín Café com código.*
