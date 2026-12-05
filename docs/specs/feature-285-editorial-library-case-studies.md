# Feature #285 — biblioteca editorial e leitura de estudos de caso

## Discovery e baseline (05/12/2026)

- `main` inicial: `a1721dc802ee00279132d291ba270b5b067c503f`; working tree versionada limpa. Dois scripts locais `homologacao-dominio*.ps1` não rastreados foram preservados. Nenhum PR aberto no início.
- A #282 está na `main`; #284 e #300 foram integradas pelo PR #314. A #202 continua aberta. Consulta pública ao domínio canônico: home e estudo `/case-studies/adr-guard/` responderam 200; `/biblioteca-offline/` respondeu 404 apesar de estar na `main`. A nova `/publicacoes/` também respondeu 404 antes da feature. Produção e `main` não foram consideradas equivalentes.
- Catálogos existentes: LinkedIn 12, DEV Community 12, Hashnode 6. Cada home mostra até quatro artigos da fonte correspondente ao idioma. Os catálogos contêm título, URL, resumo e data de publicação; DEV e Hashnode conservam tags internas que não aparecem na interface. Cinco estudos de caso têm versões PT-BR, EN e ES, IDs de navegação, evidências e ação de salvamento da #284.
- Geração editorial existente: `render-newsletter.py`, `sync-devto-articles.py`, `sync-hashnode-articles.py`, `sync-seo.py`, RSS e workflows de PR. `editorial-publication.py` e a cadeia de Web Push tratam publicação confirmada. A deduplicação da apresentação deve permanecer separada dessa cadeia.
- ADRs consultadas: 0001, 0002, 0005, 0012, 0026, 0029, 0035; nova decisão proposta na ADR 0036. Referência Web consultada em 05/12/2026: [Modern Web Guidance — Build a Card](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/card) e [Typography](https://developer.chrome.com/docs/modern-web-guidance/guides/visual-design/typography). O HTML básico, links e CSS existentes são a base; o filtro depende de JS apenas como melhoria progressiva.

## Jornadas, solução e rastreabilidade

| ID | História / requisito | Entrega | Aceite verificável |
| --- | --- | --- | --- |
| E1 | Leitor consulta artigos de todas as fontes sem tags. | #296, três rotas localizadas | 30 URLs do catálogo em cada lista; plataforma textual, data, resumo quando houver e link original. |
| E2 | Leitor encontra uma publicação por texto. | #296, filtro local | Título, resumo e plataforma; caixa vazia exibe tudo; acentos e caixa ignorados; mensagem localizada sem resultados. Sem JS, a lista integral continua visível. |
| E3 | Leitor parte da home para o acervo. | #296 | CTA localizado nas três homes; destaques derivados dos mesmos catálogos. |
| E4 | Avaliador lê decisões e evidências de cada caso. | #297 | Cinco slugs em três idiomas preservam conteúdo e âncoras, com índice interno e tempo estimado. |
| E5 | Leitor salva um estudo hospedado aqui. | #297, integração #284 | O botão e estados existentes de `offline-reading.js` continuam; artigos externos não recebem ação de salvamento. |
| E6 | Publicação nova mantém seu significado operacional. | #296/#297 | Workflows chamam renderização antes de SEO, sem mudar eventos, contratos de Push ou lógica de idempotência. |
| E7 | Crawlers encontram rotas corretas. | #296/#297 | Canonical, hreflang, metadados sociais, sitemap e lastmod localizados. |

Fluxo desktop: home → destaque de publicação → fonte original; ou home → acervo → busca opcional → fonte original. Fluxo técnico: projeto → estudo de caso → resumo → índice → decisão e evidência → salvar offline quando elegível. Mobile usa a mesma ordem DOM, com lista de uma coluna e índice em links simples.

```text
Desktop: RO | Início Currículo Serviços | idiomas
         Publicações — introdução — aviso sobre links externos
         [Busca opcional]
         Fonte · data  Título / resumo / link
         Fonte · data  Título / resumo / link ...

Mobile:  RO | menu | idiomas
         Publicações
         [Busca opcional]
         Fonte · data
         Título / resumo / link
```

## Contratos e decisões

- A ordem usa somente `publishedAt`, normalizada a UTC; datas sem fuso são interpretadas como UTC e datas ausentes ficam por último. Em empate, URL exata em ordem lexical. `addedAt` e data de importação não representam publicação. Datas ausentes recebem texto explícito; resumos ausentes são omitidos. Título ou URL inválida excluem a entrada da apresentação.
- URLs são validadas por HTTPS e host/caminho esperado de cada fonte. A URL de destino não tem query removida nem é alterada. Apenas repetição da mesma URL validada é deduplicada. Títulos parecidos e republicações em plataformas distintas continuam entradas separadas. Os identificadores e mecanismos de Push não consultam essa lista.
- Cada uma das três rotas mostra os metadados no idioma original do catálogo, com `lang` no artigo. A interface, datas, rótulos e estados são localizados. As variantes traduzem a interface, sem fingir que artigos externos foram traduzidos.
- A busca textual local se justifica por 30 itens e três fontes; é progressiva, sem backend, indexador ou telemetria. A consulta não altera URL nem produz página indexável.
- A biblioteca editorial é página institucional no shell PWA. Artigos externos exigem conexão. Estudos de caso permanecem fora do shell e usam o salvamento explícito da #284, com seus orçamentos, falhas e políticas de atualização intactos.
- Cinco estudos existentes já têm narrativa de problema, escolhas, trade-offs, resultados limitados e evidências. O padrão acrescenta navegação no corpo reaproveitando âncoras existentes e tempo de leitura por idioma; não força seções sem evidência. O script conta palavras visíveis em `main`, incluindo títulos, tabelas e legendas; ignora `nav`, blocos de código e código inline. Divide por 200 palavras/min, arredonda para cima e usa mínimo de um minuto. É estimativa, sem telemetria.
- Alternativas: runtime fetch dos catálogos (custo de rede e ausência de HTML sem JS), CMS externo (complexidade e dependência), deduplicação por título (risco de ocultar publicações), cache externo (direitos e disponibilidade). A geração estática e links originais atendem às jornadas com menor mudança de arquitetura.

## Padrão reutilizável para a #171

Publicar estudo autoral somente após revisão própria da #171 e verificação do estado implantado da #202. Usar título factual, resumo executivo no hero, problema e contexto, restrições, decisões e alternativas documentadas, implementação, evidências com links verificáveis, limitações e referências. Omitir tópicos sem sustentação. IDs de seção em inglês minúsculo e hífens permanecem estáveis entre traduções; links profundos são preservados. Inserir o índice com links convencionais após o hero quando houver ao menos duas seções ancoradas. O tempo estimado deve ser calculado em cada idioma pelo gerador. Diagramas devem ter fonte versionada, texto alternativo e nenhuma informação interna. Canonical, hreflang, Open Graph e JSON-LD seguem o sincronizador existente. `offline-reading.js` reconhece automaticamente o slug publicado da mesma origem; não conectar artigo externo a essa ação. Revisar fatos, classificação da informação, tradução, âncoras, links, teste offline e sitemap antes de publicar. A #171 continua independente e não há rascunho nem rota dela nesta feature.

## Testes, rollback e limites

- Suítes: normalização e escape editorial; SEO/sitemap; i18n; serviços; WebMCP; PWA e artefato; testes de publicação editorial e Web Push; visualização em Chromium, Firefox e WebKit quando disponíveis. Conferir teclado, 320–1920 px, sem JS e estados de busca. Capturas antes/depois devem usar mesmo viewport e tema.
- A publicação real do PR depende de release separado. A produção consultada ainda não expõe a biblioteca offline da `main`; isso impede homologar offline em produção agora. Testes físicos iOS/Android/Windows e standalone são pendências explícitas até execução pelo mantenedor.
- Rollback: reverter os commits da feature, executar `sync-seo.py` e `pwa_revision.py --write` com arquivos alterados detectáveis, validar gates e publicar por release manual. Os catálogos e contratos Web Push continuam como eram.

## Evidência da implementação local

- O gerador produziu 30 URLs editoriais distintas (12 LinkedIn, 12 DEV Community, 6 Hashnode) em cada rota. As três homepages mostram quatro entradas da fonte do idioma e o link para o acervo completo. As 15 páginas de estudo preservam a ação da biblioteca offline; nenhuma URL da #171 foi criada.
- O sitemap passou de 26 para 29 URLs, exclusivamente pelas três novas rotas. Os `<lastmod>` das novas páginas são `2026-12-05`; as URLs existentes já tinham essa data na baseline e foram mantidas. As variantes têm canonical e hreflang recíproco.
- Shell PWA da `main` inicial: 55 caminhos, 801.817 bytes. Shell da branch final: 60 caminhos, 896.924 bytes. A diferença de 95.107 bytes permanece abaixo do orçamento de 5 MiB. As três homepages passaram de 105.294 para 110.339 bytes somados; a biblioteca acrescenta 89.786 bytes em três arquivos. São bytes de arquivo local, não transferência comprimida nem métricas de usuário.
- A montagem real do artefato Pages passou na branch: três rotas editoriais e estudo estão presentes, enquanto `docs/specs` e `docs/evidence` não são publicados. Comparação equivalente sem PDFs gerados localmente: 8.172.051 bytes na baseline e 8.282.232 bytes na branch final, aumento de 110.181 bytes. O diretório local da branch continha três PDFs de currículo ignorados pelo Git; eles foram excluídos desta comparação e não entram no PR como fonte.
- Chromium, Firefox e WebKit: 84 cenários de rota da biblioteca em 320, 360, 375, 390, 393, 768, 1024, 1440 e 1920 px, com busca, vazio, acesso da home, links, sem overflow e listagem sem JS. O fixture HTTP de WebKit remove apenas `upgrade-insecure-requests` para evitar upgrade indevido a HTTPS local; a política de produção não foi alterada. O erro de registro de SW no fixture foi isolado dos erros da interface.
- Capturas de `main` e branch sob Chromium, tema escuro, movimento reduzido e viewports iguais: `docs/evidence/feature-285/before/` e `after/`. A biblioteca não tem tela anterior comparável. Há capturas de busca, índice e ação offline no estudo. A pasta `docs/evidence` não integra o Pages artifact.
- `test-pwa-experience.cjs` falhou no fixture local aguardando ativação do service worker. A execução repetida no worktree limpo da `main` falhou no mesmo passo e tempo; é limitação preexistente do ambiente local, não comprovação de falha da feature. Os testes de unidade de PWA e Web Push passaram; o gate remoto e a homologação física permanecem necessários.
- Passaram localmente: `test_editorial_library.py`, `test_editorial_html.py`, `test-editorial-search.cjs` (24/24 linhas cobertas no LCOV do módulo), `test_case_study_reading.py`, `test_sync_seo.py`, `test_site_domain.py`, `test_editorial_publication.py`, `test_sync_*articles.py`, `test_import_newsletter.py`, `test_pwa_revision.py`, `test_assemble_site.py`, `test_site_release.py`, `test_site_only_smoke.py`, `test_zap_dast.py`, `test-site-i18n.cjs`, `test-services.cjs`, `test-webmcp.mjs`, `test-pwa.cjs`, `test-pwa-web-push.mjs`, `test-security-edge-policy.cjs` e `test-select-lighthouse-pages.mjs`. O ambiente Windows usa `python` onde o workflow Linux usa `python3`. `git diff --check` passou.
- CodeRabbitAI revisou o PR draft: quatro apontamentos procedentes foram corrigidos e respondidos; os threads foram resolvidos. Os jobs remotos de produto, SEO, SonarQube, ADR Guard, Web Push backend, montagem Pages, segurança de Actions e PWA cross-browser passaram na revisão `6870472`; acessibilidade e Lighthouse ainda estavam em execução no fechamento desta evidência.
- Lighthouse, LCP, CLS e TBT não foram medidos neste ambiente porque o executável Lighthouse não está disponível localmente. O workflow `Lighthouse CI` no PR deve fornecer a comparação sintética com thresholds do projeto. Nenhuma métrica de experiência real foi inferida.
