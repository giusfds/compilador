"""Exemplos do enunciado (pasta examples/), com as saídas esperadas do PDF."""

import unittest

from .util import EXEMPLOS, rodar

# Saída esperada de cada exemplo, conforme o enunciado.
ESPERADO = {
    "01_let_e_print.bc": "8\n",
    "02_variaveis.bc": "20\n",
    "03_if_else.bc": "1\n",
    "04_funcao_add_com_rotulos.bc": "7\n",
    "05_while.bc": "5\n4\n3\n2\n1\n",
    "06_funcao_com_retorno.bc": "10\n",
}


class ExemplosDoEnunciadoTest(unittest.TestCase):
    def test_saidas_esperadas(self):
        for nome, saida_esperada in ESPERADO.items():
            with self.subTest(exemplo=nome):
                codigo, saida = rodar((EXEMPLOS / nome).read_text(encoding="utf-8"))
                self.assertEqual(codigo, 0)
                self.assertEqual(saida, saida_esperada)

    def test_exemplo4_literal_do_pdf_diverge_documentado(self):
        # Os endereços numéricos do PDF não batem com as posições das instruções.
        # O comportamento é um erro de pilha, documentado em docs/ESPECIFICACAO.md.
        codigo, saida = rodar((EXEMPLOS / "07_pdf_exemplo4_literal.bc").read_text(encoding="utf-8"))
        self.assertEqual(codigo, 1)
        self.assertEqual(saida, "# error: stack underflow\n")


if __name__ == "__main__":
    unittest.main()
