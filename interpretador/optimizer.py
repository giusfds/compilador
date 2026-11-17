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
- Depois de cada passagem, todos os endereços de salto são recalculados
  (``_rebuild`` / ``_retarget``). Endereços fora do programa continuam fora,
  então a mensagem ``invalid jump address: N`` não muda.
- Programas com CALL ou RET não são otimizados. Um endereço de retorno é um
  número na pilha: se as instruções antes dele forem renumeradas, o valor
  muda, e um RET pode saltar para outro lugar. Ver docs/OTIMIZACAO.md.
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
    code = list(program.instructions)
    if any(ins.op in (Op.CALL, Op.RET) for ins in code):
        return Program(code)
    while True:
        new_code = _remove_unreachable(_peephole_pass(code))
        if new_code == code:
            return Program(new_code)
        code = new_code


# ----------------------------------------------------------------------
# Passagem de peephole (R1 a R5)
# ----------------------------------------------------------------------

def _peephole_pass(code: list[Instruction]) -> list[Instruction]:
    entries = _entry_points(code)
    return _rebuild(code, lambda i: _match(code, i, entries))


def _match(code: list[Instruction], i: int, entries: set[int]) -> Rewrite | None:
    """Tenta cada regra na posição ``i``. Devolve a primeira que casar, ou ``None``."""
    n = len(code)
    first = code[i]

    def inner_ok(size: int) -> bool:
        # Nenhuma instrução interna à janela pode ser destino de salto/retorno.
        return all(i + k not in entries for k in range(1, size))

    # R5: JMP para a instrução seguinte não faz nada.
    if first.op is Op.JMP and first.arg == i + 1:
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


def _entry_points(code: list[Instruction]) -> set[int]:
    """Endereços que podem ser alcançados por um salto: o início (0) e todo alvo válido."""
    n = len(code)
    entries = {0}
    for ins in code:
        if ins.op in JUMP_OPS and isinstance(ins.arg, int) and 0 <= ins.arg <= n:
            entries.add(ins.arg)
    return entries


# ----------------------------------------------------------------------
# R6: código inalcançável
# ----------------------------------------------------------------------

def _remove_unreachable(code: list[Instruction]) -> list[Instruction]:
    """Remove as instruções que nenhum caminho de execução a partir de 0 alcança."""
    n = len(code)
    reachable: set[int] = set()
    todo = [0]
    while todo:
        i = todo.pop()
        if not 0 <= i < n or i in reachable:
            continue
        reachable.add(i)
        todo.extend(_successors(i, code[i]))
    return _rebuild(code, lambda i: None if i in reachable else (1, []))


def _successors(i: int, ins: Instruction) -> list[int]:
    """Próximos endereços possíveis depois da instrução ``i``."""
    if ins.op is Op.HALT:
        return []
    if ins.op is Op.JMP:
        return [ins.arg]
    if ins.op in (Op.JZ, Op.JNZ):
        return [i + 1, ins.arg]
    return [i + 1]


# ----------------------------------------------------------------------
# Reconstrução do código com endereços recalculados
# ----------------------------------------------------------------------

def _rebuild(
    code: list[Instruction],
    decide: Callable[[int], Rewrite | None],
) -> list[Instruction]:
    """Percorre ``code`` da esquerda para a direita e aplica as reescritas decididas.

    ``decide(i)`` devolve ``(tamanho, substituição)`` ou ``None`` para manter a
    instrução ``i``. Todos os endereços de salto são convertidos com ``mapping``
    (endereço antigo -> endereço novo), inclusive os que vieram das substituições.
    """
    n = len(code)
    out: list[Instruction] = []
    mapping = [0] * (n + 1)  # endereço antigo -> endereço novo
    i = 0
    while i < n:
        rewrite = decide(i)
        size, replacement = rewrite if rewrite is not None else (1, [code[i]])
        for k in range(size):
            # Instruções removidas apontam para a próxima que sobrar.
            mapping[i + k] = len(out)
        out.extend(replacement)
        i += size
    mapping[n] = len(out)
    return [_retarget(ins, mapping, n) for ins in out]


def _retarget(ins: Instruction, mapping: list[int], n: int) -> Instruction:
    if ins.op not in JUMP_OPS:
        return ins
    return Instruction(ins.op, _map_address(ins.arg, mapping, n))


def _map_address(addr: int, mapping: list[int], n: int) -> int:
    if 0 <= addr <= n:
        return mapping[addr]
    # Fora do programa. O programa só encolhe, então o endereço continua inválido
    # e a mensagem "invalid jump address: N" mostra o mesmo número.
    return addr
