import sys
from collections import deque
from typing import TextIO

from . import arith
from .errors import ErroExecucao
from .isa import OPS_BINARIAS, PASSO_ENDERECO, Op, Programa


LIMITE_PILHA = 1 << 20


class VM:
    def __init__(
        self,
        programa: Programa,
        entrada: TextIO | None = None,
        saida: TextIO | None = None,
        limite_pilha: int = LIMITE_PILHA,
    ) -> None:
        self.programa = programa
        self.entrada = entrada if entrada is not None else sys.stdin
        self.saida = saida if saida is not None else sys.stdout
        self.limite_pilha = limite_pilha

        self.pilha: list[int] = []
        self.memoria: dict[str, int] = {}
        self.pc = 0
        self.parou = False
        self._tokens_entrada: deque[str] = deque()

    def executar(self) -> None:
        while not self.parou and self.pc < len(self.programa.instrucoes):
            self.passo()

    def passo(self) -> None:
        ins = self.programa.instrucoes[self.pc]
        self.pc += 1
        self._executar_instrucao(ins.op, ins.arg)

    def _executar_instrucao(self, op: Op, arg: int | str | None) -> None:
        match op:
            case Op.PUSH:
                self._empilhar(arg)
            case Op.POP:
                self._desempilhar()

            case _ if op in OPS_BINARIAS:
                b = self._desempilhar()
                a = self._desempilhar()
                self._empilhar(arith.aplicar_binaria(op, a, b))
            case Op.NEG:
                self._empilhar(arith.negar(self._desempilhar()))

            case Op.LOAD:
                self._empilhar(self._carregar(arg))
            case Op.STORE:
                self.memoria[arg] = self._desempilhar()

            case Op.JMP:
                self._saltar(arg)
            case Op.JZ:
                if self._desempilhar() == 0:
                    self._saltar(arg)
            case Op.JNZ:
                if self._desempilhar() != 0:
                    self._saltar(arg)
            case Op.CALL:
                self._empilhar(self.programa.endereco_de(self.pc - 1) + PASSO_ENDERECO)
                self._saltar(arg)
            case Op.RET:
                self._saltar(self._desempilhar())
            case Op.HALT:
                self.parou = True

            case Op.PRINT:
                if self.pilha:
                    self.saida.write(f"{self.pilha[-1]}\n")
            case Op.READ:
                self._empilhar(self._ler_inteiro())

            case _:
                raise ErroExecucao(f"unknown instruction {op.value}")

    def _empilhar(self, valor: int) -> None:
        if len(self.pilha) >= self.limite_pilha:
            raise ErroExecucao("stack overflow")
        self.pilha.append(valor)

    def _desempilhar(self) -> int:
        if not self.pilha:
            raise ErroExecucao("stack underflow")
        return self.pilha.pop()

    def _saltar(self, alvo: int) -> None:
        indice = self.programa.indice_em(alvo)
        if indice is None:
            raise ErroExecucao(f"invalid jump address: {alvo}")
        self.pc = indice

    def _carregar(self, nome: str) -> int:
        if nome not in self.memoria:
            raise ErroExecucao("undefined variable")
        return self.memoria[nome]

    def _ler_inteiro(self) -> int:
        while not self._tokens_entrada:
            linha = self.entrada.readline()
            if not linha:
                raise ErroExecucao("READ: no more input")
            self._tokens_entrada.extend(linha.split())
        token = self._tokens_entrada.popleft()
        if not arith.eh_decimal(token):
            raise ErroExecucao(f"READ: not an integer: {token}")
        return arith.converter_int32(token)
