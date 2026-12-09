"""Testes da máquina virtual: o comportamento de cada instrução e seus erros."""

import io
import unittest

from interpretador import VM, assemble
from interpretador.errors import VMError

from .util import rodar, saida_de


def erro_de(texto: str, entrada: str = "") -> str:
    """Executa ``texto`` esperando um erro e devolve a mensagem do erro (sem o prefixo)."""
    codigo, saida = rodar(texto, entrada)
    assert codigo == 1, f"esperava erro, saída foi: {saida!r}"
    linhas = [linha for linha in saida.splitlines() if linha.startswith("# error: ")]
    return linhas[-1].removeprefix("# error: ")


class AritmeticaTest(unittest.TestCase):
    def test_operacoes_basicas(self):
        self.assertEqual(saida_de("PUSH 2\nPUSH 3\nADD\nPRINT"), "5\n")
        self.assertEqual(saida_de("PUSH 5\nPUSH 3\nSUB\nPRINT"), "2\n")
        self.assertEqual(saida_de("PUSH 4\nPUSH 2\nMUL\nPRINT"), "8\n")
        self.assertEqual(saida_de("PUSH 8\nPUSH 4\nDIV\nPRINT"), "2\n")
        self.assertEqual(saida_de("PUSH 10\nPUSH 3\nMOD\nPRINT"), "1\n")
        self.assertEqual(saida_de("PUSH 5\nNEG\nPRINT"), "-5\n")

    def test_ordem_dos_operandos_em_subtracao_e_divisao(self):
        # O primeiro valor empilhado é o da esquerda: 10 - 4 = 6, não 4 - 10.
        self.assertEqual(saida_de("PUSH 10\nPUSH 4\nSUB\nPRINT"), "6\n")
        self.assertEqual(saida_de("PUSH 10\nPUSH 4\nDIV\nPRINT"), "2\n")

    def test_divisao_trunca_em_direcao_a_zero(self):
        self.assertEqual(saida_de("PUSH -7\nPUSH 2\nDIV\nPRINT"), "-3\n")
        self.assertEqual(saida_de("PUSH 7\nPUSH -2\nDIV\nPRINT"), "-3\n")
        self.assertEqual(saida_de("PUSH -7\nPUSH -2\nDIV\nPRINT"), "3\n")

    def test_resto_tem_sinal_do_dividendo(self):
        self.assertEqual(saida_de("PUSH -7\nPUSH 2\nMOD\nPRINT"), "-1\n")
        self.assertEqual(saida_de("PUSH 7\nPUSH -2\nMOD\nPRINT"), "1\n")

    def test_estouro_de_32_bits_da_a_volta(self):
        self.assertEqual(saida_de("PUSH 2147483647\nPUSH 1\nADD\nPRINT"), "-2147483648\n")
        self.assertEqual(saida_de("PUSH -2147483648\nPUSH 1\nSUB\nPRINT"), "2147483647\n")
        self.assertEqual(saida_de("PUSH 65536\nPUSH 65536\nMUL\nPRINT"), "0\n")

    def test_negacao_de_int_min_continua_int_min(self):
        self.assertEqual(saida_de("PUSH -2147483648\nNEG\nPRINT"), "-2147483648\n")

    def test_divisao_por_zero(self):
        self.assertEqual(erro_de("PUSH 10\nPUSH 0\nDIV"), "div by zero")

    def test_resto_por_zero(self):
        self.assertEqual(erro_de("PUSH 10\nPUSH 0\nMOD"), "div by zero")


class ComparacaoTest(unittest.TestCase):
    CASOS = [
        ("EQ", 3, 3, 1), ("EQ", 3, 4, 0),
        ("NEQ", 3, 4, 1), ("NEQ", 3, 3, 0),
        ("LT", 2, 3, 1), ("LT", 3, 2, 0), ("LT", 3, 3, 0),
        ("GT", 5, 2, 1), ("GT", 2, 5, 0),
        ("LE", 2, 2, 1), ("LE", 3, 2, 0),
        ("GE", 4, 3, 1), ("GE", 3, 4, 0), ("GE", 3, 3, 1),
        ("LT", -5, 1, 1), ("GT", -5, -6, 1),
    ]

    def test_comparacoes(self):
        for op, a, b, esperado in self.CASOS:
            with self.subTest(op=op, a=a, b=b):
                texto = f"PUSH {a}\nPUSH {b}\n{op}\nPRINT"
                self.assertEqual(saida_de(texto), f"{esperado}\n")


class PilhaEVariaveisTest(unittest.TestCase):
    def test_print_nao_desempilha(self):
        self.assertEqual(saida_de("PUSH 42\nPRINT\nPRINT"), "42\n42\n")

    def test_print_com_pilha_vazia_nao_imprime(self):
        self.assertEqual(saida_de("PRINT"), "")

    def test_pop_descarta_o_topo(self):
        self.assertEqual(saida_de("PUSH 1\nPUSH 2\nPOP\nPRINT"), "1\n")

    def test_pop_com_pilha_vazia(self):
        self.assertEqual(erro_de("POP"), "stack underflow")

    def test_operacao_binaria_com_um_so_valor(self):
        self.assertEqual(erro_de("PUSH 1\nADD"), "stack underflow")

    def test_store_e_load(self):
        self.assertEqual(saida_de("PUSH 9\nSTORE x\nLOAD x\nLOAD x\nADD\nPRINT"), "18\n")

    def test_store_sobrescreve_valor_anterior(self):
        self.assertEqual(saida_de("PUSH 1\nSTORE x\nPUSH 2\nSTORE x\nLOAD x\nPRINT"), "2\n")

    def test_load_de_variavel_inexistente(self):
        self.assertEqual(erro_de("LOAD ghost"), "undefined variable")

    def test_estouro_de_pilha(self):
        self.assertEqual(erro_de("LABEL T\nPUSH 1\nJMP T"), "stack overflow")

    def test_limite_de_pilha_configuravel(self):
        vm = VM(assemble("PUSH 1\nPUSH 2\nPUSH 3"), stdout=io.StringIO(), stack_limit=2)
        with self.assertRaisesRegex(VMError, "stack overflow"):
            vm.run()


