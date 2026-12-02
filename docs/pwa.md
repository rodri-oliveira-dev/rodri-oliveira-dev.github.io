# PWA offline do portfólio

Este projeto permanece estático, sem backend e sem framework de aplicativo. O manifest existente habilita a instalação e o Service Worker adiciona resiliência de navegação no GitHub Pages.

## Comportamento e escopo

- `/sw.js` controla apenas a origem do portfólio, com registro explícito em páginas HTML indexáveis (PT/EN/ES).
- O app shell inclui as páginas iniciais, currículos HTML e serviços nos três idiomas, páginas Web Push publicadas, scripts, CSS, imagens e ícones essenciais, além dos fallbacks localizados. O primeiro carregamento e a instalação completa do worker necessitam de rede. Screenshots de instalação, PDFs e metadados sociais não entram no shell.
- Navegações e assets locais mutáveis usam **network-first** com limite de 5 segundos e `cache: "no-store"`; em falha de rede ou erro transitório HTTP 5xx, uma cópia válida pode ser usada. HTTP 404 legítimo é preservado. Rotas editoriais ou desconhecidas não salvas apresentam fallback no idioma do caminho; rotas institucionais pré-cacheadas abrem sem visita anterior. Não há classe `cache-first` porque os assets atuais não possuem URLs imutáveis versionadas.
- O runtime cache tem até 64 entradas, 512 KiB por corpo, 8 MiB de corpos contabilizados e validade de 7 dias para HTML ou 1 dia para assets. As escritas são serializadas e ocorrem em segundo plano depois da leitura limitada do corpo: uma gravação lenta não substitui uma resposta de rede válida pelo fallback. Um corpo acima do limite é descartado sem esperar o cancelamento do clone. Requisições com query string não são armazenadas nem reutilizam uma cópia sem parâmetros. URLs externas, POST, PDFs, redirecionamentos, MIME inesperado e respostas privadas, `no-store`, opacas ou de erro não entram no cache.
- Os caches são de **melhor esforço**: modo privado, limpeza do navegador e limites de armazenamento podem removê-los. Após o precache concluído, páginas institucionais e suas dependências essenciais abrem offline mesmo sem visita anterior; links externos, PDFs e operações Web Push continuam a exigir conexão.

## Inventário e orçamento institucional

A fonte de verdade é `.github/pwa-shell-policy.json`. Ela classifica as nove páginas de home, currículo HTML e serviços nos três idiomas; `/notificacoes/` e `/privacidade-web-push/`; os fallbacks `/offline.html`, `/en/offline.html` e `/es/offline.html`; e o redirecionamento legado excluído `/pt-br/`. Não há traduções fictícias das páginas Web Push.

O gerador compara as páginas reais com o inventário, confere referências de HTML/CSS, importações de módulos e ícones do manifest, e rejeita itens extras ou ausentes. Ele gera `APP_SHELL`, `APP_SHELL_HASHES` e `CACHE_VERSION` de modo determinístico. O limite é 5 MiB somados dos corpos e 2 MiB por recurso. Esses bytes não equivalem à quota física de Cache Storage. O runtime mantém 64 entradas/8 MiB/512 KiB por recurso; o cache de estudos salvos mantém 10 páginas/12 MiB/2 MiB por página.

A conexão exibida no site é confirmada por uma requisição de rede de mesma origem com query única e `no-store`, que o worker não satisfaz com URL sem query. O indicador muda quando a requisição falha ou volta a funcionar; `navigator.onLine` apenas dispara nova verificação. Sem worker ativo ou depois de limpeza/evicção, não há garantia offline. PDFs são gerados e baixados online pelo fluxo existente, fora do Service Worker.

## Instalação nas páginas iniciais

Em iPhone e iPad, a sugestão mantém as instruções do navegador e a alternativa Safari. Em Android, o guia indica as opções do menu e oferece a ação nativa somente quando o navegador disponibiliza `beforeinstallprompt`. A chamada a `prompt()` ocorre por ação explícita do visitante; cancelar ou falhar preserva a ajuda manual, e o evento não é reutilizado. A escolha de aceitar o diálogo oculta o painel naquela página; `appinstalled` e o modo standalone também o ocultam. A dispensa da sugestão continua restrita à sessão, inclusive entre idiomas. Não há detecção garantida de instalação em outra aba ou de navegadores que não exponham a API; instalação e atalhos dependem do navegador e do launcher. Desktop permanece inalterado. A ADR 0002 continua aplicável.

