# Otimização de bytecode

Esta parte é o item "Extra" do enunciado: implementar pelo menos uma otimização que
**não muda a semântica** do programa, com pelo menos 5 exemplos distintos que
ficam menores ou mais eficientes.

Implementamos seis regras, todas no módulo `interpretador/optimizer.py`. Os exemplos
estão em `examples/otimizacao/` (sete programas).

Para ver a otimização acontecendo:

```bash
python3 -m interpretador --listar examples/otimizacao/o3_desvio_constante.bc
python3 -m interpretador --listar --otimizar examples/otimizacao/o3_desvio_constante.bc
```

---

## Técnica: peephole

*Peephole* (olho mágico) é uma técnica clássica de otimização: o compilador olha uma
janela pequena de instruções vizinhas, reconhece um padrão e troca a janela por uma
versão mais curta. Repete até nada mais casar.

O otimizador faz isso em dois tipos de passagem:

1. **Peephole** (R1 a R5): olha janelas de 1, 2 ou 3 instruções consecutivas.
2. **Remoção de código inalcançável** (R6): olha o grafo de execução, a partir da
   instrução 0, e descarta o que nunca é alcançado.

As duas se repetem até o programa parar de mudar. Cada passagem reduz o tamanho ou
deixa tudo igual, então o processo sempre termina.

---

## As regras

| Regra | Padrão (antes)                        | Substituição (depois)      | Por que é seguro                                              |
|-------|---------------------------------------|----------------------------|---------------------------------------------------------------|
| R1    | `PUSH a; PUSH b; OP` (OP binária)     | `PUSH (a OP b)`            | As duas constantes são empilhadas e OP as consome. A conta usa a mesma `arith` da VM. |
| R2    | `PUSH a; NEG`                         | `PUSH (-a)`                | Mesmo raciocínio, com uma operação.                           |
| R3    | `PUSH a; POP`                         | (nada)                     | O valor empilhado é descartado logo em seguida. Nada lê a pilha entre os dois. |
| R4    | `PUSH c; JZ L` ou `PUSH c; JNZ L`     | (nada) ou `JMP L`          | A condição é constante, então o salto é sempre tomado ou nunca é. |
| R5    | `JMP L`, onde `L` é a instrução seguinte | (nada)                  | Saltar para a próxima instrução não faz nada.                 |
| R6    | instrução que nenhum caminho alcança  | (nada)                     | Nunca é executada.                                            |

### Divisão por zero não é dobrada

R1 **não** calcula `PUSH a; PUSH 0; DIV`. O erro `div by zero` continua acontecendo
na execução, exatamente como no programa original. O mesmo vale para MOD.

---

## A regra de segurança: nenhum salto pode apontar para o meio de uma janela

Este é o ponto delicado. Suponha:

```text
0  PUSH 0
1  JZ MEIO        ; salta para o índice 3
2  PUSH 10
3  MEIO: PUSH 20  ; <- alvo do salto está no meio de uma janela
4  ADD
5  PRINT
```

A janela `PUSH 10; PUSH 20; ADD` (índices 2, 3, 4) poderia ser dobrada em
`PUSH 30`. Mas o `JZ` cai no índice 3, que deixaria de existir. O salto passaria a
apontar para um `PUSH 30` inexistente, e o resultado mudaria.

Por isso, uma janela só é reescrita se **nenhuma instrução depois da primeira**
for um destino possível de salto ou retorno. A função `_entry_points` calcula esses
destinos:

- o endereço 0 (início do programa);
- todo destino de `JMP`, `JZ` e `JNZ`.

Como programas com `CALL` ou `RET` não são otimizados (ver abaixo), não há
endereço de retorno para considerar.

O teste `test_salto_para_o_meio_de_uma_janela_bloqueia_a_dobra` em
`tests/test_otimizador.py` cobre exatamente esse caso.

---

## Endereços não mudam

O endereço é 4 × a linha do arquivo, e cada instrução guarda a sua linha. `_rebuild`
mantém essa linha nas instruções que sobram, e uma substituição herda a linha da
primeira instrução da janela. Por isso nenhum salto precisa ser reescrito:

- saltar para a linha de uma instrução removida cai na próxima que sobrou;
- endereços inválidos continuam inválidos, com o mesmo número na mensagem.

---

## Exemplos

Todos os sete exemplos produzem a mesma saída com e sem `--otimizar`. Os números
abaixo são instruções antes e depois.

