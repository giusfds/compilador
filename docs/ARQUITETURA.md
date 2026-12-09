# Arquitetura

Este documento explica **como o código está organizado** e por quê. Para o
comportamento de cada instrução, veja [ESPECIFICACAO.md](ESPECIFICACAO.md).

## Visão geral

O fluxo de um programa tem quatro estágios. Cada estágio é um módulo, e um módulo só
conhece o que vem antes dele:

```mermaid
flowchart LR
    A["texto<br/>(.bc)"] --> B["assembler<br/>texto → Programa"]
    B --> C{"--otimizar?"}
    C -- sim --> D["optimizer<br/>Programa → Programa"]
    C -- não --> E
    D --> E["vm<br/>executa Programa"]
    E --> F["saída<br/>(stdout)"]
```

A CLI (`cli.py`) só faz a ponte com o sistema: lê o arquivo ou a entrada padrão,
chama os estágios e escreve o resultado.

## Camadas e dependências

Os módulos formam uma pilha. Uma seta `A → B` significa "A importa B":

```mermaid
flowchart TB
    cli["cli.py<br/>(interface)"] --> init["__init__.py<br/>(API pública: executar_fonte)"]
    init --> assembler
    init --> optimizer
    init --> vm
    assembler --> isa
    optimizer --> isa
    optimizer --> arith
    vm --> isa
    vm --> arith
    arith --> isa
    assembler --> errors
    arith --> errors
    vm --> errors
```

Regra de ouro: **nenhum módulo de baixo importa um de cima.** `isa.py` e
`errors.py` não sabem que existe VM, otimizador ou CLI.

## Módulos

| Módulo         | Responsabilidade                                                                 | Não faz                                    |
|----------------|----------------------------------------------------------------------------------|--------------------------------------------|
| `errors.py`    | Hierarquia de exceções: `ErroBytecode`, `ErroMontagem`, `ErroExecucao`.             | Nada além de definir as classes.           |
| `isa.py`       | Define o que existe na linguagem: `Op`, `Instrucao`, `Programa`, tipo de cada operando, conjuntos `OPS_BINARIAS` e `OPS_SALTO`. | Não diz o que cada instrução faz.          |
| `arith.py`     | Aritmética de 32 bits: `ajustar32`, `dividir`, `resto`, `aplicar_binaria`, `negar`; e a leitura de inteiros decimais (`eh_decimal`, `converter_int32`), usada por montador e READ. | Não conhece pilha nem memória.             |
| `assembler.py` | Transforma o texto em `Programa`. Trata comentários, rótulos e operandos.         | Não executa nada.                          |
| `vm.py`        | Executa um `Programa`: pilha, memória, contador, entrada e saída.                 | Não reescreve código.                      |
| `optimizer.py` | Reescreve um `Programa` em outro equivalente e menor.                             | Não executa nada.                          |
| `cli.py`       | Argumentos de linha de comando, leitura do arquivo, `--listar`.                  | Não tem lógica de linguagem.               |
| `__init__.py`  | `executar_fonte()`, a função que junta os estágios. É a API pública.                 | —                                          |
| `__main__.py`  | Permite `python3 -m src`.                                              | —                                          |

## Ideias que sustentam o desenho

### 1. Uma única fonte da verdade para as instruções

Adicionar ou renomear uma instrução mexe em `isa.py` e em um `case` da VM. O
montador usa as tabelas de `isa.py` para saber quantos operandos esperar e de que
tipo. O otimizador usa `OPS_SALTO` e `OPS_BINARIAS`. Nada duplica a lista de opcodes.

### 2. `Programa` é só uma lista

Um `Programa` é uma lista de `Instrucao` mais a linha do arquivo de cada uma. O
endereço de uma instrução é 4 × a sua linha; `Programa.indice_em` converte um endereço
no índice da instrução a executar. Não existe outra representação. Isso faz o otimizador e a VM
concordarem sobre o que é um endereço, e evita uma classe de bugs em que a lista de
instruções e o mapa de rótulos saem de sincronia.

