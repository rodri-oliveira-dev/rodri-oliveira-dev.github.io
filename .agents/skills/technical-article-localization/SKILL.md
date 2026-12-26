---
name: technical-article-localization
description: >-
  Adaptar ou revisar artigos técnicos autorais escritos em português brasileiro para inglês técnico de alcance internacional e espanhol latino-americano neutro. Use para localizar texto, exemplos, diagramas e metadados de artigos de engenharia e arquitetura de software preservando a voz do autor e a equivalência técnica.
license: Proprietary
---

# Localização de artigos técnicos autorais

Use a edição aprovada em PT-BR como fonte autoral, salvo indicação explícita em contrário. Carregue o [AGENTS.md](../../../AGENTS.md), as [diretrizes editoriais](../../../docs/editorial-guidelines.md) e o [contrato de conteúdo autoral](../../../docs/specs/editorial-content-contract.md). Quando a tarefa incluir geração ou publicação, siga o [guia de publicação](../../../docs/authorial-publishing.md), incluindo seus critérios de geração, validação e revisão editorial. Consulte [portfolio-localization](../portfolio-localization/SKILL.md) para convenções gerais do site e [portfolio-seo-sitemap](../portfolio-seo-sitemap/SKILL.md) quando a mudança afetar páginas publicadas. Siga as regras vigentes em caso de divergência e registre seu efeito na entrega.

Além das regras de localização, aplicar o [AGENTS.md](../../../AGENTS.md) para artigos novos, traduções e revisões materiais: consultar [portfolio-seo-content-strategy](../portfolio-seo-content-strategy/SKILL.md) e [portfolio-geo-visibility](../portfolio-geo-visibility/SKILL.md) na preparação; usar [portfolio-seo-audit](../portfolio-seo-audit/SKILL.md) na validação final do escopo publicado. Revisar intenção de busca, títulos e descrições naturais, autoria verificável e links contextuais equivalentes quando pertinentes, sem modificar a tese ou inserir termos artificiais. Registrar as verificações e lacunas de dados no PR.

## Processo

1. Leia o artigo inteiro, incluindo títulos, exemplos, código e figuras. Identifique a versão aprovada e quais idiomas e entregáveis foram pedidos.
2. Mapeie a tese, o propósito, a pessoa narrativa, o registro e o grau de certeza das afirmações. Preserve experiências, opiniões e escolhas do autor, inclusive quando ele apresenta uma ressalva ou deixa uma questão aberta.
3. Identifique termos de domínio, nomes oficiais e conceitos com consequências técnicas. Mantenha um termo por conceito e por idioma, inclusive nos diagramas. Diferencie fatos de exemplos, hipóteses e recomendações.
4. Adapte cada versão à sintaxe e ao ritmo do idioma. Preserve a progressão do argumento, a hierarquia semântica e o papel dos exemplos. Ajuste a redação de cada parágrafo conforme a ideia que ele precisa transmitir.
5. Leia a versão localizada como texto independente. Troque calques e expressões idiomáticas literais por construções naturais. Elimine clichês, formalidade gratuita, repetições, adjetivos e conectivos dispensáveis, travessões em excesso e conclusões que só repetem o argumento. Varie o ritmo onde a leitura pedir. Preserve o registro de um ensaio, relato ou artigo de opinião. Avalie a qualidade pela leitura editorial e pela fidelidade à fonte.
6. Compare a localização com a fonte por seção. Confirme equivalência de fatos, condições, exceções, causalidade, exemplos, argumentos e conclusões. Leve ambiguidades factuais ou escolhas que mudem o sentido à revisão do autor.
7. Valide a escrita, a precisão técnica e a estrutura. Confira referências cruzadas, identificadores, blocos de código, links e figuras, incluindo o texto alternativo.
8. Confira os contratos editoriais do repositório. Quando houver arquivos do site para gerar, siga as verificações aplicáveis do guia de publicação e revise os metadados renderizados no idioma de destino.

A experiência de mais de 20 anos orienta a voz e o julgamento técnico. Preserve a forma como o autor pondera evidências, custos, limites e trade-offs. Siga as diretrizes do repositório para fatos pessoais e use apenas experiências, opiniões e conclusões sustentadas pelo original. Reserve linguagem comercial aos trechos em que ela faça parte da voz original.

## Idiomas de destino

- **Inglês, `en`.** Escreva para uma audiência internacional de engenharia de software. Use as convenções de inglês americano exigidas pelo portfólio, com vocabulário técnico amplamente entendido. Prefira o termo usado pela comunidade ao cognato mais próximo do português.
- **Espanhol latino-americano, `es-419`.** Use vocabulário neutro e familiar a leitores da América Latina. Evite regionalismos fortes e construções típicas da Espanha. Mantenha termos ingleses consolidados na comunidade quando isso facilitar o reconhecimento do conceito. Em `hreflang`, use `es` conforme o contrato.

## Integridade editorial e critérios de validação

- **Sentido e voz.** Preserve quem age, o que cada componente garante, em que condições e com quais limites. Mantenha distinções como possibilidade, obrigação, intenção e garantia. Confirme que a versão pode ser lida sozinha e conserva o tom e as afirmações da fonte.
- **Estrutura e exemplos.** Preserve a hierarquia de Markdown e HTML, a sequência dos exemplos, a posição das figuras, as atribuições e as citações. Mantenha código, comandos, nomes de APIs, chaves, eventos, valores e identificadores executáveis. Localize a explicação ao redor deles.
- **Figuras e links.** Localize legendas e textos alternativos de forma que transmitam o fluxo essencial. Preserve a topologia dos diagramas. Altere rótulos incorporados em imagens ou diagramas somente quando necessário e dentro da autorização da tarefa. Confira destinos de links e fragmentos após localizar os títulos. Preserve a referência original quando ela fizer parte da atribuição.
- **Identidade e descoberta.** Localize títulos, subtítulos, descrição, texto alternativo e os campos de SEO aplicáveis. Preserve autoria, data editorial original, `id`, `slug` já publicado e `translation_id` conforme o contrato. Ao criar uma edição, use `id` e `slug` próprios e o `translation_id` do conjunto. Preserve `original_url` na fonte PT-BR quando aplicável. Revise canonical, alternates recíprocos e metadados sociais e estruturados nas saídas do gerador.

## Exemplos de uso

- “Use `$technical-article-localization` para preparar as edições EN e ES-419 do Markdown PT-BR aprovado. Preserve os comandos e localize os textos alternativos. Aponte termos que precisem de decisão editorial.”
- “Use `$technical-article-localization` para revisar a edição ES-419 em relação à fonte PT-BR. Entregue os trechos que precisam de ajuste e explique qualquer diferença de sentido.”

Se a fonte diz “O broker pode entregar `LoanApproved` mais de uma vez. O consumidor precisa evitar que a mesma autorização gere dois desembolsos”, preserve a possibilidade de nova entrega e a obrigação do consumidor.

- **EN** “The broker may deliver `LoanApproved` more than once. The consumer must prevent a single authorization from triggering two disbursements.”
- **ES-419** “El broker puede entregar `LoanApproved` más de una vez. El consumidor debe impedir que una misma autorización genere dos desembolsos.”
