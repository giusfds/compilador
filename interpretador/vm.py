"""Máquina virtual de pilha: executa um ``Program`` instrução por instrução.

Estado da máquina
-----------------
- ``stack``  : pilha de inteiros. CALL também empilha o endereço de retorno aqui.
- ``memory`` : dicionário nome da variável -> valor (o "map" do enunciado).
- ``pc``     : contador de programa, índice da próxima instrução a executar.
               Endereços (saltos, CALL/RET) são 4 × linha do arquivo; ver ``Program.index_at``.

Ciclo de execução (``step``)
----------------------------
1. Pega a instrução em ``pc``.
2. Avança ``pc`` para a instrução seguinte.
3. Executa a instrução. Saltos sobrescrevem ``pc``.

O programa termina em ``HALT`` ou quando ``pc`` chega ao fim da lista.
"""

import sys
from collections import deque
from typing import TextIO

from . import arith
from .errors import VMError
from .isa import ADDRESS_STEP, BINARY_OPS, Op, Program

# Número máximo de valores na pilha. O enunciado diz que a pilha é limitada
# pela memória; usamos um teto fixo para que laços infinitos que empilham
# sem parar terminem com "stack overflow" (caso de teste in2).
STACK_LIMIT = 1 << 20


class VM:
    """Executa um programa montado.

    ``stdin``/``stdout`` são injetáveis para que os testes possam simular
    a entrada e capturar a saída sem tocar no terminal.
    """

    def __init__(
        self,
        program: Program,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
        stack_limit: int = STACK_LIMIT,
    ) -> None:
        self.program = program
        self.stdin = stdin if stdin is not None else sys.stdin
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stack_limit = stack_limit

        self.stack: list[int] = []
        self.memory: dict[str, int] = {}
        self.pc = 0
        self.halted = False
        self._input_tokens: deque[str] = deque()

    # ------------------------------------------------------------------
    # Laço principal
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Executa até HALT ou até sair do fim do programa."""
        while not self.halted and self.pc < len(self.program.instructions):
            self.step()

    def step(self) -> None:
        """Executa uma única instrução."""
        ins = self.program.instructions[self.pc]
        self.pc += 1
        self._execute(ins.op, ins.arg)

    def _execute(self, op: Op, arg: int | str | None) -> None:
        match op:
            # --- pilha ---------------------------------------------------
            case Op.PUSH:
                self._push(arg)
            case Op.POP:
                self._pop()

            # --- aritmética e comparação (dois operandos) ----------------
            case _ if op in BINARY_OPS:
                b = self._pop()
                a = self._pop()
                self._push(arith.apply_binary(op, a, b))
            case Op.NEG:
                self._push(arith.negate(self._pop()))

            # --- variáveis ----------------------------------------------
            case Op.LOAD:
                self._push(self._load(arg))
            case Op.STORE:
                self.memory[arg] = self._pop()

            # --- fluxo de controle --------------------------------------
            case Op.JMP:
                self._jump(arg)
            case Op.JZ:
                if self._pop() == 0:
                    self._jump(arg)
            case Op.JNZ:
                if self._pop() != 0:
                    self._jump(arg)
            case Op.CALL:
                # O endereço de retorno é o da linha seguinte à do CALL.
                self._push(self.program.address_of(self.pc - 1) + ADDRESS_STEP)
                self._jump(arg)
            case Op.RET:
                self._jump(self._pop())
            case Op.HALT:
                self.halted = True

            # --- entrada e saída ----------------------------------------
            case Op.PRINT:
                # PRINT não desempilha (ver docs/ESPECIFICACAO.md). Com pilha vazia,
                # não imprime nada: é o comportamento exigido pelo caso in3.
                if self.stack:
                    self.stdout.write(f"{self.stack[-1]}\n")
            case Op.READ:
                self._push(self._read_integer())

            case _:  # pragma: no cover - ISA e VM estão sempre sincronizadas
                raise VMError(f"unknown instruction {op.value}")

    # ------------------------------------------------------------------
    # Operações auxiliares (cada uma valida uma condição de erro)
    # ------------------------------------------------------------------

    def _push(self, value: int) -> None:
        if len(self.stack) >= self.stack_limit:
            raise VMError("stack overflow")
        self.stack.append(value)

    def _pop(self) -> int:
        if not self.stack:
            raise VMError("stack underflow")
        return self.stack.pop()

    def _jump(self, target: int) -> None:
        # O alvo pode ser o fim do programa: isso encerra a execução normalmente.
        index = self.program.index_at(target)
        if index is None:
            raise VMError(f"invalid jump address: {target}")
        self.pc = index

    def _load(self, name: str) -> int:
        if name not in self.memory:
            raise VMError("undefined variable")
        return self.memory[name]

    def _read_integer(self) -> int:
        """Lê o próximo inteiro da entrada padrão (separado por espaços ou quebras de linha)."""
        while not self._input_tokens:
            line = self.stdin.readline()
            if not line:
                raise VMError("READ: no more input")
            self._input_tokens.extend(line.split())
        token = self._input_tokens.popleft()
        if not arith.is_decimal(token):
            raise VMError(f"READ: not an integer: {token}")
        return arith.parse_int32(token)
