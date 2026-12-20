# Guia de Compilação, Empacotamento e Instalação no Linux (CachyOS / Arch / Ubuntu)

A **Suite de Depuração** roda de forma híbrida e nativa no **Windows** e no **Linux** (incluindo KDE Plasma / Wayland).

---

## 1. Pré-requisitos de Sistema

No **CachyOS / Arch Linux**, instale o suporte ao Tkinter e as ferramentas do Android/Tray:

```bash
# 1. Ferramentas Android e scrcpy nativos
sudo pacman -S android-tools scrcpy

# 2. Suporte gráfico (Tkinter e bandeja AppIndicator)
sudo pacman -S tk python-gobject libappindicator-gtk3

# 3. (Opcional) Gnirehtet para internet reversa USB
paru -S gnirehtet-bin
```

> **Nota sobre o Tkinter:** No Arch / CachyOS, o módulo Python `tkinter` exige o pacote `tk` (`libtk8.6.so`).

---

## 2. Compilar o Pacote `.tar.gz` e Instalar

Para compilar o binário nativo com PyInstaller, gerar o pacote distribuível `.tar.gz` (com `install.sh` e `uninstall.sh`) **e já instalar** no seu usuário:

```bash
cd "/mnt/nvme-secundario/Dev/Projetos/Suite de depuração"
./build_linux.sh --install
```

Opções úteis:
- `./build_linux.sh` — apenas compila e gera `installer_output/SuiteDepuracao-v2.0.0-linux-x86_64.tar.gz`.
- `./build_linux.sh --install --autostart` — compila, instala e ativa início automático minimizado na bandeja (`~/.config/autostart/`).

Para instalar a partir de um `.tar.gz` baixado/compilado:
```bash
tar -xzf SuiteDepuracao-v2.0.0-linux-x86_64.tar.gz
cd SuiteDepuracao-v2.0.0-linux-x86_64
./install.sh
```

Para desinstalar:
```bash
./uninstall.sh          # preserva ~/.config/SuiteDepuracao
./uninstall.sh --purge  # remove também configurações e logs
```

---

## 3. Executar em Modo Desenvolvimento

```bash
cd "/mnt/nvme-secundario/Dev/Projetos/Suite de depuração"
./run_linux.sh
```

O script cria automaticamente o ambiente virtual isolado `.venv-linux` (preservando eventual `.venv` do Windows).

---

## 4. Onde Ficam os Arquivos no Linux vs Windows

| O que é | Windows | Linux (padrão XDG, sem `sudo`) |
| :--- | :--- | :--- |
| Programa instalado | `C:\Program Files\Suite de Depuração\` | `~/.local/opt/suite-depuracao/` |
| Executável / comando CLI | `SuiteDepuracao.exe` | `~/.local/bin/suite-depuracao` |
| Atalho no Menu | Menu Iniciar / Área de Trabalho | `~/.local/share/applications/suite-depuracao.desktop` |
| Ícone do Menu | `assets/icon.ico` | `~/.local/share/icons/hicolor/64x64/apps/suite-depuracao.png` |
| Início automático | Pasta Inicializar / Registro | `~/.config/autostart/suite-depuracao.desktop` |
| Configurações e Logs | `%APPDATA%\SuiteDepuracao\` | `~/.config/SuiteDepuracao/` |
| Arquivos temporários | `%TEMP%` | `/tmp` |
| Ferramentas (`adb`, `scrcpy`, `gnirehtet`) | `.exe` empacotados em `tools/` | Binários nativos do sistema (`/usr/bin/...`) |
