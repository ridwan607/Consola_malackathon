"""Configuración común de pytest: hace importable el paquete `consola` desde la raíz del repo."""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
