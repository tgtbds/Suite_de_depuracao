# Suite de Depuração Android (v1.5.0)

Aplicação desktop moderna para Windows com **Painel Principal Unificado (Dashboard CustomTkinter)** integrado à **Bandeja do Sistema (System Tray)**, centralizando o gerenciamento de dispositivos Android via **ADB** (USB e Wi-Fi/mDNS), espelhamento de tela e câmera (Webcam Full HD para OBS Studio) via **scrcpy**, e compartilhamento de internet reversa USB via **gnirehtet**.

---

## Sumário

1. [Descrição e Funcionalidades](#1-descrição-e-funcionalidades)
2. [Persistência de Configurações em `%APPDATA%`](#2-persistência-de-configurações-em-appdata)
3. [Estrutura de Pastas](#3-estrutura-de-pastas)
4. [Como Usar o Painel Principal e a Bandeja do Sistema](#4-como-usar-o-painel-principal-e-a-bandeja-do-sistema)
5. [Como Conectar ou Parear um Aparelho por Wi-Fi](#5-como-conectar-ou-parear-um-aparelho-por-wi-fi)
6. [Como Usar o Celular como Webcam no OBS Studio](#6-como-usar-o-celular-como-webcam-no-obs-studio)
7. [Como Adicionar Comandos em `commands.json`](#7-como-adicionar-comandos-em-commandsjson)
8. [Como Compilar o Executável e o Instalador Windows (Inno Setup)](#8-como-compilar-o-executável-e-o-instalador-windows-inno-setup)

---

## 1. Descrição e Funcionalidades

A **Suite de Depuração v1.5.0** oferece uma experiência visual completa estilo dashboard (inspirada no Smart Connect / KDE Connect) aliada à leveza do System Tray:

- **Janela Principal Unificada (`CustomTkinter`)**:
  - **Aba `Dispositivos`**: Coluna lateral com cards clicáveis dos aparelhos cadastrados (`devices.json`) e detectados ao vivo (`adb devices -l`), badge de status (`● Online [USB]`, `● Online [Wi-Fi]` ou `○ Offline` com último `IP:Porta`), botão rápido **`⟳ Conectar`** de 1 clique em aparelhos offline, botão de renomear (`✎`), barra superior de pílulas de ação rápida (`Espelhar Tela`, `Webcam Traseira`, `Webcam Frontal`, `Webcam + Mic`, `Internet USB`, `+ Novo Wi-Fi`) e grade de cards para todos os comandos de `commands.json`.
  - **Aba `Conexão Wi-Fi`**: Formulários integrados para `adb connect` (com dropdown de aparelhos/IPs salvos), pareamento Android 11+ (`adb pair` + `adb connect`) e botão **Reconectar Todos os Wi-Fi Salvos**.
  - **Aba `Ferramentas & Logs`**: Botões rápidos para reiniciar o servidor ADB, abrir a pasta `%APPDATA%\SuiteDepuracao\config\`, recarregar JSONs, limpar logs e console de diagnóstico em tempo real.
- **Integração Bidirecional com o System Tray**:
  - Fechar a janela principal no botão `X` apenas a oculta (`withdraw`), mantendo o monitoramento ADB e processos filhos ativos na bandeja.
  - Clicar no ícone da bandeja (ou em **"Abrir Painel Principal"**) restaura e foca a janela principal imediatamente.
  - Suporte à flag `--minimized` para iniciar diretamente oculto na bandeja ao ligar o Windows.
- **100% Portátil e Silenciosa**:
  - Usa binários locais em `tools/` (`adb.exe`, `scrcpy.exe`, `gnirehtet.exe`) com variáveis `ADB`, `GNIREHTET_APK` e `PATH` isoladas e `CREATE_NO_WINDOW`.

---

## 2. Persistência de Configurações em `%APPDATA%`

Para permitir a instalação padrão em `C:\Program Files\Suite de Depuração\` sem exigir permissões de administrador ao salvar novos dispositivos ou logs, os arquivos graváveis ficam armazenados em:

```text
%APPDATA%\SuiteDepuracao\
├── config\
│   ├── devices.json          # Dispositivos cadastrados, nomes amigáveis e último IP:Porta Wi-Fi
│   └── commands.json         # Catálogo editável de ações e comandos por dispositivo
└── logs\
    └── suite_depuracao.log   # Histórico de execução e diagnóstico
```

- **Seed e Migração Automática**: Na primeira execução, caso `%APPDATA%\SuiteDepuracao\config\` ainda não possua os arquivos, a aplicação migra automaticamente os arquivos existentes de `config/` do projeto ou copia os templates padrão de `config_defaults/`.

---

## 3. Estrutura de Pastas

```text
D:\Dev\Projetos\Suite de depuração\
├── README.md
├── requirements.txt
├── build.bat
├── config\
│   ├── devices.json          # Template inicial de dispositivos
│   └── commands.json         # Template inicial de comandos
├── installer\
│   └── SuiteDepuracao.iss    # Script Inno Setup 6 para gerar o instalador Windows
├── tools\
│   ├── platform-tools\       # adb.exe, AdbWinApi.dll, AdbWinUsbApi.dll
│   ├── scrcpy\               # scrcpy.exe, scrcpy-server e DLLs
│   └── gnirehtet\            # gnirehtet.exe e gnirehtet.apk
├── src\
│   ├── main.py               # Ponto de entrada (--minimized, --self-test), Dashboard e Tray
│   ├── core\
│   │   ├── paths.py          # Separação entre APP_DIR (somente-leitura) e USER_DATA_DIR (%APPDATA%)
│   │   ├── adb_manager.py    # Descoberta ADB, parser de dispositivos, pair/connect/tcpip
│   │   ├── config_manager.py # Leitura e escrita atômica de devices.json e commands.json
│   │   └── command_runner.py # Interpolação de placeholders e ciclo de vida de processos filhos
│   └── ui\
│       ├── main_window.py    # Janela principal (Dashboard com abas Dispositivos, Wi-Fi e Ferramentas)
│       ├── icon_generator.py # Gerador de ícones PNG em alta resolução e icon.ico multi-resolução
│       ├── tray_app.py       # Ícone da bandeja e menus dinâmicos (pystray)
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
    └── Setup_SuiteDepuracao_v1.5.0.exe # Instalador oficial do Windows gerado pelo Inno Setup
```

---

## 4. Como Usar o Painel Principal e a Bandeja do Sistema

1. Inicie a **Suite de Depuração** pelo Menu Iniciar, Área de Trabalho ou executando `dist\SuiteDepuracao\SuiteDepuracao.exe`.
2. O **Painel Principal** será aberto exibindo seus dispositivos na coluna lateral esquerda e os cards de ação à direita.
3. Para minimizar para a bandeja, clique no botão **`X`** da janela ou em **`Minimizar para Bandeja`** no canto superior direito.
4. Para reabrir o painel a qualquer momento, basta **clicar com o botão esquerdo** no ícone da bandeja do sistema ou escolher **`Abrir Painel Principal`** no menu de contexto.
5. Para encerrar completamente a aplicação (fechando eventuais instâncias abertas de `scrcpy`/`gnirehtet`), clique em **`Sair`** no menu da bandeja ou em **`Encerrar Suite`** na aba `Ferramentas & Logs`.

---

## 5. Como Conectar ou Parear um Aparelho por Wi-Fi

### 5.1. Reconexão Rápida em 1 Clique pelo Card
- Se o aparelho já estiver salvo em `devices.json` com um endpoint Wi-Fi (ex.: `192.168.100.223:38771`) e estiver offline, clique diretamente no botão **`⟳ Conectar`** dentro do card do aparelho.

### 5.2. Parear Novo Aparelho (Android 11+)
1. Abra a aba **`Conexão Wi-Fi`** na janela principal.
2. No celular, ative **Opções do desenvolvedor > Depuração por Wi-Fi** e toque em **Parear o dispositivo com um código de pareamento**.
3. Preencha o **IP:Porta de Pareamento**, o **Código de 6 dígitos** e o **IP:Porta de Depuração** e clique em **`Parear e Conectar`**.

### 5.3. Ativar Wi-Fi (TCP/IP 5555) via Cabo USB
1. Conecte o aparelho via USB.
2. No card do aparelho, clique em **`Ativar Wi-Fi (TCP/IP)`**. A Suite ativará a porta `5555`, descobrirá o IP `wlan0` do aparelho e conectará automaticamente via Wi-Fi.

---

## 6. Como Usar o Celular como Webcam no OBS Studio

1. Selecione seu aparelho na aba **`Dispositivos`** e clique em uma das opções de Webcam (pílulas superiores ou cards principais):
   - **Webcam — Traseira, sem áudio**
   - **Webcam — Frontal, sem áudio**
   - **Webcam — Traseira com microfone**
   - **Webcam — Frontal com microfone**
2. No **OBS Studio**, adicione uma fonte **Captura de Janela (Window Capture)** e selecione a janela `[scrcpy.exe]: Webcam <Nome do Aparelho> ...`.

---

## 7. Como Adicionar Comandos em `commands.json`

Clique em **`Abrir Pasta de Configuração (%APPDATA%)`** na aba **`Ferramentas & Logs`**, edite o arquivo `commands.json` e clique em **`Recarregar Configurações (JSON)`**.

Placeholders suportados: `{adb}`, `{scrcpy}`, `{gnirehtet}`, `{serial}`, `{device_name}`.

---

## 8. Como Compilar o Executável e o Instalador Windows (Inno Setup)

Execute na raiz do projeto:

```bat
build.bat
```

O script `build.bat` executa automaticamente:
1. Criação/ativação da `.venv` e instalação do `requirements.txt`.
2. Geração de todos os ícones em `assets/icons/` e `assets/icon.ico` (16x16, 32x32, 48x48, 256x256).
3. Compilação de `dist\SuiteDepuracao\SuiteDepuracao.exe` via PyInstaller (`--noconsole --onedir --icon=assets/icon.ico`).
4. Cópia de `config\`, `config_defaults\`, `assets\` e `tools\` para `dist\SuiteDepuracao\`.
5. Compilação de `installer\SuiteDepuracao.iss` via **Inno Setup 6 (`ISCC.exe`)**, gerando o instalador `installer_output\Setup_SuiteDepuracao_v1.5.0.exe`.
