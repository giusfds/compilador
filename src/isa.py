from bisect import bisect_left
from dataclasses import dataclass, field
from enum import Enum


class Op(str, Enum):
    PUSH = "PUSH"
    POP = "POP"

    ADD = "ADD"
    SUB = "SUB"
    MUL = "MUL"
    DIV = "DIV"
    MOD = "MOD"
    NEG = "NEG"

    LOAD = "LOAD"
    STORE = "STORE"

    EQ = "EQ"
    NEQ = "NEQ"
    LT = "LT"
    GT = "GT"
    LE = "LE"
    GE = "GE"

    JMP = "JMP"
    JZ = "JZ"
    JNZ = "JNZ"
    CALL = "CALL"
    RET = "RET"
    HALT = "HALT"

    READ = "READ"
    PRINT = "PRINT"


class TipoOperando(Enum):
    NENHUM = "nenhum"
    VALOR = "valor"
    NOME = "variável"
    ENDERECO = "endereço"


_TIPO_OPERANDO = {
    Op.PUSH: TipoOperando.VALOR,
    Op.LOAD: TipoOperando.NOME,
    Op.STORE: TipoOperando.NOME,
    Op.JMP: TipoOperando.ENDERECO,
    Op.JZ: TipoOperando.ENDERECO,
    Op.JNZ: TipoOperando.ENDERECO,
    Op.CALL: TipoOperando.ENDERECO,
}


def tipo_operando(op: Op) -> TipoOperando:
    return _TIPO_OPERANDO.get(op, TipoOperando.NENHUM)


OPS_SALTO = frozenset({Op.JMP, Op.JZ, Op.JNZ, Op.CALL})


OPS_BINARIAS = frozenset({
    Op.ADD, Op.SUB, Op.MUL, Op.DIV, Op.MOD,
    Op.EQ, Op.NEQ, Op.LT, Op.GT, Op.LE, Op.GE,
})


@dataclass(frozen=True)
class Instrucao:
    op: Op
    arg: int | str | None = None

    def __str__(self) -> str:
        if self.arg is None:
            return self.op.value
        return f"{self.op.value} {self.arg}"


PASSO_ENDERECO = 4


@dataclass
class Programa:
    instrucoes: list[Instrucao]
    linhas: list[int] = field(default=None)
    total_linhas: int = -1

    def __post_init__(self) -> None:
        if self.linhas is None:
            self.linhas = list(range(len(self.instrucoes)))
        if self.total_linhas < 0:
            self.total_linhas = self.linhas[-1] + 1 if self.linhas else 0

    def endereco_de(self, indice: int) -> int:
        return PASSO_ENDERECO * self.linhas[indice]

    def indice_em(self, endereco: int) -> int | None:
        linha, resto = divmod(endereco, PASSO_ENDERECO)
        if resto or not 0 <= linha <= self.total_linhas:
            return None
        return bisect_left(self.linhas, linha)

    def listagem(self) -> str:
        return "\n".join(
            f"{self.endereco_de(i):04d}  {ins}" for i, ins in enumerate(self.instrucoes)
        )
