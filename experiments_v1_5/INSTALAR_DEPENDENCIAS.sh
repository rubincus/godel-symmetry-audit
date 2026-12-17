#!/usr/bin/env bash
# Crea .venv e instala dependencias. RTX serie 50: torch >= 2.7 con CUDA >= 12.8.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
python EJECUTAR_TODO.py --check-only
echo "Listo. Ejecuta: .venv/bin/python EJECUTAR_TODO.py"
