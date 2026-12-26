---
name: portfolio-seo-audit
description: >-
  Auditar SEO técnico e regressões do portfólio, distinguindo código, build
  local e produção, incluindo indexabilidade, redirecionamentos, links
  internos, metadados, hreflang, dados estruturados, Core Web Vitals e dados
  autorizados do Search Console. Usar para revisão global, por página ou
  após release, diagnóstico e backlog de correções verificáveis.
---

# Auditoria de SEO do portfólio

## Contratos e escopo

- Ler `AGENTS.md`, `docs/information-classification.md`, `.github/AUTOMATION.md`, `portfolio-seo-sitemap` e a issue/SDD ativa.
- Usar `.github/scripts/sync-seo.py`, `test_sync_seo.py` e os workflows existentes como contratos de geração e validação; não criar um segundo gerador, gate ou score obrigatório.
- Definir revisão Git, data UTC, idiomas, URLs e camada analisada: repositório, build local ou produção. Usar leitura estática e testes locais primeiro. Inspecionar apenas recursos públicos de produção necessários e autorizados, com solicitações pontuais e limitadas; não executar crawlers ativos, varreduras ou testes destrutivos.
- Em auditoria somente leitura, não executar sincronizadores que escrevam no checkout original: usar cópia descartável quando necessário. Não alterar HTML, sitemap, infraestrutura, consentimento, workflows ou indexação sem escopo autorizado.

## Checklist

1. Inventário: comparar sitemap, rotas indexáveis do conteúdo versionado, páginas localizadas, links internos e rotas de descoberta. Identificar ausências, duplicatas, referências quebradas e possíveis páginas órfãs; excluir assets, páginas não indexáveis e aliases legítimos de diagnósticos indevidos.
2. Rastreabilidade: conferir robots.txt, diretivas meta robots e cabeçalhos aplicáveis, status, destinos de redirecionamento e canonical. Separar elegibilidade técnica de indexação confirmada; não inferir estado do índice só pelo HTML. Distinguir redirecionamento intencional, erro de navegação e soft 404.
3. Metadados: revisar title, description, idioma, títulos da página, identidade canônica, alternates recíprocos e `x-default`; manter o contrato `lang=es-419` e `hreflang=es`. Verificar Open Graph, JSON-LD e coerência com texto visível; distinguir validade sintática, elegibilidade para resultados enriquecidos e exibição efetiva.
4. Conteúdo renderizado: verificar hierarquia e links sem depender desnecessariamente de JavaScript, compatibilidade mobile e experiência de navegação no navegador. Distinguir a versão instalada/offline do PWA da página indexável online; não presumir que o cache do PWA represente o rastreador.
5. Desempenho: consultar o Lighthouse CI existente e dados de campo autorizados, se disponíveis. Distinguir laboratório de campo e reportar origem, janela, dispositivo, URL/origem agregada e cobertura das métricas LCP, INP e CLS. Consultar documentação oficial atual para limiares e interpretação; marcar ausência de dados como não avaliada, não como aprovação.
6. Indexação e tráfego: usar Search Console somente mediante acesso autorizado ou exportação aprovada. Separar inspeção de URL, cobertura, métricas de pesquisa e períodos comparáveis. Não solicitar indexação, enviar sitemap, mudar configurações ou obter dados autenticados por meios não autorizados. A ausência de impressões não prova desindexação.
7. Comparar com baseline quando houver, mantendo unidade, amostra, revisão e método comparáveis. Separar achados novos, resolvidos, persistentes e não comparáveis. Consolidar problemas editoriais com `portfolio-seo-content-strategy` e de descoberta por IA com `portfolio-geo-visibility`.

## Priorização e evidência

- Crítica: bloqueio confirmado de indexação ou acesso em rotas essenciais; alta: falha comprovada de integridade/descoberta que afeta páginas relevantes; média: melhoria mensurável ou problema limitado; baixa: aperfeiçoamento sem impacto comprovado.
- Para cada achado registrar identificador, gravidade, URL e idioma, fonte, revisão/data, comportamento esperado e observado, cobertura, impacto, confiança, sugestão e critério reproduzível de aceite.
- Usar estados confirmado, hipótese, não avaliado e conforme. Classificar e sanitizar os dados antes de compartilhar; nunca versionar exportações brutas de Analytics, GSC, logs ou credenciais.
- Entregar resumo executivo, inventário/cobertura, tabela de achados priorizados e plano de verificação. Sem evidência suficiente, declarar a limitação; não fabricar pontuações, tráfego ou resultados de testes.
- Quando a correção for autorizada, seguir `portfolio-seo-sitemap`, testes e gates relevantes, revisar idiomas e revisão do cache PWA se aplicável. Em mudanças internas sem impacto no site, preservar o sitemap.

Exemplos de uso: auditar SEO da main sem modificar arquivos; comparar regressões antes/depois de uma release; revisar links, hreflang e indexabilidade de um conjunto de artigos.

Usar a referência externa em `docs/agent-skills.md` apenas como orientação. Não instalar o pacote, acionar rotinas de monitoramento nem adicionar um gate externo automaticamente.
