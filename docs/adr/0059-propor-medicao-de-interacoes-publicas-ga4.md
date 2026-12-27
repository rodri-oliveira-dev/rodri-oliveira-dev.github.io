# ADR 0059 · Propor medição de interações públicas com GA4

## Status

Proposed

## Context

As [ADRs 0053](0053-propor-ga4-com-consentimento-basico.md) e [0057](0057-propor-eligibilidade-e-recuperacao-ga4.md) estabelecem consentimento básico, contenção e recuperação por capacidade. A [ADR 0058](0058-propor-ga4-em-pwa-instalado.md) propõe ampliar a elegibilidade ao PWA com autorização independente. A medição explícita existente cobre visualizações, intenção de download e links profissionais. As listagens de artigos e várias interações públicas ainda ficam fora dessa análise.

## Decision

Usar o emissor existente para as listagens e para os novos eventos públicos. A elegibilidade parte do endereço de entrada registrado antes das alterações de histórico. Além da canônica e das âncoras revisadas, aceitar `tag` publicado no catálogo e `utm_source` com valor aprovado. Separar o filtro digitado em um documento já elegível da entrada por uma URL de busca. Eventos usam a canônica e omitem o conteúdo de qualquer filtro. A origem é uma categoria extraída de hosts HTTPS conhecidos. Uma UTM pode declarar uma campanha, mas sua presença isolada fica na categoria direto ou indeterminado.

Reutilizar os ganchos da interface. A instalação depende de `appinstalled` confiável. A leitura usa progresso e tempo visível observados no próprio documento. RSS e cópia de link exigem confirmação da área de transferência. A chamada da opção de compartilhamento nativa registra uma solicitação ao sistema. A troca de idioma exige chegada ao destino comprovada por um recibo de sessão curto e pelo referenciador interno. O recibo nasce durante um clique com coleta ativa, é consumido uma vez e só tem efeito se o consentimento e o ciclo do documento de destino estiverem vigentes. Os resultados confirmados e as intenções usam valores fixos no [contrato de eventos](../specs/ga4-consent.md#eventos-e-atribuição).

Medição otimizada automática atribuiria significados e parâmetros fora desse contrato. Inferir instalação pela presença de uma janela independente, leitura por rolagem final ou entrega pelo retorno da API Web Share confundiria comportamentos distintos. A medição explícita prefere cobertura menor à atribuição sem evidência.

Registrar `book_download_intent` ao ativar um dos links oficiais de PDF ou EPUB nas três páginas de Engenharia .NET, sob os mesmos gates. A medição usa somente a extensão permitida e o contexto já aprovado da página. O GitHub Releases serve o arquivo e o portfólio observa apenas a ativação do link. A medição otimizada de downloads permanece desabilitada.

## Consequences

Os novos eventos passam pelos mesmos gates de consentimento e transporte. A disponibilidade de confirmação de instalação, compartilhamento e armazenamento varia por navegador e dispositivo. A cobertura da leitura é estimada e a atribuição depende dos sinais que o navegador torna observáveis. A emissão prescinde de dados de formulário, termos de busca, destinatários, identificadores e conteúdo copiado.

A propriedade GA4 precisa de revisão administrativa do parâmetro `traffic_source` e de decisão sobre eventos principais. Alterações administrativas e uso da tag real dependem de autorização. A [SDD](../specs/ga4-consent.md) e o [runbook](../privacy/analytics/runbook.md#homologação-dos-novos-eventos) descrevem os limites e a homologação. O PR combinado exige Full pela lógica do Service Worker introduzida para PWA, além da publicação protegida da Cloudflare.
