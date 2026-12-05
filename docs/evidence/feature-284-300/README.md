# Evidências visuais locais — #284 e #300

Capturas em 05/12/2026, Chromium headless do Playwright local. Estes arquivos ficam fora do artefato público de GitHub Pages. Eles mostram interface renderizada, não homologação física de PWA instalado.

| Arquivo | Origem e estado | Limite |
| --- | --- | --- |
| [baseline-public-offline.png](baseline-public-offline.png) | `https://rodrioliveira.com/offline.html`, HTTP 200 público, viewport 1280×720 | Página de fallback aberta online para registrar aparência anterior; não comprova uma falha de rede real. A produção pode estar atrás da main. |
| [chromium-library-empty.png](chromium-library-empty.png) | Fixture local com worker ativo, biblioteca sem estudos, 1280×720 | Simulação de navegador local. |
| [chromium-library-saved.png](chromium-library-saved.png) | Mesmo fixture após salvar ADR Guard e verificar Cache Storage, 1280×720 | Conteúdo salvo temporariamente no perfil de teste. |
| [chromium-library-mobile.png](chromium-library-mobile.png) | Mesmo fixture, biblioteca vazia em 390×844 | Viewport emulado, não iPhone físico. |
| [chromium-fallback.png](chromium-fallback.png) | Fixture local após `context.setOffline(true)`, rota de estudo ausente, worker ativo, 1280×720 | Fallback, links verificados pelo worker e tentar novamente; não representa a splash nativa. |

Comando da captura final: `PWA_EVIDENCE_DIR=<diretório temporário> node .github/scripts/test-pwa-experience.cjs`. O script passa por lista vazia, salvamento, recarga, perda do índice, remoção, evicção e fallback antes de salvar as imagens. A baseline pública foi capturada separadamente com `page.goto` e `page.screenshot`; não foi usada para alegar ganhos de desempenho.

Pendente: imagens de iOS/Android instalados, splash nativa, animação observada durante cold start, temas e atualização em múltiplas abas. Testes físicos devem registrar versão do sistema/navegador, estado do cache, conectividade, tema e vídeo do lançamento. As imagens Apple geradas em `assets/brand/` são assets de produto, não evidência de exibição pelo sistema.
