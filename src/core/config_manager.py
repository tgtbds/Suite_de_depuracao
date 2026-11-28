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

DEFAULT_MIRROR_SETTINGS: dict[str, Any] = {
    "turn_screen_off": False,
    "keep_active": False,
    "no_audio": False,
}

DEFAULT_WEBCAM_SETTINGS: dict[str, Any] = {
    "fps": "30",
    "resolution": "720p",
    "orientation_mode": "horizontal",
    "mirrored": True,
    "mic_enabled": False,
    "torch_enabled": False,
}

DEFAULT_DEVICES_CONFIG: dict[str, Any] = {
    "last_wifi_endpoint": "192.168.1.100:5555",
    "devices": {
        "0085813819": {
            "friendly_name": "Moto G34",
            "model": "moto g34 5G",
            "hardware_serial": "0085813819",
            "known_serials": ["0085813819"],
            "last_wifi_endpoint": "",
            "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
            "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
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
            "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
            "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
        },
    },
}

DEFAULT_COMMANDS_CONFIG: dict[str, Any] = {
    "version": 2,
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
            "command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=back --camera-size=1280x720 --camera-fps=30 --orientation=flip0 --no-audio --window-title="Webcam {device_name} (Traseira)"',
        },
        {
            "id": "webcam_front_no_audio",
            "name": "Webcam — Frontal, sem áudio",
            "type": "single",
            "command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=front --camera-size=1280x720 --camera-fps=30 --orientation=flip0 --no-audio --window-title="Webcam {device_name} (Frontal)"',
        },
        {
            "id": "webcam_back_mic",
            "name": "Webcam — Traseira com microfone",
            "type": "composite",
            "background_command": '"{scrcpy}" -s {serial} --no-video --audio-source=mic',
            "delay_seconds": 2.0,
            "primary_command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=back --camera-size=1280x720 --camera-fps=30 --orientation=flip0 --video-codec=h265 --no-audio --window-title="Webcam {device_name} (Traseira)"',
            "terminate_background_on_primary_exit": True,
        },
        {
            "id": "webcam_front_mic",
            "name": "Webcam — Frontal com microfone",
            "type": "composite",
            "background_command": '"{scrcpy}" -s {serial} --no-video --audio-source=mic',
            "delay_seconds": 2.0,
            "primary_command": '"{scrcpy}" -s {serial} --video-source=camera --camera-facing=front --camera-size=1280x720 --camera-fps=30 --orientation=flip0 --video-codec=h265 --no-audio --window-title="Webcam {device_name} (Frontal)"',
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


def normalize_mirror_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Garante que todas as chaves de `mirror_settings` existam com tipos booleanos válidos."""
    src = raw if isinstance(raw, dict) else {}
    return {
        "turn_screen_off": bool(src.get("turn_screen_off", DEFAULT_MIRROR_SETTINGS["turn_screen_off"])),
        "keep_active": bool(src.get("keep_active", DEFAULT_MIRROR_SETTINGS["keep_active"])),
        "no_audio": bool(src.get("no_audio", DEFAULT_MIRROR_SETTINGS["no_audio"])),
    }


def normalize_webcam_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Garante que todas as chaves de `webcam_settings` existam com valores válidos."""
    src = raw if isinstance(raw, dict) else {}
    fps = str(src.get("fps", DEFAULT_WEBCAM_SETTINGS["fps"])).strip()
    if fps not in ("29.97", "30", "60"):
        fps = "30"
    res = str(src.get("resolution", DEFAULT_WEBCAM_SETTINGS["resolution"])).strip().lower()
    if res not in ("720p", "1080p"):
        res = "720p"
    orient = str(src.get("orientation_mode", DEFAULT_WEBCAM_SETTINGS["orientation_mode"])).strip().lower()
    if orient not in ("horizontal", "portrait", "retrato"):
        orient = "horizontal"
    elif orient == "retrato":
        orient = "portrait"

    return {
        "fps": fps,
        "resolution": res,
        "orientation_mode": orient,
        "mirrored": bool(src.get("mirrored", DEFAULT_WEBCAM_SETTINGS["mirrored"])),
        "mic_enabled": bool(src.get("mic_enabled", DEFAULT_WEBCAM_SETTINGS["mic_enabled"])),
        "torch_enabled": bool(src.get("torch_enabled", DEFAULT_WEBCAM_SETTINGS["torch_enabled"])),
    }


def compute_scrcpy_orientation_flag(orientation_mode: str, mirrored: bool) -> str:
    """Mapeia (orientation_mode, mirrored) para a flag `--orientation` do scrcpy v5.0.1.

    No modo câmera (`--video-source=camera` com `--camera-size=1280x720` ou `1920x1080`),
    o sensor da câmera já entrega o quadro nativamente em Paisagem (Horizontal, `0°`),
    e a keyword `flip` no scrcpy aplica espelhamento horizontal ANTES da rotação horária:
    - Horizontal (Paisagem) + Espelhada=True  -> `--orientation=flip0` (espelho lateral puro, sem girar)
    - Horizontal (Paisagem) + Espelhada=False -> `--orientation=0` (paisagem natural, sem girar)
    - Retrato (Vertical)    + Espelhada=True  -> `--orientation=flip270` (em pé 90° + espelho lateral na vertical, sem ficar de ponta-cabeça)
    - Retrato (Vertical)    + Espelhada=False -> `--orientation=90` (em pé 90° natural, sem espelhar)
    """
    is_portrait = str(orientation_mode).strip().lower() in ("portrait", "retrato")
    if is_portrait:
        return "--orientation=flip270" if mirrored else "--orientation=90"
    return "--orientation=flip0" if mirrored else "--orientation=0"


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

    def _ensure_device_settings_defaults(self) -> bool:
        """Garante retrocompatibilidade preenchendo `webcam_settings` e `mirror_settings` em aparelhos antigos."""
        changed = False
        devices_map = self._devices_data.get("devices", {})
        if not isinstance(devices_map, dict):
            self._devices_data["devices"] = {}
            return True

        for _key, entry in devices_map.items():
            if not isinstance(entry, dict):
                continue
            raw_webcam = entry.get("webcam_settings")
            norm_webcam = normalize_webcam_settings(raw_webcam)
            if raw_webcam != norm_webcam:
                entry["webcam_settings"] = norm_webcam
                changed = True

            raw_mirror = entry.get("mirror_settings")
            norm_mirror = normalize_mirror_settings(raw_mirror)
            if raw_mirror != norm_mirror:
                entry["mirror_settings"] = norm_mirror
                changed = True

        return changed

    def reload(self) -> None:
        """Recarrega `devices.json` e `commands.json` do disco, aplicando migração de `webcam_settings`."""
        with self._lock:
            self._devices_data = self._safe_read_json(self.devices_path, DEFAULT_DEVICES_CONFIG)
            if "devices" not in self._devices_data or not isinstance(self._devices_data["devices"], dict):
                self._devices_data["devices"] = {}
            if self._ensure_device_settings_defaults():
                self.save_devices()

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
                        copy_entry = dict(entry)
                        copy_entry["webcam_settings"] = normalize_webcam_settings(entry.get("webcam_settings"))
                        copy_entry["mirror_settings"] = normalize_mirror_settings(entry.get("mirror_settings"))
                        result[str(key)] = copy_entry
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

    def _find_device_key_by_identifier(self, identifier: str | AdbDevice) -> str | None:
        """Localiza a chave de um dispositivo em `devices.json` por chave, hardware_serial, serial ou mDNS."""
        if isinstance(identifier, AdbDevice):
            return self._find_device_key(identifier)

        ident = str(identifier).strip()
        if not ident:
            return None
        devices_map: dict[str, dict[str, Any]] = self._devices_data.get("devices", {})
        if ident in devices_map:
            return ident
        mdns_hw = extract_hardware_serial_from_mdns(ident)
        if mdns_hw and mdns_hw in devices_map:
            return mdns_hw
        for key, entry in devices_map.items():
            if not isinstance(entry, dict):
                continue
            known = entry.get("known_serials", [])
            hw = entry.get("hardware_serial", "")
            last_ep = entry.get("last_wifi_endpoint", "")
            if ident in (hw, last_ep) or ident in known or (mdns_hw and mdns_hw == hw):
                return key
        return None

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

    def get_device_webcam_settings(self, device_or_key: str | AdbDevice) -> dict[str, Any]:
        """Retorna o dicionário `webcam_settings` salvo para o aparelho (ou os padrões da v2.0)."""
        with self._lock:
            key = self._find_device_key_by_identifier(device_or_key)
            devices_map: dict[str, dict[str, Any]] = self._devices_data.get("devices", {})
            entry = devices_map.get(key) if key else None
            if isinstance(entry, dict):
                return normalize_webcam_settings(entry.get("webcam_settings"))
            return dict(DEFAULT_WEBCAM_SETTINGS)

    def update_device_webcam_settings(
        self,
        device_or_key: str | AdbDevice,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Atualiza e salva imediatamente `webcam_settings` para o aparelho especificado em `devices.json`."""
        with self._lock:
            devices_map: dict[str, dict[str, Any]] = self._devices_data.setdefault("devices", {})
            key = self._find_device_key_by_identifier(device_or_key)
            if key is None:
                if isinstance(device_or_key, AdbDevice):
                    key = device_or_key.hardware_serial or extract_hardware_serial_from_mdns(device_or_key.serial) or device_or_key.serial
                    devices_map[key] = {
                        "friendly_name": device_or_key.display_name,
                        "model": device_or_key.model,
                        "hardware_serial": key,
                        "known_serials": [device_or_key.serial],
                        "last_wifi_endpoint": device_or_key.last_wifi_endpoint,
                        "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
                        "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
                    }
                else:
                    key = str(device_or_key).strip()
                    devices_map[key] = {
                        "friendly_name": key,
                        "model": "",
                        "hardware_serial": key,
                        "known_serials": [key],
                        "last_wifi_endpoint": "",
                        "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
                        "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
                    }

            entry = devices_map[key]
            merged = dict(normalize_webcam_settings(entry.get("webcam_settings")))
            merged.update(updates)
            normalized = normalize_webcam_settings(merged)
            entry["webcam_settings"] = normalized
            self.save_devices()
            return normalized

    def get_device_mirror_settings(self, device_or_key: str | AdbDevice) -> dict[str, Any]:
        """Retorna o dicionário `mirror_settings` salvo para o aparelho."""
        with self._lock:
            key = self._find_device_key_by_identifier(device_or_key)
            devices_map: dict[str, dict[str, Any]] = self._devices_data.get("devices", {})
            entry = devices_map.get(key) if key else None
            if isinstance(entry, dict):
                return normalize_mirror_settings(entry.get("mirror_settings"))
            return dict(DEFAULT_MIRROR_SETTINGS)

    def update_device_mirror_settings(
        self,
        device_or_key: str | AdbDevice,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Atualiza e salva imediatamente `mirror_settings` para o aparelho especificado em `devices.json`."""
        with self._lock:
            devices_map: dict[str, dict[str, Any]] = self._devices_data.setdefault("devices", {})
            key = self._find_device_key_by_identifier(device_or_key)
            if key is None:
                if isinstance(device_or_key, AdbDevice):
                    key = device_or_key.hardware_serial or extract_hardware_serial_from_mdns(device_or_key.serial) or device_or_key.serial
                    devices_map[key] = {
                        "friendly_name": device_or_key.display_name,
                        "model": device_or_key.model,
                        "hardware_serial": key,
                        "known_serials": [device_or_key.serial],
                        "last_wifi_endpoint": device_or_key.last_wifi_endpoint,
                        "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
                        "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
                    }
                else:
                    key = str(device_or_key).strip()
                    devices_map[key] = {
                        "friendly_name": key,
                        "model": "",
                        "hardware_serial": key,
                        "known_serials": [key],
                        "last_wifi_endpoint": "",
                        "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
                        "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
                    }

            entry = devices_map[key]
            merged = dict(normalize_mirror_settings(entry.get("mirror_settings")))
            merged.update(updates)
            normalized = normalize_mirror_settings(merged)
            entry["mirror_settings"] = normalized
            self.save_devices()
            return normalized

    def build_mirror_command_spec(self, device_or_key: str | AdbDevice) -> dict[str, Any]:
        """Gera a especificação de comando (`command_spec`) de Espelhamento de Tela conforme as flags persistidas."""
        settings = self.get_device_mirror_settings(device_or_key)
        flags: list[str] = []
        if settings.get("turn_screen_off"):
            flags.append("--turn-screen-off")
        if settings.get("keep_active"):
            flags.append("--keep-active")
        if settings.get("no_audio"):
            flags.append("--no-audio")

        flags_str = (" " + " ".join(flags)) if flags else ""
        return {
            "id": "mirror_screen",
            "name": "Espelhar Tela",
            "type": "single",
            "command": f'"{{scrcpy}}" -s {{serial}}{flags_str}',
            "flags_preview": f"scrcpy -s <serial>{flags_str}",
        }

    def build_webcam_command_spec(
        self,
        device_or_key: str | AdbDevice,
        facing: str = "back",
    ) -> dict[str, Any]:
        """Gera a especificação de comando (`single` ou `composite`) para Webcam Traseira ou Frontal
        respeitando `webcam_settings` salvo em `devices.json`.
        """
        is_back = str(facing).strip().lower() != "front"
        facing_flag = "back" if is_back else "front"
        facing_label = "Traseira" if is_back else "Frontal"

        settings = self.get_device_webcam_settings(device_or_key)
        fps = settings.get("fps", "30")
        res = settings.get("resolution", "720p")
        camera_size = "1920x1080" if res == "1080p" else "1280x720"
        orient_flag = compute_scrcpy_orientation_flag(
            settings.get("orientation_mode", "horizontal"),
            bool(settings.get("mirrored", True)),
        )
        mic_enabled = bool(settings.get("mic_enabled", False))
        torch_enabled = bool(settings.get("torch_enabled", False)) and is_back

        flags = [
            "--video-source=camera",
            f"--camera-facing={facing_flag}",
            f"--camera-size={camera_size}",
            f"--camera-fps={fps}",
            orient_flag,
        ]
        if torch_enabled:
            flags.append("--camera-torch")
        if mic_enabled:
            flags.append("--video-codec=h265")
        flags.append("--no-audio")

        flags_joined = " ".join(flags)
        window_title = f'Webcam {{device_name}} ({facing_label})'
        video_cmd = f'"{{scrcpy}}" -s {{serial}} {flags_joined} --window-title="{window_title}"'

        if mic_enabled:
            bg_cmd = '"{scrcpy}" -s {serial} --no-video --audio-source=mic'
            preview = (
                f"[1] scrcpy -s <serial> --no-video --audio-source=mic\n"
                f"[2] scrcpy -s <serial> {flags_joined}"
            )
            return {
                "id": f"webcam_{facing_flag}_configured",
                "name": f"Webcam {facing_label} (com Microfone)",
                "type": "composite",
                "background_command": bg_cmd,
                "delay_seconds": 2.0,
                "primary_command": video_cmd,
                "terminate_background_on_primary_exit": True,
                "flags_preview": preview,
            }

        preview = f"scrcpy -s <serial> {flags_joined}"
        return {
            "id": f"webcam_{facing_flag}_configured",
            "name": f"Webcam {facing_label}",
            "type": "single",
            "command": video_cmd,
            "flags_preview": preview,
        }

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
                        "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
                        "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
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

                if "webcam_settings" not in entry:
                    entry["webcam_settings"] = dict(DEFAULT_WEBCAM_SETTINGS)
                    changed = True
                if "mirror_settings" not in entry:
                    entry["mirror_settings"] = dict(DEFAULT_MIRROR_SETTINGS)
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
                    "mirror_settings": dict(DEFAULT_MIRROR_SETTINGS),
                    "webcam_settings": dict(DEFAULT_WEBCAM_SETTINGS),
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
                if "webcam_settings" not in entry:
                    entry["webcam_settings"] = dict(DEFAULT_WEBCAM_SETTINGS)
                if "mirror_settings" not in entry:
                    entry["mirror_settings"] = dict(DEFAULT_MIRROR_SETTINGS)

            device.friendly_name = clean_name
            self.save_devices()
