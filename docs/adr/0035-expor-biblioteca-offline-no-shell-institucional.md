# Expor a biblioteca offline no shell institucional

## Status

Accepted

## Context

A ADR 0029 separa páginas institucionais pré-cacheadas de estudos de caso salvos por escolha do visitante. A lista de estudos aparece perto do rodapé e o fallback não oferece uma superfície dedicada para continuar a navegação. Uma biblioteca que dependa da rede para abrir falharia justamente quando é necessária. O índice local pode divergir do Cache Storage.

## Decision

Adotar três rotas estáticas de biblioteca, uma por idioma, no inventário institucional do shell. O worker ativo responde a uma consulta somente leitura para declarar rotas institucionais disponíveis apenas se o shell completo continuar no Cache Storage. A lista de estudos usa o cache salvo existente e metadados locais auxiliares; a presença de HTML e dos assets declarados no próprio registro do cache é exigida antes de mostrar um estudo como disponível. O fallback consulta o mesmo contrato e não imprime links offline antes da verificação. As rotas utilitárias recebem `noindex` e não entram no sitemap.

O cache salvo, os limites e o protocolo de salvamento da ADR 0029 permanecem. Não há persistência paralela, backend, precache editorial, `skipWaiting()` automático ou mudança de origem. A interface preserva a distinção entre preparação institucional e salvamento explícito.

A biblioteca apresenta as escolhas de leitura, progresso e cópias salvas pelo visitante. A consulta de disponibilidade institucional fica na página de fallback. A navegação normal abre o shell preparado quando a rede falha. O cache de execução fica reservado a respostas fora desse conjunto, de modo que uma versão obtida durante a publicação não sobreponha a cópia instalada.

A ativação não reescreve as cópias de artigos salvas. Alterações de interface que atingem edições já publicadas podem preservar os bytes dessas páginas, com verificação pelo digest publicado, e usar os recursos compartilhados para atualizar a interface. Isso mantém as cópias compatíveis entre a versão anterior, a atualização e um rollback. Alterações editoriais continuam publicando uma nova revisão pelo fluxo de verificação existente.

Alternativas consideradas: usar apenas o índice local (pode mentir após evicção); copiar toda a biblioteca editorial (excede limites); nova persistência IndexedDB (duplica estado); biblioteca somente online (não atende a jornada offline); links fixos no fallback (podem levar a outro fallback).

## Consequences

O shell passa a conter três documentos e o script de consulta de disponibilidade, aumentando os bytes da instalação verificada. Uma evicção parcial faz a interface deixar de afirmar que qualquer rota institucional está preparada, mesmo que algumas ainda possam abrir; essa escolha é conservadora. A primeira instalação continua exigindo rede, e o navegador pode apagar o cache. A publicação deve gerar novamente hashes/revisão e usar o fluxo completo de release para a mudança de lógica do worker. Rollback exige republicar um conjunto completo anterior pelos gates de release; não apagar globalmente os caches da origem.

Decisão aceita explicitamente pelo mantenedor em 05/12/2026. O aceite arquitetural não equivale à autorização de merge, publicação ou homologação física do PWA.
