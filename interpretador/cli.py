"""Interface de linha de comando.

Exemplos::

    python -m interpretador programa.bc               # executa um arquivo
    python -m interpretador < programa.bc             # lê o programa da entrada padrão
    python -m interpretador --otimizar programa.bc    # otimiza e depois executa
    python -m interpretador --listar --otimizar p.bc  # mostra o bytecode final, sem executar

Códigos de saída: ``0`` sucesso, ``1`` erro (de montagem, de execução ou de
leitura do arquivo). Erros são impressos na saída padrão como ``# error: ...``.
"""

import argparse
import sys
from pathlib import Path

from . import run_source
from .assembler import assemble
from .errors import BytecodeError
from .optimizer import optimize


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _use_utf8_stdio()

    try:
        source = _read_source(args.arquivo)
    except (OSError, UnicodeDecodeError) as erro:
        print(f"# error: {erro}")
        return 1

    if args.listar:
        return _show_listing(source, args.otimizar)

    return run_source(source, entrada=sys.stdin, saida=sys.stdout, otimizar=args.otimizar)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="interpretador",
        description="Interpretador da máquina de pilha bytecode do trabalho de Compiladores.",
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        help="arquivo UTF-8 com o bytecode (se omitido, o programa é lido da entrada padrão)",
    )
    parser.add_argument(
        "--otimizar",
        action="store_true",
        help="aplica as otimizações (sem mudar o resultado) antes de executar",
    )
    parser.add_argument(
        "--listar",
        action="store_true",
        help="mostra as instruções montadas (otimizadas, se --otimizar) e não executa",
    )
    return parser.parse_args(argv)


def _use_utf8_stdio() -> None:
    """Entrada e saída sempre em UTF-8, qualquer que seja o locale do sistema.

    Bytes inválidos vindos do READ viram um caractere de substituição, que depois
    é recusado como inteiro ("READ: not an integer"), em vez de um erro de decodificação.
    """
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8")


def _read_source(path: str | None) -> str:
    """Lê o código como UTF-8. ``utf-8-sig`` aceita arquivos com BOM do Windows/Mac."""
    if path is None:
        return sys.stdin.buffer.read().decode("utf-8-sig")
    return Path(path).read_text(encoding="utf-8-sig")


def _show_listing(source: str, otimizar: bool) -> int:
    try:
        program = assemble(source)
        if otimizar:
            program = optimize(program)
    except BytecodeError as erro:
        print(f"# error: {erro}")
        return 1
    print(program.listing())
    print(f"# {len(program.instructions)} instruções")
    return 0
