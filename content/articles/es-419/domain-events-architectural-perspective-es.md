---
id: domain-events-architectural-perspective-es
translation_id: domain-events-architectural-perspective
title: "Eventos de dominio desde la perspectiva de la arquitectura"
description: "Explora el papel de los eventos de dominio y de integración en la arquitectura de software, desde los límites de contexto hasta la consistencia distribuida y la publicación confiable."
language: es-419
slug: eventos-de-dominio-perspectiva-de-la-arquitectura
author: "Rodrigo de Oliveira"
tags:
  - ddd
  - domain-events
  - software-architecture
  - transactional-outbox
published_at: 2026-12-21
modified_at: 2026-12-26
status: published
cover_image: "/assets/images/articles/domain-events-architectural-perspective/cover-es.webp"
cover_alt: "Préstamos se comunica con Contratos y Finanzas mediante una Outbox transaccional y un broker de eventos. El diagrama destaca la consistencia eventual, la idempotencia y la gobernanza."
---

Cuando hablamos de eventos de dominio en el desarrollo de software, solemos hablar de agregados, entidades, manejadores y desacoplamiento de responsabilidades.

Al considerar los eventos de dominio desde la arquitectura de software, aparecen desafíos muy distintos.

Dejamos de mirar solo cómo se relacionan los componentes de una aplicación y pasamos a considerar cómo colaboran los sistemas, los equipos y las capacidades de negocio dentro de un ecosistema tecnológico.

En ese escenario surgen preguntas sobre autonomía, consistencia distribuida, confiabilidad, gobernanza de contratos, observabilidad y evolución de la arquitectura.

Ahí convergen el diseño guiado por el dominio (DDD), los eventos de dominio, los eventos de integración y la arquitectura orientada a eventos (EDA).

Estos conceptos se complementan, pero cumplen funciones distintas. Entender esas diferencias nos ayuda a evitar decisiones arquitectónicas que agreguen más complejidad que valor.

Usar un broker de mensajes no basta para que una arquitectura esté orientada a eventos.

## Un hecho de negocio como elemento de la arquitectura

Imaginemos una institución financiera con capacidades de negocio para el análisis crediticio, los préstamos, los contratos, los desembolsos, la contabilidad y la comunicación con clientes.

Cuando se aprueba un préstamo, pueden iniciarse o prepararse varios procesos.

Un enfoque tradicional podría integrar esos sistemas mediante llamadas síncronas. El servicio de préstamos llamaría al de contratos, que a su vez podría consultar otros componentes y activar nuevas operaciones.

Ese enfoque puede ser adecuado. Sin embargo, según el proceso, puede crear una cadena de dependencias temporales, operativas y tecnológicas.

La indisponibilidad de un componente puede afectar una operación que es responsabilidad principal de otro contexto.

Modelar la aprobación de un préstamo como un hecho de negocio nos permite reorganizar parte de esas relaciones.

El contexto de préstamos comunica que se aprobó un préstamo. Los demás contextos deciden cómo reaccionar según sus propias responsabilidades y reglas.

![El contexto de préstamos publica LoanApproved mediante la infraestructura de mensajería para los contextos de contratos, comunicación y auditoría.](/assets/images/articles/domain-events-architectural-perspective/01-evento-de-negocio-es.webp)

El cambio va más allá de la tecnología. Cambia la forma en que distribuimos responsabilidades, definimos dependencias y entendemos la colaboración entre capacidades de negocio.

Recibir un evento no obliga a un consumidor a actuar. Por ejemplo, que un préstamo se apruebe no implica que el desembolso quede autorizado de inmediato.

Cada contexto debe interpretar los eventos según sus propias reglas.

## DDD estratégico para identificar límites

Antes de hablar de Kafka, Pub/Sub, Azure Service Bus o cualquier otra infraestructura, necesitamos entender los límites del negocio.

El DDD estratégico nos ofrece herramientas para hacer ese análisis, en particular los contextos delimitados (Bounded Contexts), los subdominios y el mapeo de contextos.

Un contexto delimitado establece los límites dentro de los cuales un modelo tiene un significado consistente.

Un préstamo puede tener representaciones distintas en los contextos de contratos, finanzas y contabilidad.

Al contexto de contratos le interesan las condiciones comerciales y los pasos para formalizar el acuerdo. El de contabilidad puede centrarse en los asientos, las clasificaciones y las obligaciones normativas.

Cada contexto puede tener su propio modelo.

