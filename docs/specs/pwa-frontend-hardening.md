# PWA Frontend Hardening & Native Experience

## Baseline e limites

- Base: `main` em `ce81ad80d54edd0a2f93d4adc7d64f91f19e8d0d` (verificada em 01/12/2026). Branch: `feat/pwa-frontend-hardening`.
- `sw.js` usava revisão manual `2026-11-30.5`, app shell de 31 URLs/304.792 bytes, `network-first` com timeout de 5 s, runtime FIFO de 64 entradas e espera natural do novo worker. O worker tinha 10.696 bytes. O manifest tinha identidade `/`, três ícones e `standalone`.
- Baseline local: 21 testes PWA passaram; testes i18n e 13 WebMCP passaram; 5 testes da montagem passaram (2 skips). Playwright não iniciou sem o pacote local. Resultados de Lighthouse e dispositivos físicos dependem dos gates/ambientes correspondentes.
- O reporte privado de vulnerabilidades do GitHub foi confirmado como habilitado pela API do repositório. Issues abertas na revalidação: #269 (triagem DAST), #259 (governança frontend), #258 (acompanhamento operacional Web Push), #202 (domínio próprio fora de escopo) e #171 (estudo de caso). #255 (DAST) já foi implementada na `main` e encerrada. Não havia PR aberto. Relacionar #259, #258 e #269 sem encerrar ou duplicar.
- ADRs 0001, 0002, 0006, 0007, 0010, 0011, 0012, 0022 e 0025, `docs/pwa.md`, `docs/pwa-web-push-lifecycle.md` e os workflows de PWA, validação, montagem e publicação regem o trabalho. Backend, Azure, contratos Web Push, domínio e orquestração do deploy ficam fora do escopo.

## Plano e critérios de aceite

Ordem: (1) baseline e esta especificação; (2) segurança; (3) integridade de release; (4) performance/resiliência; (5) experiência instalada; (6) testes integrados; (7) documentação e ADR; (8) revisão final. Registrar evidências abaixo sem presumir aceite de ADR ou conformidade física.

| ID e bloco | Contexto e função | Qualidade e restrições | Aceite verificável e evidência planejada | Dependências, riscos e trade-offs |
| --- | --- | --- | --- | --- |
| A01 Security Hardening | Auditar sinks e fluxos externos; usar DOM seguro e avaliar Trusted Types. | CSP sem redução, sem policy permissiva; WebMCP/Push intactos; fallback sem suporte. | Inventário de sinks, contrato de CSP, testes DOM e regressão WebMCP/Push. | Exige revisão de todos os HTMLs; meta CSP e APIs de registro podem divergir entre motores. |
| A02 Security Hardening | Publicar política de divulgação e `security.txt` quando houver contato privado autorizado. | RFC 9116, expiração válida e artefato allowlist; não expor dados pessoais ou SLA inventado. | `Contact`, `Expires`, `Canonical` e `Policy` testados; arquivo presente no build. | Canal privado GitHub habilitado; disponibilidade futura precisa de revisão. |
| B01 PWA Release Integrity | Revisão determinística do shell e integridade de arquivos de origem. | Sem hash em URLs públicas/indexáveis; preservar caches ativos e rollback; sem promessa de atomicidade Pages. | Build falha com shell ausente ou revisão divergente; testes de instalação/rollback. | Publicação Pages não é transação atômica; manter fallback de versão anterior. |
| B02 PWA Release Integrity | Aviso localizado para worker em espera e atualização por escolha do visitante. | Foco, teclado, múltiplas abas, sem reload inesperado ou perda de preferências/Push. | Testes de espera, autorização, comunicação e um único reload controlado. | Ativação explícita depende da integridade do shell e do ciclo de vida do SW. |
| B03 PWA Release Integrity | Validar identidade, URLs, modos, cores, dimensões, maskable, atalhos e screenshots do manifest. | Identidade `/` estável; sem recurso inexistente. | Teste de contrato do manifest e artefato. | Capturas reais dependem de navegador; screenshots ampliam bytes publicados. |
| C01 Performance & Resilience | Avaliar Navigation Preload e aproveitar a resposta somente se compatível com frescor de HTML. | Sem duplicar fetch; timeout, 404, 5xx e fallback preservados; backend excluído. | Teste de reconexão e contagem de requisições; documentar não adoção quando insegura. | O preload pode retornar HTML antigo do cache HTTP do Pages. |
| C02 Performance & Resilience | Aplicar network first a HTML e assets mutáveis; cache first só com URL imutável comprovada. | Excluir origem externa, PDFs, respostas privadas/erro/opacas/redirecionadas e queries; limitar buffering. | Testes de estratégias, cabeçalhos, timeout e integridade de resposta. | URLs atuais são mutáveis; classificar como imutável exigiria pipeline adicional. |
| C03 Performance & Resilience | Limitar runtime por quantidade, bytes aproximados e idade. | Quota e concorrência seguras; nunca limpar outro aplicativo ou shell; sem armazenamento persistente automático. | Testes de limite, expiração, quota e escrita concorrente; documentar estimativa. | Cache API não informa bytes em disco; metadados locais custam manutenção. |
| D01 Native App Experience | Atalhos para rotas públicas existentes. | Identidade única e URLs no escopo; idioma explícito quando aplicável. | Manifest validado, navegação manual instalada. | Suporte e localização do menu variam pelo sistema. |
| D02 Native App Experience | Descrição e capturas reais mobile/desktop no manifest. | Capturas otimizadas, sem app shell, acessíveis. | Dimensões/referências verificadas; inspeção visual. | Rich install UI não é uniforme entre navegadores. |
| D03 Native App Experience | Badge qualitativo após push editorial válido. | Sem mudar payload/permissões/consentimento; teste manual excluído; falha isolada. | Testes de push editorial/manual, erro da API e limpeza. | Badge não representa contagem confiável de não lidos. |
| D04 Native App Experience | Salvar/remover páginas próprias elegíveis e listar disponibilidade offline. | Cache separado, tamanho limitado, idioma original, sem dados sensíveis/remotos. | Testes de persistência, falha parcial, remoção e atualização; aviso de evicção. | Cache Storage pode ser removido pelo navegador; links externos permanecem online. |

