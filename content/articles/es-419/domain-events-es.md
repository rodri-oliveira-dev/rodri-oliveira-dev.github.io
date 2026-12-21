---
id: domain-events-es
translation_id: domain-events
title: "Eventos de dominio: escribir código que expresa el negocio"
description: "Aprende a modelar eventos de dominio en C#, definir límites transaccionales, publicar eventos de integración con Outbox y probar el comportamiento del agregado."
language: es-419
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
cover_image: "/assets/images/articles/domain-events/cover.webp"
cover_alt: "Una mano coloca una nota adhesiva naranja en una secuencia visual de eventos de negocio."
---

Imagina que estás desarrollando una aplicación de préstamos. Cuando se aprueba un préstamo, el sistema debe generar un contrato, registrar información de auditoría, notificar al cliente y preparar las siguientes etapas del proceso.

Tal vez lo primero que se te ocurra sea crear un método que coordine todas esas operaciones. Funciona, las pruebas pasan y la aplicación sigue su curso.

Hasta que aparece una nueva regla. Luego otra. Y otra más.

Poco a poco, ese método relativamente sencillo empieza a asumir responsabilidades que podrían corresponder a otros componentes. Cada funcionalidad nueva exige modificar código que ya funcionaba, lo que aumenta el acoplamiento y el riesgo de regresiones.

En ese escenario, los eventos de dominio empiezan a tener sentido.

Además de facilitar la comunicación entre componentes, los eventos de dominio nos permiten pensar de otra manera sobre el comportamiento de nuestras aplicaciones.

En lugar de preguntarnos solo qué debe hacer el sistema, también nos preguntamos qué ocurrió en el negocio y qué acciones podrían derivarse de ese hecho.

## Entender los eventos de dominio

Los eventos de dominio, o Domain Events, son uno de los patrones de modelado táctico del diseño guiado por el dominio (Domain-Driven Design, DDD).

Un evento de dominio representa un hecho relevante para el negocio que ya ocurrió en un contexto determinado.

En un sistema de préstamos podríamos identificar los siguientes eventos.

- `LoanRequested` — Se solicitó un préstamo.
- `LoanApproved` — Se aprobó un préstamo.
- `LoanRejected` — Se rechazó un préstamo.
- `ContractSigned` — Se firmó un contrato.
- `InstallmentPaid` — Se pagó una cuota.
- `LoanSettled` — Se liquidó un préstamo.

Observa que todos describen hechos en pasado. Esa convención refleja el significado de un evento.

Un evento informa de algo que ocurrió. Una solicitud para que se ejecute una acción es un comando.

Esta distinción ayuda a entender dos conceptos frecuentes en las aplicaciones que usan DDD: los comandos y los eventos.

Un comando llamado `ApproveLoan` expresa la intención de aprobar un préstamo. La operación puede rechazarse si no se cumplen las reglas de negocio.

Un evento llamado `LoanApproved` representa el hecho de que la aprobación ocurrió en el modelo de dominio.

Un comando puede fallar. Un evento representa el resultado de una operación de negocio exitosa, aunque su confirmación definitiva todavía puede depender de que se confirme la transacción.

La diferencia parece pequeña, pero cambia cómo organizamos nuestras aplicaciones.

## El problema de concentrar responsabilidades

Veamos una implementación simplificada de un servicio de aprobación de préstamos.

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

Este diseño puede ser adecuado para una aplicación sencilla, con pocas responsabilidades y un flujo bien definido.

El problema aparece cuando esas responsabilidades tienen distintos motivos para cambiar.

El servicio de aprobación pasa a conocer la generación de contratos, la comunicación con los clientes y los mecanismos de auditoría. También debemos considerar qué ocurre si una de esas operaciones falla después de que el préstamo ya se aprobó.

A medida que aparecen requisitos nuevos, el método tiende a acumular dependencias y comportamientos.

Con eventos de dominio, la aprobación del préstamo registra un hecho al que otros componentes pueden reaccionar.

![El comando ApproveLoan invoca al agregado Loan. El agregado registra LoanApproved, que puede despacharse a los manejadores de contrato, notificación y auditoría.](/assets/images/articles/domain-events/lifecycle-es.webp)

El agregado deja de conocer directamente todas las consecuencias de la aprobación. Su responsabilidad principal sigue siendo garantizar que el préstamo pueda aprobarse de acuerdo con las reglas de negocio.

El acoplamiento sigue existiendo. Los consumidores dependen del significado y del contrato del evento. El productor deja de necesitar conocer directamente a cada consumidor.

## Modelar eventos de dominio en C\#

Para empezar a implementar eventos de dominio podemos prescindir de frameworks, bibliotecas de mensajería e infraestructura sofisticada.

Podemos partir de un contrato sencillo.

```csharp
public interface IDomainEvent
{
    DateTimeOffset OccurredAt { get; }
}
```

A continuación, definimos un evento específico.