Los eventos de integración pueden ofrecer puntos explícitos de colaboración entre contextos sin exigir que todos compartan el mismo modelo de dominio.

Técnicas como Event Storming pueden ayudar a identificar los hechos relevantes, las políticas que reaccionan a ellos y los límites de responsabilidad.

El valor de ese trabajo está en entender cómo fluye el proceso de negocio antes de llevarlo a componentes de software.

Una arquitectura orientada a eventos debería partir de ese entendimiento. La disponibilidad de un servicio de mensajería en la plataforma de la empresa no basta como punto de partida.

## Cómo los eventos de dominio y de integración preservan los límites

Para quienes diseñan la arquitectura, es especialmente importante distinguir los eventos de dominio de los de integración.

Ambos pueden representar el mismo hecho de negocio, pero tienen responsabilidades y alcances distintos, y evolucionan a ritmos diferentes.

**Eventos de dominio dentro del dominio**

Los eventos de dominio forman parte del modelo interno de un contexto delimitado. Sirven para expresar hechos relevantes y coordinar los comportamientos del dominio asociados a ellos.

Sus contratos responden al lenguaje y a las necesidades de ese contexto. A menudo se procesan en la misma aplicación, sin necesidad de comunicación por red ni de infraestructura de mensajería.

Según la estrategia elegida, sus manejadores pueden participar en la misma transacción que modifica el agregado.

Como forman parte del modelo interno, estos eventos pueden evolucionar con mayor libertad, siempre que se tenga en cuenta a sus consumidores internos.

**Eventos de integración entre contextos**

Los eventos de integración son contratos que pueden usar otros contextos o sistemas.

Su propósito es comunicar hechos que les interesan a otros participantes del ecosistema, manteniendo privado el funcionamiento interno del dominio.

Estos eventos suelen enviarse mediante mecanismos de comunicación distribuida, con procesamiento asíncrono y estrategias de consistencia eventual.

Como sus consumidores pueden ser independientes, los requisitos de compatibilidad, versionado, seguridad y gobernanza son más estrictos.

Un evento de dominio puede dar lugar a un evento de integración, pero no tiene que haber una correspondencia uno a uno.

Un contexto puede combinar varios hechos internos en un solo evento externo. También puede decidir que ciertos hechos nunca crucen sus límites.

![El agregado registra un evento de dominio. El evento llega a manejadores internos o se transforma en un evento de integración en la Outbox transaccional. El publicador lo envía a los contextos externos a través del broker.](/assets/images/articles/domain-events-architectural-perspective/02-domain-integration-events-es.webp)

Esta separación protege la autonomía del modelo interno.

Si publicamos nuestras estructuras de dominio directamente en una plataforma de mensajería, convertimos decisiones de implementación en contratos distribuidos.

Un cambio aparentemente sencillo en un agregado podría afectar a consumidores que mantienen otros equipos.

Habríamos reducido el acoplamiento temporal, pero quizá a costa de aumentar el acoplamiento semántico y dificultar que los sistemas evolucionen de forma independiente.

Definir el límite de integración es, por lo tanto, una responsabilidad explícita de la arquitectura.

## Una arquitectura orientada a eventos requiere más que mensajería

La arquitectura orientada a eventos es un estilo en el que producir y consumir eventos cumple un papel central en la comunicación y la coordinación de comportamientos.

La infraestructura de mensajería proporciona mecanismos para esa comunicación. Por sí sola, no determina el estilo arquitectónico.

Podemos usar un broker para enviar comandos.

Por ejemplo, un mensaje llamado GenerateLoanContract pide a un consumidor que ejecute una acción. Aunque se envíe de forma asíncrona, sigue siendo un comando.

En cambio, un mensaje llamado LoanApproved comunica un hecho que ya ocurrió.

Lo que distingue a ambos mensajes es la intención. El transporte puede ser el mismo.

También podemos construir aplicaciones con eventos de dominio sin adoptar una arquitectura distribuida ni usar un broker de mensajes.

Un monolito modular puede emplear eventos internos para conectar sus módulos y respetar sus límites y responsabilidades.

El DDD, los eventos de dominio, la EDA, la mensajería y los microservicios son conceptos distintos que pueden combinarse.

Confundirlos suele llevar a soluciones demasiado complejas para problemas relativamente sencillos.

## Consistencia distribuida y sus consecuencias

Una de las consecuencias más importantes de la comunicación asíncrona entre sistemas es que el estado se actualiza en momentos distintos.

