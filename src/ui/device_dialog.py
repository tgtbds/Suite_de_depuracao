"""Diálogo modal para renomear ou salvar um dispositivo Android em config/devices.json."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from src.core.adb_manager import AdbDevice
from src.core.config_manager import ConfigManager


class DeviceDialog(ctk.CTkToplevel):
    """Janela modal para editar o nome amigável de um aparelho."""

    def __init__(
        self,
        master: ctk.CTk,
        device: AdbDevice,
        config_manager: ConfigManager,
        on_saved: Callable[[AdbDevice], None] | None = None,
    ) -> None:
        super().__init__(master)
        self.device = device
        self.config_manager = config_manager
        self.on_saved = on_saved

        self.title(f"Renomear Aparelho — {device.display_name}")
        self.geometry("460x260")
        self.resizable(False, False)

        self.grid_columnconfigure(0, weight=1)

        info_frame = ctk.CTkFrame(self)
        info_frame.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        info_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            info_frame,
            text="Serial Atual:",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(8, 2))
        ctk.CTkLabel(
            info_frame,
            text=device.serial,
            font=ctk.CTkFont(family="Consolas", size=12),
        ).grid(row=0, column=1, sticky="w", padx=10, pady=(8, 2))

        ctk.CTkLabel(
            info_frame,
            text="Serial Físico / Modelo:",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).grid(row=1, column=0, sticky="w", padx=10, pady=(2, 8))
        hw_model = f"{device.hardware_serial or 'N/D'} — {device.model or 'Desconhecido'}"
        ctk.CTkLabel(
            info_frame,
            text=hw_model,
            font=ctk.CTkFont(size=12),
        ).grid(row=1, column=1, sticky="w", padx=10, pady=(2, 8))

        ctk.CTkLabel(
            self,
            text="Nome amigável exibido no menu da bandeja:",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=18, pady=(4, 4))

        self.name_entry = ctk.CTkEntry(
            self,
            placeholder_text="Ex.: Moto G34, Moto Edge 60",
            height=34,
        )
        self.name_entry.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))
        self.name_entry.insert(0, device.display_name)
        self.name_entry.bind("<Return>", lambda _e: self._on_save())

        self.status_label = ctk.CTkLabel(
            self,
            text="",
            text_color="#FF6B6B",
            font=ctk.CTkFont(size=12),
        )
        self.status_label.grid(row=3, column=0, sticky="w", padx=18)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=4, column=0, sticky="e", padx=16, pady=(8, 14))

        ctk.CTkButton(
            btn_frame,
            text="Cancelar",
            fg_color="gray40",
            hover_color="gray30",
            width=100,
            command=self._on_cancel,
        ).grid(row=0, column=0, padx=(0, 8))

        ctk.CTkButton(
            btn_frame,
            text="Salvar Nome",
            width=120,
            command=self._on_save,
        ).grid(row=0, column=1)

        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.after(20, self._activate_modal)

    def _activate_modal(self) -> None:
        try:
            self.lift()
            self.attributes("-topmost", True)
            self.grab_set()
            self.name_entry.focus_set()
            self.name_entry.select_range(0, "end")
        except Exception:
            pass

    def _on_save(self) -> None:
        new_name = self.name_entry.get().strip()
        if not new_name:
            self.status_label.configure(text="Informe um nome válido para o aparelho.")
            return

        self.config_manager.rename_device(self.device, new_name)
        if self.on_saved:
            try:
                self.on_saved(self.device)
            except Exception:
                pass
        self._close()

    def _on_cancel(self) -> None:
        self._close()

    def _close(self) -> None:
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
