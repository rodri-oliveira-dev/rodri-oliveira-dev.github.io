# Adotar integridade de revisão e leitura offline explícita do PWA

## Status

Accepted

## Context

A ADR 0002 aprovou o PWA progressivo com cache `network-first`, versão manual e atualização natural após o encerramento das abas. Essa solução era suficiente para o portfólio inicial, mas uma revisão manual pode esquecer um recurso pré-cacheado. O GitHub Pages não oferece uma troca atômica verificável de todos os arquivos de um release. Um worker que instale HTML novo com CSS antigo pode produzir uma experiência inconsistente. O cache runtime anterior era limitado apenas por quantidade e não distinguia uma escolha explícita do visitante de uma cópia descartável.

O site mantém URLs estáveis, conteúdo trilíngue, CSP restritiva e Web Push separado. Os recursos atuais de CSS, JavaScript e imagens não possuem nomes imutáveis por conteúdo. O fluxo completo de release e o Site Only já são governados pelas ADRs 0012 e 0025; esta proposta não altera sua autorização ou ordem.

## Decision

Adotar uma revisão determinística derivada dos bytes do Service Worker e de todos os recursos do app shell. O script `pwa_revision.py` gera os hashes de cada recurso e a versão do cache sem dependência circular: a própria versão é substituída por um marcador antes do cálculo. A montagem allowlist verifica a revisão tanto na origem quanto no artefato final. Durante `install`, o worker usa `no-store`, confere status, ausência de redirecionamento e SHA-256 antes de gravar cada recurso. Uma falha aborta a instalação e elimina apenas o cache parcial da nova versão; o worker ativo continua disponível.

Permitir ativação antecipada somente após ação do visitante e com uma única aba do portfólio aberta. A interface localizada informa a versão em espera, aceita adiamento e recarrega apenas a aba que autorizou a ativação. A verificação do shell precede `skipWaiting()`. A ativação natural permanece disponível quando abas antigas são fechadas. O cache runtime continua separado por revisão; respostas só entram nele se forem da mesma origem, públicas, completas, HTTP 200, do tipo esperado e sem query string. O limite inicial é 64 entradas, 512 KiB por recurso, 8 MiB de corpos contabilizados e idade de 7 dias para HTML ou 1 dia para assets. Escritas são serializadas. O tamanho contabilizado não equivale ao uso em disco que `navigator.storage.estimate()` pode estimar, e a quota real permanece sob controle do navegador.

Permitir salvar explicitamente até 10 estudos de caso locais, com 2 MiB por página e 12 MiB contabilizados no conjunto, em cache separado e estável entre revisões. O worker aceita apenas mensagem da página do próprio estudo de caso, baixa somente HTML e imagens da origem e publica o HTML após concluir os recursos. O prazo da operação começa na solicitação, mesmo se outra gravação estiver na fila. O índice local contém somente caminho, título público, idioma, imagens e tamanho; é relido antes de cada alteração, e páginas completas sem índice continuam detectáveis pelo Cache Storage. Uma falha parcial ou prazo vencido desfaz as novas entradas; a interface confere a existência real do HTML no cache. Não há cópia de artigos externos, sincronização remota nem promessa de persistência diante de limpeza/evicção pelo navegador.

Não classificar os assets atuais como imutáveis nem aplicar `cache-first` sem URLs versionadas. Manter Navigation Preload desativado como decisão arquitetural vigente: no teste Chromium, o preload retornou HTML antigo do cache HTTP após a reconexão, apesar de o servidor já ter conteúdo novo. O fetch explícito com `cache: "no-store"` preserva a semântica de navegação fresca, com uma única requisição. O timeout e os fallbacks PT/EN/ES permanecem.

Alternativas consideradas: manter revisão manual (baixo custo, mas dependente de disciplina); acrescentar hashes a todas as URLs de assets (maior complexidade de geração, retenção e rollback no Pages); usar `skipWaiting()` incondicional (troca inesperada em abas abertas); manter o runtime sem limite de bytes/idade; usar IndexedDB e sincronização remota para lista de leitura (desproporcional e com risco de privacidade); aceitar Navigation Preload junto com uma segunda requisição para validar frescor (duplica tráfego e latência). As alternativas não são adotadas nesta proposta.

## Consequences

O build bloqueia uma revisão esquecida e a instalação não substitui o worker ativo se algum recurso do app shell estiver ausente ou tiver bytes de outra publicação. O Service Worker cresce pelo mapa de hashes; a instalação faz uma leitura de cada recurso do shell e uma digestão SHA-256. Screenshots do manifest ficam fora do shell. O cache salvo ocupa espaço adicional somente por escolha do visitante e pode ser apagado pelo navegador; a interface deve informar isso.