```csharp
public sealed record LoanApproved(
    Guid LoanId,
    decimal Amount,
    DateTimeOffset OccurredAt
) : IDomainEvent;
```

Un `record` con propiedades de solo inicialización es una opción práctica para este tipo de objeto. Si el evento contiene referencias a otros objetos, sus datos también deben cumplir con la inmutabilidad esperada.

Al fin y al cabo, estamos representando un hecho. Cambiar el importe dentro del evento después de crearlo desvirtuaría lo que se aprobó.

El evento debe llevar solo la información relevante para describir lo que ocurrió. No hace falta incluir el agregado completo, sus dependencias ni todos los datos del cliente.

Ahora podemos crear una clase base para las raíces de nuestros agregados.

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

Con esta estructura, los agregados pueden registrar hechos sin depender directamente del mecanismo de despacho.

La clase `Loan` es la raíz del agregado de préstamo. El siguiente fragmento muestra la transición de estado y omite la creación y reconstitución del préstamo, así como la definición del enum `LoanStatus`.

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

Observa el orden de las operaciones.

Primero comprobamos que la aprobación esté permitida. Luego modificamos el estado del agregado. Por último, registramos el evento que representa el hecho.

El agregado deja la mensajería y las llamadas HTTP en manos de otros componentes y opera sin depender de servicios externos.

También recibimos el instante de aprobación como parámetro. Así evitamos depender directamente del reloj del sistema y facilitamos las pruebas del comportamiento.

El resultado es un modelo que expresa el negocio y deja las responsabilidades de infraestructura a otros componentes.

## El papel de los manejadores de eventos

Registrar un evento en un agregado no hace que se procese automáticamente.

Necesitamos un mecanismo que identifique los eventos registrados y los despache a los componentes interesados.

A esos componentes se los suele llamar manejadores de eventos o event handlers.

Podemos definir un contrato sencillo.

```csharp
public interface IDomainEventHandler<TEvent>
    where TEvent : IDomainEvent
{
    Task HandleAsync(
        TEvent domainEvent,
        CancellationToken cancellationToken);
}
```

Un manejador puede registrar la solicitud de generar un contrato. En este fragmento, `ContractRequest` e `IContractRequestRepository` representan tipos de la aplicación que se omiten por brevedad.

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

El manejador solo conoce el evento al que responde y la tarea que debe realizar.

Si necesitamos agregar otro comportamiento independiente, podemos crear un manejador sin modificar el agregado de préstamo.

Una biblioteca como MediatR o un mecanismo de despacho propio puede facilitar ese trabajo. El patrón arquitectónico es independiente de la biblioteca.

Podemos modelar los eventos de dominio antes de decidir cómo despacharlos.

## ¿Cuándo debemos despachar los eventos?

Aquí aparece uno de los detalles más importantes de la implementación, que suele quedar fuera de los ejemplos introductorios. ¿Dónde están los límites de la transacción?

Imagina que un manejador envía un correo para informar que se aprobó un préstamo, pero inmediatamente después falla la persistencia del agregado.

El cliente recibiría una confirmación, aunque en los datos persistidos el préstamo todavía figure como pendiente de aprobación.

También podemos imaginar el caso inverso. La aprobación se persiste correctamente, pero la aplicación falla antes de ejecutar los manejadores.

En ese caso, el préstamo queda registrado como aprobado, pero algunas de las acciones posteriores podrían no ocurrir nunca.

Registrar y despachar eventos es solo una parte del trabajo. Debemos entender qué garantías exige cada comportamiento.

Si los manejadores realizan cambios internos que deben formar parte de la misma transacción que el agregado, podemos despacharlos antes del commit, siempre que compartan la unidad de trabajo y participen efectivamente en la misma transacción.

Si alguna de esas operaciones falla, la transacción puede revertirse.

Las operaciones externas, como enviar correos, publicar mensajes o llamar a otros sistemas, quedan fuera de esa transacción.

En esos casos, podemos persistir un registro de la tarea pendiente junto con el estado del agregado y procesarla más adelante.

Esta es una aplicación del patrón Transactional Outbox. El estado y el mensaje de la Outbox se guardan en la misma transacción. Una vez confirmado el commit, un proceso aparte lee los mensajes pendientes y los publica de forma asíncrona. Si el proceso falla después de publicar un mensaje y antes de marcarlo como enviado, puede volver a publicarlo. Usa un identificador de mensaje estable y consumidores idempotentes cuando el procesamiento pueda repetirse.

![En una misma transacción, la aplicación cambia el agregado, registra el evento, ejecuta los manejadores transaccionales y guarda el estado y la Outbox. Después del commit, un publicador asíncrono envía el mensaje, que puede volver a enviarse.](/assets/images/articles/domain-events/outbox-es.webp)

Una sola estrategia de despacho rara vez se ajusta a todos los manejadores.

La elección depende de los requisitos de consistencia, los recursos involucrados y las consecuencias de un posible fallo.

## Eventos de dominio y eventos de integración

A medida que nuestras aplicaciones crecen, surge la necesidad de comunicar lo ocurrido a otros sistemas.

