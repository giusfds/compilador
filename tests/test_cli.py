"""Testes da linha de comando, executando ``python -m interpretador`` de verdade."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .util import EXEMPLOS, ROOT


def cli(*args: str, entrada: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "interpretador", *args],
        cwd=ROOT,
        input=entrada.encode("utf-8"),
        capture_output=True,
        timeout=30,
    )


def saida(processo: subprocess.CompletedProcess) -> str:
    return processo.stdout.decode("utf-8")


class ExecucaoTest(unittest.TestCase):
    def test_le_programa_da_entrada_padrao(self):
        processo = cli(entrada="PUSH 3\nPUSH 5\nADD\nPRINT\n")
        self.assertEqual((processo.returncode, saida(processo)), (0, "8\n"))

    def test_le_programa_de_arquivo(self):
        processo = cli(str(EXEMPLOS / "05_while.bc"))
        self.assertEqual((processo.returncode, saida(processo)), (0, "5\n4\n3\n2\n1\n"))

    def test_erro_de_execucao_sai_com_codigo_1(self):
        processo = cli(entrada="PUSH 1\nPUSH 0\nDIV\n")
        self.assertEqual((processo.returncode, saida(processo)), (1, "# error: div by zero\n"))

    def test_erro_de_montagem_sai_com_codigo_1(self):
        processo = cli(entrada="FOO\n")
        self.assertEqual(processo.returncode, 1)
        self.assertIn("# error: line 1: unknown instruction 'FOO'", saida(processo))

    def test_read_usa_a_entrada_padrao_quando_o_programa_vem_de_arquivo(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "ler.bc"
            arquivo.write_text("READ\nPRINT\n", encoding="utf-8")
            processo = cli(str(arquivo), entrada="42\n")
        self.assertEqual((processo.returncode, saida(processo)), (0, "42\n"))

    def test_arquivo_com_bom_e_aceito(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "bom.bc"
            arquivo.write_bytes("﻿PUSH 1\nPRINT\n".encode("utf-8"))
            processo = cli(str(arquivo))
        self.assertEqual(saida(processo), "1\n")

    def test_utf8_invalido_gera_erro_controlado(self):
        processo = subprocess.run(
            [sys.executable, "-m", "interpretador"],
            cwd=ROOT,
            input=b"PUSH 1\nPRINT\n# \xff\n",
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(processo.returncode, 1)
        self.assertIn("# error:", saida(processo))
        self.assertNotIn(b"Traceback", processo.stderr)

    def test_pipe_fechado_pelo_leitor_nao_mostra_traceback(self):
        # Simula "| head -1": o leitor pega uma linha e fecha o pipe.
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "muitos.bc"
            arquivo.write_text("PUSH 7\n" + "PRINT\n" * 300000, encoding="utf-8")
            processo = subprocess.Popen(
                [sys.executable, "-m", "interpretador", str(arquivo)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            processo.stdout.readline()
            processo.stdout.close()
            erro = processo.stderr.read()
            processo.stderr.close()
            processo.wait(timeout=30)
        self.assertNotIn(b"Traceback", erro)
        self.assertNotIn(b"Exception ignored", erro)

    def test_arquivo_inexistente(self):
        processo = cli("nao_existe.bc")
        self.assertEqual(processo.returncode, 1)
        self.assertIn("# error:", saida(processo))


class OtimizacaoEListagemTest(unittest.TestCase):
    def test_otimizar_mantem_a_saida(self):
        arquivo = EXEMPLOS / "otimizacao" / "o5_codigo_morto.bc"
        sem = saida(cli(str(arquivo)))
        com = saida(cli("--otimizar", str(arquivo)))
        self.assertEqual(sem, com)

    def test_listar_mostra_instrucoes_e_contagem(self):
        processo = cli("--listar", str(EXEMPLOS / "otimizacao" / "o1_constantes.bc"))
        self.assertEqual(processo.returncode, 0)
        self.assertEqual(saida(processo), "0000  PUSH 2\n0001  PUSH 3\n0002  ADD\n"
                                          "0003  PUSH 4\n0004  MUL\n0005  PRINT\n"
                                          "# 6 instruções\n")

    def test_listar_com_otimizar(self):
        processo = cli("--listar", "--otimizar", str(EXEMPLOS / "otimizacao" / "o1_constantes.bc"))
        self.assertEqual(saida(processo), "0000  PUSH 20\n0001  PRINT\n# 2 instruções\n")

    def test_listar_nao_executa_o_programa(self):
        # Se executasse, a saída conteria apenas "1". Só pode conter a listagem.
        processo = cli("--listar", entrada="PUSH 1\nPRINT\n")
        self.assertEqual(saida(processo), "0000  PUSH 1\n0001  PRINT\n# 2 instruções\n")


if __name__ == "__main__":
    unittest.main()
