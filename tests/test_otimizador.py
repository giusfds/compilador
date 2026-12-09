"""Testes do otimizador.

Três tipos de teste:
1. cada regra isolada produz exatamente o código esperado;
2. os casos de segurança (divisão por zero, salto para o meio de uma janela)
   continuam se comportando igual ao original;
3. propriedade: para programas aleatórios, otimizar nunca muda a saída nem
   o erro, e nunca deixa o programa maior.
"""

import random
import unittest

from interpretador import Instruction, Op, Program, assemble, optimize

from .util import EXEMPLOS, rodar

P = Instruction  # abreviação para deixar as listas legíveis


def otimizado(texto: str) -> list[Instruction]:
    return optimize(assemble(texto)).instructions


class RegrasIsoladasTest(unittest.TestCase):
    def test_r1_dobra_constantes_binarias(self):
        self.assertEqual(otimizado("PUSH 2\nPUSH 3\nADD"), [P(Op.PUSH, 5)])

    def test_r1_respeita_estouro_de_32_bits(self):
        self.assertEqual(
            otimizado("PUSH 2147483647\nPUSH 1\nADD"),
            [P(Op.PUSH, -2147483648)],
        )

    def test_r2_dobra_negacao(self):
        self.assertEqual(otimizado("PUSH 5\nNEG"), [P(Op.PUSH, -5)])

    def test_r3_remove_push_seguido_de_pop(self):
        self.assertEqual(otimizado("PUSH 99\nPOP\nPUSH 1"), [P(Op.PUSH, 1)])

    def test_r4_jz_com_condicao_verdadeira_some(self):
        self.assertEqual(
            otimizado("PUSH 1\nJZ 20\nPUSH 7\nPRINT"),
            [P(Op.PUSH, 7), P(Op.PRINT)],
        )

    def test_r4_jz_com_condicao_falsa_vira_jmp_e_o_resto_some(self):
        # PUSH 0 faz o JZ sempre saltar: vira JMP ALVO. O trecho entre o JMP e o
        # ALVO fica inalcançável (R6) e o JMP passa a ser "salto para o próximo" (R5).
        texto = "PUSH 0\nJZ ALVO\nPUSH 7\nPRINT\nHALT\nALVO:\nPUSH 9\nPRINT"
        self.assertEqual(otimizado(texto), [P(Op.PUSH, 9), P(Op.PRINT)])

    def test_r5_jmp_para_a_proxima_some(self):
        self.assertEqual(otimizado("PUSH 1\nJMP 8\nPRINT"), [P(Op.PUSH, 1), P(Op.PRINT)])

    def test_r6_remove_codigo_inalcancavel(self):
        self.assertEqual(
            otimizado("HALT\nPUSH 1\nPRINT"),
            [P(Op.HALT)],
        )

    def test_programas_com_call_ou_ret_nao_sao_alterados(self):
        # Endereços de retorno são números na pilha: renumerar mudaria o valor lido.
        texto = "PUSH 1\nPOP\nCALL F\nHALT\nF:\nPRINT\nRET"
        programa = assemble(texto)
        self.assertEqual(optimize(programa).instructions, programa.instructions)

    def test_otimizacao_nao_aumenta_o_programa(self):
        programa = assemble("PUSH 1\nPUSH 2\nADD\nPUSH 3\nMUL\nPRINT")
        self.assertLessEqual(len(optimize(programa).instructions), len(programa.instructions))

    def test_otimizar_duas_vezes_nao_muda_nada(self):
        programa = optimize(assemble((EXEMPLOS / "otimizacao" / "o3_desvio_constante.bc").read_text()))
        self.assertEqual(optimize(programa), programa)


