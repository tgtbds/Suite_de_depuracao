#!/usr/bin/env bash
# Instalador de usuário (sem sudo, padrão XDG) para a Suite de Depuração Android no Linux
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

APP_ID="suite-depuracao"
INSTALL_DIR="$HOME/.local/opt/$APP_ID"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/64x64/apps"
AUTOSTART_DIR="$HOME/.config/autostart"

ENABLE_AUTOSTART=false
for arg in "$@"; do
    case "$arg" in
        --autostart)
            ENABLE_AUTOSTART=true
            ;;
        -h|--help)
            echo "Uso: ./install.sh [--autostart]"
            echo "  --autostart  Inicia minimizado na bandeja ao fazer login"
            exit 0
            ;;
    esac
done

# Detecta o bundle compilado (extraído do .tar.gz ou direto do repositório)
BUNDLE_DIR=""
if [ -d "$SCRIPT_DIR/SuiteDepuracao" ] && [ -f "$SCRIPT_DIR/SuiteDepuracao/SuiteDepuracao" ]; then
    BUNDLE_DIR="$SCRIPT_DIR/SuiteDepuracao"
elif [ -d "$SCRIPT_DIR/../../dist/SuiteDepuracao" ] && [ -f "$SCRIPT_DIR/../../dist/SuiteDepuracao/SuiteDepuracao" ]; then
    BUNDLE_DIR="$(cd "$SCRIPT_DIR/../../dist/SuiteDepuracao" && pwd)"
else
    echo "[-] Erro: Bundle compilado 'SuiteDepuracao/' não encontrado."
    echo "    Execute primeiro './build_linux.sh' na raiz do projeto."
    exit 1
fi

echo "=== Instalando Suite de Depuração Android (Linux / XDG) ==="

# Encerra instância anterior caso esteja em execução
if pgrep -x "SuiteDepuracao" >/dev/null 2>&1; then
    echo "[*] Encerrando instância anterior em execução..."
    pkill -x "SuiteDepuracao" || true
    sleep 1
fi

# Cria diretórios XDG do usuário
mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$APPS_DIR" "$ICON_DIR"

# Copia o bundle limpo para ~/.local/opt/suite-depuracao
echo "[*] Copiando arquivos para $INSTALL_DIR..."
rm -rf "${INSTALL_DIR:?}"/*
cp -a "$BUNDLE_DIR/." "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/SuiteDepuracao"

# Copia ícone da aplicação
ICON_SRC=""
if [ -f "$SCRIPT_DIR/assets/icon.png" ]; then
    ICON_SRC="$SCRIPT_DIR/assets/icon.png"
elif [ -f "$INSTALL_DIR/_internal/assets/icon.png" ]; then
    ICON_SRC="$INSTALL_DIR/_internal/assets/icon.png"
elif [ -f "$INSTALL_DIR/assets/icon.png" ]; then
    ICON_SRC="$INSTALL_DIR/assets/icon.png"
fi

if [ -n "$ICON_SRC" ]; then
    cp -f "$ICON_SRC" "$ICON_DIR/$APP_ID.png"
    cp -f "$ICON_SRC" "$INSTALL_DIR/icon.png"
fi

# Cria comando wrapper em ~/.local/bin/suite-depuracao
cat > "$BIN_DIR/$APP_ID" <<'EOF'
#!/usr/bin/env bash
exec "$HOME/.local/opt/suite-depuracao/SuiteDepuracao" "$@"
EOF
chmod +x "$BIN_DIR/$APP_ID"

# Cria entrada no menu de aplicativos (.desktop)
DESKTOP_FILE="$APPS_DIR/$APP_ID.desktop"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Suite de Depuração Android
GenericName=Gerenciador ADB e scrcpy
Comment=Gerencia dispositivos Android via ADB, espelhamento, webcam OBS (scrcpy) e internet USB (gnirehtet)
Exec=$INSTALL_DIR/SuiteDepuracao
Icon=$INSTALL_DIR/icon.png
StartupWMClass=suite-depuracao
Terminal=false
Categories=Development;Utility;
Keywords=android;adb;scrcpy;webcam;obs;gnirehtet;
StartupNotify=true
EOF

# Configura autostart opcional (minimizado na bandeja)
if [ "$ENABLE_AUTOSTART" = true ]; then
    mkdir -p "$AUTOSTART_DIR"
    cat > "$AUTOSTART_DIR/$APP_ID.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Suite de Depuração Android
Comment=Inicia a Suite de Depuração minimizada na bandeja do sistema
Exec=$INSTALL_DIR/SuiteDepuracao --minimized
Icon=$INSTALL_DIR/icon.png
Terminal=false
X-GNOME-Autostart-enabled=true
EOF
    echo "[+] Autostart configurado em $AUTOSTART_DIR/$APP_ID.desktop"
fi

# Atualiza caches do ambiente gráfico (GNOME/KDE)
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
elif command -v kbuildsycoca5 >/dev/null 2>&1; then
    kbuildsycoca5 --noincremental >/dev/null 2>&1 || true
fi

# Checa ferramentas externas recomendadas
echo ""
echo "[*] Verificando ferramentas do sistema:"
for cmd in adb scrcpy; do
    if command -v "$cmd" >/dev/null 2>&1; then
        echo "    [OK] $cmd -> $(command -v "$cmd")"
    else
        echo "    [AVISO] $cmd não encontrado. No CachyOS/Arch: sudo pacman -S android-tools scrcpy"
    fi
done
if command -v gnirehtet >/dev/null 2>&1; then
    echo "    [OK] gnirehtet -> $(command -v gnirehtet)"
else
    echo "    [OPCIONAL] gnirehtet não encontrado. Para internet USB: paru -S gnirehtet-bin"
fi

echo ""
echo "=========================================================="
echo "[+] Instalação concluída com sucesso!"
echo "    Programa:       $INSTALL_DIR"
echo "    Comando CLI:    $BIN_DIR/$APP_ID"
echo "    Atalho no menu: $DESKTOP_FILE"
echo "    Configurações:  $HOME/.config/SuiteDepuracao"
echo "    Desinstalar:    ./uninstall.sh (use --purge para apagar configs)"
echo "=========================================================="
