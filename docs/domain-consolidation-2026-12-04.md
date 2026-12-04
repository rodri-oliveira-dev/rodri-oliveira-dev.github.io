# Consolidação operacional do domínio — issue #202

Estado em 04/12/2026: `https://rodrioliveira.com` responde por HTTPS no GitHub Pages; o domínio GitHub Pages redireciona para ele. O código desta revisão prepara a origem principal do backend, mas o Environment, o backend implantado e o artifact Pages publicado ainda exigem release protegida. O PR #309 e as ADRs 0024, 0031 e 0032 permanecem sujeitos a revisão humana.

## Contrato e configuração

| Componente | Estado efetivo conhecido | Alvo preparado |
| --- | --- | --- |
| Identidade pública | Pages responde no domínio novo; artifact preparatório ainda depende de release | `.github/site-domain.json` emite canonical, hreflang, feeds, vCards, WebMCP, Agent Readiness e sitemap no domínio novo |
| CORS nativo e runtime | Environment mantém origem principal legada e adicional nova | `SITE_PUBLIC_ORIGIN=https://rodrioliveira.com`; `SITE_ADDITIONAL_ORIGINS=[]` após homologação e aprovação |
| Campanhas | Destino de novas campanhas segue a origem primária efetiva do backend | Destino canônico após a inversão aprovada; IDs, deduplicação e documentos persistidos intactos |
| VAPID Subject | App setting efetivo segue o Plan anterior | `${lower(var.site_public_origin)}/`; default local canônico, sem troca de chaves |
| PWA e Web Push | Instalações e inscrições são vinculadas à origem em que foram criadas | Nova instalação e novo consentimento no domínio novo; worker e allowlist conservam compatibilidade de clique para instalações antigas |
| IndexNow | Checkpoint preparatório legado não é mais útil | Somente `submit`, após publicação e autorização específica |

## Auditoria residual

A busca integral deve examinar tanto URL completa quanto hostname sem protocolo nos arquivos rastreados, além do artifact Pages. As ocorrências permitidas são:

| Classe | Locais e motivo | Critério de retirada |
| --- | --- | --- |
| Permanente | Identidade do repositório GitHub, hospedagem Pages, destino DNS CNAME, subjects OIDC e chave SonarCloud | Nenhum enquanto esses identificadores externos permanecerem |
| Histórica | ADRs, relatórios e documentação de baseline anterior | Preservar com contexto temporal; corrigir apenas afirmações de estado corrente |
| Teste deliberado | Redirect do legado, CORS positivo/negativo, worker antigo, campanhas persistidas e rollback | Remover apenas junto com o respectivo contrato de compatibilidade aprovado |
| Transitória | Allowlist exata no backend/Terraform, CORS dual ainda efetivo, destino manual legado opcional, worker e módulo de privacidade | Responsável: proprietário. Risco: perder gestão de inscrições e cliques de instalações antigas. Encerrar após homologação da origem nova, revisão privada de inscritos/filas, Plan sem replace/delete e aprovação da release; se não for possível afastar terceiros, manter a janela conservadora do runbook PWA |
| Indevida | Nenhuma identificada na revisão local após as alterações | Bloquear merge se uma nova ocorrência for detectada |

No artifact Pages montado localmente, as referências textuais legadas restantes estão apenas no worker, no módulo de Web Push e em um registro histórico de acessibilidade. Os três PDFs e quatro vCards usam a identidade canônica. `security.txt` anuncia apenas o `Canonical` novo e mantém `Contact` e `Policy` no repositório GitHub. A URL legada do arquivo redireciona ao canônico. A [RFC 9116](https://www.rfc-editor.org/rfc/rfc9116.html) define o campo Canonical e o tratamento de redirects; a [RFC 8292](https://www.rfc-editor.org/rfc/rfc8292.html) admite URI HTTPS como contato VAPID. A orientação oficial de [Modern Web Guidance — HTML](https://developer.chrome.com/docs/modern-web-guidance/guides/html/html), consultada em 04/12/2026, foi revisada para os contratos HTML existentes; esta revisão não acrescenta API Web experimental.

## Release e rollback

O fluxo completo exige checks do SHA na `main`, pacote anterior de rollback, Plan binário e digest, revisão humana do Plan, zero delete/replacement, revalidação de configuração e State e aprovação separada de Apply. Inverter as variables do Environment somente na janela autorizada. Depois do Apply, verificar `config/web`, CORS positivo canônico e negativo adversário, publicar pacote/backend e artifact Pages, validar TLS, `security.txt`, SEO, PDFs, PWA, inscrição/recuperação/cancelamento em dispositivo próprio e Web Push em `dry-run`. IndexNow só após publicação confirmada e autorização específica. Não usar Site Only para contornar mudanças protegidas.

Se o Plan mostrar destruição ou recriação, interromper antes do Apply. Se CORS ou backend falhar depois do Apply, restaurar a allowlist anterior por novo Plan/Apply aprovado; rollback do pacote não desfaz Terraform. Se Pages/PWA falhar, republicar o artifact anterior pelo fluxo protegido. Não excluir inscrições nem limpar armazenamento de visitantes; Service Workers podem permanecer em versões antigas após rollback.
