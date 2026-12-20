"""Janela Principal Unificada v2.0 (Dashboard CustomTkinter Contextual) integrada ao System Tray."""

from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from typing import Any, Callable

import customtkinter as ctk
from PIL import Image

from src.core.adb_manager import AdbDevice, AdbManager
from src.core.command_runner import CommandRunner
from src.core.config_manager import ConfigManager
from src.core.paths import (
    IS_WINDOWS,
    get_config_dir,
    get_ico_path,
    get_icon_path,
    get_icons_dir,
    open_directory_in_file_manager,
)
from src.ui.icon_generator import ensure_all_icons
from src.ui.log_window import LogStore

# Paleta de cores inspirada na especificação e nas imagens de referência (Smart Connect Dark)
BG_MAIN = "#0D1017"
BG_PANEL = "#14171D"
BG_CARD = "#1E222B"
BG_CARD_SELECTED = "#232936"
BG_PILL = "#262B36"
BG_PILL_HOVER = "#323947"
BORDER_SUBTLE = "#2D3340"
BORDER_ACTIVE = "#3B82F6"
ACCENT_BLUE = "#3B82F6"
ACCENT_BLUE_HOVER = "#2563EB"
CONNECT_PILL_BG = "#A8C7FA"
CONNECT_PILL_HOVER = "#8AB4F8"
CONNECT_PILL_TEXT = "#0B192C"
STATUS_GREEN = "#22C55E"
STATUS_OFFLINE = "#64748B"
DANGER_RED = "#991B1B"
DANGER_RED_HOVER = "#B91C1C"
TEXT_PRIMARY = "#F1F5F9"
TEXT_MUTED = "#94A3B8"


