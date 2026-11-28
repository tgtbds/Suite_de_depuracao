"""Gerenciador de leitura e escrita segura de config/devices.json e config/commands.json."""

from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path
from typing import Any

from src.core.adb_manager import AdbDevice, is_ip_port_endpoint
from src.core.paths import get_commands_config_path, get_devices_config_path

logger = logging.getLogger("SuiteDepuracao.ConfigManager")

_MDNS_SERIAL_RE = re.compile(r"^adb-([A-Za-z0-9]+)-[A-Za-z0-9]+\._adb-tls-connect\._tcp$")

DEFAULT_DEVICES_CONFIG: dict[str, Any] = {
    "last_wifi_endpoint": "192.168.1.100:5555",
    "devices": {
        "0085813819": {
            "friendly_name": "Moto G34",
            "model": "moto g34 5G",
            "hardware_serial": "0085813819",
            "known_serials": ["0085813819"],
            "last_wifi_endpoint": "",
        },
        "ZF525NKQD2": {
            "friendly_name": "Moto Edge 60",
            "model": "Motorola Edge 60",
            "hardware_serial": "ZF525NKQD2",
            "known_serials": [
                "ZF525NKQD2",
                "adb-ZF525NKQD2-T5X5y0._adb-tls-connect._tcp",
            ],
            "last_wifi_endpoint": "",
        },
    },
}

DEFAULT_COMMANDS_CONFIG: dict[str, Any] = {
    "version": 1,
    "commands": [
        {
            "id": "mirror_screen",
            "name": "Espelhar Tela",
            "type": "single",
            "command": '"{scrcpy}" -s {serial}',
        },
        {
            "id": "webcam_back_no_audio",
            "name": "Webcam — Traseira, sem áudio",
            "type": "single",
            "command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=back --camera-size=1920x1080 --no-audio --window-title="Webcam {device_name} (Traseira)"',
        },
        {
            "id": "webcam_front_no_audio",
            "name": "Webcam — Frontal, sem áudio",
            "type": "single",
            "command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=front --camera-size=1920x1080 --no-audio --window-title="Webcam {device_name} (Frontal)"',
        },
        {
            "id": "webcam_back_mic",
            "name": "Webcam — Traseira com microfone",
            "type": "composite",
            "background_command": '"{scrcpy}" -s {serial} --no-video --audio-source=mic',
            "delay_seconds": 2.0,
            "primary_command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=back --camera-size=1920x1080 --video-codec=h265 --no-audio --window-title="Webcam {device_name} (Traseira)"',
            "terminate_background_on_primary_exit": True,
        },
        {
            "id": "webcam_front_mic",
            "name": "Webcam — Frontal com microfone",
            "type": "composite",
            "background_command": '"{scrcpy}" -s {serial} --no-video --audio-source=mic',
            "delay_seconds": 2.0,
            "primary_command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=front --camera-size=1920x1080 --video-codec=h265 --no-audio --window-title="Webcam {device_name} (Frontal)"',
            "terminate_background_on_primary_exit": True,
        },
        {
            "id": "usb_internet",
            "name": "Internet USB",
            "type": "gnirehtet",
            "kill_existing": "gnirehtet.exe",
            "command": '"{gnirehtet}" run {serial}',
        },
    ],
}


def extract_hardware_serial_from_mdns(serial: str) -> str:
    """Extrai o serial físico de um identificador mDNS `adb-<SERIAL>-<HASH>._adb-tls-connect._tcp`."""
    m = _MDNS_SERIAL_RE.match(serial.strip())
    return m.group(1) if m else ""


