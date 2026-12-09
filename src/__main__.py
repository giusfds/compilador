import os
import sys

from .cli import principal

try:
    codigo = principal()
except BrokenPipeError:
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    codigo = 1

sys.exit(codigo)
