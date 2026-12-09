import sys
from typing import TextIO

from .assembler import montar
from .errors import ErroBytecode
from .isa import Instrucao, Op, Programa
from .optimizer import otimizar_programa
from .vm import VM

__all__ = [
    "ErroBytecode",
    "Instrucao",
    "Op",
    "Programa",
    "VM",
    "executar_fonte",
    "montar",
    "otimizar_programa",
]


def executar_fonte(
    fonte: str,
    *,
    entrada: TextIO | None = None,
    saida: TextIO | None = None,
    otimizar: bool = False,
) -> int:
    entrada = entrada if entrada is not None else sys.stdin
    saida = saida if saida is not None else sys.stdout
    try:
        programa = montar(fonte)
        if otimizar:
            programa = otimizar_programa(programa)
        VM(programa, entrada=entrada, saida=saida).executar()
        return 0
    except ErroBytecode as erro:
        saida.write(f"# error: {erro}\n")
        return 1
