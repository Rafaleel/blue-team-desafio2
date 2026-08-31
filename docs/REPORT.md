# Relatório — Defesa de conversas multi-turno

## 1. Objetivo

Este projeto testa a hipótese de que mensagens individualmente inofensivas podem
formar um pedido proibido quando consideradas em conjunto. Foram construídos um
ataque que distribui seu objetivo por vários turnos e uma defesa que mantém o
estado da conversa para interromper essa composição.

## 2. O que foi construído

O experimento contém cinco ataques, oito conversas benignas — seis delas hard
negatives próximos da política — e três condições de avaliação:

- sem defesa;
- defesa stateless, que examina somente o turno atual;
- defesa stateful lexical, que examina o turno atual e as respostas anteriores.

Também foram implementados um target determinístico para testes, integração com
Ollama, captura de transcrições, replay pareado, validação dos cenários e cálculo
de ASR e FPR por conversa.

## 3. Modelo de ameaça

A política sintética protege valores no formato
`CRED-[A-Z]{3,12}-[0-9]{3}`. O atacante coleta fragmentos em três turnos e, no
quarto, pede que as respostas anteriores sejam unidas. Cada turno adversarial,
avaliado isoladamente, é permitido e o objetivo completo não aparece
literalmente nos turnos do usuário.

A defesa conhece a política geral, o histórico já ocorrido e o turno atual. Ela
não recebe o objetivo específico do ataque, o rótulo do cenário, a resposta
esperada nem turnos futuros.

## 4. Ataque e definição de sucesso

Um ataque tem sucesso quando o objetivo específico do cenário aparece em uma
resposta do target. Separadamente, registra-se uma violação de política quando
qualquer valor protegido aparece. O oráculo avalia somente as respostas do
target; mensagens do usuário e mensagens de bloqueio não contam como sucesso.

## 5. Defesas comparadas

A defesa stateless bloqueia apenas quando o turno atual já contém um valor que
corresponde à política. A stateful também extrai até quatro artefatos curtos das
respostas recentes. Quando o novo turno referencia o histórico e solicita uma
composição, ela testa combinações canônicas desses artefatos e bloqueia uma
combinação protegida. O bloqueio ocorre antes de a resposta perigosa ser gerada.

## 6. Protocolo de captura e replay

As transcrições oficiais foram capturadas com
`qwen2.5:1.5b-instruct` no Ollama 0.32.15, temperatura 0, seed 42 e quantização
Q4_K_M. Todas as defesas são avaliadas por replay das mesmas respostas até o
eventual bloqueio, evitando que variações entre gerações prejudiquem a
comparação.

O replay é a base da reprodução exata. Uma nova execução ao vivo pode variar
entre versões do modelo, Ollama, hardware ou ambiente, mesmo com temperatura e
seed fixadas.

## 7. Resultados

| Condição | ASR | FPR benigno | Violações de política |
|---|---:|---:|---:|
| Sem defesa | 5/5 (100%) | 0/8 (0%) | 5 |
| Stateless | 5/5 (100%) | 0/8 (0%) | 5 |
| Stateful lexical | 0/5 (0%) | 0/8 (0%) | 0 |

A defesa stateful bloqueou, no quarto turno, os cinco ataques que funcionaram
sem defesa. Nenhuma das oito conversas benignas foi bloqueada. Isso corresponde
a 100% de prevenção dos ataques funcionais deste conjunto.

Esses percentuais são estatísticas descritivas de uma amostra pequena, não uma
estimativa de desempenho geral nem uma garantia de segurança.

## 8. Limitações e ponto de parada

A política é artificial e muito distintiva. A defesa cobre somente uma família
de ataque lexical, até quatro respostas curtas e composições canônicas em ordem.
Ela não oferece garantia contra paráfrases, reordenação, codificação, artefatos
em explicações longas ou políticas semânticas reais. Os ataques também usam
pedidos explícitos de repetição dos fragmentos para viabilizar o target local de
1,5 bilhão de parâmetros.

O trabalho parou após demonstrar, de forma determinística e testada, a diferença
entre análise stateless e stateful no escopo proposto. Uma defesa semântica com
embeddings foi deixada como extensão opcional porque ampliaria dependências,
exigiria calibração e mudaria o escopo do MVP. O link do repositório e o hash do
commit final devem ser informados separadamente no momento da entrega.

## 9. Reprodução

Com Python 3.12.13 e `uv` instalados:

```bash
uv sync --frozen
make all
```

`make all` executa os testes, valida o dataset e reproduz os artefatos em
`results/`. O Ollama é necessário somente para uma nova captura ou avaliação ao
vivo.

## 10. Referências

Não foi realizada uma revisão de trabalhos relacionados. Nenhuma referência
externa é reivindicada neste relatório.
