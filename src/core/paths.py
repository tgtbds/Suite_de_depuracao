"""Resolução de caminhos e variáveis de ambiente isoladas para desenvolvimento, executável PyInstaller e pasta de dados do usuário (Windows/Linux)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

IS_WINDOWS: bool = sys.platform.startswith("win")
LEGACY_PROJECT_CONFIG_DIR = Path(r"D:\Dev\Projetos\Suite de depuração\config")


def is_frozen() -> bool:
    """Retorna True se a aplicação estiver rodando empacotada pelo PyInstaller."""
    return getattr(sys, "frozen", False)


def get_base_dir() -> Path:
    """Retorna o diretório de instalação / bundle da aplicação (APP_DIR).

    - No modo congelado (--onedir do PyInstaller): diretório onde está SuiteDepuracao.exe,
      pois assets/, tools/ e templates de config/ são copiados ao lado do executável.
      Caso algum recurso esteja dentro de _internal (sys._MEIPASS), os helpers abaixo fazem fallback.
    - No modo de desenvolvimento: diretório raiz do projeto (pai de src/).
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def _resolve_resource(relative_path: str | Path) -> Path:
    """Resolve um caminho relativo somente-leitura priorizando o diretório base e usando sys._MEIPASS como fallback."""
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


def get_user_data_dir() -> Path:
    """Retorna o diretório gravável de dados do usuário (%APPDATA%\\SuiteDepuracao no Windows ou ~/.config/SuiteDepuracao no Linux)."""
    if IS_WINDOWS:
        appdata = os.environ.get("APPDATA")
        if appdata:
            user_dir = Path(appdata) / "SuiteDepuracao"
        else:
            user_dir = Path.home() / "AppData" / "Roaming" / "SuiteDepuracao"
    else:
        xdg_config = os.environ.get("XDG_CONFIG_HOME")
        if xdg_config:
            user_dir = Path(xdg_config) / "SuiteDepuracao"
        else:
            user_dir = Path.home() / ".config" / "SuiteDepuracao"
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir


def get_bundled_config_dir() -> Path:
    """Retorna o diretório de templates de configuração empacotados junto à aplicação."""
    defaults_dir = _resolve_resource("config_defaults")
    if defaults_dir.exists():
        return defaults_dir
    return _resolve_resource("config")


def _seed_config_file(filename: str, target_path: Path) -> None:
    """Popula um arquivo de configuração em %APPDATA%\\SuiteDepuracao\\config\\ se ainda não existir.

    Prioridade de origem para migração automática:
    1. Pasta antiga do projeto (D:\\Dev\\Projetos\\Suite de depuração\\config\\<filename>)
    2. Diretório config/ ou config_defaults/ empacotado junto ao app (get_bundled_config_dir())
    """
    if target_path.exists():
        return

    target_path.parent.mkdir(parents=True, exist_ok=True)

    candidates: list[Path] = []
    if IS_WINDOWS and LEGACY_PROJECT_CONFIG_DIR.exists():
        candidates.append(LEGACY_PROJECT_CONFIG_DIR / filename)

    bundled_dir = get_bundled_config_dir()
    candidates.append(bundled_dir / filename)

    base_cfg = get_base_dir() / "config" / filename
    if base_cfg not in candidates:
        candidates.append(base_cfg)

    for src in candidates:
        try:
            if src.exists() and src.resolve() != target_path.resolve():
                shutil.copy2(src, target_path)
                return
        except Exception:
            continue


def ensure_user_data_seeded() -> Path:
    """Garante que %APPDATA%\\SuiteDepuracao\\config\\ e logs\\ existam e migra os JSONs iniciais."""
    user_dir = get_user_data_dir()
    cfg_dir = user_dir / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)

    _seed_config_file("devices.json", cfg_dir / "devices.json")
    _seed_config_file("commands.json", cfg_dir / "commands.json")

    logs_dir = user_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return user_dir


def get_config_dir() -> Path:
    """Retorna o diretório de configuração gravável (%APPDATA%\\SuiteDepuracao\\config\\), garantindo o seed inicial."""
    ensure_user_data_seeded()
    cfg_dir = get_user_data_dir() / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir


def get_devices_config_path() -> Path:
    """Retorna o caminho gravável de config/devices.json em %APPDATA%\\SuiteDepuracao\\config\\."""
    return get_config_dir() / "devices.json"


def get_commands_config_path() -> Path:
    """Retorna o caminho gravável de config/commands.json em %APPDATA%\\SuiteDepuracao\\config\\."""
    return get_config_dir() / "commands.json"


