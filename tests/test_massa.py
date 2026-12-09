"""Massa de testes fornecida com o trabalho (TESTS-1.zip), em tests/massa/.

Cada caso ``inN`` é um programa; ``outN`` é a saída esperada. Os arquivos de
saída não têm a quebra de linha final, então comparamos ignorando espaços
no fim do texto.
"""

import unittest

from .util import MASSA, rodar


class MassaFornecidaTest(unittest.TestCase):
    def test_todos_os_casos(self):
        casos = sorted(p.name[2:] for p in MASSA.glob("in*"))
        self.assertEqual(len(casos), 16, "a massa deveria ter 16 casos")
        for numero in casos:
            with self.subTest(caso=numero):
                programa = (MASSA / f"in{numero}").read_text(encoding="utf-8")
                esperado = (MASSA / f"out{numero}").read_text(encoding="utf-8")
                _, obtido = rodar(programa)
                self.assertEqual(obtido.rstrip(), esperado.rstrip())


if __name__ == "__main__":
    unittest.main()
