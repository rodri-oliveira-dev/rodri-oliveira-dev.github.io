# Issue #401 — Identidade visual dos currículos

## AS-IS

PT-BR, EN e ES compartilham `curriculo/curriculo.css` com superfícies claras. O CSS contém regras A4 e de fluxo ATS já aprovadas. O controle de contraste compartilhado assume superfícies brancas no currículo. O gerador PDF valida a cor de fundo em tela antes de renderizar em impressão.

## TO-BE

Aplicar em tela a paleta, tipografia, superfícies, estados interativos e navegação visual do portfólio, mantendo o DOM e a estrutura própria do currículo. Alto contraste deve seguir a identidade escura e respeitar preferência explícita ou do sistema. A mídia de impressão deve continuar usando integralmente as regras existentes. A verificação de carregamento no gerador deve observar os estilos efetivos de impressão, não a antiga cor em tela; preservar opções, ferramentas e saída do gerador.

## Alternativas e decisão

- Importar site.css integralmente: descartado por colisões de seletores, layout e impressão.
- Duplicar HTML ou manter dois currículos: descartado por risco de divergência.
- Adotar os tokens visuais existentes com overrides locais em `@media screen`: menor superfície de mudança, sem dependência adicional. Manter regras base e print intactas.

## Invariantes e regressão

- Conteúdo, rotas, links PDF, metadados SEO e estrutura semântica inalterados; atualizar somente theme-color, estilos, lastmod e revisão PWA.
- Não modificar regras @page/@media print, binários PDF, CSP, dependências, infraestrutura, política de publicação ou permissões.
- Verificar três idiomas, contraste normal/alto/sistema, foco, responsividade em 320/360/390/768/1024/1440 px e navegação PWA instalada; comparar mídia print branca, ocultação de navegação e fluxo de uma coluna. CI existente gera prévias PDF para validação, sem publicação neste PR.
- Gate SEO, PWA, acessibilidade e testes do currículo devem passar; manter evidência no PR. Sem merge/deploy automático.

## Referência

Paleta existente em `assets/css/site.css`; padrões estáveis de CSS media queries, custom properties e cascata. Nenhuma nova API de navegador.
