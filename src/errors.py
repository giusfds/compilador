"""Exceções do interpretador.

Toda falha previsível (código mal escrito ou erro durante a execução) é um
``BytecodeError``. A CLI captura essa classe e imprime a mensagem no formato
dos casos de teste::

    # error: div by zero
"""


class BytecodeError(Exception):
    """Erro base: qualquer falha esperada do interpretador."""


class AssemblyError(BytecodeError):
    """Erro de sintaxe ou de rótulo, encontrado antes da execução."""


class VMError(BytecodeError):
    """Erro durante a execução (pilha vazia, divisão por zero, etc.)."""
