"""Aplicação System Tray com pystray: ícone dinâmico, menu por dispositivo e ações."""

from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

import pystray
from PIL import Image, ImageDraw
from pystray import Menu as TrayMenu
from pystray import MenuItem as TrayItem

from src.core.adb_manager import AdbDevice, AdbManager
from src.core.command_runner import CommandRunner
from src.core.config_manager import ConfigManager
from src.core.paths import get_config_dir, get_icon_path, open_directory_in_file_manager
from src.ui.icon_generator import ensure_all_icons

logger = logging.getLogger("SuiteDepuracao.TrayApp")


def generate_default_icon(save_path: Path | None = None, size: int = 64) -> Image.Image:
    """Gera um ícone PNG moderno para a Suite de Depuração (estilo Android/Debug Bridge)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Fundo arredondado azul-escuro / ciano
    draw.rounded_rectangle(
        (2, 2, size - 3, size - 3),
        radius=14,
        fill=(18, 28, 45, 255),
        outline=(0, 210, 150, 255),
        width=3,
    )

    # Cabeça estilizada Android em verde neon (#00E699)
    green = (0, 230, 153, 255)
    # Antenas
    draw.line((20, 14, 25, 22), fill=green, width=3)
    draw.line((size - 20, 14, size - 25, 22), fill=green, width=3)
    # Semicírculo / corpo superior
    draw.pieslice((16, 18, size - 16, 46), start=180, end=360, fill=green)
    # Corpo retangular inferior (tela de depuração)
    draw.rounded_rectangle((16, 33, size - 16, 51), radius=5, fill=green)
    # Olhos escuros
    eye_color = (18, 28, 45, 255)
    draw.ellipse((23, 24, 27, 28), fill=eye_color)
    draw.ellipse((size - 27, 24, size - 23, 28), fill=eye_color)
    # Símbolo ">_" de terminal no peito
    draw.line((22, 38, 27, 42), fill=eye_color, width=2)
    draw.line((27, 42, 22, 46), fill=eye_color, width=2)
    draw.line((31, 46, 40, 46), fill=eye_color, width=2)

    if save_path is not None:
        try:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(save_path, format="PNG")
        except Exception as exc:
            logger.warning("Não foi possível salvar ícone em %s: %s", save_path, exc)
    return img


def load_or_create_tray_icon() -> Image.Image:
    """Carrega `assets/icon.png` (gerando pacote completo de ícones se necessário)."""
    ensure_all_icons()
    icon_path = get_icon_path()
    if icon_path.exists():
        try:
            return Image.open(icon_path).convert("RGBA")
        except Exception:
            pass
    return generate_default_icon(save_path=icon_path)


class TrayApp:
    """Gerencia o ícone na Bandeja do Sistema, o menu dinâmico e o polling periódico do ADB."""

    def __init__(
        self,
        config_manager: ConfigManager,
        adb_manager: AdbManager,
        command_runner: CommandRunner,
        ui_dispatcher: Callable[[Callable[[], None]], None],
        open_wifi_dialog_cb: Callable[[str], None],
        open_device_dialog_cb: Callable[[AdbDevice], None],
        open_log_window_cb: Callable[[], None],
        on_exit_cb: Callable[[], None],
        open_main_window_cb: Callable[[], None] | None = None,
        on_devices_updated_cb: Callable[[list[AdbDevice], bool], None] | None = None,
        log_callback: Callable[[str], None] | None = None,
        poll_interval_seconds: float = 3.0,
    ) -> None:
        self.config_manager = config_manager
        self.adb_manager = adb_manager
        self.command_runner = command_runner
        self.ui_dispatcher = ui_dispatcher
        self.open_wifi_dialog_cb = open_wifi_dialog_cb
        self.open_device_dialog_cb = open_device_dialog_cb
        self.open_log_window_cb = open_log_window_cb
        self.on_exit_cb = on_exit_cb
        self.open_main_window_cb = open_main_window_cb
        self.on_devices_updated_cb = on_devices_updated_cb
        self._log_callback = log_callback
        self.poll_interval_seconds = poll_interval_seconds

        self._lock = threading.RLock()
        self._devices: list[AdbDevice] = []
        self._last_signature: tuple[Any, ...] = ()
        self._running = False
        self._icon: pystray.Icon | None = None

    def _emit_log(self, msg: str) -> None:
        logger.info(msg)
        if self._log_callback:
            try:
                self._log_callback(msg)
            except Exception:
                pass

    def get_connected_count(self) -> int:
        with self._lock:
            return sum(1 for d in self._devices if d.is_authorized)

    def get_tooltip_title(self) -> str:
        count = self.get_connected_count()
        return f"Suite de Depuração ({count} conectado(s))"

    def refresh_devices(self, force_menu_update: bool = False) -> list[AdbDevice]:
        """Consulta `adb devices -l` e reconstrói o menu da bandeja se houver alteração."""
        devices = self.adb_manager.list_devices(enrich=True)
        commands = self.config_manager.get_commands()
        sig = (
            tuple((d.serial, d.state, d.connection_type, d.display_name) for d in devices),
            tuple((c.get("id"), c.get("name")) for c in commands),
        )

        with self._lock:
            self._devices = devices
            changed = force_menu_update or (sig != self._last_signature)
            self._last_signature = sig

        if self._icon is not None and changed:
            try:
                self._icon.title = self.get_tooltip_title()
                self._icon.menu = self.build_menu()
                self._icon.update_menu()
            except Exception as exc:
                logger.debug("Aviso ao atualizar menu da bandeja: %s", exc)

        if self.on_devices_updated_cb is not None and changed:
            try:
                self.ui_dispatcher(lambda d=list(devices), f=force_menu_update: self.on_devices_updated_cb(d, f))  # type: ignore[misc]
            except Exception:
                pass
        return devices

    def _make_command_action(
        self,
        cmd_spec: dict[str, Any],
        device: AdbDevice,
    ) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            self._emit_log(f"[Menu] Executando '{cmd_spec.get('name')}' em {device.display_name} ({device.serial})")
            self.command_runner.execute_command(cmd_spec, device)

        return _action

    def _make_rename_action(self, device: AdbDevice) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            self.ui_dispatcher(lambda: self.open_device_dialog_cb(device))

        return _action

    def _make_enable_tcpip_action(self, device: AdbDevice) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            def _worker() -> None:
                self._emit_log(f"[Wi-Fi] Ativando TCP/IP (5555) para {device.display_name} ({device.serial})...")
                ok, msg = self.adb_manager.enable_tcpip_over_usb(device.serial, port=5555)
                self._emit_log(f"[Wi-Fi] Resultado TCP/IP: {msg}")
                self.refresh_devices(force_menu_update=True)
                if self._icon is not None:
                    try:
                        self._icon.notify(msg, "Ativar Wi-Fi (TCP/IP)")
                    except Exception:
                        pass

            threading.Thread(target=_worker, daemon=True).start()

        return _action

    def _make_disconnect_wifi_action(self, device: AdbDevice) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            def _worker() -> None:
                self._emit_log(f"[Wi-Fi] Desconectando {device.serial}...")
                _ok, msg = self.adb_manager.disconnect_wifi(device.serial)
                self._emit_log(f"[Wi-Fi] {msg}")
                self.refresh_devices(force_menu_update=True)

            threading.Thread(target=_worker, daemon=True).start()

        return _action

    def _make_dynamic_mirror_action(self, device: AdbDevice) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            spec = self.config_manager.build_mirror_command_spec(device)
            self._emit_log(f"[Menu] Executando '{spec.get('name')}' em {device.display_name} ({device.serial})")
            self.command_runner.execute_command(spec, device)

        return _action

    def _make_dynamic_webcam_action(self, device: AdbDevice, facing: str) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            spec = self.config_manager.build_webcam_command_spec(device, facing=facing)
            self._emit_log(f"[Menu] Executando '{spec.get('name')}' em {device.display_name} ({device.serial})")
            self.command_runner.execute_command(spec, device)

        return _action

    def _make_start_usb_internet_action(self, device: AdbDevice) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            self._emit_log(f"[Menu] Ligando Internet USB em {device.display_name} ({device.serial})")
            self.command_runner.start_usb_internet(device)

        return _action

    def _make_stop_usb_internet_action(self, device: AdbDevice) -> Callable[[Any, Any], None]:
        def _action(_icon: Any = None, _item: Any = None) -> None:
            self._emit_log(f"[Menu] Desligando Internet USB em {device.display_name} ({device.serial})")
            self.command_runner.stop_usb_internet(device)

        return _action

    def _build_device_submenu(
        self,
        device: AdbDevice,
        commands: list[dict[str, Any]],
    ) -> TrayMenu:
        if not device.is_authorized:
            label = (
                "Autorize a depuração USB/Wi-Fi na tela do celular"
                if device.state == "unauthorized"
                else f"Estado atual: {device.state}"
            )
            return TrayMenu(
                TrayItem(label, lambda _i, _m: None, enabled=False),
                TrayMenu.SEPARATOR,
                TrayItem("Atualizar Estado", lambda _i, _m: self._async_refresh()),
            )

        items: list[Any] = [
            TrayItem("Espelhar Tela", self._make_dynamic_mirror_action(device)),
            TrayItem("Webcam Traseira", self._make_dynamic_webcam_action(device, "back")),
            TrayItem("Webcam Frontal", self._make_dynamic_webcam_action(device, "front")),
            TrayMenu.SEPARATOR,
            TrayItem("Ligar Internet USB", self._make_start_usb_internet_action(device)),
            TrayItem("Desligar Internet USB", self._make_stop_usb_internet_action(device)),
        ]

        # Inclui comandos personalizados adicionais que o usuário tenha adicionado ao commands.json
        builtin_ids = {
            "mirror_screen",
            "webcam_back_no_audio",
            "webcam_front_no_audio",
            "webcam_back_mic",
            "webcam_front_mic",
            "usb_internet",
        }
        custom_cmds = [c for c in commands if str(c.get("id", "")) not in builtin_ids]
        if custom_cmds:
            items.append(TrayMenu.SEPARATOR)
            for cmd in custom_cmds:
                cmd_name = str(cmd.get("name", cmd.get("id", "Comando")))
                items.append(TrayItem(cmd_name, self._make_command_action(cmd, device)))

        items.append(TrayMenu.SEPARATOR)

        if device.is_wifi:
            items.append(TrayItem("Desconectar Wi-Fi", self._make_disconnect_wifi_action(device)))
            items.append(TrayItem("Renomear Aparelho", self._make_rename_action(device)))
        else:
            items.append(TrayItem("Renomear Aparelho", self._make_rename_action(device)))
            items.append(TrayItem("Ativar Wi-Fi (TCP/IP)", self._make_enable_tcpip_action(device)))

        return TrayMenu(*items)

    def build_menu(self) -> TrayMenu:
        """Constrói a estrutura completa do menu da bandeja conforme especificação."""
        with self._lock:
            devices = list(self._devices)
        commands = self.config_manager.get_commands()

        menu_items: list[Any] = [
            TrayItem(
                "Abrir Painel Principal",
                lambda _i, _m: self.ui_dispatcher(self.open_main_window_cb)
                if self.open_main_window_cb
                else None,
                default=True,
            ),
            TrayItem(self.get_tooltip_title(), lambda _i, _m: None, enabled=False),
            TrayMenu.SEPARATOR,
        ]

        if not devices:
            menu_items.append(
                TrayItem("Nenhum dispositivo conectado", lambda _i, _m: None, enabled=False)
            )
        else:
            for dev in devices:
                menu_items.append(
                    TrayItem(dev.menu_label, self._build_device_submenu(dev, commands))
                )

        menu_items.append(TrayMenu.SEPARATOR)

        # Submenu: Conexão Sem Fio
        wifi_menu = TrayMenu(
            TrayItem(
                "Conectar via Wi-Fi (IP:Porta)...",
                lambda _i, _m: self.ui_dispatcher(lambda: self.open_wifi_dialog_cb("connect")),
            ),
            TrayItem(
                "Parear Novo Aparelho Wi-Fi...",
                lambda _i, _m: self.ui_dispatcher(lambda: self.open_wifi_dialog_cb("pair")),
            ),
            TrayItem(
                "Reconectar Últimos Wi-Fi Salvos",
                lambda _i, _m: self._async_reconnect_saved_wifi(),
            ),
        )
        menu_items.append(TrayItem("Conexão Sem Fio", wifi_menu))

        # Submenu: Ferramentas e Configuração
        tools_menu = TrayMenu(
            TrayItem("Atualizar Lista (ADB Devices)", lambda _i, _m: self._async_refresh()),
            TrayItem("Reiniciar Servidor ADB", lambda _i, _m: self._async_restart_adb()),
            TrayItem("Abrir Pasta de Configuração", lambda _i, _m: self._open_config_folder()),
            TrayItem("Recarregar Configurações", lambda _i, _m: self._reload_configurations()),
            TrayItem(
                "Ver Logs",
                lambda _i, _m: self.ui_dispatcher(self.open_log_window_cb),
            ),
        )
        menu_items.append(TrayItem("Ferramentas e Configuração", tools_menu))
        menu_items.append(TrayMenu.SEPARATOR)
        menu_items.append(TrayItem("Sair", lambda _i, _m: self.stop()))

        return TrayMenu(*menu_items)

    def _async_refresh(self) -> None:
        threading.Thread(
            target=lambda: self.refresh_devices(force_menu_update=True),
            daemon=True,
        ).start()

    def _async_reconnect_saved_wifi(self) -> None:
        def _worker() -> None:
            self._emit_log("[Wi-Fi] Reconectando últimos endpoints Wi-Fi salvos...")
            results = self.adb_manager.reconnect_saved_wifi()
            if not results:
                self._emit_log("[Wi-Fi] Nenhum endpoint Wi-Fi salvo em devices.json.")
            for ep, ok, msg in results:
                status = "OK" if ok else "FALHA"
                self._emit_log(f"[Wi-Fi] {ep} -> {status}: {msg}")
            self.refresh_devices(force_menu_update=True)

        threading.Thread(target=_worker, daemon=True).start()

    def _async_restart_adb(self) -> None:
        def _worker() -> None:
            _ok, msg = self.adb_manager.restart_server()
            self._emit_log(f"[ADB] {msg}")
            self.refresh_devices(force_menu_update=True)

        threading.Thread(target=_worker, daemon=True).start()

    def _open_config_folder(self) -> None:
        cfg_dir = get_config_dir()
        self._emit_log(f"[Config] Abrindo pasta de configuração: {cfg_dir}")
        try:
            open_directory_in_file_manager(cfg_dir)
        except Exception as exc:
            self._emit_log(f"[Config] Erro ao abrir pasta: {exc}")

    def _reload_configurations(self) -> None:
        self._emit_log("[Config] Recarregando config/devices.json e config/commands.json...")
        self.config_manager.reload()
        self.refresh_devices(force_menu_update=True)
        self._emit_log("[Config] Configurações recarregadas com sucesso.")

    def _monitor_loop(self) -> None:
        while self._running:
            try:
                self.refresh_devices(force_menu_update=False)
            except Exception as exc:
                logger.debug("Erro no loop de monitoramento ADB: %s", exc)
            time.sleep(self.poll_interval_seconds)

    def start_in_background(self) -> None:
        """Inicia o ícone do `pystray` e a thread de monitoramento periódico."""
        if self._running:
            return
        self._running = True
        icon_img = load_or_create_tray_icon()
        # Faz uma leitura inicial rápida
        try:
            self.refresh_devices(force_menu_update=False)
        except Exception:
            pass

        self._icon = pystray.Icon(
            "SuiteDepuracao",
            icon=icon_img,
            title=self.get_tooltip_title(),
            menu=self.build_menu(),
        )

        def _run_tray_safe() -> None:
            try:
                if self._icon is not None:
                    self._icon.run()
            except Exception as exc:
                self._emit_log(f"[Tray] Aviso ao iniciar bandeja: {exc}")

        threading.Thread(target=self._monitor_loop, daemon=True, name="ADBMonitorThread").start()
        threading.Thread(target=_run_tray_safe, daemon=True, name="PystrayThread").start()
        self._emit_log("[Tray] Suite de Depuração iniciada na Bandeja do Sistema.")

    def stop(self) -> None:
        """Encerra o loop de monitoramento, fecha processos filhos e remove o ícone da bandeja."""
        if not self._running:
            return
        self._running = False
        self._emit_log("[Tray] Encerrando Suite de Depuração...")
        try:
            self.command_runner.terminate_all()
        except Exception:
            pass

        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass

        try:
            self.on_exit_cb()
        except Exception:
            pass
