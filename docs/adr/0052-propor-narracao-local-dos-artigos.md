# ADR 0052 · Propor narração local dos artigos

## Status

Proposed

## Context

A [issue #472](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/472) acrescenta uma opção de escuta aos artigos autorais trilíngues. O HTML acessível permanece a fonte editorial, inclusive nas cópias verificadas da biblioteca. A disponibilidade de síntese varia conforme o navegador e as vozes do dispositivo. O contrato de leitura offline está nas [ADRs 0029](0029-propor-integridade-e-leitura-offline-do-pwa.md), [0035](0035-expor-biblioteca-offline-no-shell-institucional.md) e [0050](0050-propor-consulta-e-lista-de-leitura-local.md).

Foram consideradas faixas de áudio pré-geradas e síntese remota em tempo real. As faixas exigiriam geração por idioma e edição, além de armazenamento e largura de banda para distribuir áudio. A síntese remota exigiria conexão e enviaria o texto a outro serviço. A Web Speech API com voz local reutiliza o corpo já renderizado e os recursos do dispositivo.

## Decision

Usar a síntese da Web Speech API como melhoria progressiva, restrita aos artigos autorais. Escolher voz explicitamente marcada com `localService === true`, priorizando a tag BCP 47 exata e aceitando variantes do idioma do artigo. Iniciar a narração por ação explícita e enviar um trecho editorial de cada vez. Manter o cursor de áudio e a velocidade em memória na página.

Usar os arquivos JavaScript e CSS autorais já precacheados. Aplicar os controles ao HTML do artigo após a carga do script, inclusive quando o HTML vem de uma cópia salva. Essa integração preserva os digests do catálogo, do corpo de leitura e das cópias existentes. A revisão do shell muda pelos hashes desses dois recursos. Os detalhes do recorte, dos estados e da homologação estão na [especificação da #472](../specs/issue-472-narracao-local-artigos.md).

## Consequences

- O navegador fica responsável pela saída sonora. Na ausência de voz compatível ou na falha do motor, o leitor recebe uma mensagem localizada e o artigo continua disponível em HTML.
- A pausa mantém o trecho corrente como ponto de retomada. A mudança de velocidade vale no próximo trecho enfileirado, inclusive ao retomar. O cancelamento invalida eventos atrasados e encerra a sessão ao trocar de página.
- Artigos salvos podem ser narrados após a ativação do shell atualizado, desde que o dispositivo consiga usar a voz sem conexão. Voz disponível na API e reprodução efetiva são condições verificadas separadamente.
- A validação automatizada cobre o controlador, o DOM, o cache e as regressões de interface. Reprodução física, comportamento do PWA instalado e interação com tecnologias assistivas exigem homologação no dispositivo.
