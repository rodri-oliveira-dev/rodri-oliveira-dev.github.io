# Especificação integrada — biblioteca offline e inicialização do PWA

Status: implementação em draft. Baseline: `16e702b1dd1ded2c2d861e56f8ad74d724987f2c` (main, 05/12/2026). Issues: #284/#293/#294/#295 e #300/#301/#302.

## Contexto e limites

O shell existente tem 50 recursos e 768.636 bytes. O cache de estudos é separado e limitado a 10 páginas, 2 MiB por página e 12 MiB no conjunto. A lista atual aparece perto do rodapé, o fallback oferece apenas a home e o aviso de atualização não explica o progresso. O manifesto já contém o monograma RO, `id`, `start_url` e `scope` em `/`. A tela branca informada na #300 não tem causa confirmada: pode preceder o primeiro HTML (fase do sistema/navegador), e o estado publicado não pode reproduzir um cold start físico remotamente. Nenhuma alteração de frontend será apresentada como correção comprovada dessa fase.

A #282 foi integrada. A #202 permanece aberta, embora o domínio canônico responda e a origem de hospedagem redirecione. A #283 ainda não foi implementada. Seus futuros componentes de navegação devem consumir as rotas estáveis desta entrega; o layout standalone e a política de idioma da #283 ficam fora do escopo. As #285/#286 podem alterar conteúdo editorial e notificações depois, sem mudar o contrato do cache salvo ou o destino de push. O PR permanece draft enquanto dependências, gates e testes físicos não estiverem resolvidos.

## Jornadas e wireframe conceitual

1. Visitante abre **Biblioteca offline** pela navegação; vê páginas institucionais verificadas e estudos efetivamente salvos; abre ou remove um estudo.
2. No início de um estudo, seleciona **Salvar para ler offline**; feedback indica salvando, sucesso, limite ou falha. A lista não anuncia sucesso antes de HTML e imagens estarem completos no Cache Storage.
3. Navegação sem rede para rota ausente mostra fallback localizado: explicação, links verificados, biblioteca e tentar novamente. Um 404 online conserva HTTP 404.
4. Em PWA instalado, a splash nativa, quando oferecida pela plataforma, usa a marca existente. Após HTML renderizável, uma transição decorativa breve pode ocorrer; conteúdo e foco permanecem acessíveis.

```text
[Navegação: Biblioteca offline] → [Institucionais disponíveis] [Estudos salvos]
                                       ↓                  ↓
                                  Abrir página       Abrir | Remover
[Estudo: Salvar] → salvando → salvo | limite | erro
[Fallback] → explicação → biblioteca | home verificada | tentar novamente
```

## Estados independentes

| Domínio | Estados e transições | Fonte de verdade |
| --- | --- | --- |
| Conexão | desconhecida → alcançável/indisponível; eventos e falhas de operação provocam nova verificação | probe da mesma origem, sem polling |
| Conteúdo | não verificado → disponível/ausente/armazenamento indisponível | `CacheStorage.match`, com dependências do estudo |
| Salvamento | não salvo → salvando → salvo/limite/erro; salvo → removendo → não salvo/erro | confirmação do worker e leitura do cache |
| Worker | ativo → instalação → aguardando → ativação solicitada/adiada/falha → novo ativo | `ServiceWorkerRegistration` e mensagem existente |
| Inicialização | documento inicial → conteúdo utilizável; decoração elegível → removida | render do HTML; animação sem gate de carregamento |

## Responsabilidades e decisões

