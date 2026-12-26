---
id: dev-containers-dotnet-pt
translation_id: dev-containers-dotnet
title: "Dev Containers em projetos .NET: quando valem a pena e como começar"
description: "Como alinhar o SDK .NET, adicionar PostgreSQL com Docker Compose e configurar Testcontainers conforme as necessidades do ambiente local."
language: pt-BR
slug: dev-containers-em-projetos-dotnet
author: "Rodrigo de Oliveira"
tags:
  - dotnet
  - dev-containers
  - docker-compose
  - testcontainers
published_at: 2026-12-16
modified_at: 2026-12-26
status: published
original_url: "https://www.linkedin.com/pulse/dev-containers-em-projetos-net-rodrigo-de-oliveira-b9q2f/"
cover_image: "/assets/images/articles/dev-containers-dotnet/cover.webp"
cover_alt: "Dev Containers em .NET: Docker Compose, PostgreSQL e Testcontainers, com os arquivos devcontainer.json e docker-compose.yml na tela."
---

Na primeira semana de um projeto .NET, instalar o SDK e rodar `dotnet build` costuma bastar. Volte ao mesmo repositório depois de algumas APIs, um banco local e uma suíte de integração. Para chegar ao primeiro build, quem entra no time já precisa acertar a versão do SDK, descobrir quais serviços iniciar e configurar o editor.

É aí que eu consideraria um Dev Container. Com a configuração versionada junto com o código, o terminal do VS Code passa a usar as ferramentas do container. Isso reduz o trabalho de preparar cada máquina. A arquitetura do host, a configuração do Docker, as credenciais e as dependências externas continuam influenciando o resultado. Se a única exigência de uma biblioteca for instalar o SDK e esse passo já funciona bem, o custo de manter um container pode superar o ganho.

## O que vai no ambiente de desenvolvimento

O Dockerfile de uma API ASP.NET pode usar o SDK para gerar os arquivos publicados e uma imagem de runtime para executá-los. O que orienta essa imagem é a execução da aplicação. No Dev Container, a rotina de trabalho com o código orienta a escolha. SDK, depurador, extensões e ferramentas de diagnóstico cabem no ambiente de desenvolvimento. A imagem de produção leva as dependências necessárias em execução.

## Comece pelo SDK

