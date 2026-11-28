# Suite de Depuração Android (v2.0.0)

[![Licença: MIT](https://img.shields.io/badge/Licen%C3%A7a-MIT-blue.svg)](LICENSE)
[![Plataforma: Windows](https://img.shields.io/badge/Plataforma-Windows%2010%2F11%20(64--bit)-0078D6.svg)](https://github.com/tgtbds/Suite_de_depuracao/releases)
[![Versão: v2.0.0](https://img.shields.io/badge/Release-v2.0.0-success.svg)](https://github.com/tgtbds/Suite_de_depuracao/releases/latest)

Aplicação desktop open-source para Windows com **Painel Principal Contextual (Dashboard CustomTkinter)** integrado à **Bandeja do Sistema (System Tray)**, centralizando o gerenciamento de dispositivos Android via **ADB** (USB e Wi-Fi/mDNS), espelhamento de tela, **Configurador Persistente de Webcam para OBS Studio** via **scrcpy**, e controle de ligação/desligamento de internet reversa USB via **gnirehtet**.

---

## 📥 Download e Instalação (Windows)

Para usuários finais, não é necessário instalar Python nem configurar ferramentas manualmente — o instalador oficial já inclui todas as dependências empacotadas (`scrcpy`, `gnirehtet` e `adb`):

1. Acesse a aba **[Releases do Repositório](https://github.com/tgtbds/Suite_de_depuracao/releases)**.
2. Baixe o instalador da versão mais recente:
   - **[`Setup_SuiteDepuracao_v2.0.0.exe`](https://github.com/tgtbds/Suite_de_depuracao/releases/download/v2.0.0/Setup_SuiteDepuracao_v2.0.0.exe)** *(Recomendado — Interface Contextual v2.0)*
   - *(Versão anterior disponível no histórico de releases: `Setup_SuiteDepuracao_v1.5.0.exe`)*
3. Execute o instalador e siga os passos na tela. O aplicativo criará atalhos no Menu Iniciar e na Área de Trabalho.

---

## ⚙️ Requisitos Mínimos e Preparação do Aparelho Android

### 💻 Requisitos do Computador (PC)
- **Sistema Operacional**: Windows 10 ou **Windows 11** (64-bit).
- **Memória RAM**: Mínimo de **4 GB de RAM** (recomendado **8 GB ou mais** caso utilize em conjunto com o OBS Studio em 1080p/60fps).
- **Espaço em Disco**: Aproximadamente **150 MB** de espaço livre para a instalação completa (já incluindo os binários integrados do `adb`, `scrcpy` e `gnirehtet`).
- **Conectividade**:
  - Porta **USB 2.0 ou 3.0** com cabo de dados (cabos apenas de carregamento não transmitem dados ADB); e/ou
  - Rede **Wi-Fi local** (computador e celular conectados ao mesmo roteador/sub-rede para uso via ADB Wi-Fi).

### 📱 Requisitos do Aparelho Android (Obrigatório)
Para que a **Suite de Depuração** reconheça e controle o seu smartphone ou tablet, **é indispensável preparar o aparelho antes da primeira conexão**:

1. **Versão do Android**:
   - **Android 5.0 (API 21)+** para espelhamento de tela e internet reversa USB (`gnirehtet`).
   - **Android 11+** para pareamento sem fio nativo via código de 6 dígitos (`Depuração por Wi-Fi`) e captura de áudio do dispositivo.
   - **Android 12+** para uso do modo **Webcam nativo** (`--video-source=camera` no `scrcpy`).
2. **Ativar as Opções do Desenvolvedor**:
   - Abra as **Configurações** do aparelho > **Sobre o telefone** (ou *Informações do software*) e toque **7 vezes seguidas** em **Número da versão** (*Build number* / *Versão da MIUI/HyperOS/One UI*) até aparecer a mensagem *"Você agora é um desenvolvedor!"*.
3. **Ativar a Depuração USB e/ou Depuração por Wi-Fi**:
   - Acesse **Configurações** > **Sistema** (ou *Configurações adicionais*) > **Opções do desenvolvedor**.
   - Ative a chave **Depuração USB** (para uso via cabo) e/ou **Depuração por Wi-Fi / Depuração sem fio** (para uso sem cabo).
   - Ao conectar pela primeira vez, marque a caixa **"Sempre permitir a partir deste computador"** na tela do celular e toque em **Permitir**.
   - > **💡 Importante (Variações por Fabricante):** Em alguns aparelhos (como Xiaomi/POCO/Redmi, Realme, OPPO, Vivo ou Samsung), pode ser necessário ativar opções adicionais dentro das *Opções do Desenvolvedor*, como **"Depuração USB (Configurações de segurança)"** (para permitir controle de toque/mouse pelo PC), **"Instalar via USB"** (necessário para o `gnirehtet` instalar o cliente VPN auxiliar) ou **"Desativar monitoramento de permissão"**. **Consulte a documentação oficial do fabricante do seu aparelho** caso o procedimento para habilitar o Modo de Desenvolvedor ou a Depuração USB/Wi-Fi seja diferente no seu modelo.

---

## 🖥️ Capturas de Tela (Interface v2.0.0)

### 1. Painel Principal Contextual (`Dispositivos`, `Webcam OBS` e `Atalhos`)
![Tela Principal da Suite de Depuração](docs/screenshots/SuiteDepuracao_tela%20principal.png)

### 2. Conexão e Pareamento Sem Fio (`ADB Wi-Fi / mDNS`)
![Conexão e Pareamento Wi-Fi](docs/screenshots/SuiteDepuracao_conex%C3%A3o.png)

### 3. Ferramentas do Ambiente e Logs em Tempo Real
![Ferramentas e Logs em Tempo Real](docs/screenshots/SuiteDepuracao_ferramentas%20e%20logs.png)

---

## Sumário

1. [Novidades da Versão 2.0 (Interface Contextual e Configurador Persistente)](#1-novidades-da-versão-20-interface-contextual-e-configurador-persistente)
2. [Persistência de Configurações em `%APPDATA%`](#2-persistência-de-configurações-em-appdata)
3. [Estrutura de Pastas](#3-estrutura-de-pastas)
4. [Modos Contextuais da Aba Dispositivos](#4-modos-contextuais-da-aba-dispositivos)
5. [Como Conectar ou Parear um Aparelho por Wi-Fi](#5-como-conectar-ou-parear-um-aparelho-por-wi-fi)
6. [Como Usar o Celular como Webcam no OBS Studio](#6-como-usar-o-celular-como-webcam-no-obs-studio)
7. [Como Compilar o Executável e o Instalador Windows (Inno Setup)](#7-como-compilar-o-executável-e-o-instalador-windows-inno-setup)
8. [Créditos, Tecnologias e Licenças de Terceiros](#8-créditos-tecnologias-e-licenças-de-terceiros)
9. [Licença do Projeto](#9-licença-do-projeto)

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
Suite_de_depuracao/
├── README.md
├── LICENSE
├── requirements.txt
├── build.bat
├── config\
│   ├── devices.json          # Template inicial de dispositivos com webcam_settings e mirror_settings
│   └── commands.json         # Template inicial de comandos
├── installer\
│   └── SuiteDepuracao.iss    # Script Inno Setup 6 (v2.0.0) com fechamento automático de processos
├── tools\
│   ├── platform-tools\       # adb.exe, AdbWinApi.dll, AdbWinUsbApi.dll (ignorados no Git)
│   ├── scrcpy\               # scrcpy.exe, scrcpy-server e DLLs (ignorados no Git)
│   └── gnirehtet\            # gnirehtet.exe e gnirehtet.apk (ignorados no Git)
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
└── assets\
    ├── icon.ico              # Ícone multi-resolução (16, 32, 48, 256) do executável e instalador
    ├── icon.png              # Ícone da bandeja do sistema
    └── icons\                # Ícones vetoriais renderizados via Pillow para a interface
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

Para compilar localmente a partir do código-fonte:

1. Certifique-se de posicionar os binários nas pastas `tools/platform-tools/`, `tools/scrcpy/` e `tools/gnirehtet/`.
2. Execute na raiz do projeto:

```bat
build.bat
```

O script `build.bat` compila `dist\SuiteDepuracao\SuiteDepuracao.exe` via PyInstaller, copia `config\`, `config_defaults\`, `assets\` e `tools\`, e gera o instalador `installer_output\Setup_SuiteDepuracao_v2.0.0.exe` via **Inno Setup 6 (`ISCC.exe`)**.

---

## 8. Créditos, Tecnologias e Licenças de Terceiros

A **Suite de Depuração** atua como uma interface gráfica e orquestradora de processos para ferramentas consolidadas do ecossistema Android. Agradecemos aos autores e mantenedores dos projetos abaixo:

| Projeto / Componente | Autor / Organização | Licença | Função na Suite de Depuração |
| :--- | :--- | :--- | :--- |
| **[scrcpy](https://github.com/Genymobile/scrcpy)** | Genymobile / Romain Vimont (`@rom1v`) | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) | Espelhamento de tela de baixa latência, modo câmera V4L2/DirectShow/Window para OBS Studio e captura de áudio/microfone. |
| **[gnirehtet](https://github.com/Genymobile/gnirehtet)** | Genymobile / Romain Vimont (`@rom1v`) | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) | Tethering reverso (compartilhamento de internet do PC para o Android via USB sem necessidade de root). |
| **[Android SDK Platform-Tools (`adb`)](https://developer.android.com/tools/releases/platform-tools)** | Google LLC / Android Open Source Project (AOSP) | [Android SDK License](https://developer.android.com/studio/terms) | Comunicação ADB por cabo USB, pareamento sem fio (`adb pair`), conexão TCP/IP (`adb connect`) e envio de intents. |
| **[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)** | Tom Schimansky | [MIT License](https://opensource.org/licenses/MIT) | Interface gráfica moderna em modo escuro para o Painel Principal Contextual e diálogos modais. |
| **[pystray](https://github.com/moses-palmer/pystray)** | Moses Palmér | [LGPLv3](https://www.gnu.org/licenses/lgpl-3.0.html) | Integração e menus dinâmicos na Bandeja do Sistema do Windows (`System Tray`). |
| **[Pillow (PIL Fork)](https://github.com/python-pillow/Pillow)** | Jeffrey A. Clark e contribuidores | [HPND License](https://raw.githubusercontent.com/python-pillow/Pillow/main/LICENSE) | Renderização vetorial dos ícones da interface e geração do `icon.ico` multi-resolução. |
| **[PyInstaller](https://github.com/pyinstaller/pyinstaller)** | PyInstaller Development Team | [GPLv2 + Bootloader Exception](https://pyinstaller.org/en/stable/license.html) | Empacotamento da aplicação Python em executável standalone para Windows. |
| **[Inno Setup](https://jrsoftware.org/isinfo.php)** | Jordan Russell e Martijn Laan | [Inno Setup License](https://jrsoftware.org/files/is/license.txt) | Criação do instalador oficial para Windows (`Setup_SuiteDepuracao_v2.0.0.exe`). |

> **Nota legal:** Os binários de terceiros (`scrcpy`, `gnirehtet` e `adb`) não estão versionados na árvore de código-fonte Git e são empacotados apenas nos instaladores distribuídos nas Releases para conveniência do usuário final, permanecendo integralmente regidos por suas respectivas licenças originais.

---

## 9. Licença do Projeto

O código-fonte original deste projeto é distribuído sob a licença **MIT**. Consulte o arquivo [LICENSE](LICENSE) para mais detalhes.
