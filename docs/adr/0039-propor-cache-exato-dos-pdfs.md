# 0039 — Propor cache exato dos PDFs derivados

## Status

Proposed

## Context

A #344 mede 23–46 s de preparação e geração PDF nas releases de 08/12/2026. Os três currículos HTML/CSS são a fonte de verdade; Full e Site Only precisam do conjunto completo e validado, inclusive nas prévias.

## Decision

Reutilizar uma Composite Action local com fingerprint SHA-256 do conjunto completo, dependências locais e ambiente de renderização. Cache nativo por chave exata sem fallback de chave, restrito à main protegida e ao SHA do evento. Nenhum PR lê ou grava esse cache. Validar arquivos, manifesto, hashes, ordem e paginação antes de incorporar; se a restauração falhar, gerar e validar todos. Dependência ou ambiente indeterminado desabilita o cache. Não promover PDFs públicos ou cache de checkout. Reutilizar o gerador e validador existentes.

Alternativas: sempre renderizar (mais simples, custo repetitivo); cache de browser/dependências (não elimina geração e amplia superfície); fingerprint global do commit (invalida artigos irrelevantes); cache por idioma (complexidade e risco de conjuntos parciais). A unidade atômica de três PDFs foi escolhida conforme RF02/RF03 da #344, apesar da possibilidade de granularidade futura.

## Consequences

O cache depende de equivalência do runner, versões e fontes; atualização de imagem ou dependência força regeneração. Instalação que altera o ambiente impede salvar sob fingerprint anterior. A retenção nativa e eviction podem causar misses; não alterar configuração administrativa. Chave corrompida imutável exige regeneração e rotação de esquema ou exclusão autorizada. Não há novo serviço, credencial, permissão ou publicação. Mudanças na action/workflows continuam inelegíveis para Site Only até baseline Full aprovada. Ver [spec #344](../specs/issue-344-resume-pdf-cache.md). Ganho real depende de benchmark integrado; aprovação humana continua pendente.
