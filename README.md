# Interpretador bytecode

Interpretador de uma máquina de pilha para uma *tiny language*, feito como Trabalho
Prático 1 da disciplina de Compiladores (PUC Minas, prof. Pedro Ramos).

O programa lê um arquivo de texto UTF-8 com bytecode, executa e imprime o resultado
na saída padrão. Inclui um otimizador que reduz o programa sem mudar o resultado.

Não tem interface gráfica. É uma ferramenta de linha de comando, escrita em Python
com apenas a biblioteca padrão.

## Requisitos

- Python 3.10 ou mais novo (usa `match`). Testado com Python 3.14.
- Nenhuma dependência externa.

## Uso

Executar um arquivo:

```bash
python3 -m interpretador examples/01_let_e_print.bc
```

Ler o programa da entrada padrão, como pede o enunciado:

```bash
python3 -m interpretador < examples/05_while.bc
```

Otimizar antes de executar:

```bash
python3 -m interpretador --otimizar examples/otimizacao/o6_comparacao_constante.bc
```

Ver as instruções montadas (com `--otimizar`, as já otimizadas) sem executar:

```bash
python3 -m interpretador --listar --otimizar examples/otimizacao/o3_desvio_constante.bc
```

Um erro aparece na saída como `# error: <mensagem>`, e o código de saída é `1`:

```bash
$ printf 'PUSH 1\nPUSH 0\nDIV\n' | python3 -m interpretador
# error: div by zero
```

Como biblioteca:

```python
import io
from interpretador import run_source

saida = io.StringIO()
run_source("PUSH 2\nPUSH 3\nADD\nPRINT", saida=saida)
print(saida.getvalue())   # 5
```

## Testes

```bash
python3 -m unittest
```

São 106 testes: a massa fornecida (`tests/massa/`, 8 casos), os exemplos do enunciado,
o montador, cada instrução, a CLI de verdade, cada regra do otimizador e uma
verificação com 400 programas aleatórios que compara a saída com e sem otimização.

## Estrutura

```text
interpretador/        código do interpretador
  assembler.py        texto -> programa
  vm.py               executa o programa
  optimizer.py        reescreve o programa (sem mudar o resultado)
  isa.py              definição das instruções
  arith.py            aritmética de 32 bits
  cli.py              linha de comando
tests/                testes unittest e massa fornecida
examples/             programas do enunciado e de otimização
docs/                 documentação detalhada
```

## Documentação

- [docs/ESPECIFICACAO.md](docs/ESPECIFICACAO.md): o que cada instrução faz, formato
  do texto, erros e **decisões de interpretação**. Leia a seção 10 para entender
  onde o enunciado deixa algo em aberto.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md): como o código está organizado, as
  dependências entre módulos e como adicionar uma instrução.
- [docs/OTIMIZACAO.md](docs/OTIMIZACAO.md): as regras de otimização, por que cada
  uma é segura, e os exemplos antes e depois.

## Resumo das decisões

O enunciado não cobre tudo. Estas são as escolhas principais, com a evidência de
cada uma na [seção 10 da especificação](docs/ESPECIFICACAO.md#10-decisões-de-interpretação):

- Inteiros de 32 bits com estouro circular (`2147483647 + 1 = -2147483648`).
- `PRINT` não remove o valor da pilha; é por isso que funções que imprimem precisam de `POP`.
- `PRINT` com pilha vazia não imprime nada e não dá erro.
- Erros vão para a saída padrão no formato `# error: ...`.
- Endereços numéricos são índices de instrução. Rótulos valem a próxima instrução.

Há uma divergência no enunciado: os endereços numéricos do exemplo 4 não batem com
a posição das instruções. A versão com rótulos está em
`examples/04_funcao_add_com_rotulos.bc`, e a versão literal, que dá erro de propósito,
está em `examples/07_pdf_exemplo4_literal.bc`.

## Exemplos do enunciado

| Arquivo                             | Saída                  |
|-------------------------------------|------------------------|
| `examples/01_let_e_print.bc`        | `8`                    |
| `examples/02_variaveis.bc`          | `20`                   |
| `examples/03_if_else.bc`            | `1`                    |
| `examples/04_funcao_add_com_rotulos.bc` | `7`                |
| `examples/05_while.bc`              | `5 4 3 2 1` (uma por linha) |
| `examples/06_funcao_com_retorno.bc` | `10`                   |