### 3. Aritmética em um lugar só

`arith.py` é usado pela VM (para executar `ADD`) e pelo otimizador (para dobrar
`PUSH 2; PUSH 3; ADD` em `PUSH 5`). Se as duas partes tivessem cada uma a sua
aritmética, o otimizador poderia produzir um resultado diferente do que a VM
produziria, e o programa mudaria de comportamento sem aviso.

### 4. Entrada e saída injetáveis

`VM` recebe `stdin` e `stdout` no construtor. Os testes passam `io.StringIO` e leem
a saída como string, sem tocar no terminal. A CLI passa `sys.stdin` e `sys.stdout`.
É a mesma VM nos dois casos.

### 5. Otimização como transformação pura

`otimizar_programa(programa)` devolve um `Programa` novo e não altera o original. Assim é fácil
comparar: `executar_fonte(texto)` e `executar_fonte(texto, otimizar=True)` têm que dar o mesmo
resultado.

### 6. Erros são exceções com mensagem fixa

Toda falha esperada é um `ErroBytecode`. `executar_fonte` captura essa classe e imprime
`# error: <mensagem>`. Nenhum traceback do Python chega ao usuário. Um traceback
significaria um bug do interpretador, não um erro do programa.

### 7. Sem dependências externas

Só a biblioteca padrão do Python 3.10+. Não há
`requirements.txt` porque não há o que instalar.

## Fluxo de execução da VM

```text
executar()
 └─ enquanto não parou e pc < len(instruções):
     └─ passo()
         ├─ ins = instruções[pc]
         ├─ pc += 1                     # já aponta para a seguinte
         └─ _executar_instrucao(ins.op, ins.arg) # um "case" por opcode
             └─ JMP/JZ/JNZ/CALL/RET     # alteram pc via _saltar()
```

`pc += 1` acontece **antes** de executar a instrução. Por isso `CALL` pode empilhar
`self.pc` diretamente como endereço de retorno.

## Fluxo do otimizador

```text
otimizar_programa(p)
 └─ repete:
     ├─ _passada_peephole(código)       # R1..R5, janela por janela
     │    ├─ _pontos_entrada(código)   # quem pode pular para cá
     │    └─ _reconstruir(código, decisão)
     ├─ _remover_inalcancavel(código)  # R6, por alcançabilidade
     └─ até não mudar mais
```

`_reconstruir` percorre o código e troca as janelas decididas, mantendo a linha de
origem de cada instrução. Como o endereço vem da linha, nenhum salto é reescrito. Ver [OTIMIZACAO.md](OTIMIZACAO.md).

## Como adicionar uma instrução

1. **`isa.py`**: acrescente o nome em `Op`. Se ela recebe operando, registre o tipo
   em `_OPERAND_KIND`. Se for um salto, acrescente em `OPS_SALTO`. Se for binária
   (dois valores → um), acrescente em `OPS_BINARIAS` e em `arith._BINARY`.
2. **`vm.py`**: acrescente o `case` em `_executar_instrucao`.
3. **`optimizer.py`**: se for um salto, ele já entra em `OPS_SALTO` e é tratado. Se
   quiser uma regra para ela, acrescente em `_casar`.
4. **`docs/ESPECIFICACAO.md`**: acrescente a linha na tabela de instruções.
5. **Testes**: um caso `inN`/`outN` em `tests/`.

## Testes

`tests/` tem só os casos fornecidos: `inN` é o programa e `outN` a saída esperada.

Para conferir um caso: `python3 -m src tests/in1` e comparar com `tests/out1`.

## Estrutura de pastas

```text
compilador/
├── src/                  # o pacote (código)
├── tests/                # casos de teste fornecidos (in1..in16, out1..out16)
├── examples/             # programas de exemplo do enunciado
│   └── otimizacao/       # programas para demonstrar as otimizações
├── docs/                 # ESPECIFICACAO, ARQUITETURA, OTIMIZACAO
├── README.md
└── TESTS-1.zip           # massa original, como veio do professor
```
