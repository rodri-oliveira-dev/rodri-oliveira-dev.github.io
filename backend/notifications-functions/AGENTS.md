# Regras do backend Azure Functions

As regras da raiz continuam aplicáveis. Em Flex Consumption Linux, qualquer função controlada por `AzureWebJobs.<FunctionName>.Disabled` deve ter identificador interno PascalCase alfanumérico, sem hífen. Mantenha o nome no manifesto `infra/terraform/function-switches.json` e valide por reflexão no teste .NET. A rota HTTP não deriva do identificador interno; preserve os contratos externos e verifique as Function Keys específicas antes de uma migração operacional.

O endpoint de teste manual precisa de identidade Entra e papel exatos, flag habilitada e prazo UTC futuro de no máximo uma hora. A expiração deve ser aplicada também ao consumidor da fila. Não use host/master keys como substituto de Function Keys individuais.
