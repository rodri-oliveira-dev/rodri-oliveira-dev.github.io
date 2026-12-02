# Evidências de validação — issue #271

Baseline: `46258e1f70570f6aca656fc9c5f834975db3b38d` (main de 02/12/2026 UTC). A matriz a seguir registra os testes locais do candidato e seu estado original; a seção de consolidação ao final registra os resultados posteriores de CI, publicação e validação humana. O artefato Pages é montado por allowlist e validado com a mesma política do checkout.

## Cobertura e armazenamento

| Métrica | Baseline | Candidato |
| --- | ---: | ---: |
| Recursos de precache | 32 | 50 |
| Soma dos corpos em bytes | 322.435 | 768.394 |
| Orçamento institucional | — | 5.242.880 bytes |
| Limite individual | — | 2.097.152 bytes |

As nove rotas trilíngues de home, currículo e serviços, as duas páginas Web Push existentes e os três fallbacks estão no shell. O CSS relativo dos currículos também integra o shell. `/pt-br/` é redirecionamento legado excluído. Os 15 estudos de caso são editoriais, nunca precacheados. Screenshots, PDF, vCard e metadados sociais não são dependências de renderização offline.

## Matriz CA01–CA10

| CA | Teste e evidência local | Estado de conclusão |
| --- | --- | --- |
| CA01 | `test-pwa-browser.cjs`, contexto limpo em Chromium e WebKit; só home online, servidor parado e modo offline; 11 rotas com HTTP 200 do Service Worker, HTML/idioma correto, sem fallback; `servicos.css` e `curriculo.css` também vêm do worker. | Local aprovado; CI e dispositivo pendentes |
| CA02 | Mesmo teste remove o cache runtime antes de navegar offline pelas 11 rotas; navega diretamente entre PT-BR/EN/ES. Testes PWA unitários verificam expiração do runtime. | Local aprovado; CI pendente |
| CA03 | Navegador: estudo não visitado recebe fallback localizado; estudo salvo e imagem abrem offline; índice órfão é recuperado; salvos persistem após update e rollback; remoção individual funciona. | Local aprovado; CI pendente |
| CA04 | Navegador: seção vazia oculta na home, ação permanece no estudo; índice sem HTML/imagem é removido após evicção e ação de salvar reaparece. Unidade: falha de escrita no índice não oculta um estudo completo no Cache Storage. | Local aprovado; CI pendente |
| CA05 | Navegador: 404 real continua 404; 503 usa fallback; reconexão lê HTML novo; indicador carrega imagem com query única pela rede, sem violar CSP. Unidade: timeout, 5xx, query e limites. | Local aprovado; CI pendente |
| CA06 | Navegador: hash de CSS divergente causa instalação redundante, remove shell parcial e mantém salvos/worker ativo; update assistido adia com duas abas; rollback volta ao shell anterior e conserva salvos. | Local aprovado; CI pendente |
| CA07 | `test_pwa_revision.py`: geração idempotente e negativas de recurso ausente, hash desatualizado, duplicidade, caminho inseguro, página omitida, dependência relativa ou indireta ausente, PDF/API/editorial/cross-origin, recurso não referenciado e orçamentos. `assemble-site.py` valida origem e artefato. | Local aprovado; CI pendente |
| CA08 | `test-pwa.cjs` confirma mesma origem, GET, limites de runtime/salvos, exclusão de query/PDF e respostas privadas; diff não altera backend/infraestrutura. | Local aprovado; CI pendente |
| CA09 | JS sai sem bloquear o site se Service Worker/Cache Storage não existirem; falha de escrita no índice local mantém visíveis os estudos completos no Cache Storage. UI de salvos não promete itens inexistentes. PDF permanece link online fora do worker. Teste físico e bloqueio de Cache Storage ainda pendentes. | Parcial |
| CA10 | `docs/pwa.md` e ADR 0029 Proposed atualizadas; SEO/i18n/WebMCP/PWA unitários locais passam; gates de PR e validação física pendentes. Todos os 26 `lastmod` já são `2026-12-02` UTC, data real da mudança, por isso o sincronizador não produziu diff no sitemap. | Parcial |

## Reprodução e diagnósticos

