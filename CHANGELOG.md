# Changelog

Histórico das versões publicadas do portfólio [rodrioliveira.com](https://rodrioliveira.com/), em ordem decrescente de publicação.

Estrutura inspirada em [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) e versionamento [SemVer](https://semver.org/). Este histórico foi reconstruído a partir das GitHub Releases e tags existentes em 19/12/2026 e atualizado em 21/12/2026 até a release oficial 1.21.2. As notas são resumidas, preservando a distinção entre implementação, preparação e ativação. As datas indicam publicação no GitHub (UTC), não necessariamente o instante do deploy.

As [GitHub Releases](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases) são a referência histórica de publicação. Conforme a [ADR 0012](docs/adr/0012-controlar-publicacao-por-release-manual.md), tags legadas criadas por integração não são, por si só, evidência de publicação. Elas estão relacionadas separadamente ao final. Cada comparação utiliza duas tags oficiais consecutivas, sem depender do estado mutável da branch principal. O changelog não substitui evidências de homologação nem confirma o estado operacional atual.

## [Não publicado]

Reservado para uma próxima release. Alterações propostas nesta entrega:

### Alterado

- Atualização das dependências do CSpell Action, Microsoft.Azure.Cosmos e Microsoft.NET.Test.Sdk.
- Classificação do changelog como documentação no fluxo de release.

### Segurança

- Secret Scanning de logs fixado no commit do [PR central #102](https://github.com/rodri-oliveira-dev/.github/pull/102), que classifica falsos positivos verificados após o scan e preserva as regras padrão do Gitleaks.

### Corrigido

- Preferências de estatísticas em mais navegadores, com elegibilidade pela contenção do Service Worker e recuperação de falhas transitórias sem reenvio de eventos.

## [1.21.2] - 2026-12-20

### Alterado

- Padronização da navegação desktop do portfólio.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.21.2) · [Comparar 1.21.1...1.21.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.21.1...1.21.2).

PRs referenciados nas notas: [#490](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/490).

## [1.21.1] - 2026-12-20

### Corrigido

- Consolidação da aprovação e recuperação de publicações parciais.
- Validação da observação Terraform contra os planos aprovados.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.21.1) · [Comparar 1.21.0...1.21.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.21.0...1.21.1).

PRs referenciados nas notas: [#488](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/488), [#489](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/489).

## [1.21.0] - 2026-12-20

### Alterado

- Integração de navegação, privacidade, RSS e experiência offline do site e PWA.

### Corrigido

- Fortalecimento da recuperação isolada do Web Push.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.21.0) · [Comparar 1.20.0...1.21.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.20.0...1.21.0).

PRs referenciados nas notas: [#484](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/484), [#485](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/485).

## [1.20.0] - 2026-12-19

### Alterado

- Unificação do design system, da navegação e das animações Motion para uma experiência mais consistente no site e no PWA.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.20.0) · [Comparar 1.19.1...1.20.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.19.1...1.20.0).

PRs referenciados nas notas: [#482](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/482).

## [1.19.1] - 2026-12-19

### Alterado

- Refinamento da leitura de artigos, da busca e de Minha biblioteca.
- Registro do destino GA4 e preparação da homologação controlada, sem pressupor ativação da coleta.

### Corrigido

- Reforço da recuperação isolada de releases.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.19.1) · [Comparar 1.19.0...1.19.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.19.0...1.19.1).

PRs referenciados nas notas: [#478](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/478), [#479](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/479), [#481](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/481).

## [1.19.0] - 2026-12-18

### Adicionado

- Preparação da integração com GA4 e Consent Mode v2 básico; a release não comprova coleta ativa.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.19.0) · [Comparar 1.18.0...1.19.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.18.0...1.19.0).

PRs referenciados nas notas: [#477](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/477).

## [1.18.0] - 2026-12-18

### Adicionado

- Narração local trilíngue de artigos.

### Corrigido

- Isolamento dos testes de contraste e reconhecimento da recuperação de Web Push.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.18.0) · [Comparar 1.17.0...1.18.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.17.0...1.18.0).

PRs referenciados nas notas: [#475](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/475), [#476](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/476).

## [1.17.0] - 2026-12-18

### Adicionado

- Consulta e leitura offline de artigos; publicação trilíngue sobre desenvolvimento de software na era da IA.

### Alterado

- Seleção de páginas e suítes de Lighthouse e Accessibility por impacto; modernização das consultas e ferramentas WebMCP.

### Segurança

- Sanitização da documentação pública e invalidação de verificações antiautomação após retirada do consentimento.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.17.0) · [Comparar 1.16.1...1.17.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.16.1...1.17.0).

PRs referenciados nas notas: [#403](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/403), [#461](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/461), [#463](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/463), [#464](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/464), [#466](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/466), [#473](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/473), [#474](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/474).

## [1.16.1] - 2026-12-17

### Alterado

- Revisão dos READMEs, indicadores e identidade profissional; atualização do estudo de arquitetura do portfólio.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.16.1) · [Comparar 1.16.0...1.16.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.16.0...1.16.1).

PRs referenciados nas notas: [#460](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/460), [#462](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/462).

## [1.16.0] - 2026-12-17

### Alterado

- Revisão da navegação, aparência e ações de leitura do site e PWA.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.16.0) · [Comparar 1.15.6...1.16.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.6...1.16.0).

PRs referenciados nas notas: [#458](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/458).

## [1.15.6] - 2026-12-16

### Adicionado

- Preparação do artigo trilíngue sobre Dev Containers em projetos .NET.

### Corrigido

- Alinhamento dos botões no aviso de atualização do PWA.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.6) · [Comparar 1.15.5...1.15.6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.5...1.15.6).

PRs referenciados nas notas: [#455](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/455), [#456](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/456).

## [1.15.5] - 2026-12-16

### Adicionado

- Continuidade de leitura e indicação da próxima leitura dos artigos.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.5) · [Comparar 1.15.4...1.15.5](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.4...1.15.5).

PRs referenciados nas notas: [#454](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/454).

## [1.15.4] - 2026-12-16

### Alterado

- Melhorias na leitura e consulta técnica de artigos.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.4) · [Comparar 1.15.3...1.15.4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.3...1.15.4).

PRs referenciados nas notas: [#453](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/453).

## [1.15.3] - 2026-12-16

### Alterado

- Melhorias na descoberta e leitura de artigos nos três idiomas.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.3) · [Comparar 1.15.2...1.15.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.2...1.15.3).

PRs referenciados nas notas: [#431](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/431).

## [1.15.2] - 2026-12-15

### Alterado

- Alinhamento dos artigos, migração do conteúdo sobre EF Core 11 nos três idiomas e ajustes nas automações editoriais.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.2) · [Comparar 1.15.1...1.15.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.1...1.15.2).

PRs referenciados nas notas: [#429](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/429).

## [1.15.1] - 2026-12-15

### Adicionado

- Habilitação experimental do WebMCP por Origin Trial.

### Corrigido

- Verificações do gateway e recuperação de release após rollback; reconciliação da política de segurança de borda.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.1) · [Comparar 1.15.0...1.15.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.15.0...1.15.1).

PRs referenciados nas notas: [#425](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/425), [#426](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/426), [#428](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/428).

## [1.15.0] - 2026-12-14

### Adicionado

- Artigos trilíngues, página 404 localizada e notificações Web Push para conteúdo autoral.

### Segurança

- Limites para a análise DAST passiva diante do crescimento editorial.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.0) · [Comparar 1.14.3...1.15.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.14.3...1.15.0).

PRs referenciados nas notas: [#423](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/423), [#424](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/424).

## [1.14.3] - 2026-12-14

### Adicionado

- Plataforma editorial multilíngue de publicação.

### Alterado

- Documentação de evidências, decisões e riscos do Web Push; consolidação de atualizações de dependências.

### Segurança

- Reforço da CSP e dos critérios auditáveis de segurança do gateway.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.3) · [Comparar 1.14.2...1.14.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.14.2...1.14.3).

PRs referenciados nas notas: [#405](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/405), [#406](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/406), [#407](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/407), [#408](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/408), [#409](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/409), [#416](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/416), [#422](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/422).

## [1.14.2] - 2026-12-13

### Alterado

- Identidade visual dos currículos alinhada ao portfólio.

### Corrigido

- Validação de CSP, compatibilidade do backend Linux e governança da janela de diagnóstico.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.2) · [Comparar 1.14.1...1.14.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.14.1...1.14.2).

PRs referenciados nas notas: [#398](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/398), [#400](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/400), [#402](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/402).

## [1.14.1] - 2026-12-11

### Alterado

- Evolução gradual da governança de infraestrutura de borda, com documentação, validações protegidas e preparação do gerenciamento de configuração.

### Segurança

- Reforço da autenticação federada, segregação de estado e controles de alteração de infraestrutura; atualização da revisão de privacidade.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.1) · [Comparar 1.14.0...1.14.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.14.0...1.14.1).

PRs referenciados nas notas: [#381](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/381), [#383](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/383), [#384](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/384), [#385](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/385), [#386](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/386), [#387](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/387), [#388](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/388), [#389](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/389), [#390](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/390), [#391](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/391), [#392](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/392), [#393](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/393), [#394](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/394), [#395](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/395), [#396](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/396).

## [1.14.0] - 2026-12-10

### Adicionado

- Gateway de Web Push na borda com autenticação, controles antiabuso e auditoria.

### Corrigido

- Configuração pública da verificação antiautomação e recuperação do fluxo completo de release após falha transitória.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.0) · [Comparar 1.13.8...1.14.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.8...1.14.0).

PRs referenciados nas notas: [#377](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/377), [#379](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/379), [#382](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/382).

## [1.13.8] - 2026-12-10

### Corrigido

- Estabilização da seleção do SDK .NET 10 e das verificações de Web Push.

### Segurança

- Consolidação das evidências de homologação da borda.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.8) · [Comparar 1.13.7...1.13.8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.7...1.13.8).

PRs referenciados nas notas: [#375](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/375), [#376](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/376).

## [1.13.7] - 2026-12-09

### Adicionado

- Arquivo llms.txt para descoberta por agentes de IA; verificação de exposição de segredos em logs de workflows.

### Alterado

- Sincronização de artigos DEV Community e Hashnode.

### Corrigido

- Tratamento de reconciliação editorial cancelada.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.7) · [Comparar 1.13.6...1.13.7](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.6...1.13.7).

PRs referenciados nas notas: [#369](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/369), [#370](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/370), [#372](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/372), [#373](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/373).

## [1.13.6] - 2026-12-09

### Corrigido

- Integração IndexNow e recuperação isolada de etapas pós-release.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.6) · [Comparar 1.13.5...1.13.6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.5...1.13.6).

PRs referenciados nas notas: [#368](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/368).

## [1.13.5] - 2026-12-09

### Alterado

- Otimização da publicação editorial, releases incrementais e política de retenção segura de tags legadas.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.5) · [Comparar 1.13.4...1.13.5](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.4...1.13.5).

PRs referenciados nas notas: [#343](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/343), [#366](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/366).

## [1.13.4] - 2026-12-08

### Alterado

- Importação de artigo da newsletter.

### Corrigido

- Tolerância a indentação nos marcadores HTML da newsletter.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.4) · [Comparar 1.13.3...1.13.4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.3...1.13.4).

PRs referenciados nas notas: [#341](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/341), [#342](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/342).

## [1.13.3] - 2026-12-08

### Corrigido

- Cálculo acumulado de elegibilidade de releases restritas ao site.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.3) · [Comparar 1.13.2...1.13.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.2...1.13.3).

PRs referenciados nas notas: [#340](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/340).

## [1.13.2] - 2026-12-08

### Adicionado

- Destaque ao projeto Engenharia .NET e preparação de estudo arquitetural.

### Corrigido

- Restauração do cartão flutuante de instalação do PWA.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.2) · [Comparar 1.13.1...1.13.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.1...1.13.2).

PRs referenciados nas notas: [#335](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/335), [#337](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/337).

## [1.13.1] - 2026-12-07

### Alterado

- Revisão editorial trilíngue, atualização de dependências e documentação pós-migração do domínio.

### Segurança

- Triagem de achados informativos do OWASP ZAP e consolidação da segurança de borda.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.1) · [Comparar 1.13.0...1.13.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.13.0...1.13.1).

PRs referenciados nas notas: [#320](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/320), [#327](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/327), [#328](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/328), [#332](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/332), [#333](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/333).

## [1.13.0] - 2026-12-06

### Corrigido

- Ajustes de experiência do PWA e reforço da CSP dos currículos.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.0) · [Comparar 1.12.0...1.13.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.12.0...1.13.0).

PRs referenciados nas notas: [#326](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/326).

## [1.12.0] - 2026-12-06

### Corrigido

- Propagação da origem canônica no processamento pós-release de Web Push.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.12.0) · [Comparar 1.11.0...1.12.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.11.0...1.12.0).

PRs referenciados nas notas: [#319](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/319).

## [1.11.0] - 2026-12-06

### Adicionado

- Experiência offline ampliada e inicialização animada do PWA.

### Alterado

- Posicionamento profissional, homepage, navegação, biblioteca editorial, estudos de caso, instalação, atalhos e gerenciamento de notificações.

### Corrigido

- Validação de links canônicos antes da publicação.

### Segurança

- Consolidação das políticas de domínio e tratamento dos achados de segurança.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.11.0) · [Comparar 1.10.0...1.11.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.10.0...1.11.0).

PRs referenciados nas notas: [#310](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/310), [#312](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/312), [#313](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/313), [#314](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/314), [#315](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/315), [#316](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/316), [#317](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/317), [#318](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/318).

## [1.10.0] - 2026-12-04

### Alterado

- Promoção do domínio próprio a origem canônica após o cutover DNS.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.10.0) · [Comparar 1.9.2...1.10.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.9.2...1.10.0).

PRs referenciados nas notas: [#309](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/309).

## [1.9.2] - 2026-12-04

### Alterado

- Preparação da migração canônica, centralização da identidade pública do domínio e compatibilidade temporária de origens; documentação da política offline e da privacidade do Web Push.

### Corrigido

- Links canônicos e de currículos durante a transição; ajuste do tempo limite do Lighthouse.

### Segurança

- Preparação de políticas de borda, diagnósticos e controles para mudança de domínio e cliques de notificações.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.9.2) · [Comparar 1.9.1...1.9.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.9.1...1.9.2).

PRs referenciados nas notas: [#275](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/275), [#276](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/276), [#277](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/277), [#278](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/278), [#279](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/279), [#280](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/280), [#303](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/303), [#304](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/304), [#305](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/305), [#306](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/306), [#307](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/307), [#308](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/308).

## [1.9.1] - 2026-12-02

### Adicionado

- Cobertura offline de páginas institucionais ampliada.

### Alterado

- Governança de práticas modernas da Web e melhorias de segurança e leitura offline.

### Corrigido

- Classificação de AGENTS.md em releases restritas ao site.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.9.1) · [Comparar 1.9.0...1.9.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.9.0...1.9.1).

PRs referenciados nas notas: [#272](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/272), [#273](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/273), [#274](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/274).

## [1.9.0] - 2026-12-02

### Adicionado

- Análise DAST passiva e ativa isolada com OWASP ZAP.

### Alterado

- Consolidação da auditoria WCAG 2.2 AA, verificação de cobertura do sitemap e melhorias da experiência instalada do PWA.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.9.0) · [Comparar 1.8.8...1.9.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.8...1.9.0).

PRs referenciados nas notas: [#266](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/266), [#268](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/268), [#270](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/270).

## [1.8.8] - 2026-12-01

### Corrigido

- Seleção de inscrições Web Push ativas.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.8) · [Comparar 1.8.7...1.8.8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.7...1.8.8).

PRs referenciados nas notas: [#267](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/267).

## [1.8.7] - 2026-12-01

### Alterado

- Importação de artigo da newsletter.

### Corrigido

- Publicação editorial pelo fluxo restrito ao site e checkout no merge editorial.

### Segurança

- Minimização da exposição de informações no repositório público.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.7) · [Comparar 1.8.6...1.8.7](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.6...1.8.7).

PRs referenciados nas notas: [#261](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/261), [#262](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/262), [#264](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/264), [#265](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/265).

## [1.8.6] - 2026-12-01

### Adicionado

- Autorização versionada de abertura pública do Web Push com revisão do consentimento e controles técnicos; padronização do ambiente com Dev Containers e Codespaces.

### Alterado

- Sincronização de artigos DEV Community, documentação de evidências e atualização de dependência de infraestrutura.

### Corrigido

- Compatibilidade de origem e CORS do Web Push; recuperação do backend.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.6) · [Comparar 1.8.5...1.8.6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.5...1.8.6).

PRs referenciados nas notas: [#251](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/251), [#252](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/252), [#253](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/253), [#254](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/254), [#256](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/256), [#257](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/257), [#260](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/260).

## [1.8.5] - 2026-11-30

### Corrigido

- Configuração do SDK .NET, ajustes de Web Push e alinhamento de release restrita ao site.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.5) · [Comparar 1.8.4...1.8.5](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.4...1.8.5).

PRs referenciados nas notas: [#250](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/250).

## [1.8.4] - 2026-11-30

### Alterado

- Refatoração da experiência e acessibilidade do gerenciamento de Web Push.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.4) · [Comparar 1.8.3...1.8.4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.3...1.8.4).

PRs referenciados nas notas: [#248](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/248).

## [1.8.3] - 2026-11-30

### Alterado

- Centralização da aprovação de releases e aprimoramento da autenticação federada; cobertura do Dependabot e separação do aviso de privacidade Web Push.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.3) · [Comparar 1.8.2...1.8.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.2...1.8.3).

PRs referenciados nas notas: [#240](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/240), [#241](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/241).

## [1.8.2] - 2026-11-29

### Alterado

- Preparação da abertura pública do Web Push em duas janelas de validação.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.2) · [Comparar 1.8.1...1.8.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.1...1.8.2).

PRs referenciados nas notas: [#239](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/239).

## [1.8.1] - 2026-11-29

### Corrigido

- Autenticação do teste manual e antecipação de verificações bloqueantes da release Web Push.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.1) · [Comparar 1.8.0...1.8.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.8.0...1.8.1).

PRs referenciados nas notas: [#237](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/237), [#238](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/238).

## [1.8.0] - 2026-11-29

### Alterado

- Preparação do Web Push público, aviso de privacidade e critérios de abertura.

### Corrigido

- vCards, compatibilidade de infraestrutura e propagação de etapas ignoradas no fluxo completo de release.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.0) · [Comparar 1.7.23...1.8.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.7.23...1.8.0).

PRs referenciados nas notas: [#234](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/234), [#235](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/235), [#236](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/236).

## [1.7.23] - 2026-11-28

### Adicionado

- Ciclo de vida de inscrições Web Push, eventos seguros do PWA, detecção e deduplicação de campanhas, integração pós-release e prontidão estática para agentes de IA.
- Cartões vCard enriquecidos e internacionalizados.

### Alterado

- Governança de privacidade, piloto Web Push, verificações e aprovações de infraestrutura.

### Corrigido

- Reconciliação de infraestrutura e diagnósticos; aprimoramento da resiliência do ciclo de inscrições.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.23) · [Comparar 1.7.22...1.7.23](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.7.22...1.7.23).

PRs referenciados nas notas: [#216](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/216), [#217](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/217), [#218](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/218), [#219](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/219), [#220](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/220), [#221](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/221), [#222](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/222), [#223](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/223), [#224](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/224), [#225](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/225), [#227](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/227), [#229](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/229), [#230](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/230), [#231](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/231), [#232](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/232), [#233](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/233).

## [1.7.22] - 2026-11-26

### Corrigido

- Reconciliação da configuração TLS do backend e registro da decisão correspondente.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.22) · [Comparar 1.7.21...1.7.22](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.7.21...1.7.22).

PRs referenciados nas notas: [#214](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/214), [#215](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/215).

## [1.7.21] - 2026-11-26

### Adicionado

- Instalação aprimorada do PWA em iOS e Android, cache seguro offline multiplataforma, testes E2E e declaração de acessibilidade.
- Implementação do backend Web Push e estrutura de infraestrutura como código.

### Alterado

- Sincronizações editoriais, README, governança de ADRs e qualidade, incluindo cobertura JavaScript e auditorias de acessibilidade.

### Corrigido

- Identidade visual dos ícones de instalação e estabilização de validações de infraestrutura.

### Segurança

- Segregação de responsabilidades e estado, autenticação federada, menor privilégio e verificações protegidas de implantação.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.21) · [Comparar 1.7.0...1.7.21](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.7.0...1.7.21).

PRs referenciados nas notas: [#131](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/131), [#132](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/132), [#133](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/133), [#134](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/134), [#135](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/135), [#169](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/169), [#170](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/170), [#172](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/172), [#173](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/173), [#175](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/175), [#176](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/176), [#177](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/177), [#178](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/178), [#179](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/179), [#180](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/180), [#181](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/181), [#182](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/182), [#183](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/183), [#184](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/184), [#186](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/186), [#187](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/187), [#188](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/188), [#189](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/189), [#190](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/190), [#191](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/191), [#192](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/192), [#193](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/193), [#194](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/194), [#195](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/195), [#196](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/196), [#197](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/197), [#198](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/198), [#199](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/199), [#200](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/200), [#201](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/201), [#203](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/203), [#204](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/204), [#205](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/205), [#206](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/206), [#207](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/207), [#208](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/208), [#209](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/209), [#210](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/210), [#211](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/211), [#212](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/212), [#213](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/213).

## [1.7.0] - 2026-11-16

### Adicionado

- Currículos em PT-BR, EN e ES-419 com PDFs gerados automaticamente; páginas trilíngues de serviços profissionais.
- Integração experimental e somente leitura com WebMCP; orientações para manutenção do projeto por agentes.

### Alterado

- SEO, dados estruturados, navegação móvel, apresentação profissional e qualidade das auditorias Lighthouse e CI.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.0) · [Comparar 1.6.0...1.7.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.6.0...1.7.0).

PRs referenciados nas notas: [#98](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/98), [#100](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/100), [#105](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/105), [#109](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/109), [#111](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/111), [#112](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/112), [#113](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/113), [#115](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/115), [#116](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/116), [#118](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/118), [#121](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/121), [#122](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/122), [#123](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/123), [#124](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/124).

## [1.6.0] - 2026-10-27

### Adicionado

- Versão em espanhol latino-americano, integração editorial com Hashnode e cinco estudos de caso de arquitetura nos três idiomas.

### Alterado

- Timeline profissional, curadoria open source, navegação, metadados SEO, validações de internacionalização e automação de publicação.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.6.0) · [Comparar 1.5.7...1.6.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.5.7...1.6.0).

PRs referenciados nas notas: [#48](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/48), [#55](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/55), [#58](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/58), [#63](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/63), [#67](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/67), [#71](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/71), [#74](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/74), [#77](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/77), [#80](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/80), [#82](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/82).

## [1.5.7] - 2026-09-17

### Adicionado

- Sincronização automática de artigos em inglês via DEV Community; verificação do site para Bing Webmaster Tools.

### Alterado

- Separação dos fluxos de RSS e SEO entre PT-BR e EN; atualização automatizada do sitemap.

### Corrigido

- Marcadores editoriais, navegação móvel e resiliência do scanner de segurança de workflows.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.5.7) · [Comparar 1.5.2...1.5.7](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.5.2...1.5.7).

## [1.5.2] - 2026-09-17

### Corrigido

- Alinhamento da navegação por âncoras em dispositivos móveis, considerando cabeçalho fixo e área segura do iOS.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.5.2) · [Comparar 1.5.0...1.5.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.5.0...1.5.2).

PRs referenciados nas notas: [#33](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/33).

## [1.5.0] - 2026-09-17

### Adicionado

- Seção de contato na navegação principal e validação determinística de contraste.

### Alterado

- Menu móvel, hierarquia de ações, integração visual com iOS, acessibilidade, versão em inglês e curadoria de projetos open source.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.5.0) · [Comparar 1.0.0...1.5.0](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.0.0...1.5.0).

PRs referenciados nas notas: [#15](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/15), [#31](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/31).

## [1.0.0] - 2026-09-16

### Adicionado

- Primeira versão oficial do portfólio profissional; automação da newsletter Café com código, catálogo, RSS, SEO e IndexNow.
- Verificações de qualidade, acessibilidade, segurança e publicação; manifest, ícones móveis e vCard.

### Alterado

- Posicionamento profissional em arquitetura de software e destaque às contribuições open source.

[Notas oficiais](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.0.0).

PRs referenciados nas notas: [#1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/1), [#2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/2), [#6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/6), [#7](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/7), [#8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/8), [#9](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/9), [#10](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/10), [#11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/11), [#12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/12), [#13](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/pull/13).

## Apêndice: tags legadas sem GitHub Release

Na reconstrução original de 19/12/2026, existiam 146 tags, das quais 51 tinham GitHub Release publicada. As 95 tags restantes são listadas para rastreabilidade; não são apresentadas como versões publicadas nem recebem datas de release inferidas. Seus commits podem ser consultados pelos links abaixo.

### Série 1.7.x (20 tags)

[1.7.20](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.20), [1.7.19](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.19), [1.7.18](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.18), [1.7.17](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.17), [1.7.16](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.16), [1.7.15](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.15), [1.7.14](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.14), [1.7.13](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.13), [1.7.12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.12), [1.7.11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.11).

[1.7.10](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.10), [1.7.9](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.9), [1.7.8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.8), [1.7.7](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.7), [1.7.6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.6), [1.7.5](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.5), [1.7.4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.4), [1.7.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.3), [1.7.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.2), [1.7.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.7.1).

### Série 1.6.x (39 tags)

[1.6.39](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.39), [1.6.38](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.38), [1.6.37](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.37), [1.6.36](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.36), [1.6.35](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.35), [1.6.34](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.34), [1.6.33](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.33), [1.6.32](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.32), [1.6.31](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.31), [1.6.30](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.30).

[1.6.29](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.29), [1.6.28](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.28), [1.6.27](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.27), [1.6.26](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.26), [1.6.25](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.25), [1.6.24](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.24), [1.6.23](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.23), [1.6.22](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.22), [1.6.21](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.21), [1.6.20](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.20).

[1.6.19](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.19), [1.6.18](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.18), [1.6.17](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.17), [1.6.16](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.16), [1.6.15](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.15), [1.6.14](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.14), [1.6.13](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.13), [1.6.12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.12), [1.6.11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.11), [1.6.10](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.10).

[1.6.9](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.9), [1.6.8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.8), [1.6.7](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.7), [1.6.6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.6), [1.6.5](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.5), [1.6.4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.4), [1.6.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.3), [1.6.2](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.2), [1.6.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.6.1).

### Série 1.5.x (36 tags)

[1.5.38](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.38), [1.5.37](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.37), [1.5.36](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.36), [1.5.35](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.35), [1.5.34](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.34), [1.5.33](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.33), [1.5.32](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.32), [1.5.31](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.31), [1.5.30](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.30), [1.5.29](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.29).

[1.5.28](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.28), [1.5.27](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.27), [1.5.26](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.26), [1.5.25](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.25), [1.5.24](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.24), [1.5.23](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.23), [1.5.22](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.22), [1.5.21](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.21), [1.5.20](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.20), [1.5.19](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.19).

[1.5.18](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.18), [1.5.17](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.17), [1.5.16](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.16), [1.5.15](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.15), [1.5.14](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.14), [1.5.13](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.13), [1.5.12](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.12), [1.5.11](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.11), [1.5.10](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.10), [1.5.9](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.9).

[1.5.8](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.8), [1.5.6](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.6), [1.5.5](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.5), [1.5.4](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.4), [1.5.3](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.3), [1.5.1](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/1.5.1).

## Referências de versão

[Não publicado]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/compare/1.21.2...main
[1.21.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.21.2
[1.21.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.21.1
[1.21.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.21.0
[1.20.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.20.0
[1.19.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.19.1
[1.19.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.19.0
[1.18.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.18.0
[1.17.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.17.0
[1.16.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.16.1
[1.16.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.16.0
[1.15.6]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.6
[1.15.5]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.5
[1.15.4]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.4
[1.15.3]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.3
[1.15.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.2
[1.15.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.1
[1.15.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.15.0
[1.14.3]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.3
[1.14.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.2
[1.14.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.1
[1.14.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.14.0
[1.13.8]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.8
[1.13.7]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.7
[1.13.6]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.6
[1.13.5]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.5
[1.13.4]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.4
[1.13.3]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.3
[1.13.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.2
[1.13.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.1
[1.13.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.13.0
[1.12.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.12.0
[1.11.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.11.0
[1.10.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.10.0
[1.9.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.9.2
[1.9.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.9.1
[1.9.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.9.0
[1.8.8]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.8
[1.8.7]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.7
[1.8.6]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.6
[1.8.5]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.5
[1.8.4]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.4
[1.8.3]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.3
[1.8.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.2
[1.8.1]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.1
[1.8.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.8.0
[1.7.23]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.23
[1.7.22]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.22
[1.7.21]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.21
[1.7.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.7.0
[1.6.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.6.0
[1.5.7]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.5.7
[1.5.2]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.5.2
[1.5.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.5.0
[1.0.0]: https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/releases/tag/1.0.0