O manifest conserva `id`, `start_url` e `scope` em `/` para não criar uma segunda identidade instalada. Os quatro atalhos usam rótulos PT-BR, o idioma principal do único manifest, e levam ao currículo, à seção de projetos, aos serviços e à seção de artigos; o navegador pode não apresentar todos. As capturas JPEG de 390×844 e 1440×900 foram feitas da aplicação real em Chromium local, revisadas visualmente e permanecem fora do pré-cache. Sua apresentação em instalação varia por plataforma. Não há solicitação automática de instalação.

## Publicações e invalidação

Execute `python3 .github/scripts/pwa_revision.py --write` após alterar `sw.js`, a política ou qualquer recurso do shell, inclusive homepages atualizadas pelos quatro fluxos editoriais. O script calcula SHA-256 dos bytes dos arquivos, gera a lista e o mapa no worker e calcula `CACHE_VERSION` a partir do worker normalizado, sem ciclo. O comando sem `--write` apenas valida. A montagem allowlist verifica a revisão antes e depois da cópia usando a política do checkout, sem publicá-la; o worker verifica status, MIME esperado, ausência de redirecionamento, resposta não privada e SHA-256 de cada recurso durante `install`. Um shell ausente ou divergente aborta a instalação. O worker ativo continua disponível até a nova instalação concluir. Os caches da versão anterior são removidos apenas em `activate`; o cache de leitura salvo é preservado. No Site Only, uma mudança em `sw.js` é elegível somente se o código do worker for idêntico ao da última release completa e apenas os campos gerados de revisão/hash mudarem; qualquer mudança de lógica continua exigindo release completo. A alteração de política executável desta issue exige Full Release.

O worker novo espera por padrão o fechamento das abas. Quando há uma versão aguardando, um aviso localizado e acessível permite ativá-la por escolha do visitante. Com outras abas abertas, o worker adia a ação e pede que elas sejam fechadas; a aba que autorizou recarrega uma vez após `controllerchange`. As demais não são recarregadas inesperadamente. Não há `skipWaiting()` incondicional. O GitHub Pages não oferece troca atômica de todos os arquivos: hashes evitam instalar uma revisão misturada, mas páginas antigas já abertas e HTTP caches fora do worker ainda podem ver uma janela de transição. O rollback deve publicar novamente um conjunto completo e passar pelos gates/smoke de release existentes.

Navigation Preload foi avaliado e não habilitado. No teste Chromium, o preload serviu HTML antigo do cache HTTP após a reconexão, enquanto o servidor já tinha conteúdo novo. Consumir essa resposta violaria a política de frescor; descartá-la e fazer outro fetch duplicaria requisições. A decisão e suas limitações estão na ADR 0029.

## Leitura offline escolhida pelo visitante

Um painel no fim das páginas permite listar conteúdos salvos nos três idiomas. Em estudos de caso locais, a ação explícita baixa o HTML da própria página e suas imagens locais por mensagem validada no Service Worker; a CSP da página não é flexibilizada. Artigos externos, currículos e páginas com dados pessoais não são elegíveis. O cache salvo é separado do runtime e persiste em atualizações compatíveis do worker; o índice local contém somente caminho, título público, idioma, imagens e tamanho. O limite é 10 estudos de caso, até 2 MiB cada e 12 MiB contabilizados no conjunto. O prazo de download conta desde a solicitação, inclusive a espera na fila do worker. Falha parcial ou prazo vencido desfaz a gravação; a lista consulta o Cache Storage e recupera páginas completas que ficaram sem índice após o fechamento de uma aba. Ao salvar em abas simultâneas, o índice é relido antes de gravar. Remover um item apaga o HTML e imagens que não são usadas por outro item salvo. O navegador ou sistema pode eliminar os dados locais a qualquer momento. Não há sincronização remota nem promessa de arquivo permanente.

## Identidade visual dos ícones

