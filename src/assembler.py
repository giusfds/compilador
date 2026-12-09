"""Montador: transforma o texto do bytecode em um ``Program``.

Formato aceito, uma instrução por linha::

    PUSH 10          instrução com operando literal
    add              nomes de instrução não diferenciam maiúsculas de minúsculas
    STORE x          nome de variável
    JZ FIM           salto para um rótulo
    JMP 12           salto para um endereço numérico: 4 × (linha do arquivo, a partir de 0)
    FIM:             define um rótulo (vale o endereço da própria linha)
    LABEL FIM        outra forma de definir um rótulo
    # comentário     do '#' até o fim da linha
                     linhas vazias são ignoradas

A montagem é feita por ``assemble()`` em duas passagens, para ficar simples de seguir:

1. Lê linha a linha, remove comentários e espaços, registra os rótulos (com o
   endereço da sua linha) e monta cada instrução, guardando a linha de onde
   ela veio. Operandos que são nomes de rótulo ficam como texto por enquanto.
2. ``_resolve`` troca cada nome de rótulo em instruções de salto pelo endereço
   correspondente.

Endereço = 4 × índice da linha no arquivo (a partir de 0). Comentários, linhas
em branco e rótulos também contam; saltar para uma delas cai na próxima instrução.

Linhas são separadas só por ``\\n`` (um ``\\r`` no fim é descartado). Outros
separadores Unicode, como U+2028, não quebram linha.
"""

import re

from .arith import is_decimal, parse_int32
from .errors import AssemblyError
from .isa import ADDRESS_STEP, JUMP_OPS, Instruction, Op, OperandKind, Program, operand_kind

# Só ASCII: nomes de instrução, rótulo e variável não aceitam letras de outros alfabetos.
_LABEL_DEF = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*:(.*)")  # "FIM:" ou "FIM: PUSH 1"
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def assemble(source: str) -> Program:
    """Converte o código-fonte em um ``Program`` pronto para ``VM``."""
    labels: dict[str, int] = {}
    # Cada item: (número da linha, instrução). Operandos de rótulo ainda são texto.
    pending: list[tuple[int, Instruction]] = []

    raw_lines = source.split("\n")
    for line_no, raw in enumerate(raw_lines, start=1):
        address = ADDRESS_STEP * (line_no - 1)
        line = raw.split("#", 1)[0].strip()

        match = _LABEL_DEF.match(line)
        if match:
            _define_label(labels, match.group(1), address, line_no)
            line = match.group(2).strip()
        if not line:
            continue

        parts = line.split()
        if _NAME.fullmatch(parts[0]) and parts[0].upper() == "LABEL":
            if len(parts) != 2:
                raise AssemblyError(f"line {line_no}: expected 'LABEL name'")
            name = _check_name(parts[1].removesuffix(":"), line_no)
            _define_label(labels, name, address, line_no)
            continue

        pending.append((line_no, _parse_instruction(parts, line_no)))

    return Program(
        [_resolve(ins, labels, line_no) for line_no, ins in pending],
        lines=[line_no - 1 for line_no, _ in pending],
        line_count=len(raw_lines),
    )


def _define_label(labels: dict[str, int], name: str, address: int, line_no: int) -> None:
    if name in labels:
        raise AssemblyError(f"line {line_no}: label '{name}' defined twice")
    labels[name] = address


def _parse_instruction(parts: list[str], line_no: int) -> Instruction:
    """Monta uma instrução a partir de seus tokens (ex.: ``['PUSH', '10']``)."""
    try:
        if not _NAME.fullmatch(parts[0]):
            raise ValueError
        op = Op(parts[0].upper())
    except ValueError:
        raise AssemblyError(f"line {line_no}: unknown instruction '{parts[0]}'") from None

    kind = operand_kind(op)
    operands = parts[1:]

    if kind is OperandKind.NONE:
        if operands:
            raise AssemblyError(f"line {line_no}: {op.value} takes no operand")
        return Instruction(op)

    if len(operands) != 1:
        raise AssemblyError(f"line {line_no}: {op.value} expects exactly one operand")
    token = operands[0]

    if kind is OperandKind.VALUE:
        if not is_decimal(token):
            raise AssemblyError(f"line {line_no}: {op.value} expects an integer, got '{token}'")
        # Literais fora de int32 são reduzidos, igual ao resultado de qualquer conta.
        return Instruction(op, parse_int32(token))

    if kind is OperandKind.NAME:
        return Instruction(op, _check_name(token, line_no))

    # ADDRESS: inteiro literal, ou nome de rótulo (resolvido na etapa 2).
    if is_decimal(token):
        try:
            return Instruction(op, int(token))
        except ValueError:  # mais de 4300 dígitos: nenhum endereço real tem tanto
            raise AssemblyError(f"line {line_no}: address too large") from None
    return Instruction(op, _check_name(token, line_no))


def _check_name(token: str, line_no: int) -> str:
    if not _NAME.fullmatch(token):
        raise AssemblyError(f"line {line_no}: invalid name '{token}'")
    return token


def _resolve(ins: Instruction, labels: dict[str, int], line_no: int) -> Instruction:
    """Troca o nome de um rótulo de salto pelo seu endereço numérico."""
    if ins.op in JUMP_OPS and isinstance(ins.arg, str):
        if ins.arg not in labels:
            raise AssemblyError(f"line {line_no}: undefined label '{ins.arg}'")
        return Instruction(ins.op, labels[ins.arg])
    return ins
