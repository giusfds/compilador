"""Interpretador bytecode para a tiny language do trabalho de Compiladores.

Uso como biblioteca::

    import io
    from interpretador import run_source

    saida = io.StringIO()
    run_source("PUSH 2\\nPUSH 3\\nADD\\nPRINT", saida=saida)
    print(saida.getvalue())   # 5

Módulos (em ordem de dependência, do mais básico ao mais alto nível):

- ``errors``    : exceções.
- ``isa``       : definição das instruções (o que existe na linguagem).
- ``arith``     : aritmética de 32 bits, compartilhada.
- ``assembler`` : texto -> ``Program``.
- ``vm``        : executa um ``Program``.
- ``optimizer`` : ``Program`` -> ``Program`` equivalente e menor.
- ``cli``       : leitura de arquivo/entrada padrão e impressão de erros.
"""

import sys
from typing import TextIO

from .assembler import assemble
from .errors import BytecodeError
from .isa import Instruction, Op, Program
from .optimizer import optimize
from .vm import VM

__all__ = [
    "BytecodeError",
    "Instruction",
    "Op",
    "Program",
    "VM",
    "assemble",
    "optimize",
    "run_source",
]


def run_source(
    source: str,
    *,
    entrada: TextIO | None = None,
    saida: TextIO | None = None,
    otimizar: bool = False,
) -> int:
    """Monta e executa ``source``.

    Devolve ``0`` se terminou sem erro e ``1`` se houve erro. Em caso de erro,
    a mensagem é escrita em ``saida`` no formato ``# error: <mensagem>``.

    ``entrada`` é usada pela instrução READ; ``saida`` recebe os PRINTs.
    Os padrões são a entrada e a saída padrão do processo.
    """
    entrada = entrada if entrada is not None else sys.stdin
    saida = saida if saida is not None else sys.stdout
    try:
        program = assemble(source)
        if otimizar:
            program = optimize(program)
        VM(program, stdin=entrada, stdout=saida).run()
        return 0
    except BytecodeError as erro:
        saida.write(f"# error: {erro}\n")
        return 1
