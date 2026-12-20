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
    IS_WINDOWS,
    get_adb_path,
    get_base_dir,
    get_existing_cwd,
    get_gnirehtet_dir,
    get_gnirehtet_path,
    get_isolated_env,
    get_scrcpy_dir,
    get_scrcpy_path,
)

logger = logging.getLogger("SuiteDepuracao.CommandRunner")

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if IS_WINDOWS else 0


def _win_subprocess_kwargs() -> dict[str, Any]:
    """Retorna kwargs exclusivos do Windows para ocultar janelas de console em subprocessos."""
    return {"creationflags": CREATE_NO_WINDOW} if IS_WINDOWS else {}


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
        self._verbose_logs: bool = False

    def set_verbose_logs(self, enabled: bool) -> None:
        """Ativa ou desativa a captura detalhada de stdout/stderr dos processos filhos."""
        self._verbose_logs = bool(enabled)

    def is_verbose_logs(self) -> bool:
        return self._verbose_logs

    def _emit_log(self, message: str) -> None:
        logger.info(message)
        if self._log_callback:
            try:
                self._log_callback(message)
            except Exception:
                pass

    @staticmethod
    def _is_important_process_line(line: str) -> bool:
        """Filtra linhas críticas/erros/avisos quando o modo de diagnóstico detalhado não está ativo."""
        low = line.lower()
        important_tokens = (
            "error",
            "erro",
            "warn",
            "aviso",
            "fail",
            "exception",
            "mediacodec",
            "codec",
            "demuxer",
            "camera",
            "disconnected",
            "unauthorized",
            "offline",
            "killed",
            "cannot",
            "could not",
            "refused",
        )
        return any(tok in low for tok in important_tokens)

    @staticmethod
    def _detect_camera_or_codec_conflict(recent_lines: list[str], elapsed_sec: float, returncode: int | None) -> str | None:
        """Identifica falhas típicas de MediaCodec / câmera / demuxer logo após iniciar o scrcpy."""
        joined = "\n".join(recent_lines).lower()
        has_codec_err = any(
            token in joined
            for token in (
                "mediacodec",
                "demuxer error",
                "camera",
                "configurefailed",
                "illegalstateexception",
                "codec",
                "video encoder",
            )
        )
        has_error_flag = any(t in joined for t in ("error", "exception", "failed", "abrupt"))
        if (has_codec_err and has_error_flag) or (returncode not in (0, None) and elapsed_sec < 6.0 and has_codec_err):
            return (
                "[Diagnóstico] Possível conflito de câmera/encoder (MediaCodec / Demuxer) detectado no aparelho. "
                "O servidor ADB NÃO foi reiniciado para preservar sua conexão Wi-Fi ativa. "
                "Sugestão: feche apps que estejam usando a câmera no celular ou teste alternar entre "
                "câmera Traseira/Frontal ou outro preset de resolução/codec."
            )
        return None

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
            return get_existing_cwd(get_base_dir())
        exe_lower = Path(args[0]).name.lower()
        if "scrcpy" in exe_lower:
            return get_existing_cwd(get_scrcpy_dir())
        if "gnirehtet" in exe_lower:
            return get_existing_cwd(get_gnirehtet_dir())
        return get_existing_cwd(get_base_dir())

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
            **_win_subprocess_kwargs(),
        )

        # Thread daemon para drenar stdout/stderr e registrar no log da aplicação sem bloquear nem inundar a UI
        exe_tag = Path(args[0]).name if args else "proc"
        spawn_time = time.time()

        def _drain_output(p: subprocess.Popen[str], tag: str) -> None:
            recent_lines: list[str] = []
            try:
                if p.stdout:
                    for line in p.stdout:
                        clean = line.strip()
                        if not clean:
                            continue
                        recent_lines.append(clean)
                        if len(recent_lines) > 40:
                            recent_lines.pop(0)
                        if self._verbose_logs or self._is_important_process_line(clean):
                            self._emit_log(f"[{tag}:{p.pid}] {clean}")
            except Exception:
                pass
            finally:
                rc = p.poll()
                if rc is None:
                    try:
                        rc = p.wait(timeout=1.0)
                    except Exception:
                        rc = p.poll()
                elapsed = time.time() - spawn_time
                if "scrcpy" in tag.lower():
                    diag = self._detect_camera_or_codec_conflict(recent_lines, elapsed, rc)
                    if diag:
                        self._emit_log(diag)
                if rc not in (0, None):
                    self._emit_log(f"[Runner] Processo {tag} (PID {p.pid}) finalizado com código {rc} após {elapsed:.1f}s.")
                elif self._verbose_logs:
                    self._emit_log(f"[Runner] Processo {tag} (PID {p.pid}) encerrado normalmente.")

        threading.Thread(target=_drain_output, args=(proc, exe_tag), daemon=True).start()
        return proc

    def kill_existing_process_by_name(self, image_name: str = "gnirehtet.exe") -> None:
        """Encerra instâncias anteriores gerenciadas e garante limpeza via taskkill (Windows) ou pkill (Linux)."""
        with self._lock:
            for grp in list(self._active_groups):
                if grp.command_id == "usb_internet" or image_name.lower() in grp.command_name.lower():
                    grp.terminate_all()
                    self._active_groups.remove(grp)

        try:
            if IS_WINDOWS:
                subprocess.run(
                    ["taskkill", "/F", "/IM", image_name],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=4.0,
                    **_win_subprocess_kwargs(),
                )
            else:
                proc_name = image_name[:-4] if image_name.lower().endswith(".exe") else image_name
                subprocess.run(
                    ["pkill", "-x", proc_name],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=4.0,
                )
        except Exception:
            pass

    def is_gnirehtet_running(self) -> bool:
        """Verifica se há uma instância gerenciada ou processo `gnirehtet` ativo no sistema."""
        with self._lock:
            for grp in list(self._active_groups):
                if grp.command_id == "usb_internet" or "gnirehtet" in grp.command_name.lower():
                    if grp.primary_process is not None and grp.primary_process.poll() is None:
                        return True
        try:
            if IS_WINDOWS:
                res = subprocess.run(
                    ["tasklist", "/FI", "IMAGENAME eq gnirehtet.exe", "/NH"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=3.0,
                    **_win_subprocess_kwargs(),
                )
                return "gnirehtet.exe" in (res.stdout or "").lower()
            res = subprocess.run(
                ["pgrep", "-x", "gnirehtet"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=3.0,
            )
            return res.returncode == 0
        except Exception:
            return False

    def start_usb_internet(self, device: AdbDevice) -> ManagedProcessGroup:
        """Inicia o compartilhamento de Internet USB (`gnirehtet run <serial>`), encerrando instâncias anteriores."""
        spec = {
            "id": "usb_internet",
            "name": "Internet USB",
            "type": "gnirehtet",
            "kill_existing": "gnirehtet.exe",
            "command": '"{gnirehtet}" run {serial}',
        }
        return self.execute_command(spec, device)

    def stop_usb_internet(self, device: AdbDevice | None = None) -> None:
        """Desliga a Internet USB:
        1. Encerra `gnirehtet.exe` no Windows (`taskkill /f /im gnirehtet.exe` + grupo gerenciado).
        2. Envia o intent oficial `com.genymobile.gnirehtet.STOP` para encerrar o túnel VPN no Android.
        3. Registra no log: `[Internet USB] Túnel encerrado e dispositivo desconectado da rede do PC.`
        """
        def _worker() -> None:
            self.kill_existing_process_by_name("gnirehtet.exe")
            if device is not None and device.serial and device.state == "device":
                adb_exe = str(get_adb_path())
                stop_cmd = [
                    adb_exe,
                    "-s",
                    device.serial,
                    "shell",
                    "am",
                    "start",
                    "-a",
                    "com.genymobile.gnirehtet.STOP",
                    "-n",
                    "com.genymobile.gnirehtet/.GnirehtetActivity",
                ]
                try:
                    subprocess.run(
                        stop_cmd,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=6.0,
                        env=get_isolated_env(),
                        **_win_subprocess_kwargs(),
                    )
                except Exception as exc:
                    logger.debug("Aviso ao enviar intent STOP do gnirehtet: %s", exc)
            self._emit_log("[Internet USB] Túnel encerrado e dispositivo desconectado da rede do PC.")

        threading.Thread(target=_worker, daemon=True).start()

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
            raw_cmd = str(command_spec.get("command", ""))
            interpolated = self.interpolate(raw_cmd, device)

            def _run_gnirehtet_flow() -> None:
                self._emit_log(f"[Runner] Encerrando instância anterior de {kill_target}...")
                self.kill_existing_process_by_name(kill_target)
                with self._lock:
                    if group not in self._active_groups:
                        self._active_groups.append(group)
                try:
                    proc = self._spawn_process(interpolated)
                    group.primary_process = proc
                except FileNotFoundError as exc:
                    self._emit_log(f"[Runner] ERRO: Executável não encontrado ({exc}).")
                except Exception as exc:
                    self._emit_log(f"[Runner] ERRO ao iniciar {cmd_name}: {exc}")

            threading.Thread(target=_run_gnirehtet_flow, daemon=True).start()
            return group

        raw_cmd = str(command_spec.get("command", ""))
        interpolated = self.interpolate(raw_cmd, device)

        def _run_single_flow() -> None:
            try:
                proc = self._spawn_process(interpolated)
                group.primary_process = proc
            except FileNotFoundError as exc:
                self._emit_log(f"[Runner] ERRO: Executável não encontrado ({exc}).")
            except Exception as exc:
                self._emit_log(f"[Runner] ERRO ao iniciar {cmd_name}: {exc}")

        threading.Thread(target=_run_single_flow, daemon=True).start()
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
