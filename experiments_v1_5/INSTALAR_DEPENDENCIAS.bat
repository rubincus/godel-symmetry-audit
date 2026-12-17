@echo off
rem Crea .venv e instala dependencias. RTX serie 50: torch >= 2.7 con CUDA >= 12.8.
setlocal
cd /d "%~dp0"
if not exist .venv (
    py -3 -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
python EJECUTAR_TODO.py --check-only
echo.
echo Listo. Ejecuta:  .venv\Scripts\python EJECUTAR_TODO.py
pause
