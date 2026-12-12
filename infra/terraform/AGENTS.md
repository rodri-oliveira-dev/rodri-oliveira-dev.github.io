# Regras da infraestrutura Web Push

As regras da raiz continuam aplicáveis. Os App Settings `AzureWebJobs.<FunctionName>.Disabled` devem ser derivados exclusivamente de `function-switches.json`; cada nome precisa existir como `[Function(...)]` no backend e ser PascalCase alfanumérico para Linux. A validação .NET por reflexão e os testes Terraform são gates de revisão.

Terraform mantém o endpoint administrativo fechado por padrão. Uma janela excepcional usa identidade ARM separada, escopo da Function App, aprovação no Environment existente e prazo verificado pelo backend; o estado efetivo deve ser reconciliado após o fechamento. Não aplique este root nem modifique IAM/App Settings sem autorização operacional específica.