En ese momento importa distinguir entre eventos de dominio y eventos de integración.

Un evento de dominio forma parte del modelo interno de un contexto delimitado (bounded context). Un evento de integración es un contrato de comunicación para otros contextos o sistemas.

Podríamos tener un evento interno llamado `LoanApproved` y un contrato externo llamado `LoanApprovedIntegrationEventV1`.

Ambos se refieren al mismo hecho de negocio, pero cumplen funciones distintas.

El evento interno puede evolucionar con el modelo de dominio. El evento de integración debe tener en cuenta la compatibilidad, el versionado, la seguridad y los consumidores externos.

Publicar por defecto todos los eventos de dominio en un intermediario de mensajería puede traer problemas.

Esa práctica puede exponer detalles internos de la aplicación, información innecesaria y contratos que deberían seguir siendo privados.

Un enfoque más cuidadoso consiste en convertir solo los hechos relevantes en eventos de integración modelados explícitamente y publicarlos después de confirmar la transacción de origen.

![En el contexto de préstamos, LoanApproved puede activar manejadores internos y convertirse en LoanApprovedIntegrationEventV1. El contrato de integración cruza el límite después del commit y llega a los consumidores de otro contexto.](/assets/images/articles/domain-events/integration-es.webp)

## Cómo probar los eventos de dominio

Representar los eventos explícitamente nos permite probar tanto el estado de un objeto como los eventos que produce.

Con una fábrica de pruebas que crea un préstamo pendiente, podemos escribir la siguiente prueba en xUnit.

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

También conviene probar qué sucede cuando se rechaza una operación.

Por ejemplo, intentar aprobar un préstamo que ya está liquidado no debería producir un nuevo evento de aprobación.

Estas pruebas pueden ejecutarse sin una base de datos, un intermediario de mensajería ni servicios externos.

Estamos probando el comportamiento del dominio de forma aislada. Las pruebas de integración pueden cubrir la persistencia, el despacho, la atomicidad y otros aspectos de la infraestructura.

## Cuándo basta una llamada directa

Después de conocer los eventos de dominio, puede ser tentador utilizarlos en casi todas las operaciones.

Conviene aplicarlos con criterio.

Cambiar una propiedad no siempre representa un hecho relevante para el negocio. Una operación CRUD puede modificar un registro sin generar un evento.

Un evento llamado `LoanApproved` comunica algo significativo para el negocio. Un nombre como `EntityPropertyUpdated` probablemente responda a una necesidad técnica.

Una forma de detectar posibles eventos es prestar atención a cómo hablan los especialistas del negocio.

Cuando alguien afirma que deben realizarse ciertas actividades después de aprobar un préstamo, hay una oportunidad natural para modelar la aprobación como un evento.

Si una llamada directa resuelve un comportamiento simple, previsible y obligatorio, agregar un evento quizá aporte poco.

Las abstracciones deben resolver problemas reales. Hacer que el código parezca más sofisticado no es motivo suficiente.

## Eventos de dominio y Event Sourcing

Otra confusión común es asumir que usar eventos de dominio implica adoptar Event Sourcing.

Podemos usar eventos de dominio en aplicaciones tradicionales que guardan el estado actual de las entidades en una base de datos relacional.

En Event Sourcing, la secuencia de eventos persistidos es la fuente de verdad para reconstruir el estado de los agregados.

La diferencia está en qué guarda la aplicación como registro definitivo de lo que ocurrió.

El uso de eventos de dominio tampoco requiere CQRS, microservicios, Kafka ni ninguna otra tecnología específica.

Un monolito modular con una base de datos relacional y un mecanismo de despacho interno puede aplicar este patrón con buenos resultados.

## Conclusión

Los eventos de dominio nos invitan a pensar menos en secuencias de llamadas entre servicios y más en lo que ocurre en el negocio.

Cuando los usamos con criterio, ayudan a conservar la cohesión de los agregados, hacen explícitos los comportamientos, facilitan las pruebas y permiten agregar funcionalidades con menos impacto sobre las responsabilidades existentes.

Las dependencias siguen existiendo aunque desacoplemos a productores y consumidores, y el procesamiento de eventos tiene consecuencias transaccionales.

El objetivo es construir un modelo que exprese el negocio con claridad. Eso exige decidir qué operaciones justifican un evento.

Antes de implementar tu próximo manejador, pregúntate si estás representando un hecho relevante para el negocio o si solo estás interponiendo una capa en una llamada a un método.

La respuesta probablemente te indique si un evento de dominio tiene sentido en ese contexto.

En definitiva, escribir buen software implica entender qué problemas resuelve cada patrón y saber cuándo aplicarlo. La calidad no depende de cuántos patrones usemos.

*Publicado originalmente en [LinkedIn](https://www.linkedin.com/pulse/eventos-de-dom%C3%ADnio-escrevendo-c%C3%B3digo-que-expressa-o-de-oliveira-trahf/).*