Cuando el contexto de préstamos registra una aprobación, los demás contextos pueden enterarse más tarde.

Durante un tiempo, la información que muestran puede parecer contradictoria, aunque cada sistema sea consistente con su propio estado local.

Esto se relaciona con la consistencia eventual.

La consistencia eventual no significa tolerar discrepancias indefinidamente, y usar mensajería no la garantiza.

La convergencia depende de nuestra capacidad para entregar y procesar eventos, recuperarnos de fallas, manejar duplicados y reconciliar el estado cuando haga falta.

También debemos identificar qué operaciones pueden tolerar ese modelo.

Un tablero de análisis puede admitir unos minutos de atraso. Una notificación al cliente puede tolerar cierto tiempo de procesamiento.

En cambio, las operaciones que mueven dinero requieren garantías explícitas de autorización, unicidad e integridad.

Esas invariantes siguen vigentes en una arquitectura distribuida. Tenemos que decidir dónde y cómo garantizarlas.

El modelo de consistencia debe responder a las necesidades del negocio y a los atributos de calidad esperados. Una preferencia tecnológica no debería dictar esa decisión.

## Publicación confiable con Transactional Outbox

Consideremos un servicio que necesita persistir la aprobación de un préstamo y publicar un evento de integración.

Una implementación que parece natural sería guardar los datos y después publicar el mensaje.

Eso deja una ventana de falla entre ambas operaciones.

Si la aplicación falla después de persistir la aprobación pero antes de publicar el mensaje, es posible que los demás sistemas nunca se enteren de que el préstamo fue aprobado.

Invertir el orden deja otra ventana de falla. El mensaje podría publicarse antes de que los datos se guarden correctamente.

Es el problema de la doble escritura, conocido como *dual write*.

El patrón Transactional Outbox busca resolverlo guardando el cambio de negocio y el registro del mensaje saliente dentro del mismo límite transaccional.

![La unidad de trabajo guarda el estado del agregado y el registro de la Outbox en la misma transacción. El publicador envía el mensaje a los consumidores a través de un broker.](/assets/images/articles/domain-events-architectural-perspective/03-transactional-outbox-es.webp)

Tras confirmar la transacción, un proceso independiente identifica los registros pendientes y los publica.

Según la plataforma, ese proceso puede recurrir a consultas periódicas (*polling*) o a la captura de cambios en los datos (CDC).

La Outbox mejora considerablemente la confiabilidad de la publicación, aunque quedan otros problemas propios de la comunicación distribuida.

Imaginemos que el mensaje se publica correctamente, pero el proceso que lo publica falla antes de registrar el resultado en la Outbox.

El mensaje podría publicarse otra vez.

Por eso necesitamos consumidores idempotentes.

