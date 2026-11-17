"""Funções auxiliares compartilhadas pelos testes."""

import io
from pathlib import Path

from interpretador import run_source

ROOT = Path(__file__).resolve().parent.parent
MASSA = ROOT / "tests" / "massa"
EXEMPLOS = ROOT / "examples"


def rodar(texto: str, entrada: str = "", otimizar: bool = False) -> tuple[int, str]:
    """Executa ``texto`` com ``entrada`` como stdin. Devolve (código de saída, saída)."""
    saida = io.StringIO()
    codigo = run_source(
        texto,
        entrada=io.StringIO(entrada),
        saida=saida,
        otimizar=otimizar,
    )
    return codigo, saida.getvalue()


def saida_de(texto: str, entrada: str = "", otimizar: bool = False) -> str:
    """Atalho: só a saída, sem o código de saída."""
    return rodar(texto, entrada, otimizar)[1]
