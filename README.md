# Suite de Depuração Android (v2.0.0)

Aplicação desktop moderna para Windows com **Painel Principal Contextual (Dashboard CustomTkinter)** integrado à **Bandeja do Sistema (System Tray)**, centralizando o gerenciamento de dispositivos Android via **ADB** (USB e Wi-Fi/mDNS), espelhamento de tela, **Configurador Persistente de Webcam para OBS Studio** via **scrcpy**, e controle de ligação/desligamento de internet reversa USB via **gnirehtet**.

---

## Sumário

1. [Novidades da Versão 2.0 (Interface Contextual e Configurador Persistente)](#1-novidades-da-versão-20-interface-contextual-e-configurador-persistente)
2. [Persistência de Configurações em `%APPDATA%`](#2-persistência-de-configurações-em-appdata)
3. [Estrutura de Pastas](#3-estrutura-de-pastas)
4. [Modos Contextuais da Aba Dispositivos](#4-modos-contextuais-da-aba-dispositivos)
5. [Como Conectar ou Parear um Aparelho por Wi-Fi](#5-como-conectar-ou-parear-um-aparelho-por-wi-fi)
6. [Como Usar o Celular como Webcam no OBS Studio](#6-como-usar-o-celular-como-webcam-no-obs-studio)
7. [Como Compilar o Executável e o Instalador Windows (Inno Setup)](#7-como-compilar-o-executável-e-o-instalador-windows-inno-setup)

---

## 1. Novidades da Versão 2.0 (Interface Contextual e Configurador Persistente)

A **Suite de Depuração v2.0.0** substitui a antiga grade de 6 blocos estáticos por uma **interface contextual limpa e focada**:

- **Barra Superior com 5 Pílulas Principais**:
  1. **`Espelhar Tela`**: Painel de espelhamento com checkboxes persistentes (`--turn-screen-off`, `--keep-active`, `--no-audio`) e card lateral de atalhos rápidos do `scrcpy`.
  2. **`Webcam Traseira`**: Configurador completo para OBS Studio com seletores de **FPS** (`29.97`, `30`, `60`), **Resolução** (`720p`, `1080p`), **Enquadramento** (`Horizontal`, `Retrato`), **Câmera Espelhada por padrão** (`True`), **Microfone do celular** (`--audio-source=mic`), **Flash/Lanterna** (`--camera-torch`), preview discreto do comando e bloco de atalhos ao vivo da câmera.
  3. **`Webcam Frontal`**: Mesmo configurador inteligente dedicado à câmera frontal (`--camera-facing=front`, sem a opção de flash).
  4. **`Internet USB`**: Painel dedicado ao `gnirehtet` com indicador de status e 2 botões principais: **`▶ Ligar Internet USB`** e **`■ Desligar Internet USB`** (encerra `gnirehtet.exe` no Windows e envia o intent `com.genymobile.gnirehtet.STOP` para fechar a VPN no Android, ideal para gravações offline).
  5. **`+ Novo Wi-Fi`**: Acesso rápido de 1 clique à aba **`Conexão Wi-Fi`** (`adb pair` / `adb connect`).
- **Persistência Automática por Aparelho (`devices.json`)**:
  - Todas as preferências de câmera (`webcam_settings`) e espelhamento (`mirror_settings`) são salvas automaticamente por dispositivo em `%APPDATA%\SuiteDepuracao\config\devices.json` e respeitadas tanto no Painel Principal quanto no menu da Bandeja do Sistema (`System Tray`).
- **Instalador Inteligente (`Setup_SuiteDepuracao_v2.0.0.exe`)**:
  - Encerra automaticamente instâncias abertas de `SuiteDepuracao.exe`, `adb.exe`, `scrcpy.exe` e `gnirehtet.exe` durante a instalação/atualização (`PrepareToInstall`), evitando erros de arquivos bloqueados.

---

## 2. Persistência de Configurações em `%APPDATA%`

Para permitir a instalação padrão em `C:\Program Files\Suite de Depuração\` sem exigir permissões de administrador ao salvar preferências de webcam, novos dispositivos ou logs, os arquivos graváveis ficam armazenados em:

```text
%APPDATA%\SuiteDepuracao\
├── config\
│   ├── devices.json          # Dispositivos cadastrados, nomes amigáveis, IP:Porta Wi-Fi, webcam_settings e mirror_settings
│   └── commands.json         # Catálogo editável de ações e comandos personalizados
└── logs\
    └── suite_depuracao.log   # Histórico de execução e diagnóstico
```

Exemplo de estrutura de `webcam_settings` salva automaticamente por aparelho em `devices.json`:

```json
"webcam_settings": {
  "fps": "30",
  "resolution": "720p",
  "orientation_mode": "horizontal",
  "mirrored": true,
  "mic_enabled": false,
  "torch_enabled": false
}
```

---

## 3. Estrutura de Pastas

```text
D:\Dev\Projetos\Suite de depuração\
├── README.md
├── requirements.txt
├── build.bat
├── config\
│   ├── devices.json          # Template inicial de dispositivos com webcam_settings e mirror_settings
│   └── commands.json         # Template inicial de comandos
├── installer\
│   └── SuiteDepuracao.iss    # Script Inno Setup 6 (v2.0.0) com fechamento automático de processos
├── tools\
│   ├── platform-tools\       # adb.exe, AdbWinApi.dll, AdbWinUsbApi.dll
│   ├── scrcpy\               # scrcpy.exe, scrcpy-server e DLLs
│   └── gnirehtet\            # gnirehtet.exe e gnirehtet.apk
├── src\
│   ├── main.py               # Ponto de entrada (--minimized, --self-test), Dashboard e Tray
│   ├── core\
│   │   ├── paths.py          # Separação entre APP_DIR (somente-leitura) e USER_DATA_DIR (%APPDATA%)
│   │   ├── adb_manager.py    # Descoberta ADB, parser de dispositivos, pair/connect/tcpip
│   │   ├── config_manager.py # Persistência atômica de devices.json, webcam_settings e builders de comandos
│   │   └── command_runner.py # Execução de processos simples, compostos (mic+vídeo) e start/stop gnirehtet
│   └── ui\
│       ├── main_window.py    # Janela principal v2.0 (Painéis Contextuais + Blocos de Atalhos)
│       ├── icon_generator.py # Gerador de ícones PNG e icon.ico multi-resolução
│       ├── tray_app.py       # Ícone da bandeja e menus dinâmicos sincronizados com webcam_settings
│       ├── wifi_dialog.py    # Diálogo modal auxiliar de conexão e pareamento Wi-Fi
│       ├── device_dialog.py  # Diálogo modal para renomear aparelho
│       └── log_window.py     # Buffer thread-safe de logs (LogStore) e janela auxiliar
├── assets\
│   ├── icon.ico              # Ícone multi-resolução (16, 32, 48, 256) do executável e instalador
│   ├── icon.png              # Ícone da bandeja do sistema
│   └── icons\                # Ícones vetoriais renderizados via Pillow para a interface
├── dist\
│   └── SuiteDepuracao\
│       └── SuiteDepuracao.exe # Executável compilado pelo PyInstaller
└── installer_output\
    └── Setup_SuiteDepuracao_v2.0.0.exe # Instalador oficial do Windows gerado pelo Inno Setup
```

---

## 4. Modos Contextuais da Aba Dispositivos

### 4.1. `Espelhar Tela`
- Permite marcar/desmarcar opções salvas por aparelho:
  - `Iniciar com a tela do celular apagada` (`--turn-screen-off`)
  - `Manter celular ativo (não suspender)` (`--keep-active`)
  - `Sem áudio do dispositivo` (`--no-audio`)
- Exibe ao lado o bloco de atalhos rápidos (`Alt + O`, `Alt + Shift + O`, `Alt + R`, `Alt + F`, `Alt + H/B/S`, `Alt + N`, `Alt + P`).

### 4.2. `Webcam Traseira` e `Webcam Frontal`
- **Taxa de Quadros (FPS)**: `29.97`, `30` ou `60` (`--camera-fps`).
- **Resolução**: `720p` (`1280x720`) ou `1080p` (`1920x1080`).
- **Enquadramento**: `Horizontal (Paisagem)` ou `Retrato (Vertical)`.
- **Espelhamento Inicial**: Marcado por padrão (`True`), aplicando espelhamento lateral sem deixar a imagem de ponta-cabeça: `--orientation=flip0` (Horizontal Espelhado), `--orientation=flip270` (Retrato Espelhado), `--orientation=0` (Horizontal Normal) ou `--orientation=90` (Retrato Normal).
- **Microfone do Celular**: Quando ativado, sobe o stream auxiliar `--no-video --audio-source=mic`, aguarda `2.0s`, abre a janela de vídeo da câmera e encerra o áudio automaticamente quando a câmera é fechada.
- **Flash / Lanterna** (somente na `Webcam Traseira`): Adiciona `--camera-torch`.
- Exibe ao lado os atalhos ao vivo da câmera (`Alt + Shift + Setas`, `Alt + Setas`, `Alt + T`, `Alt + Shift + T`, `Alt + W`).

### 4.3. `Internet USB` (`gnirehtet`)
- **`▶ Ligar Internet USB`**: Encerra instâncias anteriores e inicia `gnirehtet run <serial>`.
- **`■ Desligar Internet USB`**: Finaliza `gnirehtet.exe` no Windows e executa `adb -s <serial> shell am start -a com.genymobile.gnirehtet.STOP -n com.genymobile.gnirehtet/.GnirehtetActivity` para encerrar o túnel VPN no Android.

---

## 5. Como Conectar ou Parear um Aparelho por Wi-Fi

1. **Reconexão Rápida em 1 Clique**: Se o aparelho salvo estiver offline, clique em **`⟳ Conectar`** no card lateral ou no cabeçalho do dispositivo.
2. **Parear Novo Aparelho (Android 11+)**: Clique na pílula **`+ Novo Wi-Fi`** (ou na aba **`Conexão Wi-Fi`**), informe o **IP:Porta de Pareamento**, o **Código de 6 dígitos** e o **IP:Porta de Depuração** e clique em **`Parear e Conectar`**.
3. **Ativar Wi-Fi (TCP/IP 5555) via Cabo USB**: Com o celular conectado via USB, clique em **`Ativar Wi-Fi (TCP/IP)`**.

---

## 6. Como Usar o Celular como Webcam no OBS Studio

1. Selecione seu aparelho na aba **`Dispositivos`**, clique na pílula **`Webcam Traseira`** ou **`Webcam Frontal`**, ajuste FPS/Resolução/Orientação/Microfone e clique em **`▶ Iniciar Webcam`**.
2. No **OBS Studio**, adicione uma fonte **Captura de Janela (Window Capture)** e selecione `[scrcpy.exe]: Webcam <Nome do Aparelho> (Traseira/Frontal)`.

---

## 7. Como Compilar o Executável e o Instalador Windows (Inno Setup)

Execute na raiz do projeto:

```bat
build.bat
```

O script `build.bat` compila `dist\SuiteDepuracao\SuiteDepuracao.exe` via PyInstaller, copia `config\`, `config_defaults\`, `assets\` e `tools\`, e gera o instalador `installer_output\Setup_SuiteDepuracao_v2.0.0.exe` via **Inno Setup 6 (`ISCC.exe`)**.
