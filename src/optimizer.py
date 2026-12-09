from collections.abc import Callable

from . import arith
from .isa import OPS_BINARIAS, OPS_SALTO, Instrucao, Op, Programa


Reescrita = tuple[int, list[Instrucao]]


def otimizar_programa(programa: Programa) -> Programa:
    if any(ins.op in (Op.CALL, Op.RET) for ins in programa.instrucoes):
        return programa
    while True:
        novo = _remover_inalcancavel(_passada_peephole(programa))
        if novo.instrucoes == programa.instrucoes:
            return novo
        programa = novo


def _passada_peephole(programa: Programa) -> Programa:
    entradas = _pontos_entrada(programa)
    return _reconstruir(programa, lambda i: _casar(programa, i, entradas))


def _casar(programa: Programa, i: int, entradas: set[int]) -> Reescrita | None:
    codigo = programa.instrucoes
    n = len(codigo)
    primeira = codigo[i]

    def interior_ok(tamanho: int) -> bool:
        return all(i + k not in entradas for k in range(1, tamanho))

    if primeira.op is Op.JMP and programa.indice_em(primeira.arg) == i + 1:
        return 1, []

    if primeira.op is not Op.PUSH or i + 1 >= n:
        return None
    segunda = codigo[i + 1]

    if segunda.op is Op.PUSH and i + 2 < n and codigo[i + 2].op in OPS_BINARIAS and interior_ok(3):
        op = codigo[i + 2].op
        a, b = primeira.arg, segunda.arg
        if op in (Op.DIV, Op.MOD) and b == 0:
            return None
        return 3, [Instrucao(Op.PUSH, arith.aplicar_binaria(op, a, b))]

    if not interior_ok(2):
        return None

    if segunda.op is Op.NEG:
        return 2, [Instrucao(Op.PUSH, arith.negar(primeira.arg))]

    if segunda.op is Op.POP:
        return 2, []

    if segunda.op in (Op.JZ, Op.JNZ):
        salta = (primeira.arg == 0) if segunda.op is Op.JZ else (primeira.arg != 0)
        return 2, [Instrucao(Op.JMP, segunda.arg)] if salta else []

    return None


def _pontos_entrada(programa: Programa) -> set[int]:
    entradas = {0}
    for ins in programa.instrucoes:
        if ins.op in OPS_SALTO:
            alvo = programa.indice_em(ins.arg)
            if alvo is not None:
                entradas.add(alvo)
    return entradas


def _remover_inalcancavel(programa: Programa) -> Programa:
    n = len(programa.instrucoes)
    alcancaveis: set[int] = set()
    a_visitar = [0]
    while a_visitar:
        i = a_visitar.pop()
        if i is None or not 0 <= i < n or i in alcancaveis:
            continue
        alcancaveis.add(i)
        a_visitar.extend(_sucessores(programa, i))
    return _reconstruir(programa, lambda i: None if i in alcancaveis else (1, []))


def _sucessores(programa: Programa, i: int) -> list[int | None]:
    ins = programa.instrucoes[i]
    if ins.op is Op.HALT:
        return []
    if ins.op is Op.JMP:
        return [programa.indice_em(ins.arg)]
    if ins.op in (Op.JZ, Op.JNZ):
        return [i + 1, programa.indice_em(ins.arg)]
    return [i + 1]


def _reconstruir(programa: Programa, decidir: Callable[[int], Reescrita | None]) -> Programa:
    codigo, linhas = programa.instrucoes, programa.linhas
    saida: list[Instrucao] = []
    linhas_saida: list[int] = []
    i = 0
    while i < len(codigo):
        reescrita = decidir(i)
        tamanho, substituicao = reescrita if reescrita is not None else (1, [codigo[i]])
        saida.extend(substituicao)
        linhas_saida.extend([linhas[i]] * len(substituicao))
        i += tamanho
    return Programa(saida, linhas_saida, programa.total_linhas)
