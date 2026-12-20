#!/usr/bin/env bash
# Desinstalador de usuário (padrão XDG) para a Suite de Depuração Android no Linux
set -euo pipefail

APP_ID="suite-depuracao"
INSTALL_DIR="$HOME/.local/opt/$APP_ID"
BIN_FILE="$HOME/.local/bin/$APP_ID"
DESKTOP_FILE="$HOME/.local/share/applications/$APP_ID.desktop"
AUTOSTART_FILE="$HOME/.config/autostart/$APP_ID.desktop"
ICON_FILE="$HOME/.local/share/icons/hicolor/64x64/apps/$APP_ID.png"
CONFIG_DIR="$HOME/.config/SuiteDepuracao"

PURGE=false
for arg in "$@"; do
    case "$arg" in
        --purge)
            PURGE=true
            ;;
        -h|--help)
            echo "Uso: ./uninstall.sh [--purge]"
            echo "  --purge  Remove também as configurações e logs em ~/.config/SuiteDepuracao"
            exit 0
            ;;
    esac
done

echo "=== Desinstalando Suite de Depuração Android ==="

if pgrep -x "SuiteDepuracao" >/dev/null 2>&1; then
    echo "[*] Encerrando SuiteDepuracao em execução..."
    pkill -x "SuiteDepuracao" || true
    sleep 1
fi

rm -rf "$INSTALL_DIR" "$BIN_FILE" "$DESKTOP_FILE" "$AUTOSTART_FILE" "$ICON_FILE"

if [ "$PURGE" = true ]; then
    rm -rf "$CONFIG_DIR"
    echo "[+] Configurações removidas: $CONFIG_DIR"
else
    echo "[i] Configurações preservadas em: $CONFIG_DIR (use --purge para removê-las)"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi

echo "[+] Desinstalação concluída."
