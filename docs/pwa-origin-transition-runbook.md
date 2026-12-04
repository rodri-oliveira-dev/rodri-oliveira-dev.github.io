# PWA e Web Push na transição de origem — runbook da issue #202

Estado: domínio novo operacional no Pages; consolidação do código em revisão. Nenhuma mudança de configuração externa, inscrição real ou notificação é autorizada por este documento. As ADRs 0032 e 0024 permanecem Proposed.

## Contratos preservados

- `rodrioliveira.com` é a identidade pública no código. O produtor de campanhas usa a origem primária validada do backend; enquanto o Environment mantiver o legado como principal, envios reais continuariam com destino legado. A inversão exige homologação e aprovação. Campanhas persistidas não são reescritas.
- O worker atualizado valida apenas os dois hosts HTTPS exatos e os caminhos de raiz ou estudo de caso. O clique usa o caminho validado na origem do próprio worker. Um worker antigo pode continuar rejeitando payload com host novo.
- Manifest com id, start_url e scope relativos a / produz instalações separadas por origem. Cache Storage, IndexedDB, Local Storage, permissão e inscrição não atravessam domínios.
- Consentimento 1.2.0, cancelamento, recuperação, kill switches e chaves VAPID continuam regidos pelos contratos existentes. O aviso de privacidade usa a origem aprovada em que a página de gerenciamento está aberta.
- A deduplicação de campanha/entrega é por artigo, inscrição e geração. Duas inscrições voluntárias da mesma pessoa podem receber dois avisos; o backend não identifica pessoas entre origens. Não criar correlação, mesclagem ou exclusão automática.

## Publicação preparatória no legado

Esta sequência requer aprovação operacional específica, separada do merge:

1. Registrar SHA de main, artifact, versão/hash do worker, status dos gates e plano de rollback. Confirmar que o produtor ainda emite URLs legadas e que Web Push público não será ligado pela release.
2. Confirmar que o worker de compatibilidade foi publicado no domínio legado antes da associação já concluída ao Pages; se não houver evidência, classificar instalações legadas como potencialmente desatualizadas. Não usar Site Only para mudança executável do worker.
3. Após publicação, validar GET de /sw.js, MIME, revisão/hash do shell, manifest, páginas offline PT/EN/ES e ausência de regressão na navegação. Verificar uma instalação legada atualizada e outra intencionalmente desatualizada em ambiente controlado; não afirmar que todas as instalações atualizaram.
4. Manter URL de campanha legada e canais de cancelamento/recuperação. Se o worker ou shell falhar, pausar o cutover e executar rollback por release protegida; não apagar caches ou inscrições de terceiros.

## Matriz de homologação real

Os testes unitários e Playwright comprovam apenas comportamento simulado. Cada linha abaixo exige dispositivo próprio, consentimento aplicável e autorização específica para qualquer notificação real. Registrar navegador/versão, origem do worker, versão observada, host do payload, exibição, clique, destino final após redirect, offline, cancelamento/recuperação e evidência sanitizada. Marcar N/A quando a plataforma não oferecer Web Push; não converter N/A em aprovação.

| Plataforma | Worker/instalação | Host do payload | Cenário | Estado |
| --- | --- | --- | --- | --- |
| iOS Safari instalado | legado | legado | exibição, clique, offline e gestão | Pendente |
| iOS Safari instalado | legado | novo | worker atualizado; comparar com instalação antiga | Pendente |
| iOS Safari instalado | novo | legado | nova instalação e novo consentimento | Pendente |
| iOS Safari instalado | novo | novo | exibição, clique e cancelamento | Pendente |
| Android Chrome instalado | legado | legado | exibição, clique, offline e gestão | Pendente |
| Android Chrome instalado | legado | novo | worker atualizado; comparar com instalação antiga | Pendente |
| Android Chrome instalado | novo | legado | nova instalação e novo consentimento | Pendente |
| Android Chrome instalado | novo | novo | exibição, clique e cancelamento | Pendente |
| Desktop compatível (Chrome/Firefox; Safari onde disponível) | legado | legado | exibição, clique e gestão | Pendente |
| Desktop compatível (Chrome/Firefox; Safari onde disponível) | legado | novo | worker atualizado; comparar com instalação antiga | Pendente |
| Desktop compatível (Chrome/Firefox; Safari onde disponível) | novo | legado | nova instalação e novo consentimento | Pendente |
| Desktop compatível (Chrome/Firefox; Safari onde disponível) | novo | novo | exibição, clique e cancelamento | Pendente |

