# Ambiente de desenvolvimento

O Dev Container é opcional e pode ser usado no GitHub Codespaces ou no VS Code local com Docker e a extensão Dev Containers. Ele não altera a arquitetura de publicação nem concede acesso à infraestrutura Azure.

## Iniciar

1. No GitHub, use **Code > Codespaces > Create codespace** na branch desejada. Prefira uma máquina de dois núcleos inicialmente.
2. No VS Code local, abra a raiz do repositório e execute **Dev Containers: Reopen in Container**.
3. Aguarde a criação do ambiente e confira as versões:

```bash
node --version
python3 --version
dotnet --version
terraform version
gh --version
az version
```

Node.js 24 e .NET 10 acompanham as linhas utilizadas no CI; Terraform usa 1.17.2, conforme o workflow de validação. A imagem base e as ferramentas com versões por linha podem receber atualizações: não se trata de um build bit a bit reproduzível. As Features são versionadas e gerenciadas pelos mantenedores da especificação Dev Containers.

## Site e validações

A partir da raiz:

```bash
python3 -m http.server 8080 --bind 127.0.0.1
```

Abra a porta 8080 pelo painel **Ports**, mantendo a visibilidade privada. No VS Code desktop também é possível utilizar a tarefa existente **Site: servir em localhost:8080**.

Use **Tasks: Run Task** e selecione **Validar: conjunto local rápido** ou **Validar: repositório completo**. As tarefas existentes reutilizam as verificações JavaScript, Python, .NET e Terraform. Não é necessário instalar Angular CLI nem executar npm install para servir o site estático.

Para testes cross-browser, instale sob demanda o Playwright na mesma versão do workflow PWA (consulte `.github/workflows/pwa.yml` antes de atualizar):

```bash
npm install --no-save --no-package-lock --ignore-scripts playwright@1.65.0
npx --no-install playwright install --with-deps chromium
```

Consulte o workflow para a preparação do fixture HTTP e a execução dos cenários. Não altere a CSP do site publicado para acomodar o ambiente local.

## Backend local

Para compilar e testar sem credenciais Azure:

```bash
dotnet restore backend/notifications-functions/Notifications.Functions.slnx --locked-mode
dotnet build backend/notifications-functions/Notifications.Functions.slnx --no-restore --configuration Release
dotnet test backend/notifications-functions/Notifications.Functions.slnx --no-build --configuration Release
```

A execução do host é opcional: instale Azure Functions Core Tools 4 e Azurite conforme a documentação do [backend](../backend/notifications-functions/README.md). Copie o exemplo de configuração para `local.settings.json` somente se ele ainda não existir e preserve os endpoints desabilitados, os placeholders e as opções de lançamento público e teste manual em false. Inicie o Azurite localmente, depois execute `func start` no diretório do projeto. Use a porta 7071 privada para o health check; isso não habilita um fluxo integrado de Web Push real, Cosmos DB ou Key Vault.

## Infraestrutura e segurança

```bash
terraform fmt -check -recursive infra/terraform
terraform -chdir=infra/terraform init -backend=false -input=false -lockfile=readonly
terraform -chdir=infra/terraform validate
```

O init baixa providers e cria arquivos locais, sem utilizar o backend remoto. Não autentique a CLI Azure para testes locais, não importe credenciais ou secrets de release para Codespaces e não execute plan autenticado, apply, destroy ou operações de State pelo ambiente. O Codespaces pode disponibilizar um token GitHub da sessão; não o inclua em arquivos ou logs. Mantenha as portas privadas e não encaminhe serviços de emulação para a internet.

## Custos

O ambiente não é iniciado automaticamente. Pare o Codespace quando terminar e exclua ambientes que não utiliza mais. O armazenamento pode continuar sendo contabilizado enquanto o ambiente está parado. Prebuilds permanecem desabilitados nesta proposta; a configuração e o orçamento de Codespaces são administrados separadamente no GitHub.
