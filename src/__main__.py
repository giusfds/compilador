"""Permite executar o pacote com ``python -m interpretador``."""

import os
import sys

from .cli import main

try:
    code = main()
except BrokenPipeError:
    # Quem lê a saída fechou o pipe (ex.: "| head -1"). Não é erro do programa:
    # redireciona a saída para /dev/null para o Python não reclamar ao encerrar.
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    code = 1

sys.exit(code)