def get_logs_dir() -> Path:
    """Retorna o diretório de logs gravável (%APPDATA%\\SuiteDepuracao\\logs\\), garantindo sua existência."""
    logs_dir = get_user_data_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_assets_dir() -> Path:
    """Retorna o diretório de assets (assets/)."""
    return _resolve_resource("assets")


def get_icons_dir() -> Path:
    """Retorna o diretório de ícones da interface (assets/icons/)."""
    return _resolve_resource(Path("assets") / "icons")


def get_icon_path() -> Path:
    """Retorna o caminho do ícone PNG da aplicação (assets/icon.png)."""
    return _resolve_resource(Path("assets") / "icon.png")


def get_ico_path() -> Path:
    """Retorna o caminho do ícone ICO multi-resolução da aplicação (assets/icon.ico)."""
    return _resolve_resource(Path("assets") / "icon.ico")


def get_tools_dir() -> Path:
    """Retorna o diretório tools/."""
    return _resolve_resource("tools")


def get_platform_tools_dir() -> Path:
    """Retorna o diretório tools/platform-tools/."""
    return _resolve_resource(Path("tools") / "platform-tools")


def get_adb_path() -> Path:
    """Retorna o caminho para o executável ADB (bundle Windows ou binário do sistema no Linux)."""
    if IS_WINDOWS:
        return _resolve_resource(Path("tools") / "platform-tools" / "adb.exe")
    found = shutil.which("adb")
    if found:
        return Path(found)
    return _resolve_resource(Path("tools") / "platform-tools" / "adb")


def get_scrcpy_dir() -> Path:
    """Retorna o diretório tools/scrcpy/."""
    return _resolve_resource(Path("tools") / "scrcpy")


def get_scrcpy_path() -> Path:
    """Retorna o caminho para o executável scrcpy (bundle Windows ou binário do sistema no Linux)."""
    if IS_WINDOWS:
        return _resolve_resource(Path("tools") / "scrcpy" / "scrcpy.exe")
    found = shutil.which("scrcpy")
    if found:
        return Path(found)
    return _resolve_resource(Path("tools") / "scrcpy" / "scrcpy")


def get_gnirehtet_dir() -> Path:
    """Retorna o diretório tools/gnirehtet/."""
    return _resolve_resource(Path("tools") / "gnirehtet")


def get_gnirehtet_path() -> Path:
    """Retorna o caminho para o executável gnirehtet (bundle Windows ou binário do sistema no Linux)."""
    if IS_WINDOWS:
        return _resolve_resource(Path("tools") / "gnirehtet" / "gnirehtet.exe")
    found = shutil.which("gnirehtet")
    if found:
        return Path(found)
    return _resolve_resource(Path("tools") / "gnirehtet" / "gnirehtet")


def get_gnirehtet_apk_path() -> Path:
    """Retorna o caminho para gnirehtet.apk (bundle local ou caminhos padrão do Linux)."""
    bundled = _resolve_resource(Path("tools") / "gnirehtet" / "gnirehtet.apk")
    if bundled.exists() or IS_WINDOWS:
        return bundled
    candidates = (
        get_gnirehtet_path().parent / "gnirehtet.apk",
        Path("/usr/share/gnirehtet/gnirehtet.apk"),
        Path("/usr/lib/gnirehtet/gnirehtet.apk"),
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return bundled


def get_existing_cwd(preferred: Path) -> Path:
    """Retorna um diretório de trabalho existente para subprocessos."""
    if preferred.is_dir():
        return preferred
    base = get_base_dir()
    if base.is_dir():
        return base
    return Path.home()


def open_directory_in_file_manager(path: Path) -> None:
    """Abre um diretório no gerenciador de arquivos nativo do sistema operacional."""
    if IS_WINDOWS:
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def get_isolated_env() -> dict[str, str]:
    """Constrói o dicionário de variáveis de ambiente para subprocessos (Windows e Linux)."""
    env = os.environ.copy()
    if IS_WINDOWS:
        adb_exe = str(get_adb_path())
        gnirehtet_apk = str(get_gnirehtet_apk_path())
        platform_tools_dir = str(get_platform_tools_dir())

        env["ADB"] = adb_exe
        env["GNIREHTET_APK"] = gnirehtet_apk
        current_path = env.get("PATH", "")
        env["PATH"] = f"{platform_tools_dir}{os.pathsep}{current_path}"
        return env

    adb_path = get_adb_path()
    if adb_path.exists():
        env["ADB"] = str(adb_path)
    apk_path = get_gnirehtet_apk_path()
    if apk_path.exists():
        env["GNIREHTET_APK"] = str(apk_path)
    platform_tools_dir = get_platform_tools_dir()
    if (platform_tools_dir / "adb").exists():
        current_path = env.get("PATH", "")
        env["PATH"] = f"{platform_tools_dir}{os.pathsep}{current_path}"
    return env
