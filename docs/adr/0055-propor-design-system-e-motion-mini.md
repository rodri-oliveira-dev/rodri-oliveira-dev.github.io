# 0055 — Propor Design System compartilhado e Motion Mini

## Status

Proposed

## Context

A navegação do currículo e a do portfólio evoluíram em folhas e fluxos distintos. As diferenças aparecem nos temas, no item atual, na ordem dos destinos e no menu do PWA. A paleta escura existente fornece a base para a identidade comum. O site estático precisa conservar impressão, preferências locais e navegação utilizável durante falhas de rede ou de um recurso opcional.

## Decision

Centralizar os tokens de tela e os estilos de navegação em folhas compartilhadas. Adotar o cabeçalho e o painel do site também no currículo. Conservar o PDF como ação contextual e usar os destinos da barra instalada conforme [ADR 0037](0037-preservar-identidade-e-idioma-do-pwa-instalado.md).

O cabeçalho compartilhado mantém sete destinos globais no desktop, no painel compacto e no painel do PWA instalado. Âncoras relevantes aparecem em **Nesta página**, com estado independente da rota atual. A ação contextual do PDF ocupa o cabeçalho antes do idioma. O sino abre a única página com controles de notificações. A barra inferior instalada permanece como atalho.

Fixar `motion@15.0.3` e distribuir o bundle de navegador de Motion Mini com licença MIT na mesma origem. Carregar sob demanda para animar a entrada de menus e seletores. Preferir CSS nativo para estados simples. Limitar a Motion Mini a propriedades que não deslocam o leiaute e aplicar as preferências de movimento do sistema antes de iniciar cada animação.

Manter folhas por página preservaria a autonomia de cada área, com custo recorrente para ajustar temas e comportamentos em paralelo. CSS puro ou Web Animations API direta seriam suficientes para um conjunto menor de efeitos e dispensariam o pacote. Motion Mini atende à integração solicitada e centraliza o ciclo de execução e cancelamento. Motion completo, um framework de interface ou uma CDN aumentariam os bytes, a superfície de integração ou a dependência de rede para o mesmo conjunto de efeitos.

## Consequences

- O pacote acrescenta cerca de 13 kB ao shell offline. O carregamento inicial da página continua independente do JavaScript de animação.
- Atualizações precisam manter lockfile, bundle, licença e revisão do Service Worker coerentes. A checagem de disponibilidade institucional aceita a ausência exclusiva dos recursos de animação após a ativação. A instalação e a ativação continuam exigindo o shell integral. A mudança executável do worker segue o fluxo Full manual da [ADR 0029](0029-propor-integridade-e-leitura-offline-do-pwa.md). O CI audita as dependências e compara o artefato com a distribuição fixada.
- O CSS de impressão, as chaves de preferência e os contratos públicos permanecem sob os testes existentes. Alterações no cabeçalho são avaliadas também nas páginas de leitura e no currículo.
- O aceite da decisão exige aprovação humana. A matriz de homologação inclui dispositivos instalados, teclado e movimento reduzido. [SDD](../specs/design-system-navigation-motion.md) · [Design System](../design-system/README.md)
