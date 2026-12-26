---
id: dev-containers-dotnet-es
translation_id: dev-containers-dotnet
title: "Dev Containers en proyectos .NET: cuándo convienen y cómo empezar"
description: "Configura el SDK de .NET, agrega PostgreSQL con Docker Compose y ajusta Testcontainers según las necesidades de tu entorno de desarrollo."
language: es-419
slug: dev-containers-en-proyectos-dotnet
author: "Rodrigo de Oliveira"
tags:
  - dotnet
  - dev-containers
  - docker-compose
  - testcontainers
published_at: 2026-12-16
modified_at: 2026-12-26
status: published
cover_image: "/assets/images/articles/dev-containers-dotnet/cover.webp"
cover_alt: "Dev Containers en .NET: Docker Compose, PostgreSQL y Testcontainers, con los archivos devcontainer.json y docker-compose.yml en pantalla."
---

Una cosa es clonar una biblioteca .NET y compilarla con el SDK. Otra es llegar a un repositorio con varias APIs, PostgreSQL y una suite de integración que necesita levantar sus propios servicios. Si cada persona tiene que resolver esas dependencias en su equipo, llegar al primer build toma más tiempo del que debería.

En ese escenario, pondría la configuración del entorno de desarrollo en el repositorio. Con un Dev Container, el terminal de VS Code trabaja con las herramientas que define el proyecto. Seguimos dependiendo de la arquitectura del equipo, de cómo esté configurado Docker, de las credenciales y de los servicios externos. Si en el equipo basta con instalar el SDK y ese paso rara vez da problemas, mantener un contenedor puede ser un costo innecesario.

## Cada imagen tiene su propósito

Para publicar una API ASP.NET, un Dockerfile puede usar el SDK en la etapa de compilación y copiar la aplicación publicada a una imagen de runtime. Esa imagen contiene las dependencias necesarias para ejecutar el servicio. El Dev Container está pensado para trabajar en el código. Ahí tienen lugar el SDK, el depurador, las extensiones y las herramientas de diagnóstico.

## Primero, un SDK que funcione con el proyecto