1. Em checkout limpo, executar `python3 .github/scripts/sync-seo.py`, depois `python3 .github/scripts/pwa_revision.py --write` e `python3 .github/scripts/pwa_revision.py`. No Windows deste trabalho, usar `python` porque o alias `python3` não aponta para o interpretador.
2. Executar `python3 -m unittest discover -s .github/scripts -p 'test_pwa_revision.py'`, `test_assemble_site.py`, `test_sync_seo.py` e `node --test .github/scripts/test-pwa.cjs .github/scripts/test-pwa-web-push.mjs`.
3. Montar o artefato com `python3 .github/scripts/assemble-site.py . <destino-fora-do-repositório>`. A política interna não é publicada; o validador usa a cópia do checkout.
4. Rodar o workflow `PWA cross-browser` nos três engines. O servidor de teste aplica `Cache-Control: no-store` às rotas institucionais; os testes também param o servidor, removem o runtime e conferem `response.fromServiceWorker()`. Isso evita que o cache HTTP ou rede residual simulem cobertura offline.
   O Lighthouse usa um fixture local com Web Push indisponível de forma determinística, pois a API remota rejeita por CORS a origem de teste. Os testes de Web Push e backend cobrem essa integração separadamente; o arquivo publicado não é alterado por esse fixture.
5. Para diagnóstico, conferir DevTools > Application > Service Workers e Cache Storage: o shell da revisão deve conter as 11 rotas; runtime pode ser removido sem afetá-las; `saved-v1` só contém estudos escolhidos. Não usar `navigator.storage.estimate()` como soma dos corpos; ele estima toda a origem.

### Dispositivos físicos pendentes

Em iOS Safari e Android Chrome, criar um perfil/instalação limpa, abrir apenas a home online, esperar ativação e precache, desligar Wi-Fi **e** dados celulares, abrir diretamente as outras oito rotas trilíngues inéditas e alternar idioma/tema. Salvar um estudo com imagem online, testar offline, remover e repetir após atualização e rollback controlados. Conferir conectividade, PDF, links externos, foco, contraste, leitor de tela e larguras 320, 360, 390, 768, 1024 e 1440 px; reconectar e confirmar conteúdo atualizado. Registrar dispositivo, sistema, navegador, versão, data e resultado. WebKit automatizado não equivale ao Safari em iPhone/iPad.

Referências de orientação consultadas em 02/12/2026: [Modern Web Guidance — guias](https://developer.chrome.com/docs/modern-web-guidance/guides), revisão `9eb7c2884b645e85d6da1731fcaa96f5146f01a6`; [web.dev — caching](https://web.dev/learn/pwa/caching); [Chrome Developers — estratégias de cache](https://developer.chrome.com/docs/workbox/caching-strategies-overview). Nenhuma ferramenta externa foi instalada como dependência de produção.


## Consolidação de encerramento (02/12/2026)

A implementação foi integrada pelo [PR #274](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/274), commit `573fcee083208f437eb3bd68dc6d36579dce29fb`. Os checks aplicáveis do candidato foram registrados como aprovados no PR, incluindo Chromium, Firefox, WebKit, validação de site, SEO, acessibilidade, Lighthouse, Sonar, segurança de workflows, ADR Guard e regressões de Web Push. O merge não equivale ao aceite arquitetural, formalizado neste ajuste documental.

| Evidência complementar | Resultado e limite |
| --- | --- |
| Publicação Pages | Deploy e smoke público aprovados na execução registrada na issue. |
| Revisão publicada | Identificador `sha256-a9a5926f983bea4e` confirmado pelo responsável via consulta HTTP ao worker público; não houve comparação integral dos bytes. |
| Dispositivos físicos | iOS e Android confirmados pelo responsável; versões e resultados individualizados não foram fornecidos. Não se infere execução de cada cenário do roteiro acima. |
| CA09: Cache Storage | Playwright Chromium, rejeição `SecurityError` injetada antes dos scripts no contexto de página; seis rotas aprovadas (`/`, `/curriculo/`, `/servicos/`, `/en/`, `/es/`, `/case-studies/adr-guard/`). HTTP 200, título principal visível, remoção de `.pwa-reading` e ausência de `pageerror`. Não cobre bloqueio nativo no navegador nem o contexto de execução do worker. |
| Full Release | Aceite final informado pelo responsável; a execução anteriormente observada tinha falha em etapa pós-release. Sem novo ID ou logs para afirmar sucesso integral independente. |
| CA10: governança | Aceite humano da ADR 0029 e reconciliação da ADR 0002 formalizados neste PR; ADR Guard e revisão do ajuste documental devem passar antes do merge. |

O responsável solicitou a conclusão da [issue #271](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/271) após formalizar a última pendência documental, aceitando as limitações de evidência registradas acima. CA01–CA08 têm evidência técnica no PR de implementação; CA09 e CA10 são tratados com as evidências e aceites complementares, sem declarar cenários não executados como aprovados. O encerramento da issue não altera a conclusão de execuções históricas nem dispensa acompanhamento operacional independente do Web Push. Nenhum novo deploy ou mudança de código é necessário para este ajuste.
