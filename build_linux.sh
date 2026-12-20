#!/usr/bin/env bash
# Script de compilação e empacotamento (.tar.gz) da Suite de Depuração para Linux
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_VERSION="2.0.0"
VENV_DIR=".venv-linux"
PKG_NAME="SuiteDepuracao-v${APP_VERSION}-linux-x86_64"
STAGING_DIR="$SCRIPT_DIR/dist/$PKG_NAME"
OUTPUT_DIR="$SCRIPT_DIR/installer_output"
TAR_PATH="$OUTPUT_DIR/${PKG_NAME}.tar.gz"

DO_INSTALL=false
INSTALL_ARGS=()
for arg in "$@"; do
    case "$arg" in
        --install)
            DO_INSTALL=true
            ;;
        --autostart)
            INSTALL_ARGS+=("--autostart")
            ;;
        -h|--help)
            echo "Uso: ./build_linux.sh [--install] [--autostart]"
            echo "  --install    Instala o pacote gerado em ~/.local/opt/suite-depuracao"
            echo "  --autostart  Ativa início automático minimizado (usar com --install)"
            exit 0
            ;;
    esac
done

echo "=== Suite de Depuração v${APP_VERSION} — Compilação Linux ==="

# 1. Verifica suporte a Tkinter (libtk) antes de compilar
if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "[-] Erro: O módulo Python 'tkinter' não está disponível (falta libtk)."
    echo "    No CachyOS / Arch Linux execute:"
    echo "        sudo pacman -S tk"
    echo "    No Ubuntu / Debian execute:"
    echo "        sudo apt install python3-tk"
    exit 1
fi

# 2. Verifica ferramentas externas
MISSING_PKGS=()
for cmd in adb scrcpy; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        MISSING_PKGS+=("$cmd")
    fi
done
if [ ${#MISSING_PKGS[@]} -gt 0 ]; then
    echo "[!] Aviso: Ferramentas ausentes no sistema: ${MISSING_PKGS[*]}"
    echo "    Recomendado no CachyOS / Arch: sudo pacman -S android-tools scrcpy"
fi
if ! command -v gnirehtet >/dev/null 2>&1; then
    echo "[i] Nota: 'gnirehtet' (opcional, para Internet USB) não encontrado."
    echo "    Para instalar no CachyOS / Arch: paru -S gnirehtet-bin"
fi

# 3. Cria venv Linux separado (preservando eventual .venv Windows) com acesso aos pacotes GI/AppIndicator do sistema
if [ ! -d "$VENV_DIR" ] || [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[*] Criando ambiente virtual Linux ($VENV_DIR)..."
    python3 -m venv --system-site-packages "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

echo "[*] Instalando dependências Python do requirements.txt..."
pip install --upgrade pip
pip install -r requirements.txt pyinstaller

# 4. Compila com PyInstaller
echo "[*] Executando PyInstaller com SuiteDepuracao.spec..."
pyinstaller SuiteDepuracao.spec --noconfirm --clean

if [ ! -f "dist/SuiteDepuracao/SuiteDepuracao" ]; then
    echo "[-] Erro: O executável não foi encontrado em dist/SuiteDepuracao/SuiteDepuracao."
    exit 1
fi
chmod +x "dist/SuiteDepuracao/SuiteDepuracao"

# 5. Monta pacote distribuível (.tar.gz) com install.sh e uninstall.sh
echo "[*] Montando pacote $PKG_NAME..."
rm -rf "$STAGING_DIR"
mkdir -p "$STAGING_DIR/assets" "$OUTPUT_DIR"

cp -a "dist/SuiteDepuracao" "$STAGING_DIR/SuiteDepuracao"
cp -f "assets/icon.png" "$STAGING_DIR/assets/icon.png"
cp -f "installer/linux/install.sh" "$STAGING_DIR/install.sh"
cp -f "installer/linux/uninstall.sh" "$STAGING_DIR/uninstall.sh"
chmod +x "$STAGING_DIR/install.sh" "$STAGING_DIR/uninstall.sh"

cat > "$STAGING_DIR/README-LINUX.txt" <<EOF
Suite de Depuração Android v${APP_VERSION} (Linux x86_64)
=========================================================

Instalação (sem sudo, apenas para o usuário atual):
  ./install.sh

Instalação com início automático minimizado na bandeja:
  ./install.sh --autostart

Desinstalação (preserva configurações em ~/.config/SuiteDepuracao):
  ./uninstall.sh

Desinstalação completa (apaga também configurações e logs):
  ./uninstall.sh --purge

Dependências do sistema recomendadas (CachyOS / Arch):
  sudo pacman -S android-tools scrcpy tk python-gobject libappindicator-gtk3
  paru -S gnirehtet-bin   # opcional, para Internet USB
EOF

echo "[*] Gerando arquivo $TAR_PATH..."
tar -czf "$TAR_PATH" -C "$SCRIPT_DIR/dist" "$PKG_NAME"

echo ""
echo "=========================================================="
echo "[+] Compilação e empacotamento concluídos!"
echo "    Executável: $SCRIPT_DIR/dist/SuiteDepuracao/SuiteDepuracao"
echo "    Pacote:     $TAR_PATH"
echo "=========================================================="

# 6. Instala localmente caso --install tenha sido informado
if [ "$DO_INSTALL" = true ]; then
    echo ""
    "$STAGING_DIR/install.sh" "${INSTALL_ARGS[@]}"
fi
