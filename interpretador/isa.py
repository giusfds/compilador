"""Conjunto de instruções (ISA) da máquina de pilha.

Este módulo define *o que existe* na linguagem: os nomes das instruções e o
tipo de operando que cada uma aceita. O *comportamento* de cada instrução
fica na VM (``vm.py``). Montador, VM e otimizador consultam estas tabelas,
então existe apenas uma fonte da verdade.

Tipos de dados principais:

- ``Op``          : o código da operação (PUSH, ADD, JZ, ...).
- ``Instruction`` : uma instrução já montada (opcode + operando opcional).
- ``Program``     : a sequência de instruções pronta para execução.
"""

from dataclasses import dataclass
from enum import Enum


class Op(str, Enum):
    """Códigos de operação. O valor do enum é exatamente o nome no texto."""

    # Pilha
    PUSH = "PUSH"
    POP = "POP"

    # Aritmética (operandos vêm da pilha)
    ADD = "ADD"
    SUB = "SUB"
    MUL = "MUL"
    DIV = "DIV"
    MOD = "MOD"
    NEG = "NEG"

    # Memória (variáveis)
    LOAD = "LOAD"
    STORE = "STORE"

    # Comparação (resultado é 1 ou 0)
    EQ = "EQ"
    NEQ = "NEQ"
    LT = "LT"
    GT = "GT"
    LE = "LE"
    GE = "GE"

    # Fluxo de controle
    JMP = "JMP"
    JZ = "JZ"
    JNZ = "JNZ"
    CALL = "CALL"
    RET = "RET"
    HALT = "HALT"

    # Entrada e saída padrão
    READ = "READ"
    PRINT = "PRINT"


class OperandKind(Enum):
    """Que tipo de operando uma instrução aceita."""

    NONE = "nenhum"      # ex.: ADD, POP
    VALUE = "valor"      # inteiro literal, ex.: PUSH 10
    NAME = "variável"    # nome de variável, ex.: LOAD x
    ADDRESS = "endereço"  # rótulo ou inteiro, ex.: JMP FIM, JZ 20


_OPERAND_KIND = {
    Op.PUSH: OperandKind.VALUE,
    Op.LOAD: OperandKind.NAME,
    Op.STORE: OperandKind.NAME,
    Op.JMP: OperandKind.ADDRESS,
    Op.JZ: OperandKind.ADDRESS,
    Op.JNZ: OperandKind.ADDRESS,
    Op.CALL: OperandKind.ADDRESS,
}


def operand_kind(op: Op) -> OperandKind:
    """Devolve o tipo de operando de ``op`` (``NONE`` se não recebe nenhum)."""
    return _OPERAND_KIND.get(op, OperandKind.NONE)


# Instruções cujo operando é um endereço de código (alvo de salto/chamada).
JUMP_OPS = frozenset({Op.JMP, Op.JZ, Op.JNZ, Op.CALL})

# Instruções que pegam dois valores da pilha e empilham um resultado.
BINARY_OPS = frozenset({
    Op.ADD, Op.SUB, Op.MUL, Op.DIV, Op.MOD,
    Op.EQ, Op.NEQ, Op.LT, Op.GT, Op.LE, Op.GE,
})


@dataclass(frozen=True)
class Instruction:
    """Uma instrução montada.

    ``arg`` é ``None`` (sem operando), ``int`` (valor literal ou endereço já
    resolvido) ou ``str`` (nome de variável; ou rótulo, antes de ser resolvido).
    """

    op: Op
    arg: int | str | None = None

    def __str__(self) -> str:
        if self.arg is None:
            return self.op.value
        return f"{self.op.value} {self.arg}"


@dataclass
class Program:
    """Programa montado: a lista de instruções. O endereço de uma instrução é seu índice."""

    instructions: list[Instruction]

    def listing(self) -> str:
        """Texto legível com um endereço por linha, útil para depurar e para ``--listar``."""
        return "\n".join(f"{addr:04d}  {ins}" for addr, ins in enumerate(self.instructions))
