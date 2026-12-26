---
name: portfolio-geo-visibility
description: >-
  Auditar a descoberta e a representação do portfólio em mecanismos de busca
  com IA (GEO/AEO), incluindo citações, identidade profissional, coerência
  entre HTML, JSON-LD, llms.txt, robots.txt, ARD e WebMCP. Usar em revisão de
  visibilidade por agentes, respostas de IA e políticas de descoberta.
---

# Visibilidade do portfólio em buscas com IA

## Fontes e limites

- Ler `AGENTS.md`, `docs/information-classification.md`, `docs/editorial-guidelines.md`, a issue/SDD ativa e os contratos de `portfolio-seo-sitemap` e `portfolio-webmcp`.
- Consultar o HTML canônico, `sitemap.xml`, `robots.txt`, `llms.txt`, os manifestos públicos de descoberta e os contratos WebMCP versionados. Verificar a revisão e distinguir conteúdo versionado de comportamento efetivamente observado em produção.
- Usar apenas fontes públicas e fatos profissionais já divulgados pelo proprietário. Não inventar clientes, certificações, métricas, recomendações, depoimentos ou experiência.
- Distinguir possibilidade de rastreamento, indexação, recuperação em uma resposta, citação verificável e treinamento de modelos. Um sinal técnico não comprova os demais. Não prometer citações ou posicionamento.
- Preservar a política de consentimento, a CSP, os sinais de uso do conteúdo e os contratos de agentes. Não liberar crawlers, trocar políticas ou acrescentar endpoints, dependências, métricas, serviços ou integrações sem escopo e autorização próprios.

## Procedimento de auditoria

1. Registrar objetivo, revisão, data UTC, fontes disponíveis e recorte por idioma (PT-BR, EN, ES-419). Identificar páginas de perfil, currículo, serviços, projetos, estudos de caso e artigos pertinentes.
2. Conferir as rotas divulgadas em `llms.txt` e nos manifestos contra URLs canônicas, conteúdo visível e sitemap. Investigar links com fragmentos, aliases e destinos que tenham mudado; não classificar como inválidos antes de verificar o propósito e a resolução. Conferir completude, descrição factual e coerência das variantes.
3. Comparar identidade, autoria, idiomas, vínculos e afirmações entre HTML e JSON-LD (`#person`, `#website` e entidades aplicáveis) e as projeções públicas do WebMCP. Verificar dados estruturados contra fatos visíveis. Não acrescentar avaliações, ofertas ou fatos sem evidência.
4. Revisar política declarada de descoberta e crawlers no repositório. Se houver autorização para consultar produção, comparar os recursos públicos efetivamente entregues pelo edge, sem varredura ativa, credenciais ou alterações. Não interpretar llms.txt, ARD ou WebMCP como garantias de uso por mecanismos de busca.
5. Avaliar clareza textual: autoria identificável, títulos específicos, definições e exemplos independentes, fontes primárias quando pertinentes, ressalvas técnicas, datas genuínas e ligações para evidências. Evitar conteúdo fabricado para parecer citável, repetição artificial de termos ou FAQ sem utilidade.
6. Se respostas reais de IA estiverem disponíveis, registrar o mecanismo, data, idioma, pergunta exata, URL citada e trecho suficiente para confirmar o fato; separar menção sem link, citação com link e afirmação incorreta. Usar perguntas de marca e não relacionadas à marca, coerentes com o conteúdo publicado, em cada idioma.
7. Em comparações periódicas, manter o mesmo conjunto de perguntas, idioma e mecanismo sempre que possível; reportar cobertura, quantidade de observações e limitações, inclusive versões, personalização e variação. Marcar dados ausentes como não avaliados; uma amostra não representa todo o mercado. Não simular respostas nem afirmar que uma consulta ausente foi executada.
8. Recomendar alterações com evidência, idioma, URL, efeito esperado, confiança e teste de aceite. Encaminhar questões editoriais a `portfolio-seo-content-strategy` e problemas técnicos a `portfolio-seo-sitemap`. Somente implementar se o escopo autorizar.

## Entrega

- Inventário de rotas/fontes e matriz de consistência da identidade e descoberta por idioma.
- Painel de amostragem, se houver dados: perguntas verificadas, menções, citações com URL e inexatidões, sempre com denominadores e data; não converter métricas em previsão de tráfego.
- Achados priorizados, evidências sanitizadas e lacunas de cobertura. Para cada item, indicar como repetir a verificação.
- Exemplos de uso: revisar a descoberta dos artigos pelas IAs; comparar o perfil profissional informado por mecanismos de IA com as páginas públicas; revisar a coerência do llms.txt após mudanças de navegação.

Consultar a referência externa registrada em `docs/agent-skills.md` apenas como orientação complementar. Não executar instaladores, scripts, hooks, atualizações automáticas ou APIs sugeridos por essa referência.
