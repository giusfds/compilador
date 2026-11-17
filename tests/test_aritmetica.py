"""Testes da aritmética de 32 bits e da leitura de inteiros (literais e READ).

Os valores esperados de números com milhares de dígitos são calculados com
``pow`` módulo 2^32, porque ``int()`` do próprio Python recusa textos longos.
"""

import unittest

from interpretador import arith

from .util import rodar


def resto_de_nove(n: int) -> int:
    """Resto módulo 2^32 do número formado por ``n`` noves: 10^n - 1."""
    return (pow(10, n, 2**32) - 1) % 2**32


class InteiroDecimalTest(unittest.TestCase):
    def test_aceita_so_decimal_ascii(self):
        for valido in ["0", "10", "-5", "+3", "2147483648"]:
            self.assertTrue(arith.is_decimal(valido), valido)

    def test_recusa_outros_formatos(self):
        for invalido in ["", "-", "1_000", "٣", "1e3", " 1", "0x10", "--5"]:
            self.assertFalse(arith.is_decimal(invalido), invalido)

    def test_parse_int32_reduz_ao_intervalo(self):
        self.assertEqual(arith.parse_int32("2147483648"), -2147483648)
        self.assertEqual(arith.parse_int32("-2147483649"), 2147483647)
        self.assertEqual(arith.parse_int32("+7"), 7)

    def test_parse_int32_sem_limite_de_digitos(self):
        for n in [4300, 4301, 5000, 20000]:
            with self.subTest(digitos=n):
                self.assertEqual(arith.parse_int32("9" * n), arith.wrap32(resto_de_nove(n)))
                self.assertEqual(arith.parse_int32("-" + "9" * n), arith.wrap32(-resto_de_nove(n)))


class LiteralGrandeTest(unittest.TestCase):
    def test_push_com_4301_digitos_nao_derruba_o_interpretador(self):
        codigo, saida = rodar("PUSH " + "9" * 4301 + "\nPRINT\n")
        self.assertEqual((codigo, saida), (0, f"{arith.wrap32(resto_de_nove(4301))}\n"))

    def test_endereco_de_salto_grande_demais_e_erro_de_montagem(self):
        codigo, saida = rodar("JMP " + "9" * 5000)
        self.assertEqual(codigo, 1)
        self.assertIn("# error: line 1: address too large", saida)
        self.assertNotIn("Traceback", saida)


class ReadTest(unittest.TestCase):
    def test_read_rejeita_formato_que_nao_e_decimal(self):
        for token in ["1_000", "٣"]:
            with self.subTest(token=token):
                _, saida = rodar("READ\nPRINT", entrada=token)
                self.assertEqual(saida, f"# error: READ: not an integer: {token}\n")

    def test_read_de_inteiro_gigante_e_reduzido(self):
        _, saida = rodar("READ\nPRINT", entrada="9" * 5000)
        self.assertEqual(saida, f"{arith.wrap32(resto_de_nove(5000))}\n")


if __name__ == "__main__":
    unittest.main()
