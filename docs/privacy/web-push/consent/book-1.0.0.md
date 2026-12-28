# Consentimento Web Push para edições oficiais de Engenharia .NET

Proposta para aceite do mantenedor conforme a [ADR 0061](../../../adr/0061-propor-web-push-para-edicoes-do-livro.md). A finalidade `new-book-editions-pt-br` usa a versão `1.0.0` e o aviso `1.4.0`. Os contratos históricos de artigos permanecem associados às escolhas que os titulares fizeram.

No cadastro novo, o controle independente começa desmarcado e diz “Quero receber avisos de novas edições oficiais de Engenharia .NET, em português brasileiro.” A inscrição exige também consentimento para a possível transferência internacional dos dados técnicos aos fornecedores descritos no aviso. O navegador só pede permissão após a escolha e o clique. Também é possível iniciar a inscrição apenas para o livro.

Para uma inscrição existente, “Ativar avisos do livro” registra a seleção afirmativa após o controle desmarcado “Concordo com a possível transferência internacional dos dados técnicos desta inscrição para os avisos do livro.” A consulta e a revogação estão disponíveis separadamente por finalidade. A autorização é removida ao desativar o canal. Um novo opt-in registra um novo instante, sujeito à validade restante da inscrição. Cancelar notificações revoga as duas finalidades e usa o fluxo de remoção existente. O consentimento de Analytics tem controle separado.

O registro de edição guarda finalidade, versões do consentimento e do aviso, capacidade de navegação, instante UTC e confirmação da transferência. O registro e seus backups seguem os prazos da inscrição. A preferência não guarda dados de perfil, capítulo lido, histórico de cliques ou dados adicionais de contato. Uma revogação impede novos envios iniciados após a última verificação. Uma notificação já aceita pelo provedor pode continuar em trânsito.
