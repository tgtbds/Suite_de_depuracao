"""Resolução de caminhos e variáveis de ambiente isoladas para desenvolvimento e executável PyInstaller."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """Retorna True se a aplicação estiver rodando empacotada pelo PyInstaller."""
    return getattr(sys, "frozen", False)


def get_base_dir() -> Path:
    """Retorna o diretório raiz da aplicação.

    - No modo congelado (--onedir do PyInstaller): diretório onde está SuiteDepuracao.exe,
      pois config/, assets/ e tools/ são copiados ao lado do executável em dist/SuiteDepuracao/.
      Caso algum recurso esteja dentro de _internal (sys._MEIPASS), os helpers abaixo fazem fallback.
    - No modo de desenvolvimento: diretório raiz do projeto (pai de src/).
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def _resolve_resource(relative_path: str | Path) -> Path:
    """Resolve um caminho relativo priorizando o diretório base e usando sys._MEIPASS como fallback."""
    base = get_base_dir()
    candidate = base / relative_path
    if candidate.exists():
        return candidate
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        meipass_candidate = Path(meipass) / relative_path
        if meipass_candidate.exists():
            return meipass_candidate
    return candidate


def get_config_dir() -> Path:
    """Retorna o diretório de configuração (config/), garantindo sua existência."""
    cfg_dir = get_base_dir() / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir


def get_devices_config_path() -> Path:
    """Retorna o caminho de config/devices.json."""
    return get_config_dir() / "devices.json"


def get_commands_config_path() -> Path:
    """Retorna o caminho de config/commands.json."""
    return get_config_dir() / "commands.json"


def get_logs_dir() -> Path:
    """Retorna o diretório de logs (logs/), garantindo sua existência."""
    logs_dir = get_base_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_assets_dir() -> Path:
    """Retorna o diretório de assets (assets/)."""
    return _resolve_resource("assets")


def get_icon_path() -> Path:
    """Retorna o caminho do ícone da aplicação (assets/icon.png)."""
    return _resolve_resource(Path("assets") / "icon.png")


def get_tools_dir() -> Path:
    """Retorna o diretório tools/."""
    return _resolve_resource("tools")


def get_platform_tools_dir() -> Path:
    """Retorna o diretório tools/platform-tools/."""
    return _resolve_resource(Path("tools") / "platform-tools")


def get_adb_path() -> Path:
    """Retorna o caminho absoluto para tools/platform-tools/adb.exe."""
    return _resolve_resource(Path("tools") / "platform-tools" / "adb.exe")


def get_scrcpy_dir() -> Path:
    """Retorna o diretório tools/scrcpy/."""
    return _resolve_resource(Path("tools") / "scrcpy")


def get_scrcpy_path() -> Path:
    """Retorna o caminho absoluto para tools/scrcpy/scrcpy.exe."""
    return _resolve_resource(Path("tools") / "scrcpy" / "scrcpy.exe")


def get_gnirehtet_dir() -> Path:
    """Retorna o diretório tools/gnirehtet/."""
    return _resolve_resource(Path("tools") / "gnirehtet")


def get_gnirehtet_path() -> Path:
    """Retorna o caminho absoluto para tools/gnirehtet/gnirehtet.exe."""
    return _resolve_resource(Path("tools") / "gnirehtet" / "gnirehtet.exe")


def get_gnirehtet_apk_path() -> Path:
    """Retorna o caminho absoluto para tools/gnirehtet/gnirehtet.apk."""
    return _resolve_resource(Path("tools") / "gnirehtet" / "gnirehtet.apk")


def get_isolated_env() -> dict[str, str]:
    """Constrói o dicionário de variáveis de ambiente isoladas para subprocessos:
    - ADB=<diretório>\\tools\\platform-tools\\adb.exe
    - GNIREHTET_APK=<diretório>\\tools\\gnirehtet\\gnirehtet.apk
    - PATH=<diretório>\\tools\\platform-tools;<PATH atual>
    """
    env = os.environ.copy()
    adb_exe = str(get_adb_path())
    gnirehtet_apk = str(get_gnirehtet_apk_path())
    platform_tools_dir = str(get_platform_tools_dir())

    env["ADB"] = adb_exe
    env["GNIREHTET_APK"] = gnirehtet_apk
    current_path = env.get("PATH", "")
    env["PATH"] = f"{platform_tools_dir}{os.pathsep}{current_path}"
    return env
