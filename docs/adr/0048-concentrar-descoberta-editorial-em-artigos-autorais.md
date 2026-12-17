# 0048 — Concentrar a descoberta editorial em inglês e espanhol nos artigos autorais

## Status

Proposed

## Context

Os índices autorais em inglês e espanhol já são gerados a partir do Markdown versionado conforme a ADR 0044. As duas páginas de publicações externas replicam o caminho de entrada por idioma, e o lote RSS da issue #347 depende exclusivamente dessas superfícies. A preparação de Web Push ainda lê os catálogos históricos sob o contrato das ADRs 0005 e 0045.

## Decision

Usar `/en/articles/` e `/es/articulos/` como destino dos artigos em cada idioma. Preservar as URLs antigas com redirecionamento estático, seguindo `/pt-br/`. Retirar a descoberta das páginas de origem do sitemap, dos alternates e do shell precache. Desativar a coleta RSS de DEV Community e Hashnode. Manter os catálogos congelados para a compatibilidade de release e Web Push. Manter Publicações em português, o feed da newsletter e os feeds autorais localizados.

Manter as bibliotecas externas nos dois idiomas preservaria a consulta por plataforma, com o custo de manter duas entradas editoriais e importadores dedicados. Incorporar seus registros aos índices autorais misturaria links externos e artigos locais sob o mesmo contrato de publicação. O redirecionamento preserva a utilidade dos links antigos e mantém a identidade de cada fonte.

## Consequences

- A decisão substitui o trecho da ADR 0044 sobre a retomada do workflow RSS externo e limita a apresentação pública prevista na ADR 0036 ao acervo em português.
- As duas páginas de compatibilidade permanecem acessíveis online em seus endereços anteriores. Os índices de artigos continuam sujeitos às regras existentes de visita e salvamento offline.
- Os dados históricos e o reconhecimento das antigas branches permanecem disponíveis para reconciliação. Permissões, critérios de publicação e processamento de Web Push permanecem sob seus contratos vigentes.
