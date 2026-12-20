#!/usr/bin/env bash
# Script para executar a Suite de Depuração diretamente pelo Python no Linux
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR=".venv-linux"

if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "[-] Erro: O módulo Python 'tkinter' não está disponível (falta libtk)."
    echo "    No CachyOS / Arch Linux execute:"
    echo "        sudo pacman -S tk"
    echo "    No Ubuntu / Debian execute:"
    echo "        sudo apt install python3-tk"
    exit 1
fi

if [ ! -d "$VENV_DIR" ] || [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[*] Criando ambiente virtual Python Linux ($VENV_DIR)..."
    python3 -m venv --system-site-packages "$VENV_DIR"
    source "$VENV_DIR/bin/activate"
    pip install --upgrade pip
    pip install -r requirements.txt
else
    source "$VENV_DIR/bin/activate"
fi

python3 -m src.main "$@"
