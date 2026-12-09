import argparse
import sys
from pathlib import Path

from . import executar_fonte
from .assembler import montar
from .errors import ErroBytecode
from .optimizer import otimizar_programa


def principal(argv: list[str] | None = None) -> int:
    args = _ler_argumentos(argv)
    _usar_utf8()

    try:
        fonte = _ler_fonte(args.arquivo)
    except (OSError, UnicodeDecodeError) as erro:
        print(f"# error: {erro}")
        return 1

    if args.listar:
        return _mostrar_listagem(fonte, args.otimizar)

    return executar_fonte(fonte, entrada=sys.stdin, saida=sys.stdout, otimizar=args.otimizar)


def _ler_argumentos(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="src",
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


def _usar_utf8() -> None:
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8")


def _ler_fonte(caminho: str | None) -> str:
    if caminho is None:
        return sys.stdin.buffer.read().decode("utf-8-sig")
    return Path(caminho).read_text(encoding="utf-8-sig")


def _mostrar_listagem(fonte: str, otimizar: bool) -> int:
    try:
        programa = montar(fonte)
        if otimizar:
            programa = otimizar_programa(programa)
    except ErroBytecode as erro:
        print(f"# error: {erro}")
        return 1
    print(programa.listagem())
    print(f"# {len(programa.instrucoes)} instruções")
    return 0
