"""Ponto de entrada da Suite de Depuração: inicializa Tray, UI loop e monitoramento ADB."""

from __future__ import annotations

import argparse
import logging
import queue
import sys
from pathlib import Path
from typing import Callable

# Garante que o pacote `src` seja importável tanto via `python src/main.py` quanto via `-m src.main`
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import customtkinter as ctk

from src.core.adb_manager import AdbDevice, AdbManager
from src.core.command_runner import CommandRunner
from src.core.config_manager import ConfigManager
from src.core.paths import (
    get_adb_path,
    get_commands_config_path,
    get_devices_config_path,
    get_gnirehtet_path,
    get_icon_path,
    get_scrcpy_path,
)
from src.ui.device_dialog import DeviceDialog
from src.ui.log_window import LogStore, LogWindow
from src.ui.tray_app import TrayApp, load_or_create_tray_icon
from src.ui.wifi_dialog import WifiDialog


class SuiteDepuracaoApplication:
    """Coordena o ciclo de vida entre a thread principal de UI (CustomTkinter) e o System Tray (pystray)."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.log_store = LogStore()
        self._setup_logging()

        # Garante que o ícone exista em assets/icon.png
        load_or_create_tray_icon()

        self.config_manager = ConfigManager()
        self.adb_manager = AdbManager(
            config_manager=self.config_manager,
            log_callback=self.log_store.append,
        )
        self.command_runner = CommandRunner(
            log_callback=self.log_store.append,
        )

        self._ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self._quitting = False
        self.root = ctk.CTk()
        self.root.title("Suite de Depuração")
        self.root.withdraw()  # Janela raiz oculta (aplicação residente na bandeja)

        self._wifi_dialog: WifiDialog | None = None
        self._device_dialog: DeviceDialog | None = None
        self._log_window: LogWindow | None = None

        self.tray_app = TrayApp(
            config_manager=self.config_manager,
            adb_manager=self.adb_manager,
            command_runner=self.command_runner,
            ui_dispatcher=self.dispatch_to_ui,
            open_wifi_dialog_cb=self.open_wifi_dialog,
            open_device_dialog_cb=self.open_device_dialog,
            open_log_window_cb=self.open_log_window,
            on_exit_cb=self._schedule_quit,
            log_callback=self.log_store.append,
            poll_interval_seconds=3.0,
        )

    def _setup_logging(self) -> None:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        self.log_store.append("Inicializando Suite de Depuração...")
        self.log_store.append(f"ADB: {get_adb_path()}")
        self.log_store.append(f"scrcpy: {get_scrcpy_path()}")
        self.log_store.append(f"gnirehtet: {get_gnirehtet_path()}")
        self.log_store.append(f"Config devices: {get_devices_config_path()}")
        self.log_store.append(f"Config commands: {get_commands_config_path()}")

    def dispatch_to_ui(self, callback: Callable[[], None]) -> None:
        """Agenda uma função para ser executada na thread principal do Tkinter."""
        self._ui_queue.put(callback)

    def _poll_ui_queue(self) -> None:
        try:
            while True:
                cb = self._ui_queue.get_nowait()
                try:
                    cb()
                except Exception as exc:
                    self.log_store.append(f"[UI] Erro ao executar ação de interface: {exc}")
        except queue.Empty:
            pass

        if self._quitting:
            return
        try:
            if self.root.winfo_exists():
                self.root.after(80, self._poll_ui_queue)
        except Exception:
            pass

    def open_wifi_dialog(self, initial_tab: str = "connect") -> None:
        if self._wifi_dialog is not None and self._wifi_dialog.winfo_exists():
            self._wifi_dialog.tabview.set(
                "Parear Novo Aparelho (Android 11+)"
                if initial_tab == "pair"
                else "Conectar via Wi-Fi"
            )
            self._wifi_dialog.lift()
            self._wifi_dialog.focus_force()
            return

        self._wifi_dialog = WifiDialog(
            master=self.root,
            adb_manager=self.adb_manager,
            config_manager=self.config_manager,
            initial_tab=initial_tab,
            on_connected=lambda: self.tray_app.refresh_devices(force_menu_update=True),
        )

    def open_device_dialog(self, device: AdbDevice) -> None:
        if self._device_dialog is not None and self._device_dialog.winfo_exists():
            self._device_dialog.destroy()

        self._device_dialog = DeviceDialog(
            master=self.root,
            device=device,
            config_manager=self.config_manager,
            on_saved=lambda _dev: self.tray_app.refresh_devices(force_menu_update=True),
        )

    def open_log_window(self) -> None:
        if self._log_window is not None and self._log_window.winfo_exists():
            self._log_window.lift()
            self._log_window.focus_force()
            return

        self._log_window = LogWindow(master=self.root, log_store=self.log_store)

    def _schedule_quit(self) -> None:
        self.dispatch_to_ui(self._quit_ui)

    def _quit_ui(self) -> None:
        self._quitting = True
        try:
            self.command_runner.terminate_all()
        except Exception:
            pass
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    def run(self, self_test_seconds: float | None = None) -> int:
        """Inicia o Tray e o loop de eventos da interface gráfica."""
        self.tray_app.start_in_background()
        self.root.after(80, self._poll_ui_queue)

        if self_test_seconds is not None and self_test_seconds > 0:
            self.root.after(int(self_test_seconds * 1000), self.tray_app.stop)

        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.tray_app.stop()
        return 0


def run_self_test() -> int:
    """Executa uma verificação completa de integridade dos binários, configurações, UI e System Tray."""
    for bin_path in (get_adb_path(), get_scrcpy_path(), get_gnirehtet_path()):
        if not bin_path.exists():
            print(f"[SELF-TEST FAIL] Binário ausente: {bin_path}", file=sys.stderr)
            return 1

    app = SuiteDepuracaoApplication()
    assert get_icon_path().exists(), "Ícone não foi gerado em assets/icon.png"
    cmds = app.config_manager.get_commands()
    assert len(cmds) >= 6, f"Esperados ao menos 6 presets em commands.json, encontrados {len(cmds)}"
    return app.run(self_test_seconds=2.0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Suite de Depuração Android (System Tray)")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Inicia a aplicação na bandeja por 2 segundos, valida módulos e encerra com código 0.",
    )
    args, _unknown = parser.parse_known_args()
    if args.self_test:
        return run_self_test()

    app = SuiteDepuracaoApplication()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