Para empezar necesitas VS Code con la extensión [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) instalada en el editor local y un entorno Docker compatible con contenedores Linux. Crea `.devcontainer/devcontainer.json` en la raíz del repositorio. El ejemplo usa una imagen preparada para .NET 10 LTS. Un Dockerfile propio puede esperar hasta que el equipo necesite herramientas o ajustes que falten en la imagen base. [Guía de VS Code](https://code.visualstudio.com/docs/devcontainers/create-dev-container) · [Política de soporte de .NET](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)

```json
{
  "name": ".NET development",
  "image": "mcr.microsoft.com/devcontainers/dotnet:3-10.0"
}
```

La etiqueta `3-10.0` combina la versión principal de la imagen de desarrollo, `3`, con la línea de .NET, `10.0`. La etiqueta puede actualizarse y no fija una versión exacta del SDK. El archivo `global.json` define cómo se elige un SDK entre los disponibles. Por ejemplo, con `version: "10.0.100"` y `rollForward: "latestFeature"` en el objeto `sdk`, la CLI puede elegir la banda de características (*feature band*) y el parche más recientes que estén instalados en la línea 10.0, a partir de 10.0.100. Con `rollForward: "disable"`, exige una coincidencia exacta. Si la política no se puede satisfacer, cambia la imagen o instala un SDK compatible. [Etiquetas oficiales de la imagen](https://github.com/devcontainers/images/tree/main/src/dotnet#using-this-image) · [Selección del SDK con global.json](https://learn.microsoft.com/es-es/dotnet/core/tools/global-json)

Abre la raíz del repositorio en VS Code y ejecuta **Dev Containers: Reopen in Container**. Desde la raíz en el terminal del contenedor, revisa los SDK instalados y comprueba con `dotnet --info` cuál eligió la CLI. Sigue con los comandos que usarías para validar un cambio.

```bash
dotnet --list-sdks
dotnet --info
dotnet restore
dotnet build
dotnet test
```

Si el repositorio contiene varias soluciones o proyectos, indica la ruta del `.sln`, `.slnx` o `.csproj` que corresponda en cada comando de restauración, compilación y pruebas. Usa la misma ruta explícita si automatizas la restauración con `postCreateCommand`.

## Cuándo sumar PostgreSQL con Compose

Si el equipo levanta la API para explorar datos y necesita conservarlos entre sesiones, tiene sentido agregar PostgreSQL como servicio. Guarda el siguiente ejemplo en `.devcontainer/compose.yaml`. El usuario y la contraseña son valores de ejemplo exclusivos para desarrollo local.

```yaml
services:
  app:
    image: mcr.microsoft.com/devcontainers/dotnet:3-10.0
    volumes:
      - ..:/workspaces/app
    command: sleep infinity
    depends_on:
      postgres:
        condition: service_healthy

  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: app
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "app", "-d", "appdb"]
      interval: 5s
      timeout: 5s
      retries: 10
    volumes:
      - postgres-data:/var/lib/postgresql/data

volumes:
  postgres-data:
```

Actualiza también `devcontainer.json`. Como `dockerComposeFile` se resuelve desde el JSON, basta con el nombre `compose.yaml`. En el volumen, `..` se interpreta desde el archivo Compose y apunta a la raíz del repositorio. VS Code se conecta al servicio `app` y abre `/workspaces/app`, donde queda montado el código. El comando de restauración supone que `dotnet restore` puede seleccionar una solución o un proyecto en la raíz. [Dev Containers con Docker Compose](https://code.visualstudio.com/docs/devcontainers/create-dev-container#_use-docker-compose)

```json
{
  "name": ".NET development with PostgreSQL",
  "dockerComposeFile": "compose.yaml",
  "service": "app",
  "workspaceFolder": "/workspaces/app",
  "customizations": {
    "vscode": {
      "extensions": [
        "ms-dotnettools.csharp",
        "ms-azuretools.vscode-containers"
      ]
    }
  },
  "postCreateCommand": "dotnet restore"
}
```

Los servicios se encuentran por nombre en la red predeterminada de Compose. Desde `app`, la API accede a `postgres:5432` con una cadena de conexión local como esta.

```ini
Host=postgres;Port=5432;Database=appdb;Username=app;Password=app
```

Para ese intercambio no hace falta publicar el puerto de PostgreSQL en el host. Si vas a usar un cliente de base de datos desde el host, puedes agregar `127.0.0.1:5433:5432` a `ports` en el servicio `postgres`, siempre que el puerto local 5433 esté libre. En ese caso, el cliente usa `127.0.0.1:5433` y la API sigue usando `postgres:5432`. [Redes en Compose](https://docs.docker.com/compose/how-tos/networking/) · [Publicación de puertos](https://docs.docker.com/engine/network/port-publishing/)

La forma corta de `depends_on` indica el orden de arranque. La condición `service_healthy` hace que Compose espere a que `pg_isready` indique que PostgreSQL acepta conexiones TCP antes de iniciar `app`. La comprobación cubre el estado del servidor. Las migraciones y la disponibilidad del esquema quedan a cargo del flujo de la aplicación. [Orden de arranque en Compose](https://docs.docker.com/compose/how-tos/startup-order/) · [Manual de pg_isready](https://www.postgresql.org/docs/16/app-pg-isready.html)

Indica las extensiones del espacio de trabajo en `customizations.vscode.extensions`. El ejemplo con Compose incluye C# y [Container Tools](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-containers). C# Dev Kit, EditorConfig o el soporte para YAML se pueden sumar según el trabajo del equipo. Dev Containers se instala en el editor local y permite abrir el entorno.

## La base de datos de las pruebas tiene otro ciclo de vida

Una suite con Testcontainers puede seguir creando su propia instancia temporal de PostgreSQL. El servicio de Compose sirve para conservar los datos que el equipo usa al probar la aplicación de forma manual.

Al ejecutar `dotnet test` dentro del Dev Container, la suite debe poder comunicarse con un daemon de Docker compatible y alcanzar los puertos que publican los contenedores de prueba. Comprueba primero si las pruebas ya funcionan. Si el entorno permite reutilizar el Docker del host, puedes incorporar el bloque `features` siguiente al `devcontainer.json` que ya tienes. La Feature instala la CLI y configura el acceso al socket del host. [Feature Docker outside of Docker](https://github.com/devcontainers/features/tree/main/src/docker-outside-of-docker)

```json
{
  "features": {
    "ghcr.io/devcontainers/features/docker-outside-of-docker:1": {}
  }
}
```

El acceso al socket y la dirección de los puertos publicados dependen del entorno. Para una configuración de contenedores hermanos en Docker Desktop, la documentación de Testcontainers para .NET indica `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` para acceder a esos puertos. También describe el uso de `/var/run/docker.sock.raw` en un montaje directo del socket en ese escenario. Revisa el endpoint y los permisos donde vaya a correr la suite, en especial si usas Docker en modo rootless o un daemon remoto. [Testcontainers para .NET dentro de un contenedor](https://dotnet.testcontainers.org/dind/)

Un proceso con acceso al socket puede pedirle al daemon que cree contenedores y monte archivos a los que el daemon tiene acceso. Si Docker Engine se ejecuta como root, eso puede equivaler a controlar el host. Solo habilitaría ese acceso en un entorno de trabajo de confianza y con autorización. [Seguridad del daemon de Docker](https://docs.docker.com/engine/security/#docker-daemon-attack-surface)

Las pruebas de ingesta de [dotnet-observability-lab](/es/case-studies/dotnet-observability-lab/#evidence) muestran este enfoque en un proyecto .NET. La suite usa Testcontainers para iniciar su propia instancia de PostgreSQL.

## Cómo lo incorporaría al trabajo del equipo

1. Empezaría con el SDK y comprobaría que el proyecto restaura dependencias, compila y ejecuta sus pruebas dentro del contenedor.
2. Ejecutaría la suite de integración en los entornos del equipo. Configuraría el acceso a Docker si las pruebas lo requieren.
3. Incorporaría servicios a Compose cuando aparezca una necesidad recurrente. Si el flujo local requiere publicar y consumir mensajes, elegiría Kafka o una alternativa según el comportamiento que la aplicación necesite. Cada servicio suma tiempo de arranque y mantenimiento.
4. Dejaría en el README los requisitos, **Dev Containers: Reopen in Container** y los comandos de validación. Después de un cambio en `.devcontainer/`, aplicaría la configuración con **Dev Containers: Rebuild Container**.

Poder compilar el proyecto apenas se clona ya justifica una primera versión. Dejaría que el trabajo diario marque cuándo vale la pena sumar la siguiente pieza.
