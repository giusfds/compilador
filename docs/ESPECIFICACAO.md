# Especificação do interpretador bytecode

Este documento descreve **o que o interpretador faz**, instrução por instrução.
Quando o enunciado (PDF do trabalho) deixa algo em aberto, a decisão tomada aparece
na seção [Decisões de interpretação](#decisões-de-interpretação), com a evidência
que a sustenta.

Notação usada nas tabelas de pilha: a pilha é mostrada da base para o topo, e o
topo é o último item. Por exemplo, `[…, a, b] → […, a + b]` significa que `a` foi
empilhado antes de `b`, e a instrução deixa a soma no topo.

---

## 1. Visão geral

O interpretador é uma **máquina de pilha**. Um programa é uma lista de instruções.
Cada instrução pega seus operandos do topo da pilha e/ou deixa resultados nela.

Estado da máquina:

| Parte      | O que guarda                                                       |
|------------|--------------------------------------------------------------------|
| pilha      | valores inteiros. Também guarda endereços de retorno (CALL/RET).  |
| memória    | variáveis: nome → valor. Uma única memória global.                |
| contador   | `pc`, a próxima instrução a executar (ver seção 5, Endereços).    |

O programa termina em `HALT` ou quando `pc` passa da última instrução.

---

## 2. Formato do texto

Uma instrução por linha. Exemplo completo:

```text
PUSH 10        # empilha 10
STORE x        # x = 10
LABEL FIM      # define o rótulo FIM
print          # minúsculas também funcionam
FIM:           # outra forma de definir um rótulo
```

| Regra                        | Detalhe                                                                 |
|------------------------------|-------------------------------------------------------------------------|
| Comentário                   | `#` até o fim da linha. Pode começar no meio da linha.                   |
| Linha vazia                  | Ignorada (inclusive linhas só com espaços ou comentário).                |
| Nome de instrução            | Só letras ASCII. Não diferencia maiúsculas de minúsculas (`push` = `PUSH`). |
| Nome de variável e rótulo    | Só letras, dígitos e `_` em ASCII. Começa com letra ou `_`. Diferencia maiúsculas. |
| Rótulo                       | `NOME:` ou `LABEL NOME`. Também aceito `NOME: INSTRUÇÃO` na mesma linha. |
| Inteiro literal              | Sinal opcional e só dígitos ASCII (`1_000` é recusado). Pode ter qualquer número de dígitos; o valor é reduzido a int32. |
| Codificação                  | UTF-8, com BOM aceito no início. Linhas terminam em `\n` (ou `\r\n`). Outros separadores Unicode, como U+2028, não quebram linha. |

---

## 3. Inteiros e aritmética

Todos os valores são **inteiros de 32 bits com sinal**, no intervalo
`[-2147483648, 2147483647]`.

- **Estouro circular.** O resultado que sai do intervalo volta do outro lado:
  `2147483647 + 1 = -2147483648`. Vale para ADD, SUB, MUL, NEG e para literais
  fora do intervalo em `PUSH` e `READ`.
- **Divisão e resto truncam em direção a zero.** `-7 / 2 = -3`, `7 / -2 = -3`,
  `-7 % 2 = -1`, `7 % -2 = 1`. O sinal do resto é o do dividendo.
- **Comparações** devolvem `1` (verdadeiro) ou `0` (falso).
- **Zero como condição**: em JZ e JNZ, qualquer valor diferente de `0` é verdadeiro.

---

## 4. Tabela de instruções

### Pilha e aritmética

| Instrução | Operando | Pilha: antes → depois                        | Observação                                             |
|-----------|----------|----------------------------------------------|--------------------------------------------------------|
| `PUSH v`  | inteiro  | `[…] → […, v]`                               | `v` é reduzido a int32.                                |
| `POP`     | —        | `[…, x] → […]`                               | Pilha vazia: `stack underflow`.                        |
| `ADD`     | —        | `[…, a, b] → […, a + b]`                     |                                                        |
| `SUB`     | —        | `[…, a, b] → […, a - b]`                     |                                                        |
| `MUL`     | —        | `[…, a, b] → […, a * b]`                     |                                                        |
| `DIV`     | —        | `[…, a, b] → […, a / b]`                     | `b = 0`: `div by zero`. Trunca em direção a zero.      |
| `MOD`     | —        | `[…, a, b] → […, a % b]`                     | `b = 0`: `div by zero`. Sinal do dividendo.            |
| `NEG`     | —        | `[…, a] → […, -a]`                           |                                                        |

### Variáveis

| Instrução | Operando | Pilha: antes → depois           | Observação                                              |
|-----------|----------|---------------------------------|---------------------------------------------------------|
| `STORE x` | nome     | `[…, v] → […]`                  | Grava `v` em `x`, sobrescrevendo o valor anterior.       |
| `LOAD x`  | nome     | `[…] → […, valor de x]`         | `x` não definida: `undefined variable`.                  |

### Comparação

| Instrução | Pilha: antes → depois                     | Resultado                  |
|-----------|-------------------------------------------|----------------------------|
| `EQ`      | `[…, a, b] → […, a == b]`                 | `1` se igual, senão `0`    |
| `NEQ`     | `[…, a, b] → […, a != b]`                 | `1` se diferente           |
| `LT`      | `[…, a, b] → […, a < b]`                  | `1` se `a` menor que `b`   |
| `GT`      | `[…, a, b] → […, a > b]`                  | `1` se `a` maior que `b`   |
| `LE`      | `[…, a, b] → […, a <= b]`                 | `1` se `a` ≤ `b`           |
| `GE`      | `[…, a, b] → […, a >= b]`                 | `1` se `a` ≥ `b`           |

### Fluxo de controle

| Instrução | Operando | Pilha: antes → depois           | Efeito                                                       |
|-----------|----------|---------------------------------|--------------------------------------------------------------|
| `JMP L`   | endereço | `[…] → […]`                     | Salta para `L`.                                              |
| `JZ L`    | endereço | `[…, c] → […]`                  | Desempilha `c`. Salta se `c == 0`.                           |
| `JNZ L`   | endereço | `[…, c] → […]`                  | Desempilha `c`. Salta se `c != 0`.                           |
| `HALT`    | —        | `[…] → […]`                     | Encerra o programa. O topo da pilha não é impresso.          |

### Funções e entrada/saída

| Instrução | Operando | Pilha: antes → depois           | Efeito                                                                 |
|-----------|----------|---------------------------------|------------------------------------------------------------------------|
| `CALL L`  | endereço | `[…] → […, retorno]`            | Empilha o endereço da instrução seguinte e salta para `L`.             |
| `RET`     | —        | `[…, retorno] → […]`            | Desempilha o endereço e salta para ele.                                |
| `PRINT`   | —        | `[…, v] → […, v]`               | Imprime `v` seguido de `\n`. **Não desempilha.** Pilha vazia: nada.    |
| `READ`    | —        | `[…] → […, n]`                  | Lê um inteiro da entrada padrão e empilha.                             |

### Diretiva (não é instrução)

| Forma              | Efeito                                                                              |
|--------------------|-------------------------------------------------------------------------------------|
| `LABEL NOME`       | Define o rótulo `NOME`, que vale o endereço da próxima instrução. Não ocupa endereço. |
| `NOME:`            | Igual a `LABEL NOME`.                                                                |

---

## 5. Endereços

Há dois jeitos de escrever um endereço de salto:

- **Número** (`JMP 8`). Vale **4 × (índice da linha no arquivo, começando em 0)**.
  Linhas de comentário, linhas em branco e linhas de rótulo **também contam**.
  `JMP 8` vai para a linha 2. Se a linha não tem instrução, a execução segue na
  próxima instrução abaixo dela.
- **Rótulo** (`JZ ELSE_BLOCK`). É resolvido na montagem e vale o endereço da sua
  própria linha (4 × linha).
- **Endereço de retorno**: `CALL` empilha o endereço da linha seguinte à do `CALL`;
  `RET` desempilha um endereço e salta para ele (pode ser um número calculado).

Regras de execução:

- Saltar para uma linha depois da última instrução (até 4 × número de linhas)
  **encerra o programa normalmente**. É assim que um rótulo colocado no final funciona.
- Endereço negativo, que não é múltiplo de 4 ou além do arquivo gera
  `invalid jump address: N`. O erro só
  acontece quando o salto é **executado**. Um salto inválido que nunca é executado
  não causa erro.

### Nota sobre o exemplo 4 do enunciado

Com essa regra, os números fixos do enunciado (`CALL 12`, `CALL 52`) batem com as
linhas de `MAIN_START:` e `ADD_INICIO:`. `examples/07_pdf_exemplo4_literal.bc` é o
texto literal do PDF e dá `7`, igual a `examples/04_funcao_add_com_rotulos.bc`.

---

## 6. Pilha, memória e limites

- **Limite de pilha:** 1 048 576 valores (`STACK_LIMIT` em `interpretador/vm.py`).
  Passar disso gera `stack overflow`. O enunciado diz que a pilha é limitada pela
  memória, mas um teto fixo é necessário para que um laço que só empilha termine
  com erro (caso de teste `in2`).
- **Underflow:** tirar valor de pilha vazia gera `stack underflow`. Vale para POP,
  operações binárias, NEG, STORE, JZ, JNZ e RET.
- **Memória:** um único dicionário global. Não há escopo por função. Uma função
  usa as mesmas variáveis do chamador (é o modelo do enunciado: "um map entre
  variáveis (endereços) e valores").

---

## 7. Chamadas de função

`CALL` e `RET` usam **a mesma pilha** dos valores:

```text
CALL F        ; pilha: [..., 1]     (1 = endereço da instrução seguinte)
...
F:
  PUSH 5      ; pilha: [..., 1, 5]
  POP         ; pilha: [..., 1]
  RET         ; desempilha 1 e salta para 1
```

Consequência importante: **uma função que imprime precisa de `POP` depois do
`PRINT`**. Como `PRINT` deixa o valor no topo, sem o `POP` o `RET` pega o valor
impresso em vez do endereço de retorno. O exemplo 4 do enunciado faz isso
(`PRINT` seguido de `POP`), e é por isso que o modelo de `PRINT` não desempilha.

---

## 8. Entrada e saída

### PRINT

- Imprime o topo da pilha seguido de `\n`.
- **Não desempilha.** A tabela do enunciado mostra `PUSH 42, PRINT → [42]`.
  Então `PUSH 42 / PRINT / PRINT` imprime `42` duas vezes.
- Com pilha vazia, **não imprime nada e não dá erro**. É o que o caso de teste `in3` exige.

### READ

- Lê inteiros da entrada padrão, separados por espaços ou quebras de linha. Um
  `READ` consome um inteiro. Uma linha com vários inteiros serve para vários `READ`.
  O formato é o mesmo dos literais: sinal opcional e dígitos ASCII. Entrada em UTF-8,
  independentemente do locale do sistema.
- Em EOF: `READ: no more input`. Valor que não é inteiro: `READ: not an integer: abc`.

### O conflito entre programa e READ na entrada padrão

O enunciado diz que o programa é lido da **entrada padrão**. Mas `READ` também lê da
entrada padrão. Os dois não cabem no mesmo fluxo, porque o programa é lido inteiro
antes de executar. As combinações possíveis:

| Como você executa                                  | Programa vem de | READ lê de              |
|----------------------------------------------------|-----------------|-------------------------|
| `python3 -m interpretador < programa.bc`           | entrada padrão  | nada (EOF): erro        |
| `python3 -m interpretador programa.bc < dados.txt` | arquivo         | `dados.txt`             |

---

## 9. Erros

Qualquer erro esperado é impresso na saída padrão no formato

```text
# error: <mensagem>
```

e a CLI termina com código `1`. Sucesso termina com código `0`.

| Mensagem                       | Quando                                                      |
|--------------------------------|-------------------------------------------------------------|
| `stack underflow`              | pilha vazia ao tirar um valor                               |
| `stack overflow`               | pilha com mais de 1 048 576 valores                         |
| `div by zero`                  | DIV ou MOD com divisor `0`                                  |
| `undefined variable`           | LOAD de variável que nunca recebeu valor                    |
| `invalid jump address: N`      | salto executado para endereço fora do programa              |
| `READ: no more input`          | READ com entrada esgotada                                   |
| `READ: not an integer: t`      | READ com token que não é inteiro                            |
| `line N: ...`                  | erro de montagem (instrução desconhecida, operando errado, rótulo indefinido ou repetido, nome inválido) |

---

## 10. Decisões de interpretação

O enunciado deixa algumas coisas em aberto. A tabela registra cada decisão, de onde
ela veio e o que aconteceria se fosse diferente.

| # | Assunto | Decisão | Evidência |
|---|---------|---------|-----------|
| 1 | Tamanho do inteiro | int32 com estouro circular | Caso `in8`: `2147483647 + 1` dá `-2147483648`. |
| 2 | Divisão e resto | Truncam em direção a zero (como C e Java) | Inferência: o estouro de 32 bits do `in8` sugere uma referência em C ou Java. Nenhum caso da massa testa sinal negativo. |
| 3 | `PRINT` desempilha? | Não | Tabela da seção 1.2 do PDF: `PUSH 42, PRINT → [42]`. Exemplo 4 tem `POP` depois do `PRINT`. |
| 4 | `PRINT` com pilha vazia | Imprime nada, sem erro | Caso `in3`: a saída esperada é vazia. |
| 5 | Erros | Na saída padrão, `# error: ...`, código 1 | Casos `in1`, `in2`, `in5` (os arquivos `out` trazem o erro). Código 1 é inferência. |
| 6 | Limite de pilha | 1 048 576 valores | Caso `in2` precisa de algum limite. O valor é uma escolha que deixa o teste rodar em menos de 1 s. |
| 7 | Sintaxe de rótulo | `LABEL NOME` e `NOME:` | Caso `in2` usa `LABEL loop_start`. A forma `NOME:` vem dos exemplos do PDF. |
| 8 | Endereço numérico | Índice da instrução, rótulos não contam | Inferência. O exemplo 4 do PDF não bate com nenhuma contagem (seção 5). |
| 9 | Variável não definida | Erro em LOAD | Inferência. O enunciado não diz. Erro é mais seguro que valor padrão silencioso. |
| 10 | `READ` na entrada padrão | Lê o que sobrar da entrada | Inferência. Ver seção 8. |
| 11 | Fim de linha da saída | Cada `PRINT` e cada erro termina com `\n` | Os arquivos `out` não têm `\n` final, então os testes comparam ignorando espaços no fim. Se o avaliador comparar byte a byte, é preciso mudar três lugares: o caso `PRINT` em `vm.py`, a mensagem de erro em `run_source` (`interpretador/__init__.py`) e as mensagens de erro em `cli.py`. |
| 12 | Literal fora de int32 | Reduzido a int32 | Coerente com a regra 1. O enunciado não diz. |

---

## 11. Limitações conhecidas

- **Sem escopo de variáveis por função.** Como no modelo do enunciado, tudo é global.
  Recursão funciona só se a função não reusar variáveis que a chamadora ainda precisa.
- **Sem detecção de laço infinito.** Um laço que não empilha nem para roda para sempre.
  Um limite de passos seria fácil de acrescentar, mas o enunciado não pede.
- **Programas com `CALL` ou `RET` não são otimizados**, porque um endereço de retorno
  é um número na pilha, que pode ser calculado, e a análise de alcance não sabe para
  onde o `RET` vai. Ver [OTIMIZACAO.md](OTIMIZACAO.md).
- **Laços que imprimem sem `POP`** acumulam um valor na pilha por volta, porque
  `PRINT` não desempilha. Depois de 1 048 576 voltas o programa dá `stack overflow`,
  mesmo que esteja correto pelo enunciado. Essa é a principal consequência prática
  da decisão 3 e pode justificar um limite maior.
