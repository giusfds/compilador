import re

from .arith import converter_int32, eh_decimal
from .errors import ErroMontagem
from .isa import OPS_SALTO, PASSO_ENDERECO, Instrucao, Op, Programa, TipoOperando, tipo_operando


_DEF_ROTULO = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*:(.*)")
_NOME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def montar(fonte: str) -> Programa:
    rotulos: dict[str, int] = {}

    pendentes: list[tuple[int, Instrucao]] = []

    linhas = fonte.split("\n")
    for num_linha, bruta in enumerate(linhas, start=1):
        endereco = PASSO_ENDERECO * (num_linha - 1)
        linha = bruta.split("#", 1)[0].strip()

        achou = _DEF_ROTULO.match(linha)
        if achou:
            _definir_rotulo(rotulos, achou.group(1), endereco, num_linha)
            linha = achou.group(2).strip()
        if not linha:
            continue

        partes = linha.split()
        if _NOME.fullmatch(partes[0]) and partes[0].upper() == "LABEL":
            if len(partes) != 2:
                raise ErroMontagem(f"line {num_linha}: expected 'LABEL name'")
            nome = _checar_nome(partes[1].removesuffix(":"), num_linha)
            _definir_rotulo(rotulos, nome, endereco, num_linha)
            continue

        pendentes.append((num_linha, _ler_instrucao(partes, num_linha)))

    return Programa(
        [_resolver(ins, rotulos, num_linha) for num_linha, ins in pendentes],
        linhas=[num_linha - 1 for num_linha, _ in pendentes],
        total_linhas=len(linhas),
    )


def _definir_rotulo(rotulos: dict[str, int], nome: str, endereco: int, num_linha: int) -> None:
    if nome in rotulos:
        raise ErroMontagem(f"line {num_linha}: label '{nome}' defined twice")
    rotulos[nome] = endereco


def _ler_instrucao(partes: list[str], num_linha: int) -> Instrucao:
    try:
        if not _NOME.fullmatch(partes[0]):
            raise ValueError
        op = Op(partes[0].upper())
    except ValueError:
        raise ErroMontagem(f"line {num_linha}: unknown instruction '{partes[0]}'") from None

    tipo = tipo_operando(op)
    operandos = partes[1:]

    if tipo is TipoOperando.NENHUM:
        if operandos:
            raise ErroMontagem(f"line {num_linha}: {op.value} takes no operand")
        return Instrucao(op)

    if len(operandos) != 1:
        raise ErroMontagem(f"line {num_linha}: {op.value} expects exactly one operand")
    token = operandos[0]

    if tipo is TipoOperando.VALOR:
        if not eh_decimal(token):
            raise ErroMontagem(f"line {num_linha}: {op.value} expects an integer, got '{token}'")

        return Instrucao(op, converter_int32(token))

    if tipo is TipoOperando.NOME:
        return Instrucao(op, _checar_nome(token, num_linha))

    if eh_decimal(token):
        try:
            return Instrucao(op, int(token))
        except ValueError:
            raise ErroMontagem(f"line {num_linha}: address too large") from None
    return Instrucao(op, _checar_nome(token, num_linha))


def _checar_nome(token: str, num_linha: int) -> str:
    if not _NOME.fullmatch(token):
        raise ErroMontagem(f"line {num_linha}: invalid name '{token}'")
    return token


def _resolver(ins: Instrucao, rotulos: dict[str, int], num_linha: int) -> Instrucao:
    if ins.op in OPS_SALTO and isinstance(ins.arg, str):
        if ins.arg not in rotulos:
            raise ErroMontagem(f"line {num_linha}: undefined label '{ins.arg}'")
        return Instrucao(ins.op, rotulos[ins.arg])
    return ins