class FluxoDeControleTest(unittest.TestCase):
    def test_jmp(self):
        self.assertEqual(saida_de("JMP PULA\nPUSH 1\nPRINT\nPULA:\nPUSH 2\nPRINT"), "2\n")

    def test_jz_salta_quando_zero(self):
        texto = "PUSH 0\nJZ ALVO\nPUSH 1\nPRINT\nHALT\nALVO:\nPUSH 2\nPRINT"
        self.assertEqual(saida_de(texto), "2\n")

    def test_jz_nao_salta_quando_nao_zero(self):
        texto = "PUSH 5\nJZ ALVO\nPUSH 1\nPRINT\nHALT\nALVO:\nPUSH 2\nPRINT"
        self.assertEqual(saida_de(texto), "1\n")

    def test_jnz_salta_quando_nao_zero(self):
        texto = "PUSH -1\nJNZ ALVO\nPUSH 1\nPRINT\nHALT\nALVO:\nPUSH 2\nPRINT"
        self.assertEqual(saida_de(texto), "2\n")

    def test_jnz_nao_salta_quando_zero(self):
        texto = "PUSH 0\nJNZ ALVO\nPUSH 1\nPRINT\nHALT\nALVO:\nPUSH 2\nPRINT"
        self.assertEqual(saida_de(texto), "1\n")

    def test_jz_consome_a_condicao(self):
        self.assertEqual(erro_de("PUSH 0\nJZ FIM\nFIM:\nJZ FIM"), "stack underflow")

    def test_salto_para_depois_do_fim_encerra_normalmente(self):
        self.assertEqual(rodar("JMP 4")[0], 0)

    def test_endereco_que_nao_e_multiplo_de_4_e_invalido(self):
        self.assertEqual(erro_de("JMP 2\nHALT"), "invalid jump address: 2")

    def test_salto_para_endereco_invalido(self):
        self.assertEqual(erro_de("JMP 99"), "invalid jump address: 99")

    def test_halt_interrompe_a_execucao(self):
        self.assertEqual(saida_de("PUSH 1\nPRINT\nHALT\nPUSH 2\nPRINT"), "1\n")

    def test_programa_vazio(self):
        self.assertEqual(rodar(""), (0, ""))

    def test_so_comentarios(self):
        self.assertEqual(rodar("# nada aqui\n\n# ainda nada"), (0, ""))


class ChamadasDeFuncaoTest(unittest.TestCase):
    # Observação: PRINT não desempilha, então toda função que imprime precisa de
    # POP antes do RET (como no exemplo 4 do enunciado). Senão o valor impresso
    # fica no topo da pilha e o RET pega ele em vez do endereço de retorno.

    def test_call_e_ret(self):
        texto = "CALL F\nPUSH 2\nPRINT\nHALT\nF:\nPUSH 1\nPRINT\nPOP\nRET"
        self.assertEqual(saida_de(texto), "1\n2\n")

    def test_chamadas_aninhadas_voltam_ao_lugar_certo(self):
        texto = (
            "CALL A\n"
            "PUSH 0\nPRINT\n"
            "HALT\n"
            "A:\nPUSH 1\nPRINT\nPOP\nCALL B\nPUSH 3\nPRINT\nPOP\nRET\n"
            "B:\nPUSH 2\nPRINT\nPOP\nRET\n"
        )
        self.assertEqual(saida_de(texto), "1\n2\n3\n0\n")

    def test_ret_sem_chamada(self):
        self.assertEqual(erro_de("RET"), "stack underflow")

    def test_call_com_endereco_numerico(self):
        self.assertEqual(saida_de("CALL 8\nHALT\nPUSH 9\nPRINT\nPOP\nRET"), "9\n")

    def test_print_sem_pop_deixa_valor_no_topo_para_o_ret(self):
        # Prova de que o RET desempilha o topo: com PRINT sem POP, o RET pega o 9.
        self.assertEqual(erro_de("CALL 8\nHALT\nPUSH 9\nPRINT\nRET"), "invalid jump address: 9")


class EntradaTest(unittest.TestCase):
    def test_read_le_inteiros_separados_por_espacos_e_linhas(self):
        texto = "READ\nSTORE a\nREAD\nSTORE b\nLOAD a\nLOAD b\nSUB\nPRINT"
        self.assertEqual(saida_de(texto, entrada="10\n 4\n"), "6\n")

    def test_read_pode_ler_varios_numeros_numa_linha(self):
        self.assertEqual(saida_de("READ\nPRINT\nREAD\nPRINT", entrada="7 8"), "7\n8\n")

    def test_read_sem_mais_entrada(self):
        self.assertEqual(erro_de("READ", entrada=""), "READ: no more input")

    def test_read_de_valor_que_nao_e_inteiro(self):
        self.assertEqual(erro_de("READ", entrada="abc"), "READ: not an integer: abc")

    def test_read_reduz_valor_fora_de_int32(self):
        self.assertEqual(saida_de("READ\nPRINT", entrada="2147483648"), "-2147483648\n")


if __name__ == "__main__":
    unittest.main()
