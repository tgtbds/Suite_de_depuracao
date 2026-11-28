"""Motor de execução de comandos de config/commands.json com interpolação de placeholders e gestão de processos."""

from __future__ import annotations

import logging
import shlex
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from src.core.adb_manager import AdbDevice
from src.core.paths import (
    get_adb_path,
    get_base_dir,
    get_gnirehtet_dir,
    get_gnirehtet_path,
    get_isolated_env,
    get_scrcpy_dir,
    get_scrcpy_path,
)

logger = logging.getLogger("SuiteDepuracao.CommandRunner")

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


@dataclass
class ManagedProcessGroup:
    """Representa um processo simples ou grupo composto (ex.: microfone + vídeo) gerenciado pela aplicação."""

    command_id: str
    command_name: str
    device_serial: str
    primary_process: subprocess.Popen[str] | None = None
    auxiliary_processes: list[subprocess.Popen[str]] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)

    def terminate_all(self) -> None:
        """Encerra todos os processos do grupo com segurança."""
        procs = [*self.auxiliary_processes]
        if self.primary_process is not None:
            procs.append(self.primary_process)

        for proc in procs:
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass

        for proc in procs:
            if proc and proc.poll() is None:
                try:
                    proc.wait(timeout=1.5)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass


class CommandRunner:
    """Interpola placeholders e gerencia a execução de comandos simples, compostos e gnirehtet."""

    def __init__(self, log_callback: Callable[[str], None] | None = None) -> None:
        self._log_callback = log_callback
        self._lock = threading.RLock()
        self._active_groups: list[ManagedProcessGroup] = []

    def _emit_log(self, message: str) -> None:
        logger.info(message)
        if self._log_callback:
            try:
                self._log_callback(message)
            except Exception:
                pass

    def build_placeholders(self, device: AdbDevice) -> dict[str, str]:
        """Constrói o dicionário oficial de placeholders para um dispositivo."""
        return {
            "adb": str(get_adb_path()),
            "scrcpy": str(get_scrcpy_path()),
            "gnirehtet": str(get_gnirehtet_path()),
            "serial": device.serial,
            "device_name": device.display_name,
        }

    def interpolate(self, template: str, device: AdbDevice) -> str:
        """Substitui `{adb}`, `{scrcpy}`, `{gnirehtet}`, `{serial}` e `{device_name}` no template."""
        mapping = self.build_placeholders(device)
        result = template
        for key, value in mapping.items():
            result = result.replace(f"{{{key}}}", value)
        return result

    def split_command_args(self, command_str: str) -> list[str]:
        """Converte uma linha de comando interpolada em lista de argumentos compatível com Windows."""
        return shlex.split(command_str, posix=True)

    def _determine_working_dir(self, args: list[str]) -> Path:
        if not args:
            return get_base_dir()
        exe_lower = Path(args[0]).name.lower()
        if "scrcpy" in exe_lower:
            return get_scrcpy_dir()
        if "gnirehtet" in exe_lower:
            return get_gnirehtet_dir()
        return get_base_dir()

    def _spawn_process(self, command_str: str) -> subprocess.Popen[str]:
        """Inicia um processo filho com ambiente isolado e sem janela preta de console."""
        args = self.split_command_args(command_str)
        cwd = self._determine_working_dir(args)
        self._emit_log(f"[Runner] Iniciando: {command_str}")

        proc = subprocess.Popen(
            args,
            cwd=str(cwd),
            env=get_isolated_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )

        # Thread daemon para drenar stdout/stderr e registrar no log da aplicação
        exe_tag = Path(args[0]).name if args else "proc"

        def _drain_output(p: subprocess.Popen[str], tag: str) -> None:
            try:
                if p.stdout:
                    for line in p.stdout:
                        clean = line.strip()
                        if clean:
                            self._emit_log(f"[{tag}:{p.pid}] {clean}")
            except Exception:
                pass

        threading.Thread(target=_drain_output, args=(proc, exe_tag), daemon=True).start()
        return proc

    def kill_existing_process_by_name(self, image_name: str = "gnirehtet.exe") -> None:
        """Encerra instâncias anteriores gerenciadas e chama taskkill silencioso para garantir limpeza."""
        with self._lock:
            for grp in list(self._active_groups):
                if grp.command_id == "usb_internet" or image_name.lower() in grp.command_name.lower():
                    grp.terminate_all()
                    self._active_groups.remove(grp)

        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", image_name],
                capture_output=True,
                text=True,
                timeout=4.0,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception:
            pass

    def execute_command(
        self,
        command_spec: dict[str, Any],
        device: AdbDevice,
    ) -> ManagedProcessGroup:
        """Executa uma definição de comando (`single`, `composite` ou `gnirehtet`) para um dispositivo."""
        cmd_id = str(command_spec.get("id", "custom"))
        cmd_name = str(command_spec.get("name", cmd_id))
        cmd_type = str(command_spec.get("type", "single")).lower()

        group = ManagedProcessGroup(
            command_id=cmd_id,
            command_name=cmd_name,
            device_serial=device.serial,
        )
        with self._lock:
            self._active_groups.append(group)

        if cmd_type == "composite":
            threading.Thread(
                target=self._run_composite_flow,
                args=(command_spec, device, group),
                daemon=True,
            ).start()
            return group

        if cmd_type == "gnirehtet" or command_spec.get("kill_existing"):
            kill_target = str(command_spec.get("kill_existing", "gnirehtet.exe"))
            self._emit_log(f"[Runner] Encerrando instância anterior de {kill_target}...")
            self.kill_existing_process_by_name(kill_target)
            with self._lock:
                if group not in self._active_groups:
                    self._active_groups.append(group)

        raw_cmd = str(command_spec.get("command", ""))
        interpolated = self.interpolate(raw_cmd, device)
        proc = self._spawn_process(interpolated)
        group.primary_process = proc
        return group

    def _run_composite_flow(
        self,
        command_spec: dict[str, Any],
        device: AdbDevice,
        group: ManagedProcessGroup,
    ) -> None:
        """Executa fluxo composto (ex.: Webcam com microfone):
        1. Inicia processo auxiliar (áudio) em background.
        2. Aguarda `delay_seconds` (padrão 2.0s).
        3. Inicia processo principal (vídeo).
        4. Quando a janela de vídeo fechar, encerra automaticamente o processo auxiliar de áudio.
        """
        bg_template = str(command_spec.get("background_command", ""))
        primary_template = str(command_spec.get("primary_command", ""))
        delay_sec = float(command_spec.get("delay_seconds", 2.0))
        terminate_bg = bool(command_spec.get("terminate_background_on_primary_exit", True))

        bg_cmd = self.interpolate(bg_template, device)
        primary_cmd = self.interpolate(primary_template, device)

        bg_proc: subprocess.Popen[str] | None = None
        try:
            self._emit_log(f"[Composto] Iniciando processo auxiliar de áudio para {device.display_name}...")
            bg_proc = self._spawn_process(bg_cmd)
            group.auxiliary_processes.append(bg_proc)

            if delay_sec > 0:
                time.sleep(delay_sec)

            self._emit_log(f"[Composto] Iniciando processo principal de vídeo para {device.display_name}...")
            primary_proc = self._spawn_process(primary_cmd)
            group.primary_process = primary_proc

            primary_proc.wait()
            self._emit_log(f"[Composto] Janela principal encerrada ({group.command_name}).")
        except Exception as exc:
            self._emit_log(f"[Composto] Erro na execução composta: {exc}")
        finally:
            if terminate_bg and bg_proc is not None and bg_proc.poll() is None:
                self._emit_log("[Composto] Encerrando processo auxiliar de áudio automaticamente...")
                try:
                    bg_proc.terminate()
                    bg_proc.wait(timeout=1.5)
                except Exception:
                    try:
                        bg_proc.kill()
                    except Exception:
                        pass
            with self._lock:
                if group in self._active_groups:
                    self._active_groups.remove(group)

    def terminate_all(self) -> None:
        """Encerra todos os processos gerenciados pela aplicação ao sair."""
        with self._lock:
            groups = list(self._active_groups)
            self._active_groups.clear()

        if groups:
            self._emit_log(f"[Runner] Encerrando {len(groups)} grupo(s) de processos ativos...")
        for grp in groups:
            grp.terminate_all()