Os quatro fluxos editoriais que modificam homepages pré-cacheadas geram e versionam também a revisão do worker. O Site Only aceita apenas essa diferença determinística de metadados quando o código executável do worker coincide com a última release completa e a revisão valida no checkout. Alterações de lógica do worker continuam protegidas e exigem release completo. Essa exceção restrita mantém a publicação editorial elegível sem permitir que uma edição de código contorne os gates da release completa. A escrita de runtime ocorre em segundo plano após leitura limitada do corpo, para não transformar uma resposta 200 em fallback por latência de armazenamento.

A hospedagem continua sem transação atômica. Uma página já aberta pode encontrar um asset mutável removido durante uma publicação; por isso o novo worker não é ativado durante múltiplas abas e o app shell anterior continua em cache até a ativação. O Pages pode servir HTML antigo do cache HTTP fora do controle do worker ou remover um arquivo antigo durante rollback. Essas janelas exigem validação de publicação e smoke existentes, não são eliminadas por hashes locais. `navigator.storage.estimate()` informa uso aproximado da origem, não o tamanho exato deste cache. Badges, install UI, ícones e suporte de APIs variam entre navegadores; testes WebKit automatizados não substituem iOS físico.

A decisão foi aceita pelo responsável pelo projeto em 02/12/2026, mediante autorização explícita para formalizar a evolução documental da issue #271. O aceite é posterior à integração do PR #274 e não constitui autorização de novo deploy nem altera retrospectivamente a conclusão de workflows. A decisão complementa a [ADR 0002](0002-oferecer-pwa-progressiva-com-suporte-offline.md), que permanece Accepted como fundamento da PWA progressiva.

### Ampliação aceita pela issue #271 (02/12/2026)

O escopo inicial da ADR 0002 descrevia páginas nunca visitadas como não disponíveis offline. A cobertura institucional da issue #271 altera esse limite funcional. O aceite humano é formalizado após a integração; preserva-se o registro de que essa aprovação era originalmente prevista antes do merge. A regra `network-first`, os limites do runtime/salvos e a atualização assistida continuam vigentes.

Adota-se um inventário versionado em `.github/pwa-shell-policy.json`, dividido em páginas institucionais, fallbacks, redirecionamentos excluídos e dependências essenciais. `pwa_revision.py` produz a lista do worker a partir dele, confere as páginas reais, referências HTML/CSS/módulos e ícones do manifest, e bloqueia entradas ausentes, indevidas ou acima de 5 MiB no conjunto e 2 MiB por recurso. O inventário não é um crawler do sitemap nem inclui estudos de caso, artigos, PDFs ou vCards. A validação do artefato Pages reutiliza a política do checkout sem publicá-la.

As nove páginas home/currículo/serviços PT-BR, EN e ES passam a integrar o shell. As duas páginas Web Push e os três fallbacks permanecem. Imagens visíveis e ícones usados pela interface entram no shell; screenshots e metadados sociais não entram. Estudos de caso continuam por escolha explícita e persistem no cache separado entre revisões, sujeitos à evicção do navegador.

Essa ampliação aumenta bytes transferidos na primeira instalação e em cada revisão. A instalação completa e verificada é condição para navegar por uma rota institucional inédita sem rede. Limpeza de dados, falta de quota, aba já aberta com versão anterior e publicação não atômica do Pages permanecem limites. A interface distingue preparação automática de páginas institucionais da leitura editorial salva manualmente e verifica a rede com uma imagem da mesma origem e query única, permitida pela CSP e não satisfeita por cópia sem query.

A implementação alterou o código executável do worker e a política de shell; a entrega exigiu o fluxo completo de release conforme ADRs 0012 e 0025. Publicação, merge e aceite arquitetural seguem atos separados. Não há mudança de backend, infraestrutura ou autorização de Web Push.


As evidências técnicas, os aceites humanos e suas limitações estão consolidados em [docs/pwa-offline-271-validation.md](../pwa-offline-271-validation.md). A validação não promete persistência permanente nem cobertura de cenários sem evidência direta.

## Disposição operacional pós-cutover — 06/12/2026

O mantenedor autorizou expressamente o encerramento do item de acompanhamento da atualização do Service Worker entre releases na #311. A decisão encerra a pendência operacional; não constitui nova evidência de teste físico nem altera os controles de integridade, ativação assistida, cache, rollback ou gates de publicação desta ADR.

## Disposição definitiva sobre Navigation Preload — 23/12/2026

O mantenedor decidiu expressamente manter o Navigation Preload desativado. A opção deixa de ser uma restrição temporária e não constitui pendência de homologação, item de backlog ou melhoria a ser reavaliada periodicamente. A prioridade é preservar a integridade e o frescor da navegação com fetch explícito `cache: "no-store"`, sem duplicação de requisições, mantendo a estratégia network-first, os timeouts e os fallbacks existentes.

Qualquer reconsideração futura exige mudança material de contexto, evidência técnica de que a alternativa preserva as garantias de integridade e frescor e nova decisão arquitetural explicitamente aprovada pelo mantenedor. O status Accepted da ADR e todos os demais controles permanecem inalterados. Esta formalização documental não altera o Service Worker, a configuração em produção nem autoriza deploy.
