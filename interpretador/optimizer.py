"""Otimizador de bytecode: reescreve o programa sem mudar o que ele faz.

Técnica: *peephole* (olho mágico). O otimizador anda pelo programa procurando
pequenas janelas de instruções com padrões conhecidos e troca cada janela por
uma versão mais curta. Repete até não haver mais nada a trocar.

Regras
------
R1  PUSH a ; PUSH b ; OP      ->  PUSH (a OP b)    dobra constantes binárias
R2  PUSH a ; NEG              ->  PUSH (-a)        dobra negação de constante
R3  PUSH a ; POP              ->  (nada)           valor empilhado e descartado
R4  PUSH c ; JZ L             ->  (nada) ou JMP L  desvio com condição constante
    PUSH c ; JNZ L            ->  JMP L ou (nada)
R5  JMP L  (onde L é a próxima instrução)  ->  (nada)
R6  código inalcançável       ->  (nada)           nunca é executado

Garantias
---------
- Cada regra mantém a pilha e as variáveis iguais ao longo da execução.
- Uma janela só é reescrita se nenhuma instrução *depois da primeira* for
  destino de salto (``_entry_points``). Assim nenhum salto fica apontando
  para uma instrução que foi removida.
- Cada instrução guarda a linha do arquivo de onde veio, e o endereço é
  derivado dela (4 × linha). Uma substituição herda a linha da primeira
  instrução da janela. Assim nenhum endereço de salto precisa ser
  reescrito: saltar para a linha de uma instrução removida cai na próxima
  que sobrou, e endereços inválidos continuam inválidos com o mesmo número.
- Programas com CALL ou RET não são otimizados. Um endereço de retorno é um
  número na pilha, que pode ser calculado (ex.: ``PUSH 4; ADD`` antes do RET):
  a análise de alcance (R6) não sabe para onde o RET vai e apagaria código
  vivo. Ver docs/OTIMIZACAO.md.
- A única diferença observável possível: se a pilha estiver cheia, o
  ``stack overflow`` que aconteceria dentro de um PUSH removido pode deixar
  de acontecer. Ver docs/OTIMIZACAO.md.
"""

from collections.abc import Callable

from . import arith
from .isa import BINARY_OPS, JUMP_OPS, Instruction, Op, Program

# Uma decisão de reescrita: (quantas instruções originais consome, o que colocar no lugar).
Rewrite = tuple[int, list[Instruction]]


def optimize(program: Program) -> Program:
    """Aplica as regras até o programa parar de mudar. Nunca fica maior.

    Programas com CALL ou RET são devolvidos sem mudança (ver docstring do módulo).
    """
    if any(ins.op in (Op.CALL, Op.RET) for ins in program.instructions):
        return program
    while True:
        new = _remove_unreachable(_peephole_pass(program))
        if new.instructions == program.instructions:
            return new
        program = new


# ----------------------------------------------------------------------
# Passagem de peephole (R1 a R5)
# ----------------------------------------------------------------------

def _peephole_pass(program: Program) -> Program:
    entries = _entry_points(program)
    return _rebuild(program, lambda i: _match(program, i, entries))


def _match(program: Program, i: int, entries: set[int]) -> Rewrite | None:
    """Tenta cada regra na posição ``i``. Devolve a primeira que casar, ou ``None``."""
    code = program.instructions
    n = len(code)
    first = code[i]

    def inner_ok(size: int) -> bool:
        # Nenhuma instrução interna à janela pode ser destino de salto/retorno.
        return all(i + k not in entries for k in range(1, size))

    # R5: JMP para a instrução seguinte não faz nada.
    if first.op is Op.JMP and program.index_at(first.arg) == i + 1:
        return 1, []

    if first.op is not Op.PUSH or i + 1 >= n:
        return None
    second = code[i + 1]

    # R1: PUSH a ; PUSH b ; OP
    if second.op is Op.PUSH and i + 2 < n and code[i + 2].op in BINARY_OPS and inner_ok(3):
        op = code[i + 2].op
        a, b = first.arg, second.arg
        if op in (Op.DIV, Op.MOD) and b == 0:
            return None  # mantém o erro "div by zero" para acontecer em tempo de execução
        return 3, [Instruction(Op.PUSH, arith.apply_binary(op, a, b))]

    if not inner_ok(2):
        return None

    # R2: PUSH a ; NEG
    if second.op is Op.NEG:
        return 2, [Instruction(Op.PUSH, arith.negate(first.arg))]

    # R3: PUSH a ; POP
    if second.op is Op.POP:
        return 2, []

    # R4: PUSH c ; JZ/JNZ L
    if second.op in (Op.JZ, Op.JNZ):
        jumps = (first.arg == 0) if second.op is Op.JZ else (first.arg != 0)
        return 2, [Instruction(Op.JMP, second.arg)] if jumps else []

    return None


def _entry_points(program: Program) -> set[int]:
    """Índices que podem ser alcançados por um salto: o início (0) e todo alvo válido."""
    entries = {0}
    for ins in program.instructions:
        if ins.op in JUMP_OPS:
            target = program.index_at(ins.arg)
            if target is not None:
                entries.add(target)
    return entries


# ----------------------------------------------------------------------
# R6: código inalcançável
# ----------------------------------------------------------------------

def _remove_unreachable(program: Program) -> Program:
    """Remove as instruções que nenhum caminho de execução a partir de 0 alcança."""
    n = len(program.instructions)
    reachable: set[int] = set()
    todo = [0]
    while todo:
        i = todo.pop()
        if i is None or not 0 <= i < n or i in reachable:
            continue
        reachable.add(i)
        todo.extend(_successors(program, i))
    return _rebuild(program, lambda i: None if i in reachable else (1, []))


def _successors(program: Program, i: int) -> list[int | None]:
    """Próximos índices possíveis depois da instrução ``i`` (``None``: salto inválido)."""
    ins = program.instructions[i]
    if ins.op is Op.HALT:
        return []
    if ins.op is Op.JMP:
        return [program.index_at(ins.arg)]
    if ins.op in (Op.JZ, Op.JNZ):
        return [i + 1, program.index_at(ins.arg)]
    return [i + 1]


# ----------------------------------------------------------------------
# Reconstrução do código
# ----------------------------------------------------------------------

def _rebuild(program: Program, decide: Callable[[int], Rewrite | None]) -> Program:
    """Percorre o programa da esquerda para a direita e aplica as reescritas decididas.

    ``decide(i)`` devolve ``(tamanho, substituição)`` ou ``None`` para manter a
    instrução ``i``. A substituição herda a linha da instrução ``i``; os
    operandos de salto (endereços) não mudam.
    """
    code, lines = program.instructions, program.lines
    out: list[Instruction] = []
    out_lines: list[int] = []
    i = 0
    while i < len(code):
        rewrite = decide(i)
        size, replacement = rewrite if rewrite is not None else (1, [code[i]])
        out.extend(replacement)
        out_lines.extend([lines[i]] * len(replacement))
        i += size
    return Program(out, out_lines, program.line_count)