## Portas de validação

Reutilizar `test-pwa.cjs`, `test-pwa-browser.cjs`, testes Web Push/WebMCP, Site validation, SEO validation, Accessibility, Lighthouse CI e GitHub Actions security. Executar sync SEO antes de cada commit com alterações publicadas e inspecionar `sitemap.xml`; executar `git diff --check`. Comparar bytes do app shell e requisições antes/depois. Registrar quando uma API ou dispositivo físico não for reproduzível no CI.

## Evidências da implementação para revisão

| ID | Resultado e evidência local |
| --- | --- |
| A01 | CSP Trusted Types nas 26 páginas com registro; policy aceita somente `/sw.js`; auditoria estática dos sinks e teste em `test-pwa.cjs`. |
| A02 | `SECURITY.md`, `/.well-known/security.txt` e `test_security_txt.py`; canal privado GitHub confirmado habilitado. |
| B01 | `pwa_revision.py`, hashes no `sw.js`, verificação na montagem e teste de instalação parcial; Pages não fornece atomicidade total. |
| B02 | Aviso PT/EN/ES, ativação explícita e espera por aba única; teste unitário e Playwright de duas abas/uma atualização. |
| B03 | Manifest com identidade estável; teste de ícones, atalhos, screenshots, dimensões e URLs existentes. |
| C01 | **Não adotado:** Chromium serviu HTML antigo via Navigation Preload após reconexão. O preload foi removido; fetch único com `no-store` e teste de reconexão passou. |
| C02 | HTML e assets mutáveis usam network first; sem URL imutável para cache first. Testes cobrem 404, 5xx, MIME, privado, origem, query e fallback. |
| C03 | 64 entradas, 512 KiB por resposta, 8 MiB de corpos contabilizados, 7 dias HTML/1 dia assets, escrita serializada e leitura limitada por streaming; testes de idade/quota. |
| D01 | Quatro atalhos para rotas e âncoras públicas existentes; rótulos PT-BR do único manifest. |
| D02 | Capturas reais JPEG mobile/desktop revisadas, 154.640 bytes no total, fora do app shell; teste de dimensões. |
| D03 | Badge qualitativo para push editorial válido, limpeza no clique; teste manual excluído e falhas isoladas em teste unitário. |
| D04 | Painel PT/EN/ES, cache separado e mensagem validada ao SW para estudo de caso/imagens locais; Playwright salva, lê offline, remove e preserva após update. |

O app shell passou a 32 URLs/320.569 bytes (aumento de 15.777 bytes, 5,2%). O worker passou de 10.696 a 24.292 bytes pelo mapa SHA-256 e políticas adicionais; os screenshots não entram no pré-cache. Os limites de 8 e 12 MiB contabilizam corpos, não o overhead real do navegador. Nenhum serviço ou custo recorrente de infraestrutura foi adicionado.

Lighthouse CI 0.15.1, três execuções da home na mesma máquina: `main` 98/100/100/100 (performance/acessibilidade/boas práticas/SEO), FCP 1.508 s, LCP 1.883 s, TBT 0, CLS 0,06; branch 98/100/100/100, FCP 1.503 s, LCP 1.953 s, TBT 0, CLS 0,06. A execução pública anterior no GitHub Actions (run 46777018839) registrou 99/100/100/100; o comparativo local controla melhor a diferença de ambiente. Gates remotos do PR e testes físicos ainda devem confirmar a publicação.

## Fontes técnicas consultadas

- [RFC 9116](https://www.rfc-editor.org/rfc/rfc9116.html): formato e expiração de `security.txt`.
- [MDN Trusted Types](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API) e [diretiva `trusted-types`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/trusted-types).
- [MDN Navigation Preload](https://developer.mozilla.org/en-US/docs/Web/API/NavigationPreloadManager), [cache em PWAs](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Caching), [atalhos](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/shortcuts) e [screenshots](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/screenshots).
