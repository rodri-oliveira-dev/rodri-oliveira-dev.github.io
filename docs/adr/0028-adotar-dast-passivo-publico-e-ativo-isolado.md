# ADR 0028: Adotar DAST passivo público e ativo isolado

## Status

Proposed

## Context

O portfólio no GitHub Pages e a API Web Push em Azure Functions têm testes estáticos e de contrato, mas não possuíam análise dinâmica repetível das respostas HTTP. Um scanner ativo sobre o serviço público poderia criar ou revogar inscrições, consumir capacidade e testar endpoints administrativos fora da finalidade autorizada. Relatórios brutos do ZAP também podem conter corpos, chaves ou identificadores.

A `main` atual publica `GET /api/health` e `GET /api/web-push/config`; a origem da Function está no módulo público de configuração do frontend. Os handlers de `POST` e `DELETE /api/subscriptions` usam persistência Cosmos, controle de abuso e capacidades. O endpoint administrativo `/api/web-push/test` é separado e protegido por identidade. Não há OpenAPI versionado para importar.

## Decision

Propor um workflow independente, manual e semanal, com três alvos. O cliente controlado envia apenas GET/OPTIONS permitidos para origens públicas exatas por meio do proxy ZAP; o Automation Framework executa análise passiva e produz os relatórios. O inventário do frontend deriva do sitemap versionado e inclui os recursos PWA. O backend público usa apenas as rotas de leitura e preflights autorizados. A execução manual aceita seleção explícita; a execução semanal inclui os três alvos e aplica política estrita de alertas.

Para o scan ativo, compilar um projeto de teste separado com os mesmos handlers HTTP e atributos de rota da Function. O host de Azure Functions executa com persistência em memória, VAPID sintético, serviço administrativo negado e Azurite local; o consumidor de fila não integra esse assembly. Functions, Azurite e ZAP compartilham uma rede Docker `internal`, sem publicação de portas ou socket Docker no scanner. Um preflight valida egress, respostas de negócio e negação administrativa antes do active scan. O projeto de produção não referencia o host de teste.

Os artifacts contêm metadados de método, rota e status e diagnóstico por ocorrência: ID/referência da regra, nome validado, severidade, rota, diretiva ou parâmetro e evidência somente quando pertencem a um vocabulário seguro. Campos ausentes ou não reconhecidos ficam marcados como ausentes/ocultados, com motivo. Corpos, query strings, valores de headers, chaves, identificadores e relatórios brutos continuam excluídos. A configuração versionada do domínio fornece papéis de identidade, mas a allowlist DAST decide separadamente quais hosts exatos podem ser escaneados. Redirects são inspecionados e validados sem seguimento implícito. Exceções exigem ID, alvo, caminho exato, justificativa, referência, responsável e validade. Falhas de ferramenta, isolamento, cobertura ou relatório são `ERROR`; High/Medium não aceitos são `ALERTS` e bloqueiam no modo estrito.

### Revisão do orçamento em 14/12/2026

O orçamento inicial de 36 GETs evoluiu para 37 páginas de sitemap e dois recursos PWA. O [PR editorial #423](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/423) eleva o inventário de 35 para 41 páginas com três índices e três traduções. Depois da abertura dos índices, cada publicação trilíngue acrescenta três páginas.

Propor um teto fixo de 56 páginas e reservar duas posições para os recursos PWA, para um máximo de 58 requisições ao inventário HTTPS por execução. As 15 posições livres após a estreia comportam outras cinco publicações trilíngues, considerando apenas crescimento editorial. O total deriva do limite de páginas e da lista de recursos PWA usada para montar o inventário. A checagem de upgrade HTTP continua separada.

A alternativa de elevar o limite só até 41 páginas retomaria a revisão na próxima publicação trilíngue. Ajustar o teto automaticamente ao tamanho do sitemap removeria o limite independente de tráfego. A cobertura integral do inventário, a allowlist, os métodos HTTP, a validação de origem e o bloqueio antecipado de duplicatas e excessos seguem a política existente.

O probe conserva o prazo global de 330 segundos e o job conserva o prazo de 10 minutos. Uma média hipotética de cinco segundos por requisição consumiria 290 segundos no teto, antes da sobrecarga do probe. A confirmação do desempenho em produção depende de medição autorizada. Excesso de inventário ou tempo esgotado gera erro, mesmo com respostas parciais. A mudança exige o perfil Full; este PR propõe o ajuste sem homologação por scan em ambiente publicado.

## Alternatives considered

- Executar active scan contra a Function pública: rejeitado pelos efeitos potenciais sobre inscrições, custos e dados reais.
- Usar apenas o ZAP Baseline Action contra uma URL: oferece menos controle sobre método, rota, redirect, cobertura e artifacts.
- Introduzir bypass de DI ou autenticação no pacote de produção: rejeitado por ampliar a superfície de risco e acoplar o teste à release.
- Provisionar ambiente Azure dedicado: rejeitado pelo custo recorrente, credenciais e manutenção adicional.

## Consequences

O workflow consome minutos de runner. A proposta inicial previa até 36 GETs no frontend e 12 requisições de leitura/preflight no backend por execução. A revisão de 14/12/2026 altera somente o orçamento do frontend. Não cria recursos Azure, altera gates de release ou faz deploy. A origem pública e o sitemap exigem manutenção junto às mudanças futuras de contrato; divergências bloqueiam o scan em vez de produzir sucesso vazio.

O host efêmero exercita handlers e validação reais, mas não reproduz Easy Auth, Cosmos, Key Vault, limites de produção ou a rede Azure. O preflight administrativo comprova apenas negação sem identidade. Achados de CSP no GitHub Pages precisam distinguir meta tag de header, sem supressão automática. Esta ADR permanece Proposed até aprovação humana; o workflow não a aceita por conta própria.

### Complemento proposto da #515 — 28/12/2026

Separar gateway canônico (4 GET/OPTIONS de configuração pública) e origem Azure direta (8 GET/OPTIONS de health e configuração, 12 com segundo Origin aprovado). Teto agregado fixo de 16: não autoriza discovery, credenciais, métodos de escrita ou novos hosts arbitrários. Esperar 401 na configuração direta sem identidade e manter a verificação de CORS por camada. O host descartável registra o validador de identidade real com dados fabricados, sem alterar autenticação produtiva. O schema sanitizado 3 registra destino e falha por fase/código; qualquer falha operacional ou cobertura incompleta bloqueia a consolidação. A revisão mantém esta ADR Proposed, os limites de active scan e a política de exceções. Rollback: reverter o complemento do scanner/fixture sem alterar borda nem Azure; a versão anterior não deve ser interpretada como cobertura válida do gateway.
