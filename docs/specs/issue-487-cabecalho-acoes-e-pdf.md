# Cabeçalho, ações de leitura e currículo PDF

Seguimento da [issue 487](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/487) e da [spec da issue 480](issue-480-artigos-minha-biblioteca.md). A análise partiu da `main` em `263769fd2e3aac5ea578d2435350c2251db93238`, com a implementação na branch do [PR 488](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/488).

## Diagnóstico e contrato

| Componente | Causa reproduzida | Comportamento esperado |
| --- | --- | --- |
| Cabeçalho | O limite fixo de 900 px mantinha a navegação ampla em larguras nas quais os sete destinos e os controles já precisavam de duas linhas. O contêiner de 1180 px também restringia o cabeçalho em janelas maiores. | A marca, os destinos, a navegação contextual e os controles são medidos em uma linha no próprio cabeçalho. Se excederem a largura útil, o menu compacto os agrupa na ordem original. A medida é refeita em mudanças de tamanho, fontes ou conteúdo. |
| Artigo | As quatro ações iniciais e os dois controles de progresso pertenciam a contêineres de layout distintos, mesmo com espaço disponível. | Os seis controles participam da mesma linha flexível quando disponíveis. Cada ação conserva nome acessível, foco e estado próprio. O grupo pode quebrar em telas estreitas. HTML gerado e revisões de leitura permanecem byte a byte. |
| Currículo PDF | A margem física já existia. O Chromium do fluxo versionado pintava as margens com `rgba(18,18,18,255)` nas três páginas de cada idioma. Em uma variação que só declarava esquema claro na raiz, as mesmas amostras ficaram transparentes. | `@page` explicita o papel branco, com 13 mm verticais e 15 mm laterais. A impressão declara esquema claro e o teste raster exige branco opaco em oito pontos de cada página. O teste Poppler confere A4, posição do texto, PDF etiquetado e ordem de leitura. |

O painel compacto preserva o conteúdo de “Nesta página” no idioma atual. Ao ampliar a janela com foco numa âncora do painel, a mesma âncora recebe foco na seção contextual do cabeçalho. Ao recolher a navegação com foco na linha ampla, o acionador recebe foco. O modo instalado mantém a barra com **Mais** até 700 px de largura e a partir de 480 px de altura útil. O cabeçalho conserva os destinos acessíveis no HTML quando o JavaScript está indisponível.

[Comparação do cabeçalho a 390, 1024 e 1440 px](../evidence/issue-487/cabecalho.png) · [Comparação das seis ações com progresso salvo](../evidence/issue-487/artigo.png).

O processo de PDF mantém as rotas e a chave de cache calculada a partir das fontes, dos testes e do gerador. A alteração no CSS e no gerador muda essa chave. O teste de cor executa durante a geração, e o cache continua validando os três arquivos por digest e Poppler antes de restaurá-los como conjunto. O limite continua em três páginas por idioma. O teste raster cobre o papel do arquivo e o leitor pode aplicar seus próprios filtros de visualização.

Os PDFs publicados em 20/12/2026 também apresentaram `rgba(18,18,18,255)` em todos os pontos de margem amostrados. Nenhum artefato anterior de referência visual foi localizado. Antes e depois da correção local, os três arquivos têm o mesmo texto extraído e os mesmos seis links, com MediaBox e CropBox de 594,96 × 841,92 pt. Os arquivos corrigidos chegaram a `rgba(255,255,255,255)` em todos os pontos externos. [Comparação raster com conteúdo central mascarado](../evidence/issue-487/pdf-margens.png).

## Verificação

| Requisito | Cobertura |
| --- | --- |
| Cabeçalho e foco | PT-BR, EN e ES-419 a 320, 360, 390, 768, 1024, 1440, 1660 e 1920 px. Medir alinhamento, ausência de overflow, menu único, fontes a 200%, transferência de foco e Escape. |
| Ações no artigo | Artigos equivalentes, temas claro e escuro, estados de favorito e cópia offline, reabertura com 5% de progresso, alvos de 44 px, ordem dos seis controles e retirada do progresso sem remover as outras ações. |
| PDF | Três idiomas com três páginas cada. Comparar texto selecionável, ordem e links. Verificar MediaBox, CropBox, posição das caixas de texto e opacidade das margens nas nove páginas. |
| SEO e PWA | Sincronização do sitemap para os 48 endereços indexáveis que carregam os recursos compartilhados. Validação dos digests do shell e dos testes de integridade do Service Worker. |

O teste de instalação nos motores de navegador é uma simulação. A homologação física em Android e Safari/Chrome para iOS continua pendente.

## Publicação

A classificação de caminhos da release combinada do PR 488 exige **Full**. A comparação usa a última release formal `1.20.0` (`c43cb7432734bc07326d5918ccf2617840e2ccc0`) e encontra workflows e código operacional protegidos. Após aprovação da mudança e integração em `main`, o operador deve confirmar a versão pretendida no preflight e usar o runbook de release para o modo de Web Push autorizado.

```bash
gh workflow run deploy-pages.yml --ref main -f bump=minor -f web_push_mode=dry-run -f indexnow_mode=submit
```

Após a publicação, conferir o SHA, o digest do Service Worker e o cache da instalação anterior, baixar os três PDFs pelo domínio canônico e confirmar data, dimensões e fundo no leitor. Em iOS e Android, validar a abertura do PDF baixado, a navegação compacta e a retomada de um artigo salvo previamente.

Orientação consultada em 20/12/2026. [Modern Web Guidance sobre responsive design, revisão 9eb7c28](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/skills/modern-web-guidance/guides/css/responsive-design.md) · [ResizeObserver](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver) · [CSS `@page`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@page).