class SegurancaTest(unittest.TestCase):
    def test_divisao_por_zero_nao_e_dobrada(self):
        # Se o otimizador calculasse 1/0 na montagem, o erro sumiria ou quebraria.
        texto = "PUSH 1\nPUSH 0\nDIV\nPRINT"
        self.assertIn(P(Op.DIV), otimizado(texto))
        self.assertEqual(rodar(texto, otimizar=True), rodar(texto))
        self.assertEqual(rodar(texto, otimizar=True)[1], "# error: div by zero\n")

    def test_salto_para_o_meio_de_uma_janela_bloqueia_a_dobra(self):
        # O JZ pula direto para o PUSH 20, que é o meio de "PUSH 10; PUSH 20; ADD".
        # Dobrar essa janela faria o salto cair num PUSH 30 que não existia.
        texto = "PUSH 0\nJZ MEIO\nPUSH 10\nMEIO:\nPUSH 20\nADD\nPRINT"
        self.assertEqual(rodar(texto, otimizar=True), rodar(texto))

    def test_salto_para_o_meio_com_caminho_que_nao_pula(self):
        texto = "PUSH 1\nJZ MEIO\nPUSH 10\nMEIO:\nPUSH 20\nADD\nPRINT"
        self.assertEqual(rodar(texto, otimizar=True), rodar(texto))
        self.assertEqual(rodar(texto)[1], "30\n")

    def test_ret_com_endereco_calculado_continua_igual(self):
        # RET salta para 12 = linha 3 (um número empilhado, não um CALL). Sem otimizar: imprime 3.
        texto = "PUSH 7\nPUSH 12\nRET\nPUSH 1\nPUSH 2\nADD\nPRINT"
        self.assertEqual(rodar(texto)[1], "3\n")
        self.assertEqual(rodar(texto, otimizar=True), rodar(texto))

    def test_mensagem_de_endereco_invalido_nao_muda(self):
        texto = "PUSH 0\nJZ 99\nPUSH 1\nPOP\nJMP 99"
        self.assertEqual(rodar(texto)[1], "# error: invalid jump address: 99\n")
        self.assertEqual(rodar(texto, otimizar=True), rodar(texto))

    def test_pop_que_e_alvo_de_salto_nao_e_removido(self):
        texto = "PUSH 5\nJMP ALVO\nPUSH 1\nALVO:\nPOP\nPUSH 2\nPRINT"
        self.assertEqual(rodar(texto, otimizar=True), rodar(texto))


class ExemplosDeOtimizacaoTest(unittest.TestCase):
    """Os exemplos em examples/otimizacao/: mesma saída e menos instruções."""

    def test_todos_reduzem_e_mantem_a_saida(self):
        arquivos = sorted((EXEMPLOS / "otimizacao").glob("*.bc"))
        self.assertGreaterEqual(len(arquivos), 5)
        for arquivo in arquivos:
            with self.subTest(exemplo=arquivo.name):
                texto = arquivo.read_text(encoding="utf-8")
                antes = assemble(texto)
                depois = optimize(antes)
                self.assertLess(len(depois.instructions), len(antes.instructions))
                self.assertEqual(rodar(texto, otimizar=True), rodar(texto))


def programa_aleatorio(rng: random.Random, tamanho: int) -> str:
    """Gera código aleatório com saltos apenas para a frente.

    Sem saltos para trás não há laço infinito, e sem RET não há endereço
    calculado (o otimizador assume que endereços de retorno vêm de CALL).
    """
    linhas = []
    for i in range(tamanho):
        escolha = rng.random()
        if escolha < 0.30:
            linhas.append(f"PUSH {rng.randint(-3, 3)}")
        elif escolha < 0.50:
            linhas.append(rng.choice(["ADD", "SUB", "MUL", "DIV", "MOD", "EQ", "LT", "GE"]))
        elif escolha < 0.56:
            linhas.append(rng.choice(["NEG", "POP", "PRINT"]))
        elif escolha < 0.66:
            alvo = 4 * rng.randint(i + 1, tamanho)  # endereço = 4 × linha
            linhas.append(f"{rng.choice(['JMP', 'JZ', 'JNZ'])} {alvo}")
        elif escolha < 0.70:
            linhas.append(f"STORE v{rng.randint(0, 2)}")
        elif escolha < 0.80:
            linhas.append(f"LOAD v{rng.randint(0, 2)}")
        elif escolha < 0.83:
            linhas.append("HALT")
        else:
            linhas.append(rng.choice(["PUSH 0", "PUSH 1", "PRINT"]))
    return "\n".join(linhas)


class PropriedadeAleatoriaTest(unittest.TestCase):
    def test_otimizar_nunca_muda_saida_nem_erro(self):
        rng = random.Random(1234)  # semente fixa: o teste é reproduzível
        for caso in range(400):
            texto = programa_aleatorio(rng, rng.randint(1, 25))
            with self.subTest(caso=caso, codigo=texto):
                original = rodar(texto)
                otimizado_ = rodar(texto, otimizar=True)
                self.assertEqual(otimizado_, original)

    def test_otimizar_nunca_aumenta_o_tamanho(self):
        rng = random.Random(99)
        for _ in range(300):
            programa: Program = assemble(programa_aleatorio(rng, rng.randint(1, 25)))
            self.assertLessEqual(
                len(optimize(programa).instructions),
                len(programa.instructions),
            )


if __name__ == "__main__":
    unittest.main()