class MainDashboardWindow:
    """Controla a janela principal `ctk.CTk` com abas Dispositivos (Modos Contextuais v2.0), Conexão Wi-Fi e Ferramentas & Logs."""

    def __init__(
        self,
        root: ctk.CTk,
        config_manager: ConfigManager,
        adb_manager: AdbManager,
        command_runner: CommandRunner,
        log_store: LogStore,
        open_device_dialog_cb: Callable[[AdbDevice], None],
        on_refresh_requested_cb: Callable[[], None],
        on_minimize_to_tray_cb: Callable[[], None],
        on_exit_requested_cb: Callable[[], None],
    ) -> None:
        self.root = root
        self.config_manager = config_manager
        self.adb_manager = adb_manager
        self.command_runner = command_runner
        self.log_store = log_store
        self.open_device_dialog_cb = open_device_dialog_cb
        self.on_refresh_requested_cb = on_refresh_requested_cb
        self.on_minimize_to_tray_cb = on_minimize_to_tray_cb
        self.on_exit_requested_cb = on_exit_requested_cb

        ensure_all_icons()
        self._icon_cache: dict[tuple[str, int, int], ctk.CTkImage] = {}

        self._connected_devices: list[AdbDevice] = []
        self._selected_device_key: str | None = None
        self._active_tab: str = "devices"
        # Modos contextuais da aba Dispositivos: 'mirror_screen', 'webcam_back', 'webcam_front', 'usb_internet'
        self._selected_context_mode: str = "mirror_screen"
        self._pill_buttons: dict[str, ctk.CTkButton] = {}
        self._last_render_signature: Any = None
        self._pending_log_lines: list[str] = []
        self._pending_log_lock = threading.Lock()
        self._log_flush_scheduled: bool = False
        self._logs_has_placeholder: bool = False

        self._configure_root_window()
        self._build_layout()
        self.log_store.add_listener(self._on_new_log_threadsafe)

    def _configure_root_window(self) -> None:
        self.root.title("Suite de Depuração v2.0")
        self.root.geometry("1150x740")
        self.root.minsize(980, 640)
        self.root.configure(fg_color=BG_MAIN)

        if IS_WINDOWS:
            ico_path = get_ico_path()
            if ico_path.exists():
                try:
                    self.root.iconbitmap(default=str(ico_path))
                except Exception:
                    pass
        else:
            png_path = get_icon_path()
            if png_path.exists():
                try:
                    self._window_icon_photo = tk.PhotoImage(file=str(png_path))
                    self.root.iconphoto(True, self._window_icon_photo)
                except Exception:
                    pass

        # Fechar no X apenas oculta para a bandeja
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

    def _get_icon(self, name: str, size: tuple[int, int] = (20, 20)) -> ctk.CTkImage | None:
        key = (name, size[0], size[1])
        if key in self._icon_cache:
            return self._icon_cache[key]
        path = get_icons_dir() / f"{name}.png"
        if not path.exists():
            return None
        try:
            pil_img = Image.open(path).convert("RGBA")
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=size)
            self._icon_cache[key] = ctk_img
            return ctk_img
        except Exception:
            return None

    def _build_layout(self) -> None:
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        # 1. Cabeçalho Superior (Header)
        self.header_frame = ctk.CTkFrame(
            self.root,
            fg_color=BG_PANEL,
            corner_radius=0,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.header_frame.grid(row=0, column=0, sticky="ew")
        self.header_frame.grid_columnconfigure(1, weight=1)

        # Bloco Esquerdo: Logo + Título + Subtítulo em tempo real
        brand_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        brand_frame.grid(row=0, column=0, sticky="w", padx=(18, 12), pady=10)

        logo_icon = self._get_icon("smartphone", size=(26, 26))
        ctk.CTkLabel(
            brand_frame,
            text="  Suite de Depuração",
            image=logo_icon,
            compound="left",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).grid(row=0, column=0, sticky="w")

        self.subtitle_label = ctk.CTkLabel(
            brand_frame,
            text="0 dispositivo(s) conectado(s)",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", padx=(4, 0))

        # Bloco Central: Navegação por Abas Superiores Claras
        nav_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        nav_frame.grid(row=0, column=1, pady=10)

        self.nav_btn_devices = ctk.CTkButton(
            nav_frame,
            text="Dispositivos",
            image=self._get_icon("smartphone", (18, 18)),
            compound="left",
            width=140,
            height=36,
            corner_radius=18,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self.switch_tab("devices"),
        )
        self.nav_btn_devices.grid(row=0, column=0, padx=6)

        self.nav_btn_wifi = ctk.CTkButton(
            nav_frame,
            text="Conexão Wi-Fi",
            image=self._get_icon("wifi", (18, 18)),
            compound="left",
            width=150,
            height=36,
            corner_radius=18,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self.switch_tab("wifi"),
        )
        self.nav_btn_wifi.grid(row=0, column=1, padx=6)

        self.nav_btn_tools = ctk.CTkButton(
            nav_frame,
            text="Ferramentas & Logs",
            image=self._get_icon("terminal", (18, 18)),
            compound="left",
            width=175,
            height=36,
            corner_radius=18,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self.switch_tab("tools"),
        )
        self.nav_btn_tools.grid(row=0, column=2, padx=6)

        # Bloco Direito: Ações Rápidas Globais
        actions_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        actions_frame.grid(row=0, column=2, sticky="e", padx=(12, 18), pady=10)

        self.btn_refresh_adb = ctk.CTkButton(
            actions_frame,
            text="Atualizar ADB",
            image=self._get_icon("refresh", (16, 16)),
            compound="left",
            width=130,
            height=32,
            corner_radius=16,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_manual_refresh,
        )
        self.btn_refresh_adb.grid(row=0, column=0, padx=(0, 8))

        self.btn_hide_tray = ctk.CTkButton(
            actions_frame,
            text="Minimizar para Bandeja",
            width=165,
            height=32,
            corner_radius=16,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(size=12),
            command=self.hide_to_tray,
        )
        self.btn_hide_tray.grid(row=0, column=1)

        # 2. Container Principal de Páginas
        self.pages_container = ctk.CTkFrame(self.root, fg_color=BG_MAIN, corner_radius=0)
        self.pages_container.grid(row=1, column=0, sticky="nsew")
        self.pages_container.grid_columnconfigure(0, weight=1)
        self.pages_container.grid_rowconfigure(0, weight=1)

        self.page_devices = ctk.CTkFrame(self.pages_container, fg_color=BG_MAIN, corner_radius=0)
        self.page_wifi = ctk.CTkFrame(self.pages_container, fg_color=BG_MAIN, corner_radius=0)
        self.page_tools = ctk.CTkFrame(self.pages_container, fg_color=BG_MAIN, corner_radius=0)

        for page in (self.page_devices, self.page_wifi, self.page_tools):
            page.grid(row=0, column=0, sticky="nsew")

        self._build_devices_page()
        self._build_wifi_page()
        self._build_tools_page()

        self.switch_tab("devices")

    # =========================================================================
    # ABA 1: DISPOSITIVOS (v2.0 — Interface Contextual acionada pelas 5 Pílulas)
    # =========================================================================
    def _build_devices_page(self) -> None:
        self.page_devices.grid_columnconfigure(0, weight=0, minsize=310)
        self.page_devices.grid_columnconfigure(1, weight=1)
        self.page_devices.grid_rowconfigure(0, weight=1)

        # Coluna Esquerda: Lista de Cards dos Aparelhos Cadastrados e Detectados + Botão "+"
        left_wrapper = ctk.CTkFrame(self.page_devices, fg_color="transparent")
        left_wrapper.grid(row=0, column=0, sticky="nsew", padx=(18, 8), pady=16)
        left_wrapper.grid_columnconfigure(0, weight=1)
        left_wrapper.grid_rowconfigure(0, weight=1)

        self.sidebar_scroll = ctk.CTkScrollableFrame(
            left_wrapper,
            width=285,
            fg_color="transparent",
            corner_radius=12,
        )
        self.sidebar_scroll.grid(row=0, column=0, sticky="nsew")
        self.sidebar_scroll.grid_columnconfigure(0, weight=1)

        # Painel Direito: Barra de 5 Pílulas Superiores + Painel Contextual do Modo Selecionado
        right_panel = ctk.CTkFrame(self.page_devices, fg_color="transparent")
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 18), pady=16)
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(2, weight=1)

        # Barra Superior com apenas as 5 Pílulas Principais (sem "Webcam + Mic")
        self.pills_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        self.pills_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        pills_spec = [
            ("Espelhar Tela", "screen", "mirror_screen"),
            ("Webcam Traseira", "camera", "webcam_back"),
            ("Webcam Frontal", "camera", "webcam_front"),
            ("Internet USB", "usb", "usb_internet"),
            ("+ Novo Wi-Fi", "wifi", "__new_wifi__"),
        ]
        self._pill_buttons.clear()
        for idx, (label, icon_name, mode_id) in enumerate(pills_spec):
            self.pills_frame.grid_columnconfigure(idx, weight=1)
            btn = ctk.CTkButton(
                self.pills_frame,
                text=label,
                image=self._get_icon(icon_name, (18, 18)),
                compound="left",
                height=44,
                corner_radius=16,
                fg_color=BG_PILL,
                hover_color=BG_PILL_HOVER,
                border_width=1,
                border_color=BORDER_SUBTLE,
                text_color=TEXT_PRIMARY,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda mid=mode_id: self._on_quick_pill_clicked(mid),
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=4)
            self._pill_buttons[mode_id] = btn

        self._update_pill_selection_styles()

        # Linha divisória sutil abaixo das pílulas
        divider = ctk.CTkFrame(right_panel, height=1, fg_color=BORDER_SUBTLE)
        divider.grid(row=1, column=0, sticky="ew", pady=(2, 12))

        # Área principal rolável com o Cabeçalho do Dispositivo + Painel Contextual de 2 Colunas
        self.workspace_scroll = ctk.CTkScrollableFrame(
            right_panel,
            fg_color="transparent",
            corner_radius=12,
        )
        self.workspace_scroll.grid(row=2, column=0, sticky="nsew")
        self.workspace_scroll.grid_columnconfigure(0, weight=3)
        self.workspace_scroll.grid_columnconfigure(1, weight=2)

    def _update_pill_selection_styles(self) -> None:
        """Destaca visualmente a pílula do modo contextual ativo."""
        for mode_id, btn in self._pill_buttons.items():
            if mode_id == self._selected_context_mode:
                btn.configure(
                    fg_color=ACCENT_BLUE,
                    hover_color=ACCENT_BLUE_HOVER,
                    border_color=BORDER_ACTIVE,
                )
            else:
                btn.configure(
                    fg_color=BG_PILL,
                    hover_color=BG_PILL_HOVER,
                    border_color=BORDER_SUBTLE,
                )

    def _collect_all_device_records(self) -> list[dict[str, Any]]:
        """Combina todos os aparelhos salvos em `devices.json` com os detectados ao vivo em `adb devices -l`."""
        saved_map = self.config_manager.get_saved_devices()
        records_by_key: dict[str, dict[str, Any]] = {}

        for idx, (key, entry) in enumerate(saved_map.items()):
            variant = "purple" if idx % 2 == 0 else "amber"
            records_by_key[key] = {
                "key": key,
                "friendly_name": str(entry.get("friendly_name") or entry.get("model") or key),
                "model": str(entry.get("model") or ""),
                "hardware_serial": str(entry.get("hardware_serial") or key),
                "known_serials": list(entry.get("known_serials") or []),
                "last_wifi_endpoint": str(entry.get("last_wifi_endpoint") or ""),
                "online_devices": [],
                "variant": variant,
            }

        for dev in self._connected_devices:
            matched_key: str | None = None
            for k, rec in records_by_key.items():
                if (
                    dev.hardware_serial == k
                    or dev.serial == k
                    or dev.serial in rec["known_serials"]
                    or (rec["last_wifi_endpoint"] and dev.serial == rec["last_wifi_endpoint"])
                ):
                    matched_key = k
                    break

            if matched_key is None:
                matched_key = dev.hardware_serial or dev.serial
                records_by_key[matched_key] = {
                    "key": matched_key,
                    "friendly_name": dev.display_name,
                    "model": dev.model,
                    "hardware_serial": dev.hardware_serial or dev.serial,
                    "known_serials": [dev.serial],
                    "last_wifi_endpoint": dev.last_wifi_endpoint,
                    "online_devices": [dev],
                    "variant": "blue",
                }
            else:
                rec = records_by_key[matched_key]
                rec["online_devices"].append(dev)
                if dev.friendly_name:
                    rec["friendly_name"] = dev.friendly_name
                if dev.model and not rec["model"]:
                    rec["model"] = dev.model
                if dev.last_wifi_endpoint:
                    rec["last_wifi_endpoint"] = dev.last_wifi_endpoint

        records = list(records_by_key.values())
        if records:
            valid_keys = {r["key"] for r in records}
            if self._selected_device_key not in valid_keys:
                online_first = next((r["key"] for r in records if r["online_devices"]), records[0]["key"])
                self._selected_device_key = online_first
        else:
            self._selected_device_key = None

        return records

    def _get_active_device_for_record(self, record: dict[str, Any]) -> AdbDevice:
        """Retorna o `AdbDevice` online principal do registro (ou um objeto offline representativo)."""
        online_list: list[AdbDevice] = record.get("online_devices", [])
        if online_list:
            for d in online_list:
                if d.is_authorized:
                    return d
            return online_list[0]

        ep = record.get("last_wifi_endpoint") or record.get("hardware_serial") or record["key"]
        return AdbDevice(
            serial=str(ep),
            state="offline",
            connection_type="Wi-Fi" if ":" in str(ep) else "USB",
            model=record.get("model", ""),
            hardware_serial=record.get("hardware_serial", ""),
            friendly_name=record.get("friendly_name", ""),
            last_wifi_endpoint=record.get("last_wifi_endpoint", ""),
        )

    def _render_devices_view(self, force: bool = False) -> None:
        records = self._collect_all_device_records()

        sig = (
            self._selected_device_key,
            self._selected_context_mode,
            tuple(
                (
                    r["key"],
                    r["friendly_name"],
                    r["model"],
                    r["last_wifi_endpoint"],
                    tuple((d.serial, d.state, d.connection_type, d.display_name, d.last_wifi_endpoint) for d in r["online_devices"]),
                )
                for r in records
            ),
        )
        if not force and sig == self._last_render_signature:
            return
        self._last_render_signature = sig

        self._update_pill_selection_styles()

        # Atualiza contador no cabeçalho
        connected_count = sum(1 for d in self._connected_devices if d.is_authorized)
        self.subtitle_label.configure(
            text=f"{connected_count} dispositivo(s) conectado(s) • {len(records)} cadastrado(s)"
        )

        # Limpa sidebar e workspace
        for child in self.sidebar_scroll.winfo_children():
            child.destroy()
        for child in self.workspace_scroll.winfo_children():
            child.destroy()

        # Renderiza Cards na Coluna Lateral Esquerda
        for idx, rec in enumerate(records):
            self._create_sidebar_device_card(self.sidebar_scroll, rec, row_idx=idx)

        # Botão circular "+" abaixo dos cards na coluna lateral esquerda
        plus_btn = ctk.CTkButton(
            self.sidebar_scroll,
            text="+",
            width=44,
            height=44,
            corner_radius=22,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=22, weight="bold"),
            command=lambda: self.switch_tab("wifi"),
        )
        plus_btn.grid(row=len(records), column=0, pady=(10, 16))

        # Renderiza o Painel Direito com o cabeçalho do aparelho selecionado + Painel Contextual Ativo
        selected_rec = next((r for r in records if r["key"] == self._selected_device_key), None)
        if selected_rec is not None:
            self._populate_workspace_for_device(selected_rec)

    def _create_sidebar_device_card(
        self,
        parent: ctk.CTkScrollableFrame,
        rec: dict[str, Any],
        row_idx: int,
    ) -> None:
        is_selected = rec["key"] == self._selected_device_key
        online_devs: list[AdbDevice] = rec["online_devices"]
        authorized_devs = [d for d in online_devs if d.is_authorized]
        is_online = len(authorized_devs) > 0

        card = ctk.CTkFrame(
            parent,
            fg_color=BG_CARD_SELECTED if is_selected else BG_CARD,
            corner_radius=16,
            border_width=2 if is_selected else 1,
            border_color=BORDER_ACTIVE if is_selected else BORDER_SUBTLE,
        )
        card.grid(row=row_idx, column=0, sticky="ew", padx=4, pady=7)
        card.grid_columnconfigure(1, weight=1)

        def _select_this(_e: Any = None, k: str = rec["key"]) -> None:
            if self._selected_device_key != k:
                self._selected_device_key = k
                self._render_devices_view(force=True)

        card.bind("<Button-1>", _select_this)

        phone_img = self._get_icon(f"phone_{rec.get('variant', 'purple')}", size=(56, 102))
        img_lbl = ctk.CTkLabel(card, text="", image=phone_img)
        img_lbl.grid(row=0, column=0, rowspan=3, padx=(16, 14), pady=16)
        img_lbl.bind("<Button-1>", _select_this)

        # Linha 0: Nome Amigável + Botão Renomear (✎)
        title_row = ctk.CTkFrame(card, fg_color="transparent")
        title_row.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(18, 2))
        title_row.grid_columnconfigure(0, weight=1)

        name_lbl = ctk.CTkLabel(
            title_row,
            text=rec["friendly_name"],
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        name_lbl.grid(row=0, column=0, sticky="w")
        name_lbl.bind("<Button-1>", _select_this)

        active_dev = self._get_active_device_for_record(rec)
        edit_btn = ctk.CTkButton(
            title_row,
            text="✎",
            width=28,
            height=26,
            corner_radius=8,
            fg_color="transparent",
            hover_color=BG_PILL_HOVER,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=14),
            command=lambda d=active_dev: self.open_device_dialog_cb(d),
        )
        edit_btn.grid(row=0, column=1, sticky="e")

        # Linha 1: Badge de Status (Online [USB] / Online [Wi-Fi] / Offline com último IP)
        if is_online:
            conn_badges = ", ".join(f"{d.connection_type} ({d.serial})" for d in authorized_devs)
            status_text = f"● Online [{conn_badges}]"
            status_color = STATUS_GREEN
        elif online_devs:
            d0 = online_devs[0]
            status_text = f"⚠ {d0.state.upper()} ({d0.serial})"
            status_color = "#F59E0B"
        else:
            last_ep = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint()
            ep_hint = f" • {last_ep}" if last_ep else ""
            status_text = f"○ Offline{ep_hint}"
            status_color = STATUS_OFFLINE

        status_lbl = ctk.CTkLabel(
            card,
            text=status_text,
            font=ctk.CTkFont(size=11, weight="bold" if is_online else "normal"),
            text_color=status_color,
            anchor="w",
            wraplength=175,
            justify="left",
        )
        status_lbl.grid(row=1, column=1, sticky="w", padx=(0, 12), pady=(0, 6))
        status_lbl.bind("<Button-1>", _select_this)

        # Linha 2: Botão Pílula "⟳ Conectar" (ou "Desconectar Wi-Fi" / "Ativar Wi-Fi (TCP/IP)")
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=2, column=1, sticky="w", padx=(0, 12), pady=(2, 16))

        if not is_online:
            target_ep = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint()
            connect_btn = ctk.CTkButton(
                btn_row,
                text="⟳ Conectar",
                width=118,
                height=32,
                corner_radius=16,
                fg_color=CONNECT_PILL_BG,
                hover_color=CONNECT_PILL_HOVER,
                text_color=CONNECT_PILL_TEXT,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda r=rec, ep=target_ep: self._on_card_connect_clicked(r, ep),
            )
            connect_btn.grid(row=0, column=0, sticky="w")
        else:
            primary_dev = authorized_devs[0]
            if primary_dev.is_wifi:
                disc_btn = ctk.CTkButton(
                    btn_row,
                    text="Desconectar Wi-Fi",
                    width=132,
                    height=30,
                    corner_radius=15,
                    fg_color=BG_PILL,
                    hover_color="#7F1D1D",
                    text_color=TEXT_PRIMARY,
                    font=ctk.CTkFont(size=11, weight="bold"),
                    command=lambda d=primary_dev: self._on_disconnect_wifi_device(d),
                )
                disc_btn.grid(row=0, column=0, sticky="w")
            else:
                tcpip_btn = ctk.CTkButton(
                    btn_row,
                    text="Ativar Wi-Fi (TCP/IP)",
                    width=142,
                    height=30,
                    corner_radius=15,
                    fg_color=ACCENT_BLUE,
                    hover_color=ACCENT_BLUE_HOVER,
                    text_color=TEXT_PRIMARY,
                    font=ctk.CTkFont(size=11, weight="bold"),
                    command=lambda d=primary_dev: self._on_enable_tcpip_device(d),
                )
                tcpip_btn.grid(row=0, column=0, sticky="w")

    def _populate_workspace_for_device(self, rec: dict[str, Any]) -> None:
        """Constrói o cabeçalho do aparelho selecionado + o painel contextual correspondente à pílula ativa."""
        online_devs: list[AdbDevice] = rec["online_devices"]
        authorized_devs = [d for d in online_devs if d.is_authorized]
        is_online = len(authorized_devs) > 0
        active_dev = self._get_active_device_for_record(rec)

        # 3.1. Cabeçalho do Aparelho Selecionado (Topo da Área Central)
        banner = ctk.CTkFrame(
            self.workspace_scroll,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        banner.grid(row=0, column=0, columnspan=2, sticky="ew", padx=6, pady=(2, 12))
        banner.grid_columnconfigure(0, weight=1)

        left_info = ctk.CTkFrame(banner, fg_color="transparent")
        left_info.grid(row=0, column=0, sticky="w", padx=18, pady=14)

        title_str = f"{rec['friendly_name']}"
        if rec.get("model") and rec["model"].lower() != rec["friendly_name"].lower():
            title_str += f"  ({rec['model']})"

        ctk.CTkLabel(
            left_info,
            text=title_str,
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        last_ep = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint() or "Nenhum IP salvo"
        if is_online:
            sub_str = (
                f"● Conectado via {', '.join(f'{d.connection_type} [{d.serial}]' for d in authorized_devs)}  "
                f"•  Serial físico: {rec.get('hardware_serial') or active_dev.serial}"
            )
            sub_color = STATUS_GREEN
        else:
            sub_str = (
                f"○ Dispositivo off-line  •  Último endpoint Wi-Fi: {last_ep}  "
                f"•  Serial físico: {rec.get('hardware_serial')}"
            )
            sub_color = TEXT_MUTED

        ctk.CTkLabel(
            left_info,
            text=sub_str,
            font=ctk.CTkFont(size=12),
            text_color=sub_color,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))

        right_btns = ctk.CTkFrame(banner, fg_color="transparent")
        right_btns.grid(row=0, column=1, sticky="e", padx=18, pady=14)

        ctk.CTkButton(
            right_btns,
            text="✎ Renomear",
            width=110,
            height=34,
            corner_radius=12,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            command=lambda d=active_dev: self.open_device_dialog_cb(d),
        ).grid(row=0, column=0, padx=5)

        if not is_online:
            ep_to_conn = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint()
            ctk.CTkButton(
                right_btns,
                text="⟳ Conectar Wi-Fi",
                width=145,
                height=34,
                corner_radius=17,
                fg_color=CONNECT_PILL_BG,
                hover_color=CONNECT_PILL_HOVER,
                text_color=CONNECT_PILL_TEXT,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda r=rec, ep=ep_to_conn: self._on_card_connect_clicked(r, ep),
            ).grid(row=0, column=1, padx=5)
        else:
            has_usb = any(not d.is_wifi for d in authorized_devs)
            has_wifi = any(d.is_wifi for d in authorized_devs)
            col_idx = 1
            if has_usb:
                usb_dev = next(d for d in authorized_devs if not d.is_wifi)
                ctk.CTkButton(
                    right_btns,
                    text="Ativar Wi-Fi (TCP/IP)",
                    image=self._get_icon("wifi", (16, 16)),
                    compound="left",
                    width=165,
                    height=34,
                    corner_radius=12,
                    fg_color=ACCENT_BLUE,
                    hover_color=ACCENT_BLUE_HOVER,
                    font=ctk.CTkFont(size=12, weight="bold"),
                    command=lambda d=usb_dev: self._on_enable_tcpip_device(d),
                ).grid(row=0, column=col_idx, padx=5)
                col_idx += 1
            if has_wifi:
                wifi_dev = next(d for d in authorized_devs if d.is_wifi)
                ctk.CTkButton(
                    right_btns,
                    text="Desconectar Wi-Fi",
                    width=145,
                    height=34,
                    corner_radius=12,
                    fg_color="#7F1D1D",
                    hover_color="#991B1B",
                    font=ctk.CTkFont(size=12, weight="bold"),
                    command=lambda d=wifi_dev: self._on_disconnect_wifi_device(d),
                ).grid(row=0, column=col_idx, padx=5)

        # Renderiza o Painel Contextual selecionado pelas Pílulas Superiores
        mode = self._selected_context_mode
        if mode == "mirror_screen":
            self._render_contextual_mirror_panel(rec, authorized_devs)
        elif mode == "webcam_back":
            self._render_contextual_webcam_panel(rec, authorized_devs, facing="back")
        elif mode == "webcam_front":
            self._render_contextual_webcam_panel(rec, authorized_devs, facing="front")
        elif mode == "usb_internet":
            self._render_contextual_usb_internet_panel(rec, authorized_devs)

    # -------------------------------------------------------------------------
    # 3.2. Modo 1: Espelhar Tela
    # -------------------------------------------------------------------------
    def _render_contextual_mirror_panel(
        self,
        rec: dict[str, Any],
        authorized_devs: list[AdbDevice],
    ) -> None:
        dev_key = rec["key"]
        is_online = len(authorized_devs) > 0
        settings = self.config_manager.get_device_mirror_settings(dev_key)

        # Coluna Esquerda — Controle de Espelhamento
        left_card = ctk.CTkFrame(
            self.workspace_scroll,
            fg_color=BG_CARD,
            corner_radius=18,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        left_card.grid(row=1, column=0, sticky="nsew", padx=(6, 7), pady=6)
        left_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left_card,
            text="  Espelhamento de Tela (scrcpy)",
            image=self._get_icon("screen", (24, 24)),
            compound="left",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=22, pady=(20, 6))

        ctk.CTkLabel(
            left_card,
            text="Controle e visualize a tela do celular em baixa latência. As opções marcadas abaixo ficam salvas automaticamente para este aparelho:",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
            wraplength=420,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=22, pady=(0, 16))

        var_turn_off = ctk.BooleanVar(value=bool(settings.get("turn_screen_off", False)))
        var_keep_active = ctk.BooleanVar(value=bool(settings.get("keep_active", False)))
        var_no_audio = ctk.BooleanVar(value=bool(settings.get("no_audio", False)))

        preview_lbl = ctk.CTkLabel(
            left_card,
            text="",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color="#93C5FD",
            fg_color=BG_MAIN,
            corner_radius=8,
            anchor="w",
            justify="left",
            padx=12,
            pady=8,
        )

        def _on_mirror_opt_changed() -> None:
            self.config_manager.update_device_mirror_settings(
                dev_key,
                {
                    "turn_screen_off": bool(var_turn_off.get()),
                    "keep_active": bool(var_keep_active.get()),
                    "no_audio": bool(var_no_audio.get()),
                },
            )
            spec = self.config_manager.build_mirror_command_spec(dev_key)
            preview_lbl.configure(text=f"Comando: {spec['flags_preview']}")

        chk_turn_off = ctk.CTkCheckBox(
            left_card,
            text="Iniciar com a tela do celular apagada (--turn-screen-off / -S)",
            variable=var_turn_off,
            font=ctk.CTkFont(size=13),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            command=_on_mirror_opt_changed,
        )
        chk_turn_off.grid(row=2, column=0, sticky="w", padx=22, pady=(4, 10))

        chk_keep_active = ctk.CTkCheckBox(
            left_card,
            text="Manter celular ativo / não suspender (--keep-active)",
            variable=var_keep_active,
            font=ctk.CTkFont(size=13),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            command=_on_mirror_opt_changed,
        )
        chk_keep_active.grid(row=3, column=0, sticky="w", padx=22, pady=(4, 10))

        chk_no_audio = ctk.CTkCheckBox(
            left_card,
            text="Sem áudio do dispositivo (--no-audio)",
            variable=var_no_audio,
            font=ctk.CTkFont(size=13),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            command=_on_mirror_opt_changed,
        )
        chk_no_audio.grid(row=4, column=0, sticky="w", padx=22, pady=(4, 16))

        preview_lbl.grid(row=5, column=0, sticky="ew", padx=22, pady=(0, 18))
        _on_mirror_opt_changed()

        def _start_mirror() -> None:
            spec = self.config_manager.build_mirror_command_spec(dev_key)
            if is_online:
                self._execute_device_command(spec, authorized_devs[0])
            else:
                ep = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint()
                self._connect_and_optionally_run(rec, ep, spec)

        btn_text = "▶ Iniciar Espelhar Tela" if is_online else "⟳ Conectar e Iniciar Espelhar Tela"
        ctk.CTkButton(
            left_card,
            text=btn_text,
            image=self._get_icon("play", (16, 16)),
            compound="left",
            height=44,
            corner_radius=14,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=_start_mirror,
        ).grid(row=6, column=0, sticky="ew", padx=22, pady=(0, 22))

        # Coluna Direita — Mini Bloco de Atalhos Rápidos (MOD = Alt Esquerdo ou Win)
        shortcuts = [
            ("Alt + O", "Apagar tela do celular (continua espelhando)"),
            ("Alt + Shift + O", "Acender tela do celular"),
            ("Alt + R", "Girar orientação da tela do celular"),
            ("Alt + F ou F11", "Alternar tela cheia"),
            ("Alt + H / B / S", "Início (Home) / Voltar (Back) / Apps Recentes"),
            ("Alt + N", "Abrir painel de notificações"),
            ("Alt + P", "Botão Power (ligar/desligar)"),
        ]
        self._render_shortcuts_card(
            row=1,
            column=1,
            title="Atalhos Rápidos do Espelhamento",
            subtitle="Tecla MOD padrão = Alt Esquerdo (ou Win)",
            shortcuts=shortcuts,
        )

    # -------------------------------------------------------------------------
    # 3.3. Modo 2 & 3: Webcam Traseira e Webcam Frontal (Configurador OBS)
    # -------------------------------------------------------------------------
    def _render_contextual_webcam_panel(
        self,
        rec: dict[str, Any],
        authorized_devs: list[AdbDevice],
        facing: str = "back",
    ) -> None:
        dev_key = rec["key"]
        is_online = len(authorized_devs) > 0
        is_back = facing == "back"
        facing_label = "Traseira" if is_back else "Frontal"
        settings = self.config_manager.get_device_webcam_settings(dev_key)

        # Coluna Esquerda — Parâmetros da Câmera (Persistentes por Aparelho)
        left_card = ctk.CTkFrame(
            self.workspace_scroll,
            fg_color=BG_CARD,
            corner_radius=18,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        left_card.grid(row=1, column=0, sticky="nsew", padx=(6, 7), pady=6)
        left_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left_card,
            text=f"  Configurador de Webcam {facing_label} (OBS Studio)",
            image=self._get_icon("camera", (24, 24)),
            compound="left",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=22, pady=(18, 4))

        ctk.CTkLabel(
            left_card,
            text=f"Personalize a câmera {facing_label.lower()} de {rec['friendly_name']}. Todas as escolhas são salvas automaticamente em devices.json:",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
            wraplength=430,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=22, pady=(0, 12))

        # Grid de seletores segmentados (FPS, Resolução, Orientação)
        selectors_frame = ctk.CTkFrame(left_card, fg_color="transparent")
        selectors_frame.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 8))
        selectors_frame.grid_columnconfigure(1, weight=1)

        # 1. Taxa de Quadros (FPS)
        ctk.CTkLabel(
            selectors_frame,
            text="Taxa de Quadros (FPS):",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 14), pady=7)

        fps_seg = ctk.CTkSegmentedButton(
            selectors_frame,
            values=["29.97", "30", "60"],
            height=32,
            selected_color=ACCENT_BLUE,
            selected_hover_color=ACCENT_BLUE_HOVER,
            unselected_color=BG_PILL,
            unselected_hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        fps_seg.set(str(settings.get("fps", "30")))
        fps_seg.grid(row=0, column=1, sticky="ew", pady=7)

        # 2. Resolução
        ctk.CTkLabel(
            selectors_frame,
            text="Resolução da Câmera:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=(0, 14), pady=7)

        res_seg = ctk.CTkSegmentedButton(
            selectors_frame,
            values=["720p", "1080p"],
            height=32,
            selected_color=ACCENT_BLUE,
            selected_hover_color=ACCENT_BLUE_HOVER,
            unselected_color=BG_PILL,
            unselected_hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        res_seg.set(str(settings.get("resolution", "720p")))
        res_seg.grid(row=1, column=1, sticky="ew", pady=7)

        # 3. Modo de Enquadramento / Orientação
        ctk.CTkLabel(
            selectors_frame,
            text="Enquadramento:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=(0, 14), pady=7)

        orient_label_map = {
            "horizontal": "Horizontal (Paisagem)",
            "portrait": "Retrato (Vertical)",
        }
        orient_value_map = {v: k for k, v in orient_label_map.items()}
        orient_seg = ctk.CTkSegmentedButton(
            selectors_frame,
            values=["Horizontal (Paisagem)", "Retrato (Vertical)"],
            height=32,
            selected_color=ACCENT_BLUE,
            selected_hover_color=ACCENT_BLUE_HOVER,
            unselected_color=BG_PILL,
            unselected_hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        saved_orient_key = str(settings.get("orientation_mode", "horizontal")).lower()
        orient_seg.set(orient_label_map.get(saved_orient_key, "Horizontal (Paisagem)"))
        orient_seg.grid(row=2, column=1, sticky="ew", pady=7)

        # Checkboxes: Espelhamento Inicial (Default True), Microfone (Default False) e Flash (apenas Traseira)
        var_mirrored = ctk.BooleanVar(value=bool(settings.get("mirrored", True)))
        var_mic = ctk.BooleanVar(value=bool(settings.get("mic_enabled", False)))
        var_torch = ctk.BooleanVar(value=bool(settings.get("torch_enabled", False)))

        preview_lbl = ctk.CTkLabel(
            left_card,
            text="",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color="#93C5FD",
            fg_color=BG_MAIN,
            corner_radius=8,
            anchor="w",
            justify="left",
            wraplength=425,
            padx=12,
            pady=8,
        )

        def _persist_webcam_changes(_: Any = None) -> None:
            chosen_orient = orient_value_map.get(orient_seg.get(), "horizontal")
            self.config_manager.update_device_webcam_settings(
                dev_key,
                {
                    "fps": fps_seg.get(),
                    "resolution": res_seg.get(),
                    "orientation_mode": chosen_orient,
                    "mirrored": bool(var_mirrored.get()),
                    "mic_enabled": bool(var_mic.get()),
                    "torch_enabled": bool(var_torch.get()),
                },
            )
            spec = self.config_manager.build_webcam_command_spec(dev_key, facing=facing)
            preview_lbl.configure(text=spec["flags_preview"])

        fps_seg.configure(command=_persist_webcam_changes)
        res_seg.configure(command=_persist_webcam_changes)
        orient_seg.configure(command=_persist_webcam_changes)

        chk_mirrored = ctk.CTkCheckBox(
            left_card,
            text="Iniciar com câmera espelhada (Default)",
            variable=var_mirrored,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            command=_persist_webcam_changes,
        )
        chk_mirrored.grid(row=3, column=0, sticky="w", padx=22, pady=(6, 8))

        chk_mic = ctk.CTkCheckBox(
            left_card,
            text="Ativar microfone do celular (--audio-source=mic)",
            variable=var_mic,
            font=ctk.CTkFont(size=13),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            command=_persist_webcam_changes,
        )
        chk_mic.grid(row=4, column=0, sticky="w", padx=22, pady=(2, 8))

        next_row = 5
        if is_back:
            chk_torch = ctk.CTkCheckBox(
                left_card,
                text="Iniciar com flash/lanterna ligado (--camera-torch)",
                variable=var_torch,
                font=ctk.CTkFont(size=13),
                text_color=TEXT_PRIMARY,
                fg_color=ACCENT_BLUE,
                hover_color=ACCENT_BLUE_HOVER,
                command=_persist_webcam_changes,
            )
            chk_torch.grid(row=next_row, column=0, sticky="w", padx=22, pady=(2, 10))
            next_row += 1

        preview_lbl.grid(row=next_row, column=0, sticky="ew", padx=22, pady=(4, 14))
        next_row += 1
        _persist_webcam_changes()

        def _start_webcam() -> None:
            spec = self.config_manager.build_webcam_command_spec(dev_key, facing=facing)
            if is_online:
                self._execute_device_command(spec, authorized_devs[0])
            else:
                ep = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint()
                self._connect_and_optionally_run(rec, ep, spec)

        btn_label = (
            f"▶ Iniciar Webcam {facing_label}"
            if is_online
            else f"⟳ Conectar e Iniciar Webcam {facing_label}"
        )
        ctk.CTkButton(
            left_card,
            text=btn_label,
            image=self._get_icon("play", (16, 16)),
            compound="left",
            height=44,
            corner_radius=14,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=_start_webcam,
        ).grid(row=next_row, column=0, sticky="ew", padx=22, pady=(0, 20))

        # Coluna Direita — Mini Bloco de Atalhos ao Vivo da Câmera (MOD = Alt Esquerdo ou Win)
        cam_shortcuts = [
            ("Alt + Shift + ← / →", "Espelhar / inverter imagem horizontalmente"),
            ("Alt + Shift + ↑ / ↓", "Espelhar / inverter imagem verticalmente"),
            ("Alt + ← / →", "Rotacionar câmera 90° (esquerda / direita)"),
            ("Alt + ↑ / ↓", "Zoom in / Zoom out da câmera"),
            ("Alt + T", "Ligar flash / lanterna (câmera traseira)"),
            ("Alt + Shift + T", "Desligar flash / lanterna"),
            ("Alt + W ou Duplo Clique", "Ajustar janela removendo bordas pretas"),
        ]
        self._render_shortcuts_card(
            row=1,
            column=1,
            title="Atalhos ao Vivo da Câmera",
            subtitle="Use com a janela da Webcam focada (MOD = Alt Esq)",
            shortcuts=cam_shortcuts,
        )

    # -------------------------------------------------------------------------
    # 3.4. Modo 4: Internet USB (gnirehtet)
    # -------------------------------------------------------------------------
    def _render_contextual_usb_internet_panel(
        self,
        rec: dict[str, Any],
        authorized_devs: list[AdbDevice],
    ) -> None:
        is_online = len(authorized_devs) > 0
        active_dev = self._get_active_device_for_record(rec)
        gnirehtet_active = self.command_runner.is_gnirehtet_running()

        # Coluna Esquerda — Painel Principal de Ligar e Desligar Internet USB
        left_card = ctk.CTkFrame(
            self.workspace_scroll,
            fg_color=BG_CARD,
            corner_radius=18,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        left_card.grid(row=1, column=0, sticky="nsew", padx=(6, 7), pady=6)
        left_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left_card,
            text="  Compartilhamento de Internet USB (gnirehtet)",
            image=self._get_icon("usb", (24, 24)),
            compound="left",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=22, pady=(20, 6))

        ctk.CTkLabel(
            left_card,
            text=(
                "Compartilha a conexão de rede do PC com o Android via túnel reverso USB (gnirehtet). "
                "Para evitar notificações e consumo de banda durante gravações como webcam no OBS, "
                "você pode desligar completamente o túnel abaixo."
            ),
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
            wraplength=430,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=22, pady=(0, 16))

        status_box = ctk.CTkFrame(
            left_card,
            fg_color=BG_MAIN,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        status_box.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 18))
        status_box.grid_columnconfigure(0, weight=1)

        proc_label = "gnirehtet.exe" if IS_WINDOWS else "gnirehtet"
        status_lbl = ctk.CTkLabel(
            status_box,
            text=(
                f"● Status do {proc_label}: ATIVO (Compartilhando rede do PC)"
                if gnirehtet_active
                else f"○ Status do {proc_label}: DESLIGADO"
            ),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=STATUS_GREEN if gnirehtet_active else TEXT_MUTED,
            anchor="w",
        )
        status_lbl.grid(row=0, column=0, sticky="w", padx=16, pady=14)

        def _refresh_gnirehtet_badge() -> None:
            if not status_lbl.winfo_exists():
                return
            running = self.command_runner.is_gnirehtet_running()
            status_lbl.configure(
                text=(
                    f"● Status do {proc_label}: ATIVO (Compartilhando rede do PC)"
                    if running
                    else f"○ Status do {proc_label}: DESLIGADO"
                ),
                text_color=STATUS_GREEN if running else TEXT_MUTED,
            )

        def _on_start_usb_internet() -> None:
            if is_online:
                target = authorized_devs[0]
                self.log_store.append(
                    f"[Internet USB] Iniciando gnirehtet para {target.display_name} ({target.serial})..."
                )
                self.command_runner.start_usb_internet(target)
                self.root.after(900, _refresh_gnirehtet_badge)
            else:
                ep = rec.get("last_wifi_endpoint") or self.config_manager.get_last_wifi_endpoint()
                spec = {
                    "id": "usb_internet",
                    "name": "Internet USB",
                    "type": "gnirehtet",
                    "kill_existing": "gnirehtet.exe",
                    "command": '"{gnirehtet}" run {serial}',
                }
                self._connect_and_optionally_run(rec, ep, spec)
                self.root.after(1500, _refresh_gnirehtet_badge)

        def _on_stop_usb_internet() -> None:
            target = authorized_devs[0] if is_online else active_dev
            self.command_runner.stop_usb_internet(target)
            self.root.after(700, _refresh_gnirehtet_badge)

        # Apenas os 2 Botões Principais solicitados na especificação
        ctk.CTkButton(
            left_card,
            text="▶ Ligar Internet USB",
            image=self._get_icon("play", (16, 16)),
            compound="left",
            height=44,
            corner_radius=14,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=_on_start_usb_internet,
        ).grid(row=3, column=0, sticky="ew", padx=22, pady=(0, 12))

        ctk.CTkButton(
            left_card,
            text="■ Desligar Internet USB",
            image=self._get_icon("power", (16, 16)),
            compound="left",
            height=44,
            corner_radius=14,
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=_on_stop_usb_internet,
        ).grid(row=4, column=0, sticky="ew", padx=22, pady=(0, 22))

        # Coluna Direita — Resumo Técnico das Operações Executadas
        info_items = [
            ("▶ Ligar", "Encerra instâncias antigas e executa gnirehtet run <serial>"),
            (
                "■ Desligar (PC)",
                "Finaliza o processo gnirehtet.exe no Windows (taskkill)"
                if IS_WINDOWS
                else "Finaliza o processo gnirehtet no Linux (pkill)",
            ),
            ("■ Desligar (Android)", "Envia intent com.genymobile.gnirehtet.STOP para fechar a VPN"),
            ("Modo Gravação OBS", "Use 'Desligar Internet USB' para deixar o celular 100% offline"),
        ]
        self._render_shortcuts_card(
            row=1,
            column=1,
            title="Como funciona o Controle USB",
            subtitle="Gerenciamento limpo do túnel reverso gnirehtet",
            shortcuts=info_items,
        )

    def _render_shortcuts_card(
        self,
        row: int,
        column: int,
        title: str,
        subtitle: str,
        shortcuts: list[tuple[str, str]],
    ) -> None:
        """Renderiza o card lateral de atalhos rápidos do `scrcpy` ou notas de operação."""
        right_card = ctk.CTkFrame(
            self.workspace_scroll,
            fg_color=BG_CARD,
            corner_radius=18,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        right_card.grid(row=row, column=column, sticky="nsew", padx=(7, 6), pady=6)
        right_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            right_card,
            text=title,
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 2))

        ctk.CTkLabel(
            right_card,
            text=subtitle,
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=18, pady=(0, 12))

        list_frame = ctk.CTkFrame(right_card, fg_color="transparent")
        list_frame.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 16))
        list_frame.grid_columnconfigure(1, weight=1)

        for idx, (key_combo, desc) in enumerate(shortcuts):
            badge = ctk.CTkLabel(
                list_frame,
                text=key_combo,
                font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
                text_color="#E2E8F0",
                fg_color=BG_MAIN,
                corner_radius=8,
                padx=10,
                pady=5,
                anchor="w",
            )
            badge.grid(row=idx, column=0, sticky="w", padx=(2, 10), pady=4)

            desc_lbl = ctk.CTkLabel(
                list_frame,
                text=desc,
                font=ctk.CTkFont(size=12),
                text_color=TEXT_MUTED,
                anchor="w",
                justify="left",
                wraplength=215,
            )
            desc_lbl.grid(row=idx, column=1, sticky="w", pady=4)

    # =========================================================================
    # ABA 2: CONEXÃO WI-FI (adb connect + adb pair + Reconectar Todos)
    # =========================================================================
    def _build_wifi_page(self) -> None:
        self.page_wifi.grid_columnconfigure(0, weight=1)
        self.page_wifi.grid_columnconfigure(1, weight=1)
        self.page_wifi.grid_rowconfigure(1, weight=1)

        # Card Esquerdo: Conectar via Wi-Fi (adb connect) com dropdown de IPs salvos
        connect_card = ctk.CTkFrame(
            self.page_wifi,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        connect_card.grid(row=0, column=0, sticky="nsew", padx=(20, 10), pady=(20, 12))
        connect_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            connect_card,
            text="  Conectar via Wi-Fi (adb connect)",
            image=self._get_icon("wifi", (22, 22)),
            compound="left",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(18, 6))

        ctk.CTkLabel(
            connect_card,
            text="Selecione um aparelho/IP salvo ou digite o endereço IP:Porta de depuração sem fio:",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=20, pady=(0, 10))

        self.wifi_saved_combo = ctk.CTkComboBox(
            connect_card,
            values=self._get_wifi_dropdown_values(),
            height=36,
            corner_radius=10,
            command=self._on_wifi_combo_selected,
        )
        self.wifi_saved_combo.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 10))

        self.wifi_connect_entry = ctk.CTkEntry(
            connect_card,
            placeholder_text="Ex.: 192.168.100.223:38771 ou 192.168.1.50:5555",
            height=38,
            corner_radius=10,
        )
        self.wifi_connect_entry.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 12))
        last_ep = self.config_manager.get_last_wifi_endpoint()
        if last_ep:
            self.wifi_connect_entry.insert(0, last_ep)
        self.wifi_connect_entry.bind("<Return>", lambda _e: self._on_wifi_tab_connect())

        self.btn_wifi_connect = ctk.CTkButton(
            connect_card,
            text="Conectar Agora (adb connect)",
            image=self._get_icon("wifi", (18, 18)),
            compound="left",
            height=40,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_wifi_tab_connect,
        )
        self.btn_wifi_connect.grid(row=4, column=0, sticky="ew", padx=20, pady=(4, 10))

        self.btn_reconnect_all = ctk.CTkButton(
            connect_card,
            text="⟳ Reconectar Todos os Wi-Fi Salvos",
            height=38,
            corner_radius=12,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_wifi_tab_reconnect_all,
        )
        self.btn_reconnect_all.grid(row=5, column=0, sticky="ew", padx=20, pady=(0, 20))

        # Card Direito: Parear Novo Aparelho Android 11+ (adb pair + adb connect)
        pair_card = ctk.CTkFrame(
            self.page_wifi,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        pair_card.grid(row=0, column=1, sticky="nsew", padx=(10, 20), pady=(20, 12))
        pair_card.grid_columnconfigure(0, weight=1)
        pair_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            pair_card,
            text="  Parear Novo Aparelho Android 11+ (adb pair)",
            image=self._get_icon("smartphone", (22, 22)),
            compound="left",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(18, 6))

        ctk.CTkLabel(
            pair_card,
            text="Em Opções do Desenvolvedor > Depuração por Wi-Fi, toque em 'Parear com código':",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 10))

        ctk.CTkLabel(
            pair_card,
            text="1. IP:Porta de Pareamento:",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=(20, 8), pady=(2, 4))

        ctk.CTkLabel(
            pair_card,
            text="2. Código de 6 dígitos:",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).grid(row=2, column=1, sticky="w", padx=(8, 20), pady=(2, 4))

        self.wifi_pair_ep_entry = ctk.CTkEntry(
            pair_card,
            placeholder_text="Ex.: 192.168.100.223:37123",
            height=36,
            corner_radius=10,
        )
        self.wifi_pair_ep_entry.grid(row=3, column=0, sticky="ew", padx=(20, 8), pady=(0, 10))
        if last_ep and ":" in last_ep:
            host_only = last_ep.split(":", 1)[0]
            self.wifi_pair_ep_entry.insert(0, f"{host_only}:")

        self.wifi_pair_code_entry = ctk.CTkEntry(
            pair_card,
            placeholder_text="Ex.: 123456",
            height=36,
            corner_radius=10,
        )
        self.wifi_pair_code_entry.grid(row=3, column=1, sticky="ew", padx=(8, 20), pady=(0, 10))

        ctk.CTkLabel(
            pair_card,
            text="3. IP:Porta de Depuração (conecta automaticamente após parear):",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).grid(row=4, column=0, columnspan=2, sticky="w", padx=20, pady=(2, 4))

        self.wifi_pair_conn_entry = ctk.CTkEntry(
            pair_card,
            placeholder_text="Ex.: 192.168.100.223:38771 (ou apenas a porta: 38771)",
            height=36,
            corner_radius=10,
        )
        self.wifi_pair_conn_entry.grid(row=5, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 14))
        if last_ep:
            self.wifi_pair_conn_entry.insert(0, last_ep)

        self.btn_wifi_pair = ctk.CTkButton(
            pair_card,
            text="Parear e Conectar (adb pair + adb connect)",
            height=40,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_wifi_tab_pair,
        )
        self.btn_wifi_pair.grid(row=6, column=0, columnspan=2, sticky="ew", padx=20, pady=(4, 20))

        # Caixa de Resposta Imediata Inferior
        out_card = ctk.CTkFrame(
            self.page_wifi,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        out_card.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=20, pady=(4, 20))
        out_card.grid_columnconfigure(0, weight=1)
        out_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            out_card,
            text="Resposta do ADB Wi-Fi:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(12, 4))

        self.wifi_output_box = ctk.CTkTextbox(
            out_card,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_MAIN,
            corner_radius=10,
        )
        self.wifi_output_box.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 16))
        self._set_wifi_output("Pronto. Utilize os formulários acima para conectar ou parear via Wi-Fi.")

    def _get_wifi_dropdown_values(self) -> list[str]:
        items: list[str] = []
        saved_devs = self.config_manager.get_saved_devices()
        for entry in saved_devs.values():
            ep = str(entry.get("last_wifi_endpoint") or "").strip()
            name = str(entry.get("friendly_name") or entry.get("model") or "").strip()
            if ep:
                label = f"{ep} ({name})" if name else ep
                if label not in items:
                    items.append(label)
        for ep in self.config_manager.get_saved_wifi_endpoints():
            if not any(ep in existing for existing in items):
                items.append(ep)
        return items or ["192.168.100.223:38771"]

    def _on_wifi_combo_selected(self, choice: str) -> None:
        ep = choice.split(" ", 1)[0].strip()
        self.wifi_connect_entry.delete(0, "end")
        self.wifi_connect_entry.insert(0, ep)

    def _set_wifi_output(self, text: str) -> None:
        try:
            self.wifi_output_box.configure(state="normal")
            self.wifi_output_box.delete("0.0", "end")
            self.wifi_output_box.insert("0.0", text)
            self.wifi_output_box.see("end")
            self.wifi_output_box.configure(state="disabled")
        except Exception:
            pass

    # =========================================================================
    # ABA 3: FERRAMENTAS & LOGS
    # =========================================================================
    def _build_tools_page(self) -> None:
        self.page_tools.grid_columnconfigure(0, weight=1)
        self.page_tools.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(
            self.page_tools,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        toolbar.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 10))
        for i in range(6):
            toolbar.grid_columnconfigure(i, weight=1)

        ctk.CTkButton(
            toolbar,
            text="Reiniciar Servidor ADB (Kill/Start)",
            image=self._get_icon("refresh", (18, 18)),
            compound="left",
            height=38,
            corner_radius=12,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_restart_adb_clicked,
        ).grid(row=0, column=0, sticky="ew", padx=(14, 5), pady=14)

        ctk.CTkButton(
            toolbar,
            text="Abrir Pasta (%APPDATA%)" if IS_WINDOWS else "Abrir Pasta (~/.config)",
            image=self._get_icon("folder", (18, 18)),
            compound="left",
            height=38,
            corner_radius=12,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_open_appdata_clicked,
        ).grid(row=0, column=1, sticky="ew", padx=5, pady=14)

        ctk.CTkButton(
            toolbar,
            text="Recarregar JSON",
            image=self._get_icon("settings", (18, 18)),
            compound="left",
            height=38,
            corner_radius=12,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_reload_json_clicked,
        ).grid(row=0, column=2, sticky="ew", padx=5, pady=14)

        self.btn_toggle_verbose_logs = ctk.CTkButton(
            toolbar,
            text=self._get_verbose_btn_text(),
            image=self._get_icon("terminal", (18, 18)),
            compound="left",
            height=38,
            corner_radius=12,
            fg_color=ACCENT_BLUE if self.command_runner.is_verbose_logs() else BG_PILL,
            hover_color=ACCENT_BLUE_HOVER if self.command_runner.is_verbose_logs() else BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_toggle_verbose_logs_clicked,
        )
        self.btn_toggle_verbose_logs.grid(row=0, column=3, sticky="ew", padx=5, pady=14)

        ctk.CTkButton(
            toolbar,
            text="Limpar Logs",
            image=self._get_icon("terminal", (18, 18)),
            compound="left",
            height=38,
            corner_radius=12,
            fg_color=BG_PILL,
            hover_color=BG_PILL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_clear_logs_clicked,
        ).grid(row=0, column=4, sticky="ew", padx=5, pady=14)

        ctk.CTkButton(
            toolbar,
            text="Encerrar Suite",
            image=self._get_icon("power", (18, 18)),
            compound="left",
            height=38,
            corner_radius=12,
            fg_color="#7F1D1D",
            hover_color="#991B1B",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.on_exit_requested_cb,
        ).grid(row=0, column=5, sticky="ew", padx=(5, 14), pady=14)

        # Console de Logs em Tempo Real
        console_card = ctk.CTkFrame(
            self.page_tools,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        console_card.grid(row=1, column=0, sticky="nsew", padx=20, pady=(4, 20))
        console_card.grid_columnconfigure(0, weight=1)
        console_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            console_card,
            text=f"Console de Diagnóstico em Tempo Real  •  Configurações em: {get_config_dir()}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(12, 6))

        self.logs_textbox = ctk.CTkTextbox(
            console_card,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_MAIN,
            text_color="#E2E8F0",
            corner_radius=10,
            wrap="word",
        )
        self.logs_textbox.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 16))
        self._refresh_full_logs()

    # =========================================================================
    # AÇÕES E EVENTOS
    # =========================================================================
    def switch_tab(self, tab_name: str) -> None:
        self._active_tab = tab_name
        active_color = ACCENT_BLUE
        inactive_color = BG_PILL

        self.nav_btn_devices.configure(fg_color=active_color if tab_name == "devices" else inactive_color)
        self.nav_btn_wifi.configure(fg_color=active_color if tab_name == "wifi" else inactive_color)
        self.nav_btn_tools.configure(fg_color=active_color if tab_name == "tools" else inactive_color)

        if tab_name == "devices":
            self.page_devices.tkraise()
            self._render_devices_view(force=False)
        elif tab_name == "wifi":
            self.wifi_saved_combo.configure(values=self._get_wifi_dropdown_values())
            self.page_wifi.tkraise()
        else:
            self.page_tools.tkraise()

    def update_devices(self, devices: list[AdbDevice], force: bool = False) -> None:
        """Recebe a lista atualizada de dispositivos do polling ADB e atualiza os cards."""
        self._connected_devices = list(devices)
        self._render_devices_view(force=force)

    def _on_manual_refresh(self) -> None:
        self.log_store.append("[UI] Atualizando lista de dispositivos ADB...")
        self.on_refresh_requested_cb()

    def _on_quick_pill_clicked(self, mode_id: str) -> None:
        """Alterna entre os modos contextuais (`mirror_screen`, `webcam_back`, `webcam_front`, `usb_internet`)
        ou abre a aba `Conexão Wi-Fi` quando `+ Novo Wi-Fi` é clicado.
        """
        if mode_id == "__new_wifi__":
            self.switch_tab("wifi")
            return

        if mode_id in ("mirror_screen", "webcam_back", "webcam_front", "usb_internet"):
            self._selected_context_mode = mode_id
            self._render_devices_view(force=True)

    def _execute_device_command(self, cmd_spec: dict[str, Any], device: AdbDevice) -> None:
        self.log_store.append(
            f"[Painel] Executando '{cmd_spec.get('name')}' em {device.display_name} ({device.serial})"
        )
        self.command_runner.execute_command(cmd_spec, device)

    def _on_card_connect_clicked(self, rec: dict[str, Any], endpoint: str) -> None:
        ep = (endpoint or "").strip()
        if not ep:
            self.switch_tab("wifi")
            return

        self.log_store.append(f"[Wi-Fi] Conectando a {rec['friendly_name']} em {ep}...")

        def _worker() -> None:
            ok, msg = self.adb_manager.connect_wifi(ep)
            status = "CONECTADO" if ok else "FALHA"
            self.log_store.append(f"[Wi-Fi] {ep} -> {status}: {msg}")
            self.on_refresh_requested_cb()

        threading.Thread(target=_worker, daemon=True).start()

    def _connect_and_optionally_run(
        self,
        rec: dict[str, Any],
        endpoint: str,
        cmd_spec: dict[str, Any],
    ) -> None:
        ep = (endpoint or "").strip()
        if not ep:
            self.switch_tab("wifi")
            return

        self.log_store.append(f"[Wi-Fi] Reconectando a {ep} para iniciar '{cmd_spec.get('name')}'...")

        def _worker() -> None:
            ok, msg = self.adb_manager.connect_wifi(ep)
            self.log_store.append(f"[Wi-Fi] {ep}: {msg}")
            self.on_refresh_requested_cb()
            if ok:
                devs = self.adb_manager.list_devices(enrich=True)
                target = next((d for d in devs if d.serial == ep or d.hardware_serial == rec["key"]), None)
                if target and target.is_authorized:
                    self.command_runner.execute_command(cmd_spec, target)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_enable_tcpip_device(self, device: AdbDevice) -> None:
        def _worker() -> None:
            self.log_store.append(f"[Wi-Fi] Ativando TCP/IP (5555) para {device.display_name} ({device.serial})...")
            _ok, msg = self.adb_manager.enable_tcpip_over_usb(device.serial, port=5555)
            self.log_store.append(f"[Wi-Fi] {msg}")
            self.on_refresh_requested_cb()

        threading.Thread(target=_worker, daemon=True).start()

    def _on_disconnect_wifi_device(self, device: AdbDevice) -> None:
        def _worker() -> None:
            self.log_store.append(f"[Wi-Fi] Desconectando {device.serial}...")
            _ok, msg = self.adb_manager.disconnect_wifi(device.serial)
            self.log_store.append(f"[Wi-Fi] {msg}")
            self.on_refresh_requested_cb()

        threading.Thread(target=_worker, daemon=True).start()

    def _on_wifi_tab_connect(self) -> None:
        ep = self.wifi_connect_entry.get().strip()
        if not ep:
            self._set_wifi_output("Informe o endereço IP:Porta antes de conectar.")
            return

        self.btn_wifi_connect.configure(state="disabled", text="Conectando...")
        self._set_wifi_output(f"Executando: adb connect {ep} ...")

        def _worker() -> None:
            ok, msg = self.adb_manager.connect_wifi(ep)
            self.on_refresh_requested_cb()
            self.root.after(0, self._finish_wifi_tab_connect, ok, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _finish_wifi_tab_connect(self, ok: bool, msg: str) -> None:
        self.btn_wifi_connect.configure(state="normal", text="Conectar Agora (adb connect)")
        prefix = "✔ CONECTADO COM SUCESSO" if ok else "✖ FALHA NA CONEXÃO"
        self._set_wifi_output(f"{prefix}:\n{msg}")
        self.wifi_saved_combo.configure(values=self._get_wifi_dropdown_values())

    def _on_wifi_tab_reconnect_all(self) -> None:
        self.btn_reconnect_all.configure(state="disabled", text="Reconectando todos...")
        self._set_wifi_output("Reconectando todos os endpoints Wi-Fi salvos em devices.json...")

        def _worker() -> None:
            results = self.adb_manager.reconnect_saved_wifi()
            self.on_refresh_requested_cb()
            lines = []
            if not results:
                lines.append("Nenhum endpoint Wi-Fi salvo encontrado.")
            for ep, ok, msg in results:
                tag = "✔ OK" if ok else "✖ FALHA"
                lines.append(f"[{tag}] {ep} -> {msg}")
            summary = "\n".join(lines)
            self.root.after(0, self._finish_wifi_reconnect_all, summary)

        threading.Thread(target=_worker, daemon=True).start()

    def _finish_wifi_reconnect_all(self, summary: str) -> None:
        self.btn_reconnect_all.configure(state="normal", text="⟳ Reconectar Todos os Wi-Fi Salvos")
        self._set_wifi_output(summary)

    def _on_wifi_tab_pair(self) -> None:
        pair_ep = self.wifi_pair_ep_entry.get().strip()
        pair_code = self.wifi_pair_code_entry.get().strip()
        conn_ep = self.wifi_pair_conn_entry.get().strip()

        if not pair_ep or ":" not in pair_ep:
            self._set_wifi_output("Informe o IP:Porta de pareamento (ex.: 192.168.100.223:37123).")
            return
        if not pair_code:
            self._set_wifi_output("Informe o código de pareamento de 6 dígitos.")
            return

        if conn_ep and ":" not in conn_ep and conn_ep.isdigit():
            host_ip = pair_ep.split(":", 1)[0]
            conn_ep = f"{host_ip}:{conn_ep}"

        self.btn_wifi_pair.configure(state="disabled", text="Pareando...")
        self._set_wifi_output(f"Executando: adb pair {pair_ep} {pair_code} ...")

        def _worker() -> None:
            ok_pair, msg_pair = self.adb_manager.pair_wifi(pair_ep, pair_code)
            final_msg = f"[Pareamento] {msg_pair}"
            if ok_pair and conn_ep:
                _ok_conn, msg_conn = self.adb_manager.connect_wifi(conn_ep)
                final_msg += f"\n[Conexão ({conn_ep})] {msg_conn}"
            self.on_refresh_requested_cb()
            self.root.after(0, self._finish_wifi_tab_pair, ok_pair, final_msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _finish_wifi_tab_pair(self, ok_pair: bool, msg: str) -> None:
        self.btn_wifi_pair.configure(state="normal", text="Parear e Conectar (adb pair + adb connect)")
        status = "✔ PAREAMENTO CONCLUÍDO" if ok_pair else "✖ FALHA NO PAREAMENTO"
        self._set_wifi_output(f"{status}:\n{msg}")
        self.wifi_saved_combo.configure(values=self._get_wifi_dropdown_values())

    def _on_restart_adb_clicked(self) -> None:
        def _worker() -> None:
            _ok, msg = self.adb_manager.restart_server()
            self.log_store.append(f"[ADB] {msg}")
            self.on_refresh_requested_cb()

        threading.Thread(target=_worker, daemon=True).start()

    def _on_open_appdata_clicked(self) -> None:
        cfg_dir = get_config_dir()
        self.log_store.append(f"[Config] Abrindo pasta de configuração: {cfg_dir}")
        try:
            open_directory_in_file_manager(cfg_dir)
        except Exception as exc:
            self.log_store.append(f"[Config] Erro ao abrir pasta: {exc}")

    def _on_reload_json_clicked(self) -> None:
        self.config_manager.reload()
        self.log_store.append("[Config] Configurações devices.json e commands.json recarregadas.")
        self._render_devices_view(force=True)

    def _get_verbose_btn_text(self) -> str:
        return "Diagnóstico: ATIVO" if self.command_runner.is_verbose_logs() else "Diagnóstico: Sob Demanda"

    def _on_toggle_verbose_logs_clicked(self) -> None:
        new_state = not self.command_runner.is_verbose_logs()
        self.command_runner.set_verbose_logs(new_state)
        self.log_store.set_verbose_mode(new_state)
        self.btn_toggle_verbose_logs.configure(
            text=self._get_verbose_btn_text(),
            fg_color=ACCENT_BLUE if new_state else BG_PILL,
            hover_color=ACCENT_BLUE_HOVER if new_state else BG_PILL_HOVER,
        )
        mode_desc = "ATIVADO (captura completa de scrcpy/gnirehtet)" if new_state else "DESATIVADO (apenas comandos, avisos e erros)"
        self.log_store.append(f"[Logs] Modo de diagnóstico detalhado {mode_desc}.")

    def _on_clear_logs_clicked(self) -> None:
        self.log_store.clear()
        self._refresh_full_logs()

    def _refresh_full_logs(self) -> None:
        with self._pending_log_lock:
            self._pending_log_lines.clear()
        text = self.log_store.get_all_text()
        self.logs_textbox.configure(state="normal")
        self.logs_textbox.delete("0.0", "end")
        if text:
            self._logs_has_placeholder = False
            self.logs_textbox.insert("0.0", text + "\n")
            self.logs_textbox.see("end")
        else:
            self._logs_has_placeholder = True
            self.logs_textbox.insert("0.0", "Nenhum evento registrado até o momento.\n")
        self.logs_textbox.configure(state="disabled")

    def _on_new_log_threadsafe(self, line: str) -> None:
        with self._pending_log_lock:
            self._pending_log_lines.append(line)
            if self._log_flush_scheduled:
                return
            self._log_flush_scheduled = True
        try:
            self.root.after(80, self._flush_pending_logs_ui)
        except Exception:
            with self._pending_log_lock:
                self._log_flush_scheduled = False

    def _flush_pending_logs_ui(self) -> None:
        with self._pending_log_lock:
            batch = list(self._pending_log_lines)
            self._pending_log_lines.clear()
            self._log_flush_scheduled = False

        if not batch:
            return

        try:
            if not self.root.winfo_exists():
                return
            self.logs_textbox.configure(state="normal")
            if self._logs_has_placeholder:
                self.logs_textbox.delete("0.0", "end")
                self._logs_has_placeholder = False

            if len(batch) > 120:
                omitted = len(batch) - 120
                batch = [f"... ({omitted} linha(s) intermediárias agrupadas) ...", *batch[-120:]]

            self.logs_textbox.insert("end", "\n".join(batch) + "\n")
            self.logs_textbox.see("end")
            self.logs_textbox.configure(state="disabled")
        except Exception:
            pass

    # =========================================================================
    # VISIBILIDADE E INTEGRAÇÃO COM SYSTEM TRAY
    # =========================================================================
    def show_and_focus(self, tab: str | None = None) -> None:
        """Exibe e traz a janela principal para frente."""
        if tab:
            self.switch_tab(tab)
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

    def hide_to_tray(self) -> None:
        """Oculta a janela principal mantendo o aplicativo ativo na bandeja do sistema."""
        try:
            self.root.withdraw()
            self.on_minimize_to_tray_cb()
        except Exception:
            pass