class ConfigManager:
    """Gerencia a leitura e gravação thread-safe de `devices.json` e `commands.json`."""

    def __init__(
        self,
        devices_path: Path | None = None,
        commands_path: Path | None = None,
    ) -> None:
        self.devices_path = devices_path or get_devices_config_path()
        self.commands_path = commands_path or get_commands_config_path()
        self._lock = threading.RLock()
        self._devices_data: dict[str, Any] = {}
        self._commands_data: dict[str, Any] = {}
        self.ensure_config_files()
        self.reload()

    def ensure_config_files(self) -> None:
        """Garante que `devices.json` e `commands.json` existam em disco."""
        with self._lock:
            self.devices_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.devices_path.exists():
                self._atomic_write_json(self.devices_path, DEFAULT_DEVICES_CONFIG)
            self.commands_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.commands_path.exists():
                self._atomic_write_json(self.commands_path, DEFAULT_COMMANDS_CONFIG)

    def _atomic_write_json(self, path: Path, payload: dict[str, Any]) -> None:
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        content = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        tmp_path.write_text(content, encoding="utf-8")
        tmp_path.replace(path)

    def _safe_read_json(self, path: Path, default_payload: dict[str, Any]) -> dict[str, Any]:
        try:
            if not path.exists():
                self._atomic_write_json(path, default_payload)
                return json.loads(json.dumps(default_payload))
            raw = path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except Exception as exc:
            logger.error("Erro ao ler %s: %s. Usando configuração padrão.", path, exc)
        return json.loads(json.dumps(default_payload))

    def reload(self) -> None:
        """Recarrega `devices.json` e `commands.json` do disco."""
        with self._lock:
            self._devices_data = self._safe_read_json(self.devices_path, DEFAULT_DEVICES_CONFIG)
            if "devices" not in self._devices_data or not isinstance(self._devices_data["devices"], dict):
                self._devices_data["devices"] = {}
            self._commands_data = self._safe_read_json(self.commands_path, DEFAULT_COMMANDS_CONFIG)
            if "commands" not in self._commands_data or not isinstance(self._commands_data["commands"], list):
                self._commands_data["commands"] = list(DEFAULT_COMMANDS_CONFIG["commands"])

    def save_devices(self) -> None:
        """Salva o estado atual de `devices.json` em disco."""
        with self._lock:
            self._atomic_write_json(self.devices_path, self._devices_data)

    def get_commands(self) -> list[dict[str, Any]]:
        """Retorna a lista de comandos configurados em `commands.json`."""
        with self._lock:
            cmds = self._commands_data.get("commands", [])
            return [dict(c) for c in cmds if isinstance(c, dict)]

    def get_last_wifi_endpoint(self) -> str:
        """Retorna o último endpoint Wi-Fi global ou o último endpoint de algum dispositivo."""
        with self._lock:
            global_ep = str(self._devices_data.get("last_wifi_endpoint", "")).strip()
            if global_ep:
                return global_ep
            for entry in self._devices_data.get("devices", {}).values():
                if isinstance(entry, dict):
                    ep = str(entry.get("last_wifi_endpoint", "")).strip()
                    if ep:
                        return ep
            return ""

    def set_last_wifi_endpoint(self, endpoint: str) -> None:
        """Atualiza o `last_wifi_endpoint` global em `devices.json`."""
        ep = endpoint.strip()
        if not ep:
            return
        with self._lock:
            self._devices_data["last_wifi_endpoint"] = ep
            self.save_devices()

    def get_saved_devices(self) -> dict[str, dict[str, Any]]:
        """Retorna um dicionário com todos os dispositivos salvos em `devices.json`."""
        with self._lock:
            devices_map = self._devices_data.get("devices", {})
            result: dict[str, dict[str, Any]] = {}
            if isinstance(devices_map, dict):
                for key, entry in devices_map.items():
                    if isinstance(entry, dict):
                        result[str(key)] = dict(entry)
            return result

    def get_saved_wifi_endpoints(self) -> list[str]:
        """Retorna a lista sem duplicatas de todos os endpoints Wi-Fi salvos."""
        with self._lock:
            endpoints: list[str] = []
            global_ep = str(self._devices_data.get("last_wifi_endpoint", "")).strip()
            if global_ep:
                endpoints.append(global_ep)
            for entry in self._devices_data.get("devices", {}).values():
                if isinstance(entry, dict):
                    ep = str(entry.get("last_wifi_endpoint", "")).strip()
                    if ep and ep not in endpoints:
                        endpoints.append(ep)
            return endpoints

    def _find_device_key(self, device: AdbDevice) -> str | None:
        """Localiza a chave de um dispositivo em `devices.json` por hardware_serial, serial ou mDNS."""
        devices_map: dict[str, dict[str, Any]] = self._devices_data.get("devices", {})
        candidates = []
        if device.hardware_serial:
            candidates.append(device.hardware_serial)
        mdns_hw = extract_hardware_serial_from_mdns(device.serial)
        if mdns_hw and mdns_hw not in candidates:
            candidates.append(mdns_hw)
        if device.serial not in candidates:
            candidates.append(device.serial)

        for cand in candidates:
            if cand in devices_map:
                return cand

        for key, entry in devices_map.items():
            if not isinstance(entry, dict):
                continue
            known = entry.get("known_serials", [])
            hw = entry.get("hardware_serial", "")
            last_ep = entry.get("last_wifi_endpoint", "")
            for cand in candidates:
                if cand == hw or cand in known or (last_ep and cand == last_ep):
                    return key
        return None

    def sync_detected_device(self, device: AdbDevice) -> None:
        """Associa um `AdbDevice` ao cadastro em `devices.json` e persiste `last_wifi_endpoint` se aplicável."""
        with self._lock:
            devices_map: dict[str, dict[str, Any]] = self._devices_data.setdefault("devices", {})
            mdns_hw = extract_hardware_serial_from_mdns(device.serial)
            if mdns_hw and (not device.hardware_serial or device.hardware_serial == device.serial):
                device.hardware_serial = mdns_hw

            key = self._find_device_key(device)
            changed = False

            if key is None:
                # Só persiste automaticamente se o dispositivo estiver autorizado ou já tiver modelo/serial válido
                key = device.hardware_serial or mdns_hw or device.serial
                if device.is_authorized:
                    devices_map[key] = {
                        "friendly_name": device.friendly_name or device.model or device.serial,
                        "model": device.model,
                        "hardware_serial": device.hardware_serial or key,
                        "known_serials": [device.serial],
                        "last_wifi_endpoint": device.serial if is_ip_port_endpoint(device.serial) else "",
                    }
                    changed = True

            entry = devices_map.get(key)
            if isinstance(entry, dict):
                friendly = str(entry.get("friendly_name", "")).strip()
                if friendly:
                    device.friendly_name = friendly
                saved_model = str(entry.get("model", "")).strip()
                if not device.model and saved_model:
                    device.model = saved_model
                elif device.model and device.model != saved_model:
                    entry["model"] = device.model
                    changed = True

                known: list[str] = list(entry.get("known_serials", []))
                if device.serial not in known:
                    known.append(device.serial)
                    entry["known_serials"] = known
                    changed = True

                if is_ip_port_endpoint(device.serial):
                    if entry.get("last_wifi_endpoint") != device.serial:
                        entry["last_wifi_endpoint"] = device.serial
                        changed = True
                    if self._devices_data.get("last_wifi_endpoint") != device.serial:
                        self._devices_data["last_wifi_endpoint"] = device.serial
                        changed = True

                device.last_wifi_endpoint = str(entry.get("last_wifi_endpoint", "")).strip()

            if changed:
                self.save_devices()

    def rename_device(self, device: AdbDevice, new_friendly_name: str) -> None:
        """Atualiza ou cadastra o nome amigável (`friendly_name`) de um dispositivo em `devices.json`."""
        clean_name = new_friendly_name.strip()
        if not clean_name:
            return
        with self._lock:
            devices_map: dict[str, dict[str, Any]] = self._devices_data.setdefault("devices", {})
            mdns_hw = extract_hardware_serial_from_mdns(device.serial)
            key = self._find_device_key(device) or device.hardware_serial or mdns_hw or device.serial

            entry = devices_map.get(key)
            if not isinstance(entry, dict):
                entry = {
                    "friendly_name": clean_name,
                    "model": device.model,
                    "hardware_serial": device.hardware_serial or mdns_hw or key,
                    "known_serials": [device.serial],
                    "last_wifi_endpoint": device.serial if is_ip_port_endpoint(device.serial) else "",
                }
                devices_map[key] = entry
            else:
                entry["friendly_name"] = clean_name
                if device.model:
                    entry["model"] = device.model
                known = list(entry.get("known_serials", []))
                if device.serial not in known:
                    known.append(device.serial)
                    entry["known_serials"] = known

            device.friendly_name = clean_name
            self.save_devices()
