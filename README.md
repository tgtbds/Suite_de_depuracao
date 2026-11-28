# Suite de Depuração Android

Aplicação desktop leve e portátil para Windows que permanece residente na **Bandeja do Sistema (System Tray)**, centralizando o gerenciamento de dispositivos Android via **ADB** (USB e Wi-Fi/mDNS), espelhamento de tela e câmera (Webcam para OBS Studio) via **scrcpy**, e compartilhamento de internet reversa USB via **gnirehtet**.

---

## Sumário

1. [Descrição e Funcionalidades](#1-descrição-e-funcionalidades)
2. [Estrutura de Pastas](#2-estrutura-de-pastas)
3. [Como Iniciar a Aplicação pela Bandeja do Sistema](#3-como-iniciar-a-aplicação-pela-bandeja-do-sistema)
4. [Como Conectar ou Parear um Aparelho por Wi-Fi](#4-como-conectar-ou-parear-um-aparelho-por-wi-fi)
5. [Como Usar o Celular como Webcam no OBS Studio](#5-como-usar-o-celular-como-webcam-no-obs-studio)
6. [Como Adicionar Comandos em `config/commands.json`](#6-como-adicionar-comandos-em-configcommandsjson)
7. [Como Compilar e Atualizar o Executável](#7-como-compilar-e-atualizar-o-executável)

---

## 1. Descrição e Funcionalidades

A **Suite de Depuração** substitui scripts `.bat` avulsos por uma ferramenta única, autocontida e extensível:

- **Monitoramento Automático (USB e Wi-Fi/mDNS)**: Detecta periodicamente dispositivos conectados via `adb devices -l`, identificando estado (`device`, `unauthorized`, `offline`), modelo comercial, serial físico (`ro.serialno`) e tipo de conexão (`USB` ou `Wi-Fi`, incluindo endpoints `IP:porta` e serviços `_adb-tls-connect._tcp`).
- **Nomes Amigáveis e Persistência**: Associa dispositivos em `config/devices.json` pelo serial físico ou identificador, exibindo o nome amigável no menu da bandeja e memorizando o último endpoint Wi-Fi (`last_wifi_endpoint`).
- **Depuração Sem Fio Completa**:
  - **Pareamento Android 11+ (`adb pair`)**: Interface gráfica para inserir `IP:Porta` de pareamento e código de 6 dígitos, seguida de conexão automática.
  - **Conexão Direta (`adb connect`)**: Conexão rápida com pré-preenchimento do último endpoint utilizado.
  - **Ativação TCP/IP via USB (`adb tcpip 5555`)**: Ativa a porta 5555 no dispositivo conectado por USB, descobre automaticamente o IPv4 da interface `wlan0` e conecta via Wi-Fi.
  - **Reconexão Rápida**: Reconecta todos os últimos endpoints Wi-Fi salvos com um clique.
- **Catálogo Dinâmico de Comandos (`config/commands.json`)**:
  - Espelhamento de tela (`scrcpy`).
  - Modo Webcam (câmera traseira ou frontal, 1920x1080, com ou sem microfone).
  - Processos compostos sincronizados (ex.: stream auxiliar de microfone iniciado 2 segundos antes do vídeo e encerrado automaticamente ao fechar a janela de vídeo).
  - Internet reversa USB (`gnirehtet run`) com encerramento automático de instâncias anteriores.
- **100% Portátil e Silenciosa**:
  - Usa binários locais em `tools/` (`adb.exe`, `scrcpy.exe`, `gnirehtet.exe`) com variáveis `ADB`, `GNIREHTET_APK` e `PATH` isoladas, sem depender de Android Studio ou variáveis globais do Windows.
  - Executa todos os processos em segundo plano com `CREATE_NO_WINDOW`, sem abrir janelas pretas de console.

---

## 2. Estrutura de Pastas

```text
D:\Dev\Projetos\Suite de depuração\
├── README.md
├── requirements.txt
├── build.bat
├── config\
│   ├── devices.json          # Dispositivos conhecidos, nomes amigáveis e último IP:porta Wi-Fi
│   └── commands.json         # Catálogo extensível de ações e presets por dispositivo
├── tools\
│   ├── platform-tools\       # adb.exe, AdbWinApi.dll, AdbWinUsbApi.dll
│   ├── scrcpy\               # scrcpy.exe v5.0.1, scrcpy-server e DLLs (SDL3, FFmpeg, etc.)
│   └── gnirehtet\            # gnirehtet.exe (Rust) e gnirehtet.apk
├── src\
│   ├── main.py               # Ponto de entrada, inicialização do Tray e loop de monitoramento
│   ├── core\
│   │   ├── paths.py          # Resolução de caminhos (modo dev vs. executável PyInstaller)
│   │   ├── adb_manager.py    # Descoberta ADB, parser de dispositivos, pair/connect/tcpip
│   │   ├── config_manager.py # Leitura e escrita atômica/segura de devices.json e commands.json
│   │   └── command_runner.py # Interpolação de placeholders e ciclo de vida de processos filhos
│   └── ui\
│       ├── tray_app.py       # Ícone da bandeja e construção dinâmica de menus (pystray)
│       ├── wifi_dialog.py    # Diálogo de conexão e pareamento Wi-Fi (Android 11+)
│       ├── device_dialog.py  # Diálogo para renomear e salvar dispositivo
│       └── log_window.py     # Visualizador de logs e histórico de comandos/erros
├── assets\
│   └── icon.png              # Ícone da aplicação na bandeja do sistema
└── dist\
    └── SuiteDepuracao\
        └── SuiteDepuracao.exe # Executável final portátil gerado pelo build.bat
```

---

## 3. Como Iniciar a Aplicação pela Bandeja do Sistema

### Usando o Executável Portátil (Recomendado)

1. Execute `dist\SuiteDepuracao\SuiteDepuracao.exe` (ou o atalho `SuiteDepuracao.lnk` na raiz do projeto).
2. O ícone da **Suite de Depuração** aparecerá na **Bandeja do Sistema (System Tray)**, próximo ao relógio do Windows.
3. Passe o mouse sobre o ícone para ver o tooltip com a quantidade de dispositivos conectados (`Suite de Depuração (X conectado(s))`).
4. Clique com o **botão direito** no ícone para abrir o menu dinâmico de dispositivos, ações, conexões Wi-Fi e ferramentas.

### Em Modo de Desenvolvimento (Python)

```bat
.venv\Scripts\python.exe src\main.py
```

---

## 4. Como Conectar ou Parear um Aparelho por Wi-Fi

### 4.1. Parear Novo Aparelho (Android 11 ou superior)

1. No celular, acesse **Configurações > Opções do desenvolvedor > Depuração por Wi-Fi** e ative a chave.
2. Toque em **Parear o dispositivo com um código de pareamento**.
3. No menu da bandeja da Suite de Depuração, clique em **Conexão Sem Fio > Parear Novo Aparelho Wi-Fi...**.
4. Informe:
   - **IP:Porta de Pareamento** (ex.: `192.168.1.50:37123`)
   - **Código de Pareamento de 6 dígitos** (ex.: `123456`)
   - **Porta de Conexão/Depuração** (opcionalmente exibida na tela principal de Depuração por Wi-Fi, ex.: `192.168.1.50:41555`)
5. Clique em **Parear e Conectar**. O aparelho aparecerá automaticamente no menu da bandeja.

### 4.2. Conectar via Wi-Fi (`IP:Porta`)

1. No menu da bandeja, clique em **Conexão Sem Fio > Conectar via Wi-Fi (IP:Porta)...**.
2. O campo já virá pré-preenchido com o último endpoint salvo. Ajuste se necessário e clique em **Conectar**.

### 4.3. Ativar Wi-Fi (TCP/IP 5555) a partir do USB

1. Conecte o aparelho por cabo USB e aguarde ele aparecer no menu com a tag `[USB]`.
2. Abra o submenu do aparelho e clique em **Ativar Wi-Fi (TCP/IP)**.
3. A Suite executará `adb tcpip 5555`, descobrirá automaticamente o IP da interface `wlan0` do celular e fará `adb connect <ip>:5555`. Em seguida, você já pode remover o cabo USB.

---

## 5. Como Usar o Celular como Webcam no OBS Studio

1. Clique no ícone da bandeja, selecione o seu aparelho conectado e escolha uma das opções de Webcam:
   - **Webcam — Traseira, sem áudio**
   - **Webcam — Frontal, sem áudio**
   - **Webcam — Traseira com microfone**
   - **Webcam — Frontal com microfone**
2. Uma janela do `scrcpy` em `1920x1080` será aberta com o título `Webcam <Nome do Aparelho> (Traseira)` ou `(Frontal)`.
3. Nos modos **com microfone**, a aplicação inicia primeiro o processo de captura de áudio (`--no-video --audio-source=mic`), aguarda 2 segundos e abre a janela de vídeo (`--no-audio`). Quando você fechar a janela de vídeo, o processo de áudio será encerrado automaticamente.
4. No **OBS Studio**:
   - Adicione uma fonte do tipo **Captura de Janela (Window Capture)**.
   - Selecione a janela `[scrcpy.exe]: Webcam <Nome do Aparelho> ...`.
   - Caso tenha escolhido a opção com microfone, o áudio do celular será reproduzido no dispositivo de saída padrão do Windows (capturado pelo Áudio do Desktop no OBS).

---

## 6. Como Adicionar Comandos em `config/commands.json`

Você pode adicionar, editar ou remover ações a qualquer momento editando `config/commands.json` sem precisar recompilar o executável. Após salvar o arquivo, basta clicar em **Ferramentas e Configuração > Recarregar Configurações** no menu da bandeja.

### Placeholders Suportados

| Placeholder | Valor em Tempo de Execução |
|---|---|
| `{adb}` | Caminho absoluto de `tools/platform-tools/adb.exe` |
| `{scrcpy}` | Caminho absoluto de `tools/scrcpy/scrcpy.exe` |
| `{gnirehtet}` | Caminho absoluto de `tools/gnirehtet/gnirehtet.exe` |
| `{serial}` | Serial atual do dispositivo no ADB (`0085813819`, `192.168.1.50:5555`, etc.) |
| `{device_name}` | Nome amigável configurado para o dispositivo |

### Exemplo de Comando Simples

```json
{
  "id": "espelhar_60fps",
  "name": "Espelhar Tela (60 FPS)",
  "type": "single",
  "command": "\"{scrcpy}\" -s {serial} --max-fps=60 --window-title=\"{device_name}\""
}
```

### Exemplo de Comando Composto (Áudio + Vídeo Vinculados)

```json
{
  "id": "webcam_back_mic",
  "name": "Webcam — Traseira com microfone",
  "type": "composite",
  "background_command": "\"{scrcpy}\" -s {serial} --no-video --audio-source=mic",
  "delay_seconds": 2.0,
  "primary_command": "\"{scrcpy}\" -s {serial} --video-source=camera --camera-facing=back --camera-size=1920x1080 --video-codec=h265 --no-audio --window-title=\"Webcam {device_name} (Traseira)\"",
  "terminate_background_on_primary_exit": true
}
```

---

## 7. Como Compilar e Atualizar o Executável

Para gerar ou atualizar a distribuição portátil em `dist\SuiteDepuracao\SuiteDepuracao.exe`, execute na raiz do projeto:

```bat
build.bat
```

O script `build.bat` realiza automaticamente:
1. Criação/ativação do ambiente virtual `.venv`.
2. Instalação das dependências de `requirements.txt` (`pystray`, `Pillow`, `customtkinter`, `pyinstaller`).
3. Compilação com PyInstaller em modo `--noconsole --onedir --name SuiteDepuracao`.
4. Cópia das pastas `config\`, `assets\` e `tools\` para `dist\SuiteDepuracao\`.
5. Criação de um atalho `SuiteDepuracao.lnk` na raiz do projeto apontando para `dist\SuiteDepuracao\SuiteDepuracao.exe`.