Em cada plataforma, validar também manifest id/start_url/scope, ícone, abertura instalada, atualização do worker com uma e várias abas, cache institucional e leitura salva, fallback PT/EN/ES, perda de rede, reconexão e navegação iniciada no legado que redireciona para o novo host. Uma navegação após redirect deve registrar qual origem controla a página e qual instalação é aberta; não presumir transferência de storage ou permissões.

## Duplicidade e retirada legada

Durante coexistência, a mesma pessoa pode manter inscrições distintas. Uma campanha pode gerar dois avisos sem erro de deduplicação: a identidade de entrega é por inscrição/geração. A comunicação permite cancelar voluntariamente a inscrição antiga depois de confirmar a nova, mas não pede credenciais de recuperação por outro domínio e não elimina registros automaticamente. Qualquer alteração de frequência ou público de campanhas exige decisão editorial e gate próprio.

Não iniciar retirada de inscrições legadas sem todos estes critérios:

Responsável pela decisão e pelas evidências: proprietário do portfólio. O contrato persistido não guarda origem; consultas agregadas de inscrições ativas não distinguem legado e novo. Uma decisão privada do proprietário aceita o risco de perda de compatibilidade para inscrições sob seu controle. O encerramento antecipado da coexistência exige, adicionalmente, revisão privada que exclua inscrições de terceiros e homologação de inscrição, recuperação e cancelamento na origem nova. Nesse caso, a aprovação da release pode autorizar `SITE_PUBLIC_ORIGIN=https://rodrioliveira.com` e `SITE_ADDITIONAL_ORIGINS=[]` sem aguardar 365 dias; a retenção normal continua e nada é excluído automaticamente. Se a ausência de terceiros não for demonstrável, manter o legado como exceção transitória até o critério conservador abaixo. Risco de retirada antecipada: perder gestão/cancelamento e rejeitar inscrições ainda válidas. Não usar endpoint, chave ou identificador para inferir origem.

1. Um mecanismo aprovado impede **novos registros** do legado a partir de um marco T0 verificável, preservando cancelamento e recuperação. O backend atual não armazena origem da inscrição; sem esse mecanismo e sua evidência, o parecer é NO-GO. Não inferir origem por endpoint ou identificador.
2. Desde T0 decorreram pelo menos os 365 dias de validade máxima do consentimento vigente, sem novos registros legados; ou foi aprovada a exceção restrita às inscrições sob controle do proprietário descrita acima, com evidência privada da ausência de terceiros. Filas ou campanhas pendentes exigem decisão explícita; registros seguem o ciclo normal de retenção, sem limpeza em massa.
3. Redirects, TLS, domínio novo e gerenciamento estão estáveis por janela aprovada; a comunicação de reinstalação/reinscrição foi publicada e canais de cancelamento/recuperação permanecem acessíveis. Validar em dispositivos reais e manter rollback praticável.
4. Revisão de privacidade e aprovação humana específica confirmam evidência agregada sanitizada, retenção aplicável, ausência de pendências e plano de remoção gradual de origem autorizada. HSTS e exclusão de dados têm gates separados. Contagem zero observada não prova ausência de instalações offline.

## Checks de CI e lacunas

Classificar por SHA cada check como aprovado, falho, pendente, pulado por condição de workflow ou não aplicável ao PR. No PR #278, jobs de release/deploy, Terraform plan protegido e Site Only foram pulados porque não houve workflow_dispatch autorizado; isso é esperado e não valida produção. O check alternativo SonarQube not run foi pulado enquanto Quality Gate passou. O CodeRabbit revisou o código inicial e apontou o risco do worker; no SHA de sincronização com main, o check CodeRabbit foi pulado e não constitui nova revisão. Na Etapa 04, o workflow PWA cross-browser deve executar pelo diff de HTML/worker; se for pulado, investigar como lacuna, sem baixar limiar ou marcar como sucesso.

## Rollback e evidência

Antes da publicação, revert do PR retorna ao código anterior. Depois da release autorizada, publicar um artifact anterior pelo fluxo protegido, conferir versão/hash, manifest, offline e gerenciamento; não forçar skipWaiting nem limpar dados de visitantes. A ativação de workers ocorre em tempos diferentes por navegador, então rollback não é instantâneo. Guardar somente SHA, versão, status, rotas, cabeçalhos e resultados sanitizados; nunca registrar endpoint, chaves, capacidades ou identificadores de inscrição em evidência pública.