El [estudio de caso de dotnet-observability-lab](/es/case-studies/dotnet-observability-lab/#decisions) muestra cómo la Outbox acompaña la escritura de negocio y cómo la Inbox protege al consumidor cuando el broker vuelve a entregar un mensaje.

## Idempotencia y garantías de entrega

En los sistemas distribuidos, tenemos que prever mensajes duplicados, atrasados, entregados fuera de orden o temporalmente no disponibles.

La arquitectura debe contemplar estos escenarios como condiciones normales de operación.

Con la entrega de al menos una vez (*at-least-once*), el consumidor debe estar preparado para recibir el mismo mensaje más de una vez.

Una operación idempotente garantiza que procesar de nuevo una misma intención no produzca efectos adicionales indebidos.

En el ejemplo del préstamo, recibir dos veces un mensaje de autorización de desembolso no puede terminar en dos transferencias.

El patrón Inbox es una forma de registrar los mensajes ya procesados. Cuando ese registro y el efecto de negocio forman parte de la misma transacción, podemos evitar que se repitan ciertos cambios locales.

Las operaciones externas pueden requerir garantías adicionales, como claves de idempotencia, restricciones de unicidad, protocolos de confirmación y reconciliación.

El orden también importa. Los eventos de un agregado pueden llegar en un orden distinto del que tenían al producirse. Particionar los eventos, versionar el agregado y tratar los eventos atrasados puede ayudar a mantener un procesamiento coherente.

También debemos tener cuidado con las promesas de procesamiento exactamente una vez (*exactly-once*).

Una plataforma puede ofrecer esa garantía dentro de ciertos límites técnicos. Eso no protege automáticamente de duplicados a toda la operación de negocio si intervienen bases de datos y sistemas externos.

Quien diseña la arquitectura debe evaluar las garantías de extremo a extremo y considerar más que lo que anuncia el broker.

En el [estudio de caso de ReliableWebhooks](/es/case-studies/reliable-webhooks/#tradeoffs), un identificador estable ayuda al destinatario a reconocer duplicados. El sistema receptor decide cómo evitar un segundo efecto al procesar el webhook.

## ¿Coreografía u orquestación?

Cuando varios contextos participan en un proceso distribuido, suelen aparecer dos estrategias: coreografía y orquestación.

En la coreografía, los participantes reaccionan a los eventos y producen otros nuevos. Puede que no exista un coordinador central para todo el proceso.

En la orquestación, un componente es explícitamente responsable de coordinar las etapas del proceso.

![En la orquestación, el gestor del proceso envía comandos a contratos, finanzas y contabilidad. Contratos y finanzas devuelven ContractSigned y LoanDisbursed. En la coreografía, préstamos publica LoanApproved para contratos, que publica ContractSigned para finanzas. Finanzas publica LoanDisbursed para contabilidad.](/assets/images/articles/domain-events-architectural-perspective/04-coreografia-orquestracao-es.webp)

La coreografía puede funcionar bien cuando los comportamientos son relativamente independientes y la autonomía de los participantes tiene mucho peso.

Los procesos largos, con múltiples dependencias, compensaciones y reglas de tiempo, pueden volverse difíciles de entender y operar cuando todo el flujo se reparte entre los consumidores.

La orquestación permite ver mejor el estado del proceso y facilita el control de ciertas etapas, a cambio de asumir una responsabilidad adicional de coordinación.

Patrones como Saga y Process Manager pueden ayudar a organizar ese trabajo.

Una compensación no equivale necesariamente a un *rollback*. Por ejemplo, revertir una transferencia que ya se realizó puede requerir una nueva operación sujeta a reglas específicas del negocio.

Ninguna estrategia es superior en todos los casos. La elección depende de qué tan crítico es el proceso, de sus necesidades de trazabilidad, de los límites de la organización y de la complejidad operativa.

En muchos ecosistemas tiene sentido combinar ambas estrategias.

## Gobernanza y evolución de los contratos

En una arquitectura distribuida, los eventos de integración deben tratarse como contratos de comunicación.

Eso implica considerar la evolución de los esquemas, la compatibilidad, las responsabilidades de publicación, las políticas de consumo y la seguridad de los datos.

Un sobre de evento simplificado podría verse así:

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

El ejemplo separa los metadatos de comunicación de los datos del evento.

Estándares como CloudEvents ayudan a estandarizar los sobres de eventos. Especificaciones como AsyncAPI facilitan la documentación de contratos asíncronos, y los registros de esquemas pueden apoyar la gobernanza y la validación de compatibilidad.

Estas herramientas se complementan. Aun así, los productores y los consumidores tienen que definir quién se hace cargo de cada responsabilidad.

Un cambio incompatible debe tomar en cuenta a los consumidores actuales, cómo van a migrar y si las versiones deben coexistir.

También debemos evitar publicar datos personales o financieros innecesarios.

Los eventos pueden replicarse, almacenarse, volver a procesarse y enviarse a distintos entornos. Exponer información por esa vía puede tener consecuencias más amplias que en una integración convencional.

La minimización de datos, la autorización de los consumidores, la retención y el cumplimiento normativo deben formar parte del diseño de la arquitectura.

Tener acceso a un tema de mensajería no basta. El consumidor también debe estar autorizado para recibir la información que contiene el contrato, de acuerdo con su finalidad de negocio.

## Observabilidad en arquitecturas orientadas a eventos

En una aplicación tradicional, a menudo podemos seguir una operación mediante una secuencia de llamadas relativamente predecible.

En una arquitectura orientada a eventos, un mismo evento puede activar varios flujos independientes que se ejecutan en momentos distintos y en diferentes componentes.

Por eso, la observabilidad es fundamental.

Los identificadores de correlación, la causalidad y el rastreo distribuido ayudan a reconstruir las relaciones entre los eventos.

Observar solo los errores técnicos es insuficiente.

Los indicadores de CPU, memoria y disponibilidad pueden verse bien mientras miles de mensajes siguen esperando a que se procesen.

También necesitamos observar cuánto llevan pendientes los mensajes, el atraso de los consumidores, los intentos de procesamiento, los mensajes enviados a colas de mensajes no procesados (*dead-letter queues*) y el crecimiento de la Outbox.

Una *dead-letter queue*, por ejemplo, aísla los mensajes que no se pudieron procesar correctamente. La falla de procesamiento sigue por resolverse.

Todavía debemos asignar responsabilidades operativas y definir cómo investigar fallas, cuándo volver a procesar mensajes y qué estrategias usar para reconciliar el estado.

Más importante aún, debemos seguir indicadores del propio negocio.

¿Cuántos préstamos aprobados siguen pendientes de formalización? ¿Cuántos desembolsos autorizados siguen pendientes? ¿Cuánto debería tardar cada etapa?

Estas preguntas pueden orientar la definición de indicadores y objetivos de nivel de servicio para los procesos de negocio, más allá de la disponibilidad de cada componente.

Una arquitectura técnicamente disponible todavía puede quedar por debajo de sus objetivos de negocio.

## Cuándo evitar una arquitectura orientada a eventos

Un riesgo recurrente en la arquitectura de software es convertir patrones útiles en respuestas universales.

Usar microservicios o disponer de cierto broker en la plataforma no es razón suficiente para adoptar la EDA.

Las llamadas directas o las transacciones locales pueden ser más adecuadas para consultas que requieren respuestas inmediatas, validaciones síncronas, operaciones sencillas y procesos con invariantes estrechamente relacionadas.

Introducir eventos distribuidos también tiene un costo.

Hay que considerar la infraestructura, el almacenamiento, la retención, la observabilidad, el soporte operativo, el costo de volver a procesar mensajes, la evolución de esquemas, la seguridad y la capacitación de los equipos.

Todos esos aspectos forman parte de la evaluación de costos y beneficios.

Desde la perspectiva de FinOps, por ejemplo, debemos considerar cuánto cuesta publicar los mensajes, distribuirlos, almacenarlos, procesarlos del lado del consumidor y generar telemetría.

Un solo hecho de negocio puede activar varias operaciones distribuidas, cada una con su propio costo de cómputo y de operación.

En algunos casos, un monolito modular con eventos internos puede ofrecer los beneficios que necesitamos sin asumir la complejidad de una arquitectura distribuida.

En otros, puede bastar con adoptar eventos de integración de forma selectiva.

También podemos combinar la comunicación síncrona y la asíncrona, usando cada una donde mejor se ajuste al trabajo.

La madurez arquitectónica está en reconocer esas diferencias.

## Conclusión

Los eventos de dominio conectan nuestra comprensión del negocio con el diseño de las soluciones tecnológicas.

En el nivel táctico, ayudan a expresar hechos relevantes y a mantener la cohesión de los modelos.

En el nivel estratégico, identificar esos hechos ayuda a entender los límites de los contextos y las relaciones entre capacidades de negocio.

Cuando ciertos hechos tienen que cruzar esos límites, los eventos de integración ofrecen contratos de comunicación explícitos.

La arquitectura orientada a eventos ofrece una forma de organizar esa colaboración, y la infraestructura de mensajería proporciona los mecanismos para llevarla a la práctica.

Distribuir eventos también significa distribuir responsabilidades, estados y posibilidades de falla.

Debemos evaluar una arquitectura orientada a eventos por su capacidad para preservar las reglas de negocio, dar a los participantes la autonomía adecuada, evolucionar los contratos con seguridad y recuperarse de fallas previsibles. La cantidad de temas, colas o consumidores aporta poco para evaluar esas cualidades.

Quien diseña la arquitectura debe decidir dónde tiene sentido comunicarse mediante eventos.

Eso implica entender qué hechos merecen representación, cuáles se deben compartir, qué garantías hay que ofrecer y qué costos está dispuesta a asumir la organización.

Desacoplar tiene un costo. A menudo sustituimos dependencias explícitas por contratos, mecanismos de coordinación y responsabilidades operativas distribuidas.

El objetivo es encontrar un acoplamiento que permita satisfacer las necesidades de evolución, autonomía y confiabilidad del negocio. Reducirlo por sí solo es insuficiente.

La tecnología es solo una parte de la solución. Una arquitectura realmente orientada a eventos empieza por entender los hechos que mueven el negocio.

Quizá una de las responsabilidades más importantes de quien diseña la arquitectura sea lograr que las necesidades del negocio sigan guiando las decisiones tecnológicas.