| Arquivo                          | Regras usadas      | Antes | Depois | Resultado |
|----------------------------------|--------------------|-------|--------|-----------|
| `o1_constantes.bc`               | R1                 | 6     | 2      | `PUSH 20; PRINT` |
| `o2_push_pop.bc`                 | R3                 | 4     | 2      | `PUSH 1; PRINT` |
| `o3_desvio_constante.bc`         | R4, R5, R6         | 7     | 2      | `PUSH 222; PRINT` |
| `o4_salto_para_proxima.bc`       | R5                 | 3     | 2      | `PUSH 5; PRINT` |
| `o5_codigo_morto.bc`             | R6, R5             | 6     | 3      | `PUSH 1; PRINT; HALT` |
| `o6_comparacao_constante.bc`     | R1, R4, R6, R5     | 9     | 2      | `PUSH 1; PRINT` |
| `o7_dupla_negacao.bc`            | R2                 | 4     | 2      | `PUSH 5; PRINT` |

### Exemplo detalhado: `o3_desvio_constante.bc`

Antes (7 instruções):

```text
0000  PUSH 0
0001  JZ 5
0002  PUSH 111
0003  PRINT
0004  JMP 7
0005  PUSH 222
0006  PRINT
```

Depois (2 instruções):

```text
0000  PUSH 222
0001  PRINT
```

Passo a passo:

1. **R4**: `PUSH 0; JZ 5` vira `JMP 5`, porque 0 faz o `JZ` sempre saltar.
2. **R6**: `PUSH 111`, `PRINT` e `JMP 7` ficaram inalcançáveis, porque o `JMP` acima
   pula por cima deles. Saem.
3. **R5**: sobrou um `JMP` para a instrução seguinte. Sai.

### Exemplo detalhado: `o6_comparacao_constante.bc`

Antes (9 instruções) faz `if (7 == 7) print(1) else print(0)`. Depois (2
instruções) é `PUSH 1; PRINT`. Três regras se encadeiam:

1. **R1** dobra `PUSH 7; PUSH 7; EQ` em `PUSH 1`.
2. **R4** resolve `PUSH 1; JZ` como "não salta" e remove os dois.
3. **R6** e **R5** removem o ramo `else` e o `JMP` que pulava por cima dele.

---

## O que o otimizador não faz

- **Propagação de constantes entre variáveis.** `PUSH 2; STORE x; LOAD x; PUSH 3; ADD`
  não é dobrado, porque `x` passa pela memória. Seria o próximo passo natural, mas
  exige analisar o fluxo de valores de cada variável.
- **Eliminação de variáveis mortas.** Um `STORE` sem `LOAD` depois continua lá.
- **Otimizações globais de laço** (movimentar código para fora do laço, por exemplo).
- **Desempenho em cadeias longas.** Cada passagem dobra só um par `PUSH`/`ADD` de uma
  cadeia, então uma cadeia de `k` dobras precisa de `k` passagens. Medido: 500 termos
  (`1 + 2 + … + 500`) levam cerca de 0,4 s; 2 000 termos, cerca de 5 s. O pior caso é
  quadrático. Programas comuns têm poucas dessas cadeias e otimizam em milissegundos.
- **Programas com `CALL` ou `RET`.** Um endereço de retorno é um número na pilha.
  Se o otimizador removesse instruções antes de um `CALL`, o número mudaria, e um
  `PRINT` que lesse esse número (ou um `RET` que saltasse para um número calculado)
  daria resultado diferente. Por isso `optimize()` devolve esses programas sem
  mudança. Os exemplos 04 e 06 do enunciado, por exemplo, não são otimizados.

---

## Uma diferença observável, aceita

Se a pilha estiver no limite (1 048 576 valores), o `stack overflow` que aconteceria
dentro de um `PUSH` removido por R1, R2, R3 ou R4 deixa de acontecer. Fora disso o
resultado é idêntico. Estourar a pilha com um programa desses seria uma situação
patológica, e ainda assim a diferença fica registrada aqui.

---

## Como foi verificado

- Cada regra tem um teste isolado em `tests/test_otimizador.py`, que confere o código
  exato produzido.
- Os casos de segurança (divisão por zero, salto para o meio de uma janela, `POP`
  que é alvo de salto) comparam a saída com e sem otimização.
- A propriedade principal, `PropriedadeAleatoriaTest`, gera 400 programas aleatórios
  com saltos apenas para a frente, com semente fixa, e exige que a saída e o erro
  sejam os mesmos com e sem otimização. Também exige que o programa não cresça.
- Os exemplos em `examples/otimizacao/` reduzem o tamanho e mantêm a saída
  (`ExemplosDeOtimizacaoTest`).
