# Interpretador de bytecode

Trabalho de Compiladores. Interpretador para a maquina de pilha.

## Precisa de que

So Python 3.10 ou mais novo. Nao tem biblioteca pra instalar e nao precisa compilar nada.

Pra ver a versao:

```
python3 --version
```

## Como rodar

Na pasta raiz do projeto:

```
python3 -m src programa.bc
```

Tambem da pra passar o programa pela entrada padrao:

```
python3 -m src < programa.bc
```

Opcoes:

- `--otimizar` otimiza o codigo antes de rodar
- `--listar` so mostra as instrucoes montadas, sem executar

Exemplo:

```
python3 -m src examples/01_let_e_print.bc
python3 -m src --listar --otimizar examples/otimizacao/o1_constantes.bc
```

## Testes

Os testes de mesa ficam em `tests/`. O `inN` e o programa e o `outN` e a saida esperada.

```
python3 -m src tests/in1
```

e compara com o `tests/out1`.

Mais detalhes na pasta `docs/`.
