"""Janela de visualização de logs e erros da Suite de Depuração."""

from __future__ import annotations

import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

import customtkinter as ctk

from src.core.paths import get_logs_dir


class LogStore:
    """Armazena logs em memória (thread-safe) e persiste em logs/suite_depuracao.log."""

    def __init__(self, max_entries: int = 1000) -> None:
        self._lock = threading.RLock()
        self._entries: deque[str] = deque(maxlen=max_entries)
        self._listeners: list[Callable[[str], None]] = []
        self._log_file: Path = get_logs_dir() / "suite_depuracao.log"
        self.verbose_mode: bool = False

    def set_verbose_mode(self, enabled: bool) -> None:
        with self._lock:
            self.verbose_mode = bool(enabled)

    def append(self, message: str) -> None:
        msg = (message or "").strip()
        if not msg or "Nenhum evento registrado até o momento." in msg:
            return
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        formatted = f"[{timestamp}] {msg}"
        with self._lock:
            if self._entries and self._entries[-1].endswith(f"] {msg}"):
                # Evita duplicar exatamente a mesma linha de status consecutivo no mesmo segundo
                if self._entries[-1] == formatted:
                    return
            self._entries.append(formatted)
            listeners = list(self._listeners)
            try:
                with self._log_file.open("a", encoding="utf-8") as f:
                    f.write(formatted + "\n")
            except Exception:
                pass

        for listener in listeners:
            try:
                listener(formatted)
            except Exception:
                pass

    def get_all_text(self) -> str:
        with self._lock:
            return "\n".join(self._entries)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def add_listener(self, callback: Callable[[str], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[str], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)


class LogWindow(ctk.CTkToplevel):
    """Janela CustomTkinter para exibir logs em tempo real."""

    def __init__(self, master: ctk.CTk, log_store: LogStore) -> None:
        super().__init__(master)
        self.log_store = log_store
        self.title("Suite de Depuração — Logs e Diagnóstico")
        self.geometry("780x480")
        self.minsize(560, 320)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 6))
        header_frame.grid_columnconfigure(0, weight=1)

        title_lbl = ctk.CTkLabel(
            header_frame,
            text="Histórico de Execução e Comandos ADB / scrcpy / gnirehtet",
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="w",
        )
        title_lbl.grid(row=0, column=0, sticky="w")

        btn_clear = ctk.CTkButton(
            header_frame,
            text="Limpar Logs",
            width=110,
            height=30,
            command=self._on_clear,
        )
        btn_clear.grid(row=0, column=1, padx=(8, 0))

        self.btn_verbose = ctk.CTkButton(
            header_frame,
            text=self._get_verbose_label(),
            width=155,
            height=30,
            fg_color="#2563EB" if self.log_store.verbose_mode else "#334155",
            command=self._on_toggle_verbose,
        )
        self.btn_verbose.grid(row=0, column=2, padx=(8, 0))

        btn_refresh = ctk.CTkButton(
            header_frame,
            text="Atualizar",
            width=100,
            height=30,
            command=self._refresh_full,
        )
        btn_refresh.grid(row=0, column=3, padx=(8, 0))

        self.textbox = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=12),
            wrap="word",
        )
        self.textbox.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

        self._pending_lines: list[str] = []
        self._pending_lock = threading.Lock()
        self._flush_scheduled = False
        self._has_placeholder = False

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_full()
        self.log_store.add_listener(self._on_new_log_threadsafe)

        self.after(20, self._bring_to_front)

    def _get_verbose_label(self) -> str:
        return "Diagnóstico: ATIVO" if self.log_store.verbose_mode else "Diagnóstico: Sob Demanda"

    def _on_toggle_verbose(self) -> None:
        new_state = not self.log_store.verbose_mode
        self.log_store.set_verbose_mode(new_state)
        self.btn_verbose.configure(
            text=self._get_verbose_label(),
            fg_color="#2563EB" if new_state else "#334155",
        )
        estado_str = "ATIVADO (captura detalhada)" if new_state else "DESATIVADO (apenas eventos e erros)"
        self.log_store.append(f"[Logs] Modo de diagnóstico detalhado {estado_str}.")

    def _bring_to_front(self) -> None:
        try:
            self.lift()
            self.focus_force()
        except Exception:
            pass

    def _refresh_full(self) -> None:
        with self._pending_lock:
            self._pending_lines.clear()
        text = self.log_store.get_all_text()
        self.textbox.configure(state="normal")
        self.textbox.delete("0.0", "end")
        if text:
            self._has_placeholder = False
            self.textbox.insert("0.0", text + "\n")
            self.textbox.see("end")
        else:
            self._has_placeholder = True
            self.textbox.insert("0.0", "Nenhum evento registrado até o momento.\n")
        self.textbox.configure(state="disabled")

    def _on_new_log_threadsafe(self, line: str) -> None:
        with self._pending_lock:
            self._pending_lines.append(line)
            if self._flush_scheduled:
                return
            self._flush_scheduled = True
        try:
            self.after(80, self._flush_pending_ui)
        except Exception:
            with self._pending_lock:
                self._flush_scheduled = False

    def _flush_pending_ui(self) -> None:
        with self._pending_lock:
            batch = list(self._pending_lines)
            self._pending_lines.clear()
            self._flush_scheduled = False

        if not batch or not self.winfo_exists():
            return

        self.textbox.configure(state="normal")
        if self._has_placeholder:
            self.textbox.delete("0.0", "end")
            self._has_placeholder = False

        # Agrupa até as últimas 120 linhas da rajada para não congelar a UI
        if len(batch) > 120:
            omitted = len(batch) - 120
            batch = [f"... ({omitted} linha(s) intermediárias agrupadas) ...", *batch[-120:]]

        self.textbox.insert("end", "\n".join(batch) + "\n")
        self.textbox.see("end")
        self.textbox.configure(state="disabled")

    def _on_clear(self) -> None:
        self.log_store.clear()
        self._refresh_full()

    def _on_close(self) -> None:
        self.log_store.remove_listener(self._on_new_log_threadsafe)
        self.destroy()
