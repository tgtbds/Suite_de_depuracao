"""Ponto de entrada da Suite de Depuração: inicializa Janela Principal (Dashboard), Tray e monitoramento ADB."""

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
    IS_WINDOWS,
    ensure_user_data_seeded,
    get_adb_path,
    get_commands_config_path,
    get_devices_config_path,
    get_gnirehtet_path,
    get_ico_path,
    get_icon_path,
    get_scrcpy_path,
    get_user_data_dir,
)
from src.ui.device_dialog import DeviceDialog
from src.ui.icon_generator import ensure_all_icons
from src.ui.log_window import LogStore, LogWindow
from src.ui.main_window import MainDashboardWindow
from src.ui.tray_app import TrayApp, load_or_create_tray_icon
from src.ui.wifi_dialog import WifiDialog


class SuiteDepuracaoApplication:
    """Coordena o ciclo de vida entre o Dashboard Principal (CustomTkinter) e o System Tray (pystray)."""

    def __init__(self, start_minimized: bool = False) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.start_minimized = start_minimized
        ensure_user_data_seeded()
        ensure_all_icons()

        self.log_store = LogStore()
        self._setup_logging()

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
        self.root = ctk.CTk(className="suite-depuracao")

        self._wifi_dialog: WifiDialog | None = None
        self._device_dialog: DeviceDialog | None = None
        self._log_window: LogWindow | None = None

        self.main_window = MainDashboardWindow(
            root=self.root,
            config_manager=self.config_manager,
            adb_manager=self.adb_manager,
            command_runner=self.command_runner,
            log_store=self.log_store,
            open_device_dialog_cb=self.open_device_dialog,
            on_refresh_requested_cb=self._trigger_async_refresh,
            on_minimize_to_tray_cb=lambda: self.log_store.append(
                "[UI] Janela principal minimizada para a Bandeja do Sistema."
            ),
            on_exit_requested_cb=self._on_exit_from_window,
        )

        if self.start_minimized:
            self.root.withdraw()

        self.tray_app = TrayApp(
            config_manager=self.config_manager,
            adb_manager=self.adb_manager,
            command_runner=self.command_runner,
            ui_dispatcher=self.dispatch_to_ui,
            open_wifi_dialog_cb=self.open_wifi_dialog,
            open_device_dialog_cb=self.open_device_dialog,
            open_log_window_cb=self.open_log_window,
            on_exit_cb=self._schedule_quit,
            open_main_window_cb=self.open_main_window,
            on_devices_updated_cb=self.main_window.update_devices,
            log_callback=self.log_store.append,
            poll_interval_seconds=3.0,
        )

    def _setup_logging(self) -> None:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        self.log_store.append("Inicializando Suite de Depuração v2.0.0...")
        self.log_store.append(f"Diretório de Dados: {get_user_data_dir()}")
        self.log_store.append(f"ADB: {get_adb_path()}")
        self.log_store.append(f"scrcpy: {get_scrcpy_path()}")
        self.log_store.append(f"gnirehtet: {get_gnirehtet_path()}")
        self.log_store.append(f"Config devices: {get_devices_config_path()}")
        self.log_store.append(f"Config commands: {get_commands_config_path()}")

    def _trigger_async_refresh(self) -> None:
        self.tray_app._async_refresh()

    def _on_exit_from_window(self) -> None:
        self.tray_app.stop()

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

    def open_main_window(self) -> None:
        """Exibe e foca o painel principal ao clicar no ícone da bandeja."""
        self.main_window.show_and_focus()

    def open_wifi_dialog(self, initial_tab: str = "connect") -> None:
        """Abre a aba Conexão Wi-Fi da janela principal ou o diálogo modal auxiliar."""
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

        def _after_saved(_dev: AdbDevice) -> None:
            self.tray_app.refresh_devices(force_menu_update=True)
            self.main_window.update_devices(self.tray_app._devices, force=True)

        self._device_dialog = DeviceDialog(
            master=self.root,
            device=device,
            config_manager=self.config_manager,
            on_saved=_after_saved,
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
        """Inicia o Tray, sincroniza a visualização inicial do Dashboard e roda o loop de eventos."""
        self.tray_app.start_in_background()
        self.main_window.update_devices(self.tray_app._devices, force=True)
        self.root.after(80, self._poll_ui_queue)

        if self_test_seconds is not None and self_test_seconds > 0:
            self.root.after(int(self_test_seconds * 1000), self.tray_app.stop)

        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.tray_app.stop()
        return 0


def run_self_test() -> int:
    """Executa uma verificação completa de integridade dos binários, configurações, ícones, Dashboard UI Contextual v2.0 e System Tray."""
    required_bins = (
        (get_adb_path(), get_scrcpy_path(), get_gnirehtet_path())
        if IS_WINDOWS
        else (get_adb_path(), get_scrcpy_path())
    )
    for bin_path in required_bins:
        if not bin_path.exists():
            print(f"[SELF-TEST FAIL] Binário ausente: {bin_path}", file=sys.stderr)
            return 1
    if not IS_WINDOWS and not get_gnirehtet_path().exists():
        print(f"[SELF-TEST WARN] gnirehtet opcional não encontrado: {get_gnirehtet_path()}", file=sys.stderr)

    app = SuiteDepuracaoApplication(start_minimized=False)
    assert get_icon_path().exists(), "Ícone não foi gerado em assets/icon.png"
    assert get_ico_path().exists(), "Ícone .ico não foi gerado em assets/icon.ico"

    # Valida as 5 pílulas superiores da v2.0
    expected_pills = {"mirror_screen", "webcam_back", "webcam_front", "usb_internet", "__new_wifi__"}
    assert set(app.main_window._pill_buttons.keys()) == expected_pills, (
        f"Pílulas esperadas {expected_pills}, encontradas {set(app.main_window._pill_buttons.keys())}"
    )

    # Valida persistência de webcam_settings e geração de comandos v2.0
    saved_devs = app.config_manager.get_saved_devices()
    for dev_key, entry in saved_devs.items():
        assert "webcam_settings" in entry, f"webcam_settings ausente para {dev_key}"
        ws = entry["webcam_settings"]
        for required_key in ("fps", "resolution", "orientation_mode", "mirrored", "mic_enabled", "torch_enabled"):
            assert required_key in ws, f"Chave {required_key} ausente em webcam_settings de {dev_key}"

    from src.core.config_manager import compute_scrcpy_orientation_flag

    assert compute_scrcpy_orientation_flag("horizontal", True) == "--orientation=flip0"
    assert compute_scrcpy_orientation_flag("horizontal", False) == "--orientation=0"
    assert compute_scrcpy_orientation_flag("portrait", True) == "--orientation=flip270"
    assert compute_scrcpy_orientation_flag("portrait", False) == "--orientation=90"

    spec_back = app.config_manager.build_webcam_command_spec("0085813819", facing="back")
    assert "--camera-facing=back" in spec_back.get("command", spec_back.get("primary_command", ""))

    # Cicla pelos 4 modos contextuais na UI para validar renderização sem erros
    for mode in ("webcam_back", "webcam_front", "usb_internet", "mirror_screen"):
        app.main_window._on_quick_pill_clicked(mode)

    return app.run(self_test_seconds=2.0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Suite de Depuração Android (Dashboard + System Tray)")
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Inicia a aplicação oculta diretamente na bandeja do sistema (usado no autostart do Windows).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Inicia a aplicação por 2 segundos, valida módulos/UI/Tray e encerra com código 0.",
    )
    args, _unknown = parser.parse_known_args()
    if args.self_test:
        return run_self_test()

    app = SuiteDepuracaoApplication(start_minimized=bool(args.minimized))
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
