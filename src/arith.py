from collections.abc import Callable

from .errors import ErroExecucao
from .isa import Op

_DOIS_A_32 = 1 << 32
_DOIS_A_31 = 1 << 31


def ajustar32(valor: int) -> int:
    return (valor + _DOIS_A_31) % _DOIS_A_32 - _DOIS_A_31


def dividir(a: int, b: int) -> int:
    if b == 0:
        raise ErroExecucao("div by zero")
    quociente = abs(a) // abs(b)
    return quociente if (a >= 0) == (b >= 0) else -quociente


def resto(a: int, b: int) -> int:
    if b == 0:
        raise ErroExecucao("div by zero")
    r = abs(a) % abs(b)
    return r if a >= 0 else -r


_BINARIAS: dict[Op, Callable[[int, int], int]] = {
    Op.ADD: lambda a, b: ajustar32(a + b),
    Op.SUB: lambda a, b: ajustar32(a - b),
    Op.MUL: lambda a, b: ajustar32(a * b),
    Op.DIV: lambda a, b: ajustar32(dividir(a, b)),
    Op.MOD: lambda a, b: ajustar32(resto(a, b)),
    Op.EQ: lambda a, b: int(a == b),
    Op.NEQ: lambda a, b: int(a != b),
    Op.LT: lambda a, b: int(a < b),
    Op.GT: lambda a, b: int(a > b),
    Op.LE: lambda a, b: int(a <= b),
    Op.GE: lambda a, b: int(a >= b),
}


def aplicar_binaria(op: Op, a: int, b: int) -> int:
    return _BINARIAS[op](a, b)


def negar(a: int) -> int:
    return ajustar32(-a)
