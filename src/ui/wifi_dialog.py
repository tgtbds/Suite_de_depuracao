"""Diálogo para conexão direta e pareamento Wi-Fi (Android 11+) via ADB."""

from __future__ import annotations

import threading
from typing import Callable

import customtkinter as ctk

from src.core.adb_manager import AdbManager
from src.core.config_manager import ConfigManager


class WifiDialog(ctk.CTkToplevel):
    """Janela de Conexão Wi-Fi (`adb connect`) e Pareamento Android 11+ (`adb pair`)."""

    def __init__(
        self,
        master: ctk.CTk,
        adb_manager: AdbManager,
        config_manager: ConfigManager,
        initial_tab: str = "connect",
        on_connected: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master)
        self.adb_manager = adb_manager
        self.config_manager = config_manager
        self.on_connected = on_connected

        self.title("Suite de Depuração — Conexão e Pareamento Sem Fio (Wi-Fi)")
        self.geometry("540x430")
        self.resizable(False, False)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=0, column=0, sticky="nsew", padx=16, pady=(12, 8))

        self.tab_connect = self.tabview.add("Conectar via Wi-Fi")
        self.tab_pair = self.tabview.add("Parear Novo Aparelho (Android 11+)")

        self._build_connect_tab()
        self._build_pair_tab()

        if initial_tab == "pair":
            self.tabview.set("Parear Novo Aparelho (Android 11+)")
        else:
            self.tabview.set("Conectar via Wi-Fi")

        self.output_box = ctk.CTkTextbox(
            self,
            height=90,
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self.output_box.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        self._set_output("Pronto. Selecione Conectar ou Parear acima.")

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(20, self._activate_window)

    def _activate_window(self) -> None:
        try:
            self.lift()
            self.attributes("-topmost", True)
            self.focus_force()
        except Exception:
            pass

    def _build_connect_tab(self) -> None:
        self.tab_connect.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.tab_connect,
            text="Endereço IP:Porta de Depuração Sem Fio:",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))

        self.connect_endpoint_entry = ctk.CTkEntry(
            self.tab_connect,
            placeholder_text="Ex.: 192.168.1.50:5555 ou 192.168.1.50:41235",
            height=34,
        )
        self.connect_endpoint_entry.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))

        last_ep = self.config_manager.get_last_wifi_endpoint()
        if last_ep:
            self.connect_endpoint_entry.insert(0, last_ep)

        self.connect_endpoint_entry.bind("<Return>", lambda _e: self._on_connect_clicked())

        hint = (
            "Dica: Em 'Depuração por Wi-Fi' no Android, use o endereço IP e porta "
            "exibidos na seção principal (ou porta 5555 após ativar TCP/IP via USB)."
        )
        ctk.CTkLabel(
            self.tab_connect,
            text=hint,
            font=ctk.CTkFont(size=11),
            text_color="gray70",
            wraplength=470,
            justify="left",
        ).grid(row=2, column=0, sticky="w", padx=10, pady=(0, 14))

        self.btn_connect = ctk.CTkButton(
            self.tab_connect,
            text="Conectar Agora (adb connect)",
            height=36,
            command=self._on_connect_clicked,
        )
        self.btn_connect.grid(row=3, column=0, sticky="ew", padx=10, pady=(4, 8))

    def _build_pair_tab(self) -> None:
        self.tab_pair.grid_columnconfigure(0, weight=1)
        self.tab_pair.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.tab_pair,
            text="1. IP:Porta de Pareamento:",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=8, pady=(6, 2))

        ctk.CTkLabel(
            self.tab_pair,
            text="2. Código de 6 dígitos:",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).grid(row=0, column=1, sticky="w", padx=8, pady=(6, 2))

        self.pair_endpoint_entry = ctk.CTkEntry(
            self.tab_pair,
            placeholder_text="Ex.: 192.168.1.50:37123",
            height=32,
        )
        self.pair_endpoint_entry.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 8))

        last_ep = self.config_manager.get_last_wifi_endpoint()
        if last_ep and ":" in last_ep:
            host_only = last_ep.split(":", 1)[0]
            self.pair_endpoint_entry.insert(0, f"{host_only}:")

        self.pair_code_entry = ctk.CTkEntry(
            self.tab_pair,
            placeholder_text="Ex.: 123456",
            height=32,
        )
        self.pair_code_entry.grid(row=1, column=1, sticky="ew", padx=8, pady=(0, 8))

        ctk.CTkLabel(
            self.tab_pair,
            text="3. IP:Porta de Depuração (para conectar automaticamente após parear):",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=8, pady=(4, 2))

        self.pair_connect_entry = ctk.CTkEntry(
            self.tab_pair,
            placeholder_text="Opcional — Ex.: 192.168.1.50:41555 (ou apenas a porta: 41555)",
            height=32,
        )
        self.pair_connect_entry.grid(row=3, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 10))
        if last_ep:
            self.pair_connect_entry.insert(0, last_ep)

        self.btn_pair = ctk.CTkButton(
            self.tab_pair,
            text="Parear e Conectar (adb pair + adb connect)",
            height=36,
            command=self._on_pair_clicked,
        )
        self.btn_pair.grid(row=4, column=0, columnspan=2, sticky="ew", padx=8, pady=(4, 6))

    def _set_output(self, text: str) -> None:
        if not self.winfo_exists():
            return
        self.output_box.configure(state="normal")
        self.output_box.delete("0.0", "end")
        self.output_box.insert("0.0", text)
        self.output_box.see("end")
        self.output_box.configure(state="disabled")

    def _on_connect_clicked(self) -> None:
        endpoint = self.connect_endpoint_entry.get().strip()
        if not endpoint:
            self._set_output("Por favor, preencha o campo IP:Porta antes de conectar.")
            return

        self.btn_connect.configure(state="disabled", text="Conectando...")
        self._set_output(f"Executando: adb connect {endpoint} ...")

        def _worker() -> None:
            ok, msg = self.adb_manager.connect_wifi(endpoint)
            self.after(0, self._finish_connect, ok, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _finish_connect(self, ok: bool, msg: str) -> None:
        if not self.winfo_exists():
            return
        self.btn_connect.configure(state="normal", text="Conectar Agora (adb connect)")
        prefix = "✔ CONECTADO COM SUCESSO" if ok else "✖ FALHA NA CONEXÃO"
        self._set_output(f"{prefix}:\n{msg}")
        if ok and self.on_connected:
            try:
                self.on_connected()
            except Exception:
                pass

    def _on_pair_clicked(self) -> None:
        pair_ep = self.pair_endpoint_entry.get().strip()
        pair_code = self.pair_code_entry.get().strip()
        conn_ep = self.pair_connect_entry.get().strip()

        if not pair_ep or ":" not in pair_ep:
            self._set_output("Informe o endereço IP:Porta de pareamento (ex.: 192.168.1.50:37123).")
            return
        if not pair_code:
            self._set_output("Informe o código de pareamento de 6 dígitos exibido no celular.")
            return

        # Se o usuário digitou apenas a porta no campo de conexão, aproveita o IP do pareamento
        if conn_ep and ":" not in conn_ep and conn_ep.isdigit():
            host_ip = pair_ep.split(":", 1)[0]
            conn_ep = f"{host_ip}:{conn_ep}"

        self.btn_pair.configure(state="disabled", text="Pareando...")
        self._set_output(f"Executando: adb pair {pair_ep} {pair_code} ...")

        def _worker() -> None:
            ok_pair, msg_pair = self.adb_manager.pair_wifi(pair_ep, pair_code)
            final_msg = f"[Pareamento] {msg_pair}"
            ok_conn = False
            if ok_pair and conn_ep:
                ok_conn, msg_conn = self.adb_manager.connect_wifi(conn_ep)
                final_msg += f"\n[Conexão ({conn_ep})] {msg_conn}"
                self.after(0, self._update_connect_entry_after_pair, conn_ep)
            self.after(0, self._finish_pair, ok_pair, ok_conn, final_msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _update_connect_entry_after_pair(self, conn_ep: str) -> None:
        if not self.winfo_exists():
            return
        self.connect_endpoint_entry.delete(0, "end")
        self.connect_endpoint_entry.insert(0, conn_ep)

    def _finish_pair(self, ok_pair: bool, ok_conn: bool, msg: str) -> None:
        if not self.winfo_exists():
            return
        self.btn_pair.configure(state="normal", text="Parear e Conectar (adb pair + adb connect)")
        status = "✔ PAREAMENTO CONCLUÍDO" if ok_pair else "✖ FALHA NO PAREAMENTO"
        self._set_output(f"{status}:\n{msg}")
        if (ok_pair or ok_conn) and self.on_connected:
            try:
                self.on_connected()
            except Exception:
                pass

    def _on_close(self) -> None:
        self.destroy()
