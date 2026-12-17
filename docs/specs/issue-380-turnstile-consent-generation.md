# Issue #380 — Consentimento e validade do desafio Turnstile

## AS-IS e risco

O carregamento assíncrono do script e os callbacks de um widget podem sobreviver à retirada dos consentimentos. A ativação já exige ambos, mas o estado da verificação pode divergir da escolha do usuário.

## TO-BE

- Uma geração identifica cada tentativa de renderização. Apenas a geração atual com ambos os consentimentos ativos pode renderizar, aceitar tokens ou atualizar feedback.
- A retirada de qualquer consentimento, inclusive por mudança de estado da view, invalida a geração antes de remover o widget, limpa token, tentativa e feedback/retry. Falha da API de remoção não reabilita callbacks antigos.
- Compartilhar apenas a promessa de carregamento do script entre tentativas; cada tentativa revalida consentimento e geração após a espera. Falhas liberam o carregamento para retry; finally antigo não limpa tentativa nova.
- Retry autorizado de widget vigente preserva reset; falha de reset invalida callbacks e remove o widget para permitir nova tentativa. Consumo continua único; a ativação consome o token antes de a view sair de inactive.
- Não se promete cancelar requisição de script já iniciada nem desfazer dados previamente transmitidos.

## Invariantes e aceite

Sem mudanças em contratos HTTP, credenciais, Trusted Types, backend, Worker, Terraform, política de publicação, cancelamento ou recuperação. Testes determinísticos cobrem consentimento parcial, retirada durante carregamento, reconcessão rápida, callbacks tardios de todos os tipos, remoção com falha e desmarcação programática. Atualizar revisão PWA e lastmod da página de notificações. CI e revisão CodeRabbitAI antes de merge/deploy autorizado.