- `sw.js` preserva network-first, integridade SHA-256, orçamento e atualização assistida; mantém cache salvo entre revisões. A biblioteca entra no shell institucional. O índice local serve para título/metadados, nunca como prova de disponibilidade.
- `offline-reading.js` reutiliza o mesmo cache e contrato de mensagem, renderiza a biblioteca e a ação nos estudos. O fallback e a biblioteca consultam o cache antes de afirmar disponibilidade. Falha ou evicção gera estado ausente.
- `pwa-register.js` comunica a verificação de rede e o ciclo de atualização de forma contextual; não usa `navigator.onLine` como prova e não força recarga sem ação do usuário.
- Manifesto conserva identidade instalada e atalhos. Ícones existentes sustentam a splash do Chromium. Startup images iOS usam recorte limitado de dispositivos documentados, sem entrar no precache. A animação HTML só aparece com evidência suficiente de abertura standalone; se a detecção for ambígua, é omitida.

Alternativas: SPA/IndexedDB paralela aumenta complexidade e divergência; cache integral excede limites; `skipWaiting()` automático cria troca inesperada; tela bloqueante com duração mínima piora o startup; copiar PDFs/artigos externos viola o escopo. O rollback republica conjunto completo anterior pelos gates de release; caches salvos compatíveis não são apagados globalmente.

## Compatibilidade e riscos

| Plataforma | Splash nativa | Animação HTML | Evidência necessária |
| --- | --- | --- | --- |
| Android Chromium | derivada do manifesto; controle limitado | standalone detectável | instalação física, inclusive Retroid Pocket 6 se disponível |
| iPhone 14 Pro Safari | imagem estática para viewport/DPR selecionados | apenas se elegibilidade confiável | instalação física; WebKit automatizado não equivale |
| iPadOS Safari | imagem estática apenas para matriz coberta | idem | instalação física |
| Chrome/Edge desktop | navegador decide | sem simulação mobile | navegação e PWA instalado |
| Firefox/Safari desktop | variável ou sem instalação | comportamento progressivo | navegação, cache e ausência de bloqueio |

Riscos: cache removido externamente; quota indisponível; abas concorrentes; publicação Pages não atômica; splash/tema retidos pelo sistema; cold start não distinguível de reload em todas as plataformas. Nenhum desses estados autoriza promessa de persistência. Validar temas, movimento reduzido e larguras 320/360/390/768/1024/1440 px.

## Rastreabilidade e testes

| Issue | Requisito | Verificação |
| --- | --- | --- |
| #293 | rota trilíngue, salvar/abrir/remover, estados reais | teste PWA browser + inspeção de cache e UI |
| #294 | fallback acionável, localizado, 404 preservado | navegação offline e HTTP 404 online |
| #295 | conexão e atualização sem reload inesperado | testes do worker, múltiplas abas, falha de integridade |
| #301 | marca original, manifesto estável, assets racionais | checks de dimensões/referências + homologação física |
| #302 | decoração elegível, fail-open, sem espera | testes de condição de exibição, redução de movimento e navegação |

Comparar baseline/final com a mesma origem, navegador, rede, cache e perfil. Registrar FCP/LCP/CLS/TBT e bytes sem concluir melhoria por uma única medição. Gate final: SEO, revisão PWA, i18n, Site validation, Accessibility, Lighthouse CI, segurança e `git diff --check`.

### Medição sintética local (05/12/2026)

`node .github/scripts/measure-pwa-startup.cjs <raiz>` foi executado três vezes na main `16e702b1` e três vezes no checkout final da implementação, no mesmo Chromium headless do Playwright local, via HTTP em `127.0.0.1`, com perfil novo, Service Worker bloqueado e espera de 500 ms após `load`. Medianas (baseline → implementação): TTFB 6→6 ms, FCP 288→188 ms, LCP 288→204 ms, CLS 0,0025→0,0025, requisições 17→18, bytes transferidos 205.461→213.902. FCP baseline variou 280–324 ms; implementação 188–204 ms. As duas amostras foram coletadas em momentos diferentes; a amostra pequena e o servidor local não permitem declarar melhoria ou regressão real de startup instalado. TBT e INP não foram medidos por metodologia adequada. Lighthouse e dispositivos físicos devem ser avaliados separadamente no PR.
