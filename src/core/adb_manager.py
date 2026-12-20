"""Gerenciador do ADB: descoberta de dispositivos, parser USB/Wi-Fi/mDNS, pair, connect e TCP/IP."""

from __future__ import annotations

import logging
import re
import subprocess
from dataclasses import dataclass, field
from typing import Any, Callable

from src.core.paths import IS_WINDOWS, get_adb_path, get_existing_cwd, get_isolated_env, get_platform_tools_dir

logger = logging.getLogger("SuiteDepuracao.ADBManager")

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if IS_WINDOWS else 0

_IPV4_PORT_RE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})$")
_HOST_PORT_RE = re.compile(r"^([^:\s]+):(\d{1,5})$")
_WLAN_INET_RE = re.compile(r"\binet\s+(\d{1,3}(?:\.\d{1,3}){3})(?:/\d+)?")
_IP_ROUTE_SRC_RE = re.compile(r"\bsrc\s+(\d{1,3}(?:\.\d{1,3}){3})\b")


@dataclass
class AdbDevice:
    """Representa um dispositivo Android detectado via ADB."""

    serial: str
    state: str  # 'device', 'unauthorized', 'offline', etc.
    connection_type: str  # 'USB' ou 'Wi-Fi'
    model: str = ""
    product: str = ""
    device_code: str = ""
    transport_id: str = ""
    hardware_serial: str = ""
    friendly_name: str = ""
    last_wifi_endpoint: str = ""
    raw_attributes: dict[str, str] = field(default_factory=dict)

    @property
    def is_authorized(self) -> bool:
        return self.state == "device"

    @property
    def is_wifi(self) -> bool:
        return self.connection_type == "Wi-Fi"

    @property
    def display_name(self) -> str:
        if self.friendly_name:
            return self.friendly_name
        if self.model:
            return self.model.replace("_", " ")
        if self.product:
            return self.product
        return self.serial

    @property
    def menu_label(self) -> str:
        if self.state == "unauthorized":
            return f"⚠ Dispositivo não autorizado ({self.serial})"
        if self.state == "offline":
            return f"⚠ {self.display_name} [Offline] ({self.serial})"
        return f"✔ {self.display_name} [{self.connection_type}] ({self.serial})"


def is_wifi_serial(serial: str) -> bool:
    """Determina se um serial do ADB corresponde a uma conexão Wi-Fi / mDNS.

    Critérios:
    - Contém ':' e uma porta numérica (ex.: 192.168.1.50:5555), ou
    - Termina em '._adb-tls-connect._tcp' (mDNS TLS do Android 11+).
    """
    s = serial.strip()
    if s.endswith("._adb-tls-connect._tcp"):
        return True
    if _HOST_PORT_RE.match(s):
        return True
    return False


def is_ip_port_endpoint(serial: str) -> bool:
    """Retorna True se o serial estiver no formato IP:porta ou host:porta."""
    return bool(_HOST_PORT_RE.match(serial.strip()))


def parse_adb_devices_output(output: str) -> list[AdbDevice]:
    """Faz o parse da saída de `adb devices -l`."""
    devices: list[AdbDevice] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("List of devices attached") or line.startswith("* daemon"):
            continue

        parts = line.split()
        if len(parts) < 2:
            continue

        serial = parts[0]
        state = parts[1]
        attrs: dict[str, str] = {}
        for token in parts[2:]:
            if ":" in token:
                k, v = token.split(":", 1)
                attrs[k] = v

        conn_type = "Wi-Fi" if is_wifi_serial(serial) else "USB"
        model = attrs.get("model", "").replace("_", " ")
        product = attrs.get("product", "")
        device_code = attrs.get("device", "")
        transport_id = attrs.get("transport_id", "")

        devices.append(
            AdbDevice(
                serial=serial,
                state=state,
                connection_type=conn_type,
                model=model,
                product=product,
                device_code=device_code,
                transport_id=transport_id,
                raw_attributes=attrs,
            )
        )
    return devices


