---
id: dev-containers-dotnet-en
translation_id: dev-containers-dotnet
title: "Dev Containers for .NET: When to use them and how to start"
description: "Start with the .NET SDK, then add PostgreSQL with Docker Compose and configure Testcontainers when your development workflow needs them."
language: en
slug: dev-containers-for-dotnet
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
cover_alt: "Dev Containers in .NET: Docker Compose, PostgreSQL and Testcontainers, with devcontainer.json and docker-compose.yml on screen."
---

A new .NET repository is easy to get started with when all you need is an SDK and `dotnet build`. A few services later, getting to that first build may mean matching an SDK policy, setting up a database, and figuring out how the integration tests start their dependencies. A README can tell everyone what to install, but each developer still has to assemble the environment.

That's when I'd consider a Dev Container. The setup lives alongside the code and gives the VS Code terminal a consistent set of tools. The host architecture, Docker configuration, credentials, and external services still matter. For a small library whose contributors can already get the right SDK without trouble, maintaining a container may be more work than it saves.

## Give the development and production images separate jobs

An ASP.NET API might use the SDK in a build stage and copy the published application into a runtime image. The production image carries what's needed to run the service. The Dev Container carries what developers use to change and verify it, including the SDK, debugger, editor extensions, and diagnostic tools.

## Get one solution building

Start with VS Code, the [Dev Containers extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) installed locally, and a Docker environment that can run Linux containers. From the repository root, create `.devcontainer/devcontainer.json`. This example uses a prebuilt image for .NET 10 LTS. A custom Dockerfile can wait until the project needs tools or settings the image does not provide. [VS Code setup guide](https://code.visualstudio.com/docs/devcontainers/create-dev-container) · [.NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)

```json
{
  "name": ".NET development",
  "image": "mcr.microsoft.com/devcontainers/dotnet:3-10.0"
}
```

In `3-10.0`, `3` is the development image's major version and `10.0` is the .NET version line. The tag can be updated in place, so it does not pin an exact SDK version. The `global.json` file governs SDK selection from what's available. For example, with `version: "10.0.100"` and `rollForward: "latestFeature"` under `sdk`, the CLI can select the latest installed feature band and patch in the 10.0 line, starting at 10.0.100. With `rollForward: "disable"`, it requires an exact match. If the image has no SDK that satisfies the policy, choose a different image or install a compatible SDK. [Official image tags](https://github.com/devcontainers/images/tree/main/src/dotnet#using-this-image) · [SDK selection rules](https://learn.microsoft.com/en-us/dotnet/core/tools/global-json)

Open the repository root in VS Code and run **Dev Containers: Reopen in Container**. From the root in the container terminal, list the SDKs and use `dotnet --info` to check which one the CLI selected. Then run the same commands you'd use to validate a change.

```bash
dotnet --list-sdks
dotnet --info
dotnet restore
dotnet build
dotnet test
```

If the repository has several solutions or projects, give restore, build, and test the appropriate path to a `.sln`, `.slnx`, or `.csproj` file. Use the same explicit path if you automate restore with `postCreateCommand`.

## Add a database when someone needs to use it

If developers regularly run the API and inspect data across sessions, a persistent PostgreSQL instance is a good reason to add Compose. Save this example as `.devcontainer/compose.yaml`. The example username and password are for local development only.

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

Replace the first `devcontainer.json` with the following file. `dockerComposeFile` is resolved relative to the JSON file, so it finds `compose.yaml` next to it. Compose resolves the volume's `..` from its own file, which puts the repository root at `/workspaces/app`. VS Code attaches to `app` and opens that directory. The restore hook assumes the root contains a solution or project that `dotnet restore` can select. [Dev Containers with Docker Compose](https://code.visualstudio.com/docs/devcontainers/create-dev-container#_use-docker-compose)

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

On the default Compose network, services reach one another by name. The API in `app` can connect to `postgres:5432` with this local example connection string.

```ini
Host=postgres;Port=5432;Database=appdb;Username=app;Password=app
```

Traffic between services needs no published host port. If you also use a database client on the host, you can add `127.0.0.1:5433:5432` under `ports` for `postgres`, provided local port 5433 is free. The host client then uses `127.0.0.1:5433` and the API keeps using `postgres:5432`. [Compose networking](https://docs.docker.com/compose/how-tos/networking/) · [Port publishing](https://docs.docker.com/engine/network/port-publishing/)

Plain `depends_on` gives you startup order. With `condition: service_healthy`, Compose waits for `pg_isready` to report that PostgreSQL accepts TCP connections before starting `app`. That check covers database server readiness. The application workflow still needs to run any migrations and ensure the schema is available. [Compose startup and health](https://docs.docker.com/compose/how-tos/startup-order/) · [pg_isready reference](https://www.postgresql.org/docs/16/app-pg-isready.html)

Use `customizations.vscode.extensions` for extensions that belong in the workspace. The Compose example includes C# and [Container Tools](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-containers). C# Dev Kit, EditorConfig, or YAML support can be useful if the team works with them. The Dev Containers extension stays installed in the local editor so it can open the workspace.

## Give integration tests their own dependencies

When Testcontainers already starts a temporary PostgreSQL instance for the suite, the tests can continue using it. The Compose database is there for developers who need to keep their data while running the application by hand.

Running `dotnet test` in a Dev Container requires the test process to reach a compatible Docker daemon and the ports published by the test containers. See if the suite already works before changing anything. If your setup allows access to the host daemon, you can merge the `features` block below into the existing `devcontainer.json`. The Feature installs the CLI and sets up access to the host socket. [Docker outside of Docker Feature](https://github.com/devcontainers/features/tree/main/src/docker-outside-of-docker)

```json
{
  "features": {
    "ghcr.io/devcontainers/features/docker-outside-of-docker:1": {}
  }
}
```

Socket access and published port addresses depend on the environment. For a sibling-container setup on Docker Desktop, the Testcontainers for .NET guide uses `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` to reach those ports. It also documents `/var/run/docker.sock.raw` for a direct socket mount in that setup. Check the endpoint and permissions in the environment where the tests will run, especially with rootless Docker or a remote daemon. [Testcontainers for .NET in a container](https://dotnet.testcontainers.org/dind/)

A process with socket access can ask the daemon to start containers and mount files the daemon can access. With a rootful Docker Engine, that can amount to control of the host. I'd grant that access only in a trusted workspace where it's permitted. [Docker daemon security](https://docs.docker.com/engine/security/#docker-daemon-attack-surface)

The [dotnet-observability-lab](/en/case-studies/dotnet-observability-lab/#evidence) ingestion tests show this approach in a .NET project. The suite uses Testcontainers to start its own PostgreSQL instance.

## Roll it out in steps

1. Use the development image and get restore, build, and tests working in the container.
2. Run the integration suite on the setups the team uses. Configure Docker access if the suite requires it.
3. Add services when a recurring development task needs them. If people routinely test message producers or consumers locally, pick Kafka or an alternative based on the behavior the application relies on. Every service adds startup and maintenance costs.
4. Document prerequisites, **Dev Containers: Reopen in Container**, and the validation commands in the README. After a change under `.devcontainer/`, apply it with **Dev Containers: Rebuild Container**.

A predictable first build is already a useful outcome. I'd add the next service when there's a concrete task the current environment makes harder than it needs to be.
