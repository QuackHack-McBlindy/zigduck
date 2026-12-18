import json
import os
from pathlib import Path

_CACHE_BASE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "zigduck"
_DEVICES_CACHE = _CACHE_BASE / "devices.json"
_STATES_CACHE = _CACHE_BASE / "states.json"


def _ensure():
    _CACHE_BASE.mkdir(parents=True, exist_ok=True)


def save_devices(devices: list, states: dict) -> None:
    try:
        _ensure()
        _DEVICES_CACHE.write_text(json.dumps(devices, indent=2))
        _STATES_CACHE.write_text(json.dumps(states, indent=2))
    except Exception:
        pass


def load_devices() -> tuple[list, dict]:
    try:
        devices = json.loads(_DEVICES_CACHE.read_text()) if _DEVICES_CACHE.exists() else []
        states = json.loads(_STATES_CACHE.read_text()) if _STATES_CACHE.exists() else {}
        return (devices if isinstance(devices, list) else [],
                states if isinstance(states, dict) else {})
    except Exception:
        return ([], {})