O monograma geométrico RO da arte principal é a referência visual. O vetor `assets/brand/ro-architect-mark.svg` documenta a geometria do símbolo para os ícones; o favicon e os PNGs para Android e Apple devem manter o mesmo monograma, fundo escuro e gradiente da marca. Os PNGs comuns usam o símbolo centralizado, ocupando aproximadamente 92% da área de desenho; a variante maskable usa 78% da área de desenho para preservar o símbolo dentro do círculo seguro central. O fundo dos PNGs é opaco, sem cantos arredondados pré-aplicados, para permitir a máscara do sistema.

Após alteração de identidade visual, conferir as dimensões dos arquivos, regenerar a revisão do cache e validar a instalação em dispositivos físicos. Sistemas que conservem o ícone antigo podem exigir a remoção e nova instalação do atalho após a publicação.

## Segurança e compatibilidade

A CSP mantém as restrições existentes e acrescenta `trusted-types pwa-worker; require-trusted-types-for 'script'` nas páginas registradas. A única policy aceita apenas `/sw.js` como `TrustedScriptURL`; os scripts não usam sinks de HTML dinâmico. Navegadores sem Trusted Types usam o mesmo caminho fixo. O Service Worker é servido na raiz, não intercepta outras origens e não armazena dados pessoais nos caches de runtime ou leitura. Nada altera o WebMCP nem URLs canônicas/hreflang. As páginas de fallback usam `noindex` e não entram no sitemap. Instalação em tela inicial varia por navegador; o cache offline funciona sem instalação quando há Service Worker.

O evento `push` aceita somente o contrato JSON `version: 1` produzido pelo sender: `title`, `body`, `url`, `lang: "pt-BR"` e `expiresAtUtc`. O worker limita o payload a 4 KiB, rejeita campos extras, conteúdo fora dos limites, mensagens expiradas ou com validade superior ao TTL de 24 horas acrescido de até cinco minutos de tolerância para diferença de relógio, e nunca registra o conteúdo recebido. Ausência ou erro de payload não exibe notificação. O clique revalida o destino e somente foca ou abre a raiz PT-BR ou um estudo de caso PT-BR da própria origem, sem query, fragmento ou credenciais; outros caminhos e origens são ignorados. Esses eventos não solicitam permissão, não registram inscrições e não alteram os kill switches.

Após exibir uma notificação editorial válida, o worker define um badge sem número onde a API existir. Mensagens de teste manual não alteram o badge. O clique numa notificação editorial e a volta do aplicativo ao primeiro plano tentam limpar o indicador; assim, o gerenciamento/cancelamento aberto pelo visitante também não deixa um badge antigo. Uma falha da API não bloqueia a notificação ou navegação. O badge indica novidade desde a última abertura do aplicativo, não uma contagem confiável de artigos não lidos, e seu suporte depende do navegador/launcher.

O ciclo de ativação, gerenciamento, cancelamento e recuperação está centralizado em `/notificacoes/` e descrito em [`pwa-web-push-lifecycle.md`](pwa-web-push-lifecycle.md). A rota integra o app shell para entrar no pré-cache após a ativação controlada do worker atualizado. Enquanto o worker anterior ainda controla a página, uma navegação com conexão pode obter `/notificacoes/` pela rede e armazená-la no cache runtime antes dessa ativação. A implementação permanece atrás de configuração pública fail-closed e dos gates da ADR 0022.

## Verificações

```sh
python3 .github/scripts/pwa_revision.py
node --test .github/scripts/test-pwa.cjs .github/scripts/test-pwa-web-push.mjs
# CI: .github/workflows/pwa.yml executa Playwright em Chromium, Firefox e WebKit.
```

No dispositivo físico, testar: (1) instalação e screenshots/atalhos no iOS e Android; (2) navegação online e offline; (3) fallback trilíngue em rota não visitada; (4) atualização com uma e várias abas e rollback; (5) salvar/remover estudo de caso e retê-lo após atualização; (6) badge após push editorial real e limpeza por clique; (7) preferência de contraste, foco, leitor de tela e largura de 320 a 1440 px. WebKit no Playwright não substitui iOS físico. `navigator.storage.estimate()` pode ajudar diagnóstico manual de quota, mas informa uma estimativa da origem completa, sujeita a padding e overhead, não os bytes contabilizados pelo cache deste PWA.

Referências: MDN Web Docs (Service Worker, Cache API, Lifecycle), web.dev (offline e PWA), Apple WebKit (web apps no iOS), documentação Playwright.