Com o VS Code, a extensão [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) instalada no editor local e um ambiente Docker compatível com containers Linux, crie `.devcontainer/devcontainer.json` na raiz do repositório. Para uma solução em .NET 10 LTS, a configuração abaixo usa uma imagem pronta. Vale reservar um Dockerfile próprio para ferramentas ou ajustes que a imagem base ainda não oferece. [Guia do VS Code](https://code.visualstudio.com/docs/devcontainers/create-dev-container) · [Política de suporte do .NET](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)

```json
{
  "name": ".NET development",
  "image": "mcr.microsoft.com/devcontainers/dotnet:3-10.0"
}
```

Em `3-10.0`, o `3` identifica a versão principal da imagem de desenvolvimento e `10.0` identifica a linha do .NET. A tag pode receber atualizações e não fixa uma versão exata do SDK. O `global.json` define a seleção entre os SDKs disponíveis. Por exemplo, com `version: "10.0.100"` e `rollForward: "latestFeature"` no objeto `sdk`, a CLI pode escolher a faixa de recursos (*feature band*) e o patch mais recentes da linha 10.0 instalados, a partir de 10.0.100. Com `rollForward: "disable"`, o SDK precisa corresponder à versão exata. Se nenhum SDK disponível satisfizer a política, ajuste a imagem ou instale um SDK compatível. [Tags oficiais da imagem](https://github.com/devcontainers/images/tree/main/src/dotnet#using-this-image) · [Regras do global.json](https://learn.microsoft.com/pt-br/dotnet/core/tools/global-json)

Abra a raiz do repositório no VS Code e execute **Dev Containers: Reopen in Container**. No terminal do container, a partir da raiz, liste os SDKs instalados e confira com `dotnet --info` qual foi selecionado. Depois rode a sequência que o time usa para validar alterações.

```bash
dotnet --list-sdks
dotnet --info
dotnet restore
dotnet build
dotnet test
```

Em um repositório com várias soluções ou projetos, informe o caminho do `.sln`, `.slnx` ou `.csproj` em cada comando de restore, build e teste, conforme o alvo. Se quiser automatizar o restore, use `postCreateCommand` com o mesmo caminho.

## Adicione Compose quando precisar de um banco local

Se a equipe precisa subir a API e explorar dados entre sessões, um PostgreSQL persistente já justifica um segundo serviço. Coloque o exemplo abaixo em `.devcontainer/compose.yaml`. O usuário e a senha são valores fictícios exclusivos para desenvolvimento local.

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

Substitua o `devcontainer.json` anterior pelo arquivo abaixo. `dockerComposeFile` é relativo ao JSON, então `compose.yaml` aponta para o arquivo vizinho. Já o `..` do volume é relativo ao arquivo Compose e aponta para a raiz do repositório. O VS Code se conecta ao serviço `app` e abre a pasta em que o código foi montado. O `postCreateCommand` pressupõe uma solução ou um projeto selecionável na raiz. [Dev Containers com Docker Compose](https://code.visualstudio.com/docs/devcontainers/create-dev-container#_use-docker-compose)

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

Na rede padrão do Compose, os serviços se encontram pelo nome. A aplicação em `app` se conecta a `postgres:5432` e pode usar esta string de conexão local de exemplo.

```ini
Host=postgres;Port=5432;Database=appdb;Username=app;Password=app
```

A comunicação entre os dois serviços funciona sem publicar a porta no host. Se um cliente de banco rodar no host, você pode publicar `127.0.0.1:5433:5432` em `ports` no serviço `postgres`, desde que a porta local 5433 esteja livre. Nesse caso o cliente no host usa `127.0.0.1:5433` e a aplicação continua usando `postgres:5432`. [Rede do Compose](https://docs.docker.com/compose/how-tos/networking/) · [Publicação de portas](https://docs.docker.com/engine/network/port-publishing/)

O `depends_on` simples só ordena a inicialização. Com `condition: service_healthy`, o Compose aguarda o `pg_isready` indicar que o PostgreSQL aceita conexões TCP antes de iniciar `app`. A verificação indica prontidão do servidor. Migrações e disponibilidade do esquema ficam a cargo do fluxo da aplicação. [Ordem de inicialização no Compose](https://docs.docker.com/compose/how-tos/startup-order/) · [Manual do pg_isready](https://www.postgresql.org/docs/16/app-pg-isready.html)

O campo `customizations.vscode.extensions` configura extensões no ambiente de trabalho. Usei C# e [Container Tools](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-containers) no exemplo com Compose. C# Dev Kit, EditorConfig ou suporte a YAML podem entrar quando ajudarem no trabalho diário. Dev Containers é a extensão instalada no VS Code local para abrir o ambiente.

## Deixe Testcontainers cuidar das dependências dos testes

Se a suíte já cria um PostgreSQL temporário com Testcontainers, ela pode continuar usando seu próprio banco. O volume do Compose atende ao desenvolvimento manual, onde faz sentido preservar dados entre execuções.

Com `dotnet test` rodando no Dev Container, o processo de teste precisa acessar um daemon Docker compatível e alcançar as portas publicadas pelos containers de teste. Confira primeiro se a suíte já funciona. Se o ambiente permitir reutilizar o Docker do host, uma opção é mesclar o bloco `features` abaixo ao `devcontainer.json` existente. A Feature instala a CLI e prepara o acesso ao socket do host. [Feature Docker outside of Docker](https://github.com/devcontainers/features/tree/main/src/docker-outside-of-docker)

```json
{
  "features": {
    "ghcr.io/devcontainers/features/docker-outside-of-docker:1": {}
  }
}
```

O acesso ao socket e o endereço das portas variam conforme o ambiente. No cenário de containers irmãos com Docker Desktop, a documentação do Testcontainers para .NET orienta usar `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` para chegar às portas publicadas. Ela também descreve o uso de `/var/run/docker.sock.raw` em uma montagem direta do socket nesse cenário. Confira o endpoint e as permissões onde a suíte vai rodar, especialmente se o Docker usar modo rootless ou um daemon remoto. [Testcontainers para .NET dentro de um container](https://dotnet.testcontainers.org/dind/)

Processos com acesso ao socket podem instruir o daemon a criar outros containers e montar arquivos acessíveis ao daemon. Em um host com Docker Engine executando como root, esse acesso pode equivaler a controle do host. Eu só habilitaria essa configuração em um workspace confiável e com permissão para acessar o daemon. [Segurança do daemon Docker](https://docs.docker.com/engine/security/#docker-daemon-attack-surface)

Os testes de ingestão do [dotnet-observability-lab](/case-studies/dotnet-observability-lab/#evidence) mostram essa abordagem em um projeto .NET. A suíte usa Testcontainers para iniciar seu próprio PostgreSQL.

## Como eu adotaria no time

1. Começaria com a imagem do SDK e validaria restore, build e testes dentro do container.
2. Rodaria a suíte de integração nos ambientes usados pelo time. Configuraria acesso ao Docker se os testes precisassem dele.
3. Adicionaria PostgreSQL, Redis ou mensageria ao Compose quando um fluxo local pedisse o serviço. Se a equipe precisa publicar e consumir mensagens durante o desenvolvimento, escolheria Kafka ou uma alternativa conforme os recursos de que a aplicação depende. Cada serviço tem custo de inicialização e manutenção.
4. Deixaria no README os pré-requisitos, o comando **Dev Containers: Reopen in Container** e os comandos de validação. Depois de alterar a configuração em `.devcontainer/`, usaria **Dev Containers: Rebuild Container**.

O primeiro ambiente já vale se tornar o build previsível para quem acabou de clonar o repositório. O próximo serviço deve resolver um problema que a equipe já encontra ao trabalhar no código.
