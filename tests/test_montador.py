"""Testes do montador: sintaxe, rótulos, comentários e mensagens de erro."""

import unittest

from interpretador import Instruction, Op, assemble
from interpretador.errors import AssemblyError

from .util import rodar


class SintaxeTest(unittest.TestCase):
    def test_instrucoes_sem_diferenciar_maiusculas(self):
        programa = assemble("push 3\nAdd\nprint")
        self.assertEqual(
            programa.instructions,
            [Instruction(Op.PUSH, 3), Instruction(Op.ADD), Instruction(Op.PRINT)],
        )

    def test_comentarios_e_linhas_vazias_sao_ignorados(self):
        texto = "# cabeçalho\n\n   PUSH 1   # empilha 1\n\t\nPRINT\n# fim"
        self.assertEqual(
            assemble(texto).instructions,
            [Instruction(Op.PUSH, 1), Instruction(Op.PRINT)],
        )

    def test_separador_unicode_nao_quebra_linha(self):
        # U+2028 não é fim de linha: depois do '#' tudo é comentário até o \n.
        codigo, saida = rodar("PUSH 1\nPRINT # comentario PUSH 2\nPRINT\n")
        self.assertEqual((codigo, saida), (0, "1\n1\n"))

    def test_fim_de_linha_windows_e_aceito(self):
        codigo, saida = rodar("PUSH 1\r\nPRINT\r\n")
        self.assertEqual((codigo, saida), (0, "1\n"))

    def test_literal_fora_de_int32_e_reduzido(self):
        self.assertEqual(assemble("PUSH 2147483648").instructions[0].arg, -2147483648)

    def test_literal_negativo(self):
        self.assertEqual(assemble("PUSH -5").instructions[0].arg, -5)


class RotulosTest(unittest.TestCase):
    def test_rotulo_com_dois_pontos(self):
        programa = assemble("JMP FIM\nPUSH 1\nFIM:\nHALT")
        # FIM está na linha 2 (contando do 0): endereço 4 × 2.
        self.assertEqual(programa.instructions[0], Instruction(Op.JMP, 8))

    def test_rotulo_com_palavra_label(self):
        programa = assemble("JMP FIM\nPUSH 1\nLABEL FIM\nHALT")
        self.assertEqual(programa.instructions[0], Instruction(Op.JMP, 8))

    def test_rotulo_e_instrucao_na_mesma_linha(self):
        programa = assemble("JMP INICIO\nINICIO: PUSH 7\nPRINT")
        self.assertEqual(programa.instructions[0], Instruction(Op.JMP, 4))
        self.assertEqual(programa.instructions[1], Instruction(Op.PUSH, 7))

    def test_rotulo_no_fim_aponta_para_o_tamanho_do_programa(self):
        programa = assemble("JMP FIM\nPUSH 1\nFIM:")
        self.assertEqual(programa.instructions[0], Instruction(Op.JMP, 8))
        self.assertEqual(len(programa.instructions), 2)

    def test_linhas_de_rotulo_e_comentario_contam_no_endereco(self):
        programa = assemble("A:\n# nada\nB:\nPUSH 1\nJMP A\nJMP B")
        self.assertEqual(programa.instructions[1], Instruction(Op.JMP, 0))
        self.assertEqual(programa.instructions[2], Instruction(Op.JMP, 8))
        self.assertEqual(programa.lines, [3, 4, 5])

    def test_endereco_numerico_fica_como_esta(self):
        self.assertEqual(assemble("JMP 7").instructions[0], Instruction(Op.JMP, 7))


class ErrosDeMontagemTest(unittest.TestCase):
    def assertErro(self, texto: str, trecho: str) -> None:
        with self.assertRaises(AssemblyError) as contexto:
            assemble(texto)
        self.assertIn(trecho, str(contexto.exception))

    def test_instrucao_desconhecida(self):
        self.assertErro("PUSH 1\nFOO", "unknown instruction 'FOO'")

    def test_nome_com_letra_nao_ascii_nao_e_aceito(self):
        # 'ſ'.upper() == 'S', então sem a checagem ASCII "PUſH" virava PUSH.
        self.assertErro("PUſH 3", "unknown instruction 'PUſH'")

    def test_operando_faltando(self):
        self.assertErro("PUSH", "expects exactly one operand")

    def test_operando_sobrando(self):
        self.assertErro("ADD 3", "takes no operand")

    def test_push_com_nome(self):
        self.assertErro("PUSH abc", "expects an integer")

    def test_rotulo_indefinido(self):
        self.assertErro("JMP NAO_EXISTE", "undefined label 'NAO_EXISTE'")

    def test_rotulo_definido_duas_vezes(self):
        self.assertErro("X:\nPUSH 1\nX:\nHALT", "defined twice")

    def test_label_sem_nome(self):
        self.assertErro("LABEL", "expected 'LABEL name'")

    def test_nome_de_variavel_invalido(self):
        self.assertErro("STORE 1x", "invalid name '1x'")

    def test_erro_informa_a_linha(self):
        self.assertErro("PUSH 1\nPUSH 2\nFOO", "line 3")


if __name__ == "__main__":
    unittest.main()
