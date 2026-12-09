"""Aritmética da máquina: inteiros de 32 bits com sinal.

Este módulo é usado pela VM (para executar) e pelo otimizador (para dobrar
constantes). Assim as duas partes nunca discordam sobre o resultado de uma conta.

Regras:
- Todo resultado é reduzido ao intervalo de int32, com estouro circular
  (``2147483647 + 1 == -2147483648``), como em C e Java.
- Divisão e resto *truncam em direção a zero*: ``-7 / 2 == -3``, ``-7 % 2 == -1``.
- Comparações devolvem ``1`` (verdadeiro) ou ``0`` (falso).
"""

import re
from collections.abc import Callable

from .errors import VMError
from .isa import Op

_TWO_POW_32 = 1 << 32
_TWO_POW_31 = 1 << 31

# Inteiro decimal: sinal opcional e só dígitos ASCII. Não aceita "1_000" nem
# dígitos de outros alfabetos, que o int() do Python aceitaria.
_DECIMAL = re.compile(r"[+-]?[0-9]+")


def is_decimal(text: str) -> bool:
    """True se ``text`` é um inteiro decimal (ex.: ``10``, ``-5``, ``+3``)."""
    return _DECIMAL.fullmatch(text) is not None


def parse_int32(text: str) -> int:
    """Converte um inteiro decimal em int32, mesmo com milhares de dígitos.

    ``int()`` do Python recusa textos com mais de 4300 dígitos. Aqui os dígitos
    são somados módulo 2^32, um a um, e o resultado final é reduzido a int32.
    Quem chama deve validar antes com ``is_decimal``.
    """
    negative = text.startswith("-")
    value = 0
    for digit in text.lstrip("+-"):
        value = (value * 10 + (ord(digit) - ord("0"))) % _TWO_POW_32
    return wrap32(-value if negative else value)


def wrap32(value: int) -> int:
    """Reduz ``value`` ao intervalo [-2^31, 2^31 - 1] com estouro circular."""
    return (value + _TWO_POW_31) % _TWO_POW_32 - _TWO_POW_31


def div(a: int, b: int) -> int:
    """Divisão inteira que trunca em direção a zero (``7 / -2 == -3``)."""
    if b == 0:
        raise VMError("div by zero")
    quotient = abs(a) // abs(b)
    return quotient if (a >= 0) == (b >= 0) else -quotient


def mod(a: int, b: int) -> int:
    """Resto com o sinal do dividendo (``-7 % 2 == -1``), coerente com ``div``."""
    if b == 0:
        raise VMError("div by zero")
    remainder = abs(a) % abs(b)
    return remainder if a >= 0 else -remainder


_BINARY: dict[Op, Callable[[int, int], int]] = {
    Op.ADD: lambda a, b: wrap32(a + b),
    Op.SUB: lambda a, b: wrap32(a - b),
    Op.MUL: lambda a, b: wrap32(a * b),
    Op.DIV: lambda a, b: wrap32(div(a, b)),
    Op.MOD: lambda a, b: wrap32(mod(a, b)),
    Op.EQ: lambda a, b: int(a == b),
    Op.NEQ: lambda a, b: int(a != b),
    Op.LT: lambda a, b: int(a < b),
    Op.GT: lambda a, b: int(a > b),
    Op.LE: lambda a, b: int(a <= b),
    Op.GE: lambda a, b: int(a >= b),
}


def apply_binary(op: Op, a: int, b: int) -> int:
    """Aplica uma operação binária. ``a`` é o valor empilhado primeiro."""
    return _BINARY[op](a, b)


def negate(a: int) -> int:
    """Negação aritmética com estouro de 32 bits (``-(-2^31) == -2^31``)."""
    return wrap32(-a)
