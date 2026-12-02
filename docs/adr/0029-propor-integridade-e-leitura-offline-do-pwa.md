# Propor integridade de revisão e leitura offline explícita do PWA

## Status

Proposed

## Context

A ADR 0002 aprovou o PWA progressivo com cache `network-first`, versão manual e atualização natural após o encerramento das abas. Essa solução era suficiente para o portfólio inicial, mas uma revisão manual pode esquecer um recurso pré-cacheado. O GitHub Pages não oferece uma troca atômica verificável de todos os arquivos de um release. Um worker que instale HTML novo com CSS antigo pode produzir uma experiência inconsistente. O cache runtime anterior era limitado apenas por quantidade e não distinguia uma escolha explícita do visitante de uma cópia descartável.

O site mantém URLs estáveis, conteúdo trilíngue, CSP restritiva e Web Push separado. Os recursos atuais de CSS, JavaScript e imagens não possuem nomes imutáveis por conteúdo. O fluxo completo de release e o Site Only já são governados pelas ADRs 0012 e 0025; esta proposta não altera sua autorização ou ordem.

## Decision

Propor uma revisão determinística derivada dos bytes do Service Worker e de todos os recursos do app shell. O script `pwa_revision.py` gera os hashes de cada recurso e a versão do cache sem dependência circular: a própria versão é substituída por um marcador antes do cálculo. A montagem allowlist verifica a revisão tanto na origem quanto no artefato final. Durante `install`, o worker usa `no-store`, confere status, ausência de redirecionamento e SHA-256 antes de gravar cada recurso. Uma falha aborta a instalação e elimina apenas o cache parcial da nova versão; o worker ativo continua disponível.

Permitir ativação antecipada somente após ação do visitante e com uma única aba do portfólio aberta. A interface localizada informa a versão em espera, aceita adiamento e recarrega apenas a aba que autorizou a ativação. A verificação do shell precede `skipWaiting()`. A ativação natural permanece disponível quando abas antigas são fechadas. O cache runtime continua separado por revisão; respostas só entram nele se forem da mesma origem, públicas, completas, HTTP 200, do tipo esperado e sem query string. O limite inicial é 64 entradas, 512 KiB por recurso, 8 MiB de corpos contabilizados e idade de 7 dias para HTML ou 1 dia para assets. Escritas são serializadas. O tamanho contabilizado não equivale ao uso em disco que `navigator.storage.estimate()` pode estimar, e a quota real permanece sob controle do navegador.

Permitir salvar explicitamente até 10 estudos de caso locais, com 2 MiB por página e 12 MiB contabilizados no conjunto, em cache separado e estável entre revisões. O worker aceita apenas mensagem da página do próprio estudo de caso, baixa somente HTML e imagens da origem e publica o HTML após concluir os recursos. O prazo da operação começa na solicitação, mesmo se outra gravação estiver na fila. O índice local contém somente caminho, título público, idioma, imagens e tamanho; é relido antes de cada alteração, e páginas completas sem índice continuam detectáveis pelo Cache Storage. Uma falha parcial ou prazo vencido desfaz as novas entradas; a interface confere a existência real do HTML no cache. Não há cópia de artigos externos, sincronização remota nem promessa de persistência diante de limpeza/evicção pelo navegador.

Não classificar os assets atuais como imutáveis nem aplicar `cache-first` sem URLs versionadas. Não habilitar Navigation Preload nesta fase: no teste Chromium, o preload retornou HTML antigo do cache HTTP após a reconexão, apesar de o servidor já ter conteúdo novo. O fetch explícito com `cache: "no-store"` preserva a semântica de navegação fresca, com uma única requisição. O timeout e os fallbacks PT/EN/ES permanecem.

Alternativas consideradas: manter revisão manual (baixo custo, mas dependente de disciplina); acrescentar hashes a todas as URLs de assets (maior complexidade de geração, retenção e rollback no Pages); usar `skipWaiting()` incondicional (troca inesperada em abas abertas); manter o runtime sem limite de bytes/idade; usar IndexedDB e sincronização remota para lista de leitura (desproporcional e com risco de privacidade); aceitar Navigation Preload junto com uma segunda requisição para validar frescor (duplica tráfego e latência). As alternativas não são adotadas nesta proposta.

## Consequences

O build bloqueia uma revisão esquecida e a instalação não substitui o worker ativo se algum recurso do app shell estiver ausente ou tiver bytes de outra publicação. O Service Worker cresce pelo mapa de hashes; a instalação faz uma leitura de cada recurso do shell e uma digestão SHA-256. Screenshots do manifest ficam fora do shell. O cache salvo ocupa espaço adicional somente por escolha do visitante e pode ser apagado pelo navegador; a interface deve informar isso.

Os quatro fluxos editoriais que modificam homepages pré-cacheadas geram e versionam também a revisão do worker. O Site Only aceita apenas essa diferença determinística de metadados quando o código executável do worker coincide com a última release completa e a revisão valida no checkout. Alterações de lógica do worker continuam protegidas e exigem release completo. Essa exceção restrita mantém a publicação editorial elegível sem permitir que uma edição de código contorne os gates da release completa. A escrita de runtime ocorre em segundo plano após leitura limitada do corpo, para não transformar uma resposta 200 em fallback por latência de armazenamento.

A hospedagem continua sem transação atômica. Uma página já aberta pode encontrar um asset mutável removido durante uma publicação; por isso o novo worker não é ativado durante múltiplas abas e o app shell anterior continua em cache até a ativação. O Pages pode servir HTML antigo do cache HTTP fora do controle do worker ou remover um arquivo antigo durante rollback. Essas janelas exigem validação de publicação e smoke existentes, não são eliminadas por hashes locais. `navigator.storage.estimate()` informa uso aproximado da origem, não o tamanho exato deste cache. Badges, install UI, ícones e suporte de APIs variam entre navegadores; testes WebKit automatizados não substituem iOS físico.

Esta ADR é uma proposta para revisão humana. A implementação no PR não muda seu status para `Accepted` nem autoriza deploy.
