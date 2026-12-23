# 0037 — Preservar identidade e idioma do PWA instalado

## Status

Proposed

## Context

O portfólio usa um único manifest com `id`, `scope` e `start_url` em `/`. Alterar esses campos pode criar outra identidade instalada ou exigir reinstalação. Os shortcuts do manifest não aparecem de forma uniforme nos launchers; as páginas PT-BR, EN e ES e a biblioteca offline já existem em rotas estáveis. O navegador não oferece uma detecção universal de que o aplicativo foi instalado, e a escolha do idioma não deve ser inferida do dispositivo nem alterar deep links.

## Decision

Propor uma navegação inferior contextual somente quando a página é apresentada em `display-mode: standalone` ou `navigator.standalone` da Apple, com largura e altura úteis. Os destinos reutilizam as URLs do site; Mais abre o menu mobile existente. A navegação convencional permanece no navegador e em janelas largas. O manifest conserva a identidade e os quatro destinos; ícones PNG locais distintos ajudam a reconhecê-los quando o launcher os exibe.

Propor armazenamento local somente da escolha explícita PT-BR, EN ou ES feita no seletor. Na abertura limpa de `/` em standalone, a preferência válida pode substituir a raiz por `/en/` ou `/es/`, desde que o destino esteja acessível online ou no cache. Hash, query, outra rota, storage ausente ou inválido não são reescritos. Instalação e Web Push continuam decisões separadas.

Alternativas consideradas: manifests por idioma (múltiplas identidades), alteração de `start_url` (risco de identidade e deep links), reescrita global de rotas (quebra de navegação), SPA para modo instalado (complexidade), barra em qualquer janela (duplicação no desktop) e dependência exclusiva de shortcuts do SO (disponibilidade incerta). Nenhuma dessas alternativas é adotada nesta proposta.

## Consequences

- O mesmo conteúdo estático serve navegador e aplicativo instalado. O DOM continua com links normais, e a barra exige JS apenas como melhoria progressiva. O menu e os controles de idioma/notificações não são duplicados.
- O SO controla a exibição, quantidade e atualização dos shortcuts. Em janela pequena, a barra interna fornece acesso independente aos destinos principais; em janela larga, o cabeçalho continua prioritário.
- O armazenamento pode ser bloqueado ou removido; nesse caso, a abertura usa PT-BR. Uma rota localizada ou deep link continua prevalecendo sobre a preferência. O shell precisa conter as homepages localizadas para retomada offline.
- Ícones e mudanças de HTML/CSS/JS do shell exigem revisão gerada e verificada do Service Worker; sitemap e gates permanecem obrigatórios. Homologação física de iOS, Android e Windows é necessária antes de afirmar comportamento do launcher ou da instalação.
- A adoção da decisão requer aprovação humana explícita. O status `Proposed` e o resultado do ADR Guard não são aceite.


## Salvamento do currículo no aplicativo instalado

A interface instalada oferece salvamento do PDF pelo compartilhamento nativo de arquivos ou pelo download do blob binário. O Worker deriva o caminho da rota localizada do cliente e busca somente o currículo público correspondente, na mesma origem, sem credenciais ou redirecionamento. A escolha evita ampliar connect-src na CSP do currículo e preserva o fluxo do navegador convencional.

Foram avaliados o link direto com atributo download, que pode abrir o visualizador em standalone, e o fetch pelo documento, bloqueado pela CSP vigente. O caminho adotado requer um Worker compatível e acesso ao PDF na rede. Nenhum PDF é acrescentado ao Cache Storage. A chamada de compartilhamento exige gesto ativo e pode precisar de um segundo clique quando os bytes chegam depois desse gesto. A mensagem de pronto informa somente que o arquivo foi preparado. A homologação física do diálogo do sistema fica no [SDD do PWA](../specs/refinamentos-ux-pwa.md#ajustes-finais-de-cabeçalho-pdf-e-rss).