class AdbManager:
    """Executa comandos ADB de forma silenciosa (CREATE_NO_WINDOW) e gerencia a descoberta."""

    def __init__(
        self,
        config_manager: Any | None = None,
        log_callback: Callable[[str], None] | None = None,
    ) -> None:
        self.config_manager = config_manager
        self._log_callback = log_callback
        # Cache em memória de propriedades de dispositivos para evitar chamadas excessivas de shell getprop
        self._prop_cache: dict[str, dict[str, str]] = {}

    def _emit_log(self, message: str) -> None:
        logger.info(message)
        if self._log_callback:
            try:
                self._log_callback(message)
            except Exception:
                pass

    def run_adb(
        self,
        args: list[str],
        timeout: float = 10.0,
        log_command: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        """Executa `adb.exe` com variáveis isoladas e sem abrir janela de console."""
        adb_exe = str(get_adb_path())
        cmd = [adb_exe, *args]
        if log_command:
            self._emit_log(f"[ADB] Executando: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=get_isolated_env(),
                cwd=str(get_existing_cwd(get_platform_tools_dir())),
                **({"creationflags": CREATE_NO_WINDOW} if IS_WINDOWS else {}),
            )
            if log_command:
                out = (result.stdout or "").strip()
                err = (result.stderr or "").strip()
                if out:
                    self._emit_log(f"[ADB] Saída: {out}")
                if err:
                    self._emit_log(f"[ADB] Erro/Aviso: {err}")
            return result
        except subprocess.TimeoutExpired as exc:
            msg = f"Tempo limite esgotado ({timeout}s) ao executar: adb {' '.join(args)}"
            self._emit_log(f"[ADB] ERRO: {msg}")
            return subprocess.CompletedProcess(cmd, returncode=124, stdout="", stderr=msg)
        except FileNotFoundError:
            msg = f"Executável ADB não encontrado em: {adb_exe}"
            self._emit_log(f"[ADB] ERRO: {msg}")
            return subprocess.CompletedProcess(cmd, returncode=127, stdout="", stderr=msg)
        except Exception as exc:
            msg = f"Falha inesperada ao executar ADB: {exc}"
            self._emit_log(f"[ADB] ERRO: {msg}")
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr=msg)

    def get_device_prop(self, serial: str, prop_name: str, timeout: float = 4.0) -> str:
        """Executa `adb -s <serial> shell getprop <prop_name>` e retorna o valor limpo."""
        res = self.run_adb(["-s", serial, "shell", "getprop", prop_name], timeout=timeout)
        if res.returncode == 0 and res.stdout:
            val = res.stdout.strip()
            if val and not val.startswith("error:"):
                return val
        return ""

    def enrich_device_info(self, device: AdbDevice) -> AdbDevice:
        """Consulta `ro.product.model` e `ro.serialno` quando necessário e associa a `devices.json`."""
        if device.state == "device":
            cached = self._prop_cache.get(device.serial, {})
            hw_serial = cached.get("ro.serialno", "")
            model_prop = cached.get("ro.product.model", "")

            if not hw_serial:
                if device.connection_type == "USB" and not is_wifi_serial(device.serial):
                    hw_serial = device.serial
                else:
                    hw_serial = self.get_device_prop(device.serial, "ro.serialno")

            if not device.model and not model_prop:
                model_prop = self.get_device_prop(device.serial, "ro.product.model")

            if hw_serial or model_prop:
                self._prop_cache[device.serial] = {
                    "ro.serialno": hw_serial or device.serial,
                    "ro.product.model": model_prop or device.model,
                }

            if hw_serial:
                device.hardware_serial = hw_serial
            elif not device.hardware_serial:
                device.hardware_serial = device.serial

            if model_prop and not device.model:
                device.model = model_prop
        else:
            if not device.hardware_serial:
                device.hardware_serial = device.serial

        if is_ip_port_endpoint(device.serial):
            device.last_wifi_endpoint = device.serial

        if self.config_manager is not None:
            self.config_manager.sync_detected_device(device)

        return device

    def list_devices(self, enrich: bool = True) -> list[AdbDevice]:
        """Executa `adb devices -l`, faz parse e enriquece com propriedades e `devices.json`."""
        res = self.run_adb(["devices", "-l"], timeout=6.0)
        if res.returncode != 0:
            return []
        devices = parse_adb_devices_output(res.stdout)
        if enrich:
            for dev in devices:
                self.enrich_device_info(dev)
        return devices

    def list_mdns_services(self) -> list[dict[str, str]]:
        """Executa `adb mdns services` e retorna serviços mDNS descobertos."""
        res = self.run_adb(["mdns", "services"], timeout=5.0)
        services: list[dict[str, str]] = []
        if res.returncode != 0 or not res.stdout:
            return services

        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("List of discovered mdns services"):
                continue
            parts = line.split()
            if len(parts) >= 3:
                services.append(
                    {
                        "instance": parts[0],
                        "service_type": parts[1],
                        "endpoint": parts[2],
                    }
                )
        return services

    def connect_wifi(self, endpoint: str) -> tuple[bool, str]:
        """Executa `adb connect <ip>:<porta>` e atualiza `last_wifi_endpoint` em `devices.json`."""
        ep = endpoint.strip()
        if not ep:
            return False, "Informe o endereço IP:Porta para conectar."

        # Verifica dispositivos atualmente conectados para evitar reconexão redundante ou porta fixa inválida
        current_devices = self.list_devices(enrich=False)
        for dev in current_devices:
            if dev.is_authorized and dev.serial == ep:
                return True, f"Sessão Wi-Fi já está ativa em {ep}."

        if ":" not in ep and not ep.endswith("._adb-tls-connect._tcp"):
            # Se o usuário informou apenas o IP, verifica se já há sessão ativa ou endpoint salvo com porta atualizada
            for dev in current_devices:
                if dev.is_authorized and dev.serial.startswith(f"{ep}:"):
                    return True, f"Sessão Wi-Fi já está ativa em {dev.serial}."
            saved_match = ""
            if self.config_manager is not None:
                for saved_ep in self.config_manager.get_saved_wifi_endpoints():
                    if saved_ep.startswith(f"{ep}:"):
                        saved_match = saved_ep
                        break
            ep = saved_match if saved_match else f"{ep}:5555"

        res = self.run_adb(["connect", ep], timeout=12.0, log_command=True)
        combined = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
        lower = combined.lower()
        success = (
            res.returncode == 0
            and ("connected to" in lower or "already connected to" in lower)
            and "cannot connect" not in lower
            and "failed to connect" not in lower
        )
        if success and self.config_manager is not None and is_ip_port_endpoint(ep):
            self.config_manager.set_last_wifi_endpoint(ep)
            # Atualiza lista para associar ao dispositivo
            self.list_devices(enrich=True)
        return success, combined or ("Conectado com sucesso." if success else "Falha ao conectar.")

    def disconnect_wifi(self, endpoint: str) -> tuple[bool, str]:
        """Executa `adb disconnect <endpoint>`."""
        ep = endpoint.strip()
        args = ["disconnect", ep] if ep else ["disconnect"]
        res = self.run_adb(args, timeout=8.0, log_command=True)
        combined = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
        success = res.returncode == 0 and "error:" not in combined.lower()
        return success, combined or "Desconectado."

    def pair_wifi(self, pairing_endpoint: str, pairing_code: str) -> tuple[bool, str]:
        """Executa `adb pair <ip>:<porta-pareamento> <codigo>`."""
        ep = pairing_endpoint.strip()
        code = pairing_code.strip()
        if not ep or ":" not in ep:
            return False, "Informe o IP:Porta de pareamento (ex.: 192.168.1.50:37123)."
        if not code:
            return False, "Informe o código de pareamento de 6 dígitos."

        res = self.run_adb(["pair", ep, code], timeout=15.0, log_command=True)
        combined = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
        lower = combined.lower()
        success = res.returncode == 0 and "successfully paired" in lower
        return success, combined or ("Pareado com sucesso." if success else "Falha no pareamento.")

    def get_device_wlan_ip(self, serial: str) -> str:
        """Obtém o IPv4 da interface `wlan0` do aparelho via `ip addr show wlan0` ou `ip route`."""
        res_addr = self.run_adb(["-s", serial, "shell", "ip", "-4", "addr", "show", "wlan0"], timeout=5.0)
        if res_addr.returncode == 0 and res_addr.stdout:
            match = _WLAN_INET_RE.search(res_addr.stdout)
            if match:
                return match.group(1)

        res_addr2 = self.run_adb(["-s", serial, "shell", "ip", "addr", "show", "wlan0"], timeout=5.0)
        if res_addr2.returncode == 0 and res_addr2.stdout:
            match = _WLAN_INET_RE.search(res_addr2.stdout)
            if match:
                return match.group(1)

        res_route = self.run_adb(["-s", serial, "shell", "ip", "route"], timeout=5.0)
        if res_route.returncode == 0 and res_route.stdout:
            for line in res_route.stdout.splitlines():
                if "wlan0" in line:
                    m = _IP_ROUTE_SRC_RE.search(line)
                    if m:
                        return m.group(1)
            m_any = _IP_ROUTE_SRC_RE.search(res_route.stdout)
            if m_any:
                return m_any.group(1)
        return ""

    def enable_tcpip_over_usb(self, serial: str, port: int = 5555) -> tuple[bool, str]:
        """Ativa TCP/IP em um dispositivo USB e conecta via Wi-Fi:
        1. Obtém o IPv4 do aparelho em `wlan0`.
        2. Executa `adb -s <serial> tcpip 5555`.
        3. Executa `adb connect <ip>:5555`.
        """
        ip_addr = self.get_device_wlan_ip(serial)
        res_tcpip = self.run_adb(["-s", serial, "tcpip", str(port)], timeout=10.0, log_command=True)
        out_tcpip = f"{res_tcpip.stdout or ''}\n{res_tcpip.stderr or ''}".strip()

        if res_tcpip.returncode != 0 or "error:" in out_tcpip.lower():
            return False, f"Falha ao ativar modo TCP/IP ({port}): {out_tcpip}"

        if not ip_addr:
            # Tenta buscar novamente após curto intervalo
            import time

            time.sleep(1.5)
            ip_addr = self.get_device_wlan_ip(serial)

        if not ip_addr:
            return (
                True,
                f"Modo TCP/IP ativado na porta {port}, mas não foi possível detectar o IP de wlan0 automaticamente. Conecte manualmente usando o IP do aparelho:{port}.",
            )

        import time

        time.sleep(1.5)
        endpoint = f"{ip_addr}:{port}"
        ok, conn_msg = self.connect_wifi(endpoint)
        if ok:
            return True, f"TCP/IP ativado e conectado a {endpoint} ({conn_msg})"
        return False, f"TCP/IP ativado na porta {port} (IP {ip_addr}), mas a conexão falhou: {conn_msg}"

    def restart_server(self) -> tuple[bool, str]:
        """Executa `adb kill-server` seguido de `adb start-server`."""
        self._emit_log("[ADB] Reiniciando servidor ADB...")
        r_kill = self.run_adb(["kill-server"], timeout=8.0, log_command=True)
        r_start = self.run_adb(["start-server"], timeout=10.0, log_command=True)
        combined = f"{r_kill.stdout or ''} {r_kill.stderr or ''} {r_start.stdout or ''} {r_start.stderr or ''}".strip()
        ok = r_start.returncode == 0
        return ok, combined or ("Servidor ADB reiniciado com sucesso." if ok else "Erro ao reiniciar servidor ADB.")

    def reconnect_saved_wifi(self) -> list[tuple[str, bool, str]]:
        """Tenta reconectar os endpoints Wi-Fi salvos em `config/devices.json`,
        ignorando aparelhos que já possuem sessão Wi-Fi/mDNS ativa ou portas padrão inválidas obsoletas.
        """
        if self.config_manager is None:
            return []

        active_devices = self.list_devices(enrich=True)
        active_serials = {d.serial for d in active_devices if d.is_authorized}
        active_hw_serials = {d.hardware_serial for d in active_devices if d.is_authorized and d.hardware_serial}
        active_ips = {
            d.serial.split(":", 1)[0]
            for d in active_devices
            if d.is_authorized and ":" in d.serial
        }

        saved_devices = self.config_manager.get_saved_devices()
        results: list[tuple[str, bool, str]] = []
        tried_endpoints: set[str] = set()

        # 1. Prioriza o endpoint específico salvo de cada aparelho cadastrado
        for key, entry in saved_devices.items():
            ep = str(entry.get("last_wifi_endpoint") or "").strip()
            if not ep or ep in tried_endpoints:
                continue
            hw = str(entry.get("hardware_serial") or key).strip()
            known = set(entry.get("known_serials") or [])
            ip_only = ep.split(":", 1)[0] if ":" in ep else ep

            if ep in active_serials or (hw and hw in active_hw_serials) or (known & active_serials) or (ip_only in active_ips):
                tried_endpoints.add(ep)
                results.append((ep, True, "Sessão Wi-Fi já ativa para este aparelho (ignorado)."))
                continue

            tried_endpoints.add(ep)
            ok, msg = self.connect_wifi(ep)
            results.append((ep, ok, msg))
            if ok and ":" in ep:
                active_ips.add(ep.split(":", 1)[0])

        # 2. Caso não haja endpoints por dispositivo, verifica o último endpoint global (evitando placeholder padrão 192.168.1.100:5555 se já houver sessão ativa)
        for ep in self.config_manager.get_saved_wifi_endpoints():
            if not ep or ep in tried_endpoints:
                continue
            if ep == "192.168.1.100:5555" and (tried_endpoints or active_serials):
                continue
            ip_only = ep.split(":", 1)[0] if ":" in ep else ep
            if ep in active_serials or ip_only in active_ips:
                tried_endpoints.add(ep)
                results.append((ep, True, "Sessão já ativa neste IP (ignorado)."))
                continue
            tried_endpoints.add(ep)
            ok, msg = self.connect_wifi(ep)
            results.append((ep, ok, msg))

        return results
