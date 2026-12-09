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

from bisect import bisect_left
from dataclasses import dataclass, field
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


# Um endereço de código é 4 × (índice da linha no arquivo, começando em 0).
# Linhas de comentário, em branco e de rótulo também contam.
ADDRESS_STEP = 4


@dataclass
class Program:
    """Programa montado.

    ``lines[i]`` é a linha do arquivo (a partir de 0) de onde veio a instrução
    ``i``; ``line_count`` é o total de linhas. Sem eles, cada instrução ocupa
    uma linha (útil para montar programas à mão nos testes).
    """

    instructions: list[Instruction]
    lines: list[int] = field(default=None)  # type: ignore[assignment]
    line_count: int = -1

    def __post_init__(self) -> None:
        if self.lines is None:
            self.lines = list(range(len(self.instructions)))
        if self.line_count < 0:
            self.line_count = self.lines[-1] + 1 if self.lines else 0

    def address_of(self, index: int) -> int:
        """Endereço da instrução ``index``."""
        return ADDRESS_STEP * self.lines[index]

    def index_at(self, address: int) -> int | None:
        """Índice da instrução executada ao saltar para ``address``.

        Saltar para uma linha sem instrução (comentário, branco, rótulo) cai na
        próxima instrução; depois da última, devolve ``len(instructions)`` (fim).
        Endereço que não é múltiplo de 4 ou fica fora do arquivo: ``None``.
        """
        line, resto = divmod(address, ADDRESS_STEP)
        if resto or not 0 <= line <= self.line_count:
            return None
        return bisect_left(self.lines, line)

    def listing(self) -> str:
        """Texto legível com um endereço por linha, útil para depurar e para ``--listar``."""
        return "\n".join(
            f"{self.address_of(i):04d}  {ins}" for i, ins in enumerate(self.instructions)
        )
