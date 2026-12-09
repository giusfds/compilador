import argparse
import sys

from . import executar_fonte
from .assembler import montar
from .errors import ErroBytecode
from .optimizer import otimizar_programa


def principal(argv: list[str] | None = None) -> int:
    args = _ler_argumentos(argv)
    fonte = _ler_fonte(args.arquivo)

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
        help="arquivo com o bytecode (se omitido, o programa é lido da entrada padrão)",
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


def _ler_fonte(caminho: str | None) -> str:
    if caminho is None:
        return sys.stdin.read()
    with open(caminho) as f:
        return f.read()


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
