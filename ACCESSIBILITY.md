# Declaração de acessibilidade / Accessibility statement / Declaración de accesibilidad

[Português](#português-brasil) | [English](#english) | [Español](#español-américa-latina)

## Português (Brasil)

O [portfólio](https://rodri-oliveira-dev.github.io/) tem como objetivo atender às [WCAG 2.2 nível AA](https://www.w3.org/TR/WCAG22/) nas versões em português, inglês e espanhol, incluindo a experiência web instalável (PWA) quando suportada.

### Recursos de acessibilidade

- Controle de alto contraste junto ao seletor de idiomas, com dois estados (normal e alto contraste) e acesso por teclado. Nas páginas de fallback offline, o controle fica no conteúdo.
- A preferência de contraste do dispositivo é respeitada até a primeira escolha explícita. A escolha é armazenada localmente no navegador, quando possível, sem transmissão de dados.
- Navegação por teclado, indicadores de foco visível e interface responsiva, com atenção à ampliação de texto e à reorganização do conteúdo em telas menores.
- Orientações de instalação da PWA nas páginas iniciais para Android, iPhone e iPad. A instalação nativa no Android depende da disponibilidade oferecida pelo navegador; quando indisponível, são apresentadas instruções manuais.

### Avaliação e limitações

O objetivo não representa uma declaração de conformidade. Ainda não há uma avaliação completa documentada de todos os critérios WCAG 2.2 AA, tecnologias assistivas, fluxos offline ou documentos PDF. Conteúdos e serviços externos não estão sob controle direto do portfólio.

O repositório mantém [verificações automatizadas](.github/workflows/accessibility.yml) com Pa11y CI (axe e HTML_CodeSniffer), validação de contraste de tokens e testes de responsividade, navegação por teclado, ampliação e espaçamento de texto, reorganização do conteúdo, árvore de acessibilidade e preferências de contraste. Esses controles não substituem avaliação manual, inclusive com leitores de tela. A configuração atual usa WCAG2AA e não comprova cobertura integral da versão 2.2. A [auditoria técnica de acessibilidade](docs/accessibility-audit.md) registra o escopo, as evidências e as verificações pendentes. A instalação em dispositivos físicos, a avaliação manual com tecnologias assistivas e a acessibilidade dos PDFs ainda exigem validação. Em 01/12/2026, a execução automatizada de referência aprovou 29 rotas e as suítes de responsividade, teclado, adaptações de texto, árvore de acessibilidade e preferências de contraste. A auditoria inventaria os 55 critérios A/AA e distingue evidência parcial de avaliação pendente.

### Feedback

Para relatar uma barreira, utilize os canais de contato disponíveis no [site](https://rodri-oliveira-dev.github.io/). Informe a página, a dificuldade encontrada e, se possível, navegador e tecnologia assistiva utilizados. Não envie informações pessoais sensíveis. Os relatos serão considerados na manutenção do portfólio.

## English

The [portfolio](https://rodri-oliveira-dev.github.io/en/) aims to meet [WCAG 2.2 Level AA](https://www.w3.org/TR/WCAG22/) across its Portuguese, English and Spanish versions, including the installable web experience (PWA) where supported.

### Accessibility features

- A high-contrast switch next to the language selector, with two states (normal and high contrast) and keyboard access. On offline fallback pages, the switch is within the page content.
- The device's contrast preference is respected until the first explicit choice. The choice is stored locally in the browser where possible, without transmitting data.
- Keyboard navigation, visible focus indicators and responsive layouts, with attention to text enlargement and content reflow on smaller screens.
- PWA installation guidance on the homepages for Android, iPhone and iPad. Native installation on Android depends on browser support; manual instructions are available when it is unavailable.

### Assessment and limitations

This goal is not a claim of conformance. A complete documented assessment of all WCAG 2.2 AA criteria, assistive technologies, offline flows and PDF documents is not yet available. External content and services are outside the portfolio's direct control.

The repository maintains [automated checks](.github/workflows/accessibility.yml) using Pa11y CI (axe and HTML_CodeSniffer), contrast token validation and tests for responsive layout, keyboard navigation, text enlargement and spacing, content reflow, the accessibility tree and contrast preferences. These checks do not replace manual assessment, including screen reader testing. The current configuration uses WCAG2AA and does not establish full coverage of version 2.2. The [technical accessibility audit](docs/accessibility-audit.md) records the scope, evidence and outstanding checks (in Portuguese). Installation on physical devices, manual assessment with assistive technologies and PDF accessibility still require validation. On December 1, 2026, the reference automated run passed 29 routes and the responsive layout, keyboard, text adaptation, accessibility tree and contrast preference suites. The audit inventories all 55 A/AA criteria and distinguishes partial evidence from outstanding assessment.

### Feedback

Report barriers through the contact channels on the [website](https://rodri-oliveira-dev.github.io/en/). Include the page, the difficulty encountered and, if possible, the browser and assistive technology used. Do not include sensitive personal information. Reports will be considered during portfolio maintenance.

## Español (América Latina)

El [portafolio](https://rodri-oliveira-dev.github.io/es/) tiene como objetivo cumplir las [WCAG 2.2 nivel AA](https://www.w3.org/TR/WCAG22/) en sus versiones en portugués, inglés y español, incluida la experiencia web instalable (PWA) cuando sea compatible.

### Recursos de accesibilidad

- Interruptor de alto contraste junto al selector de idiomas, con dos estados (normal y alto contraste) y acceso mediante teclado. En las páginas alternativas sin conexión, el interruptor se encuentra dentro del contenido.
- Se respeta la preferencia de contraste del dispositivo hasta la primera elección explícita. La elección se almacena localmente en el navegador cuando es posible, sin transmitir datos.
- Navegación mediante teclado, indicadores de foco visible y diseño adaptable, con atención a la ampliación de texto y la reorganización del contenido en pantallas pequeñas.
- Orientaciones de instalación de la PWA en las páginas de inicio para Android, iPhone y iPad. La instalación nativa en Android depende de la compatibilidad del navegador; cuando no está disponible, se ofrecen instrucciones manuales.

### Evaluación y limitaciones

Este objetivo no constituye una declaración de conformidad. Todavía no se dispone de una evaluación completa documentada de todos los criterios WCAG 2.2 AA, tecnologías de asistencia, flujos sin conexión y documentos PDF. Los contenidos y servicios externos no están bajo el control directo del portafolio.

El repositorio mantiene [comprobaciones automatizadas](.github/workflows/accessibility.yml) con Pa11y CI (axe y HTML_CodeSniffer), validación del contraste de tokens y pruebas de diseño adaptable, navegación por teclado, ampliación y espaciado de texto, reorganización del contenido, árbol de accesibilidad y preferencias de contraste. Estas comprobaciones no sustituyen la evaluación manual, incluidas las pruebas con lectores de pantalla. La configuración actual utiliza WCAG2AA y no demuestra una cobertura completa de la versión 2.2. La [auditoría técnica de accesibilidad](docs/accessibility-audit.md) registra el alcance, las evidencias y las comprobaciones pendientes (en portugués). La instalación en dispositivos físicos, la evaluación manual con tecnologías de asistencia y la accesibilidad de los PDF aún requieren validación. El 1 de diciembre de 2026, la ejecución automatizada de referencia aprobó 29 rutas y las suites de diseño adaptable, teclado, adaptación del texto, árbol de accesibilidad y preferencias de contraste. La auditoría enumera los 55 criterios A/AA y distingue la evidencia parcial de la evaluación pendiente.

### Comentarios

Para informar sobre barreras, utiliza los canales de contacto del [sitio](https://rodri-oliveira-dev.github.io/es/). Indica la página, la dificultad encontrada y, si es posible, el navegador y la tecnología de asistencia utilizados. No incluyas datos personales sensibles. Los informes se tendrán en cuenta durante el mantenimiento del portafolio.

---

Última revisão / Last reviewed / Última revisión: 2026-12-01.
