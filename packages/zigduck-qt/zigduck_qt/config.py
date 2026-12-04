import json
import os
import sys
from pathlib import Path

from .utils import xy_to_hex


def _log(msg: str) -> None:
    print(f"Zigduck[config] {msg}", file=sys.stderr)


def _config_dirs() -> list[Path]:
    dirs = []
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        dirs.append(Path(xdg) / "zigduck")
    dirs.append(Path.home() / ".config" / "zigduck")
    dirs.append(Path.home() / ".local" / "share" / "zigduck")
    dirs.append(Path("/etc/zigduck"))
    return dirs


def _read_json_at(path: Path) -> dict:
    if not path.exists():
        _log(f"  MISSING: {path}")
        return {}
    try:
        raw = path.read_text()
    except Exception as e:
        _log(f"  READ FAILED {path}: {e}")
        return {}
    try:
        data = json.loads(raw)
    except Exception as e:
        _log(f"  PARSE FAILED {path}: {e}")
        return {}
    if not isinstance(data, dict):
        _log(f"  WRONG SHAPE {path}: {type(data).__name__} (expected object)")
        return {}
    _log(f"  read {path} ({len(raw)}B, {len(data)} top-level keys)")
    return data


def load_dashboard_config() -> dict:
    for p in [
        Path("/etc/zigduck/dashboard-config.json"),
        Path.home() / ".config" / "zigduck" / "dashboard-config.json",
    ]:
        if p.exists():
            return _read_json_at(p)
    _log("dashboard-config.json not found in any known location")
    return {}


def resolve_path(name: str, cfg_key: str | None = None) -> Path:
    if cfg_key:
        cfg = load_dashboard_config()
        v = cfg.get(cfg_key)
        if v:
            p = Path(v)
            if p.exists():
                _log(f"resolve {name}: {p} (via dashboard-config.{cfg_key})")
                return p
            _log(f"resolve {name}: dashboard-config.{cfg_key}={v!r} "
                 f"DOES NOT EXIST — falling back to search")
    p = Path(name)
    if p.is_absolute():
        _log(f"resolve {name}: {p} (absolute)")
        return p
    for d in _config_dirs():
        candidate = d / name
        if candidate.exists():
            _log(f"resolve {name}: {candidate} (search hit)")
            return candidate
    if name == "devices.json":
        for alt in (Path("/etc/devices.json"),):
            if alt.exists():
                _log(f"resolve {name}: {alt} (alt path)")
                return alt
    if name == "tv-defaults.json":
        for alt in (Path("/etc/zigduck/tv.json"), Path("/etc/tv.json")):
            if alt.exists():
                _log(f"resolve {name}: {alt} (alt path)")
                return alt
    fallback = _config_dirs()[0] / name
    _log(f"resolve {name}: NOT FOUND — fallback {fallback}")
    return fallback


def _read_json(name: str) -> dict:
    return _read_json_at(resolve_path(name))


def load_scenes() -> dict:
    _log("---- load_scenes ----")
    path = resolve_path("scenes.json", "scenes_file")
    data = _read_json_at(path)

    if "scenes" in data:
        inner = data["scenes"]
        _log(f"  using data['scenes'] (type={type(inner).__name__})")
    else:
        inner = data
        _log(f"  no 'scenes' key — using flat top-level ({len(data)} keys)")

    if not isinstance(inner, dict):
        _log(f"  scenes inner is {type(inner).__name__}, returning empty")
        return {"names": [], "colors": {}, "dark": {}}

    names, colors, dark = [], {}, {}
    skipped = 0
    for name, scene in inner.items():
        if not isinstance(scene, dict):
            skipped += 1
            continue
        names.append(name)
        on_count = off_count = 0
        seen, palette = set(), []
        for cfg in scene.values():
            if not isinstance(cfg, dict):
                continue
            st = str(cfg.get("state", "")).upper()
            if st == "ON":
                on_count += 1
            elif st == "OFF":
                off_count += 1
            if st != "ON":
                continue
            c = cfg.get("color")
            if not isinstance(c, dict):
                continue
            hex_val = None
            if isinstance(c.get("hex"), str):
                hex_val = c["hex"]
            elif isinstance(c.get("xy"), list) and len(c["xy"]) == 2:
                hex_val = xy_to_hex(c["xy"][0], c["xy"][1])
            if hex_val and hex_val.upper() not in seen:
                seen.add(hex_val.upper())
                palette.append(hex_val)
        colors[name] = palette
        dark[name] = off_count > on_count

    _log(f"  scenes parsed: {len(names)} names, {skipped} skipped")
    if names:
        _log(f"  names: {names[:8]}")
    return {"names": names, "colors": colors, "dark": dark}


def load_room_meta() -> dict:
    _log("---- load_room_meta ----")
    path = resolve_path("rooms.json", "rooms_file")
    data = _read_json_at(path)
    _log(f"  top-level keys: {list(data.keys())[:12]}")

    meta = {}
    skipped: list[tuple[str, str]] = []
    for name, room in data.items():
        if isinstance(room, dict):
            meta[name] = {
                "icon": room.get("icon") if isinstance(room.get("icon"), str) else None,
                "entertainment": bool(room.get("entertainment")),
            }
        elif isinstance(room, str):
            meta[name] = {"icon": room, "entertainment": False}
        else:
            skipped.append((name, type(room).__name__))

    if skipped:
        _log(f"  skipped {len(skipped)}: {skipped[:5]}")
    sample = [(k, v.get("icon")) for k, v in list(meta.items())[:8]]
    _log(f"  built {len(meta)} rooms, sample (name, icon): {sample}")
    return meta


def load_devices_json() -> dict:
    _log("---- load_devices_json ----")
    path = resolve_path("devices.json", "devices_file")
    data = _read_json_at(path)
    out = {}
    for dev_id, dev in data.items():
        if not isinstance(dev, dict):
            continue
        fn = dev.get("friendly_name") or dev_id
        out[fn] = dev
    _log(f"  friendly_name map: {len(out)} entries")
    return out


def load_device_meta() -> dict:
    data = load_devices_json()
    return {
        name: {k: info.get(k) for k in
               ("ieee", "hue_id", "endpoint", "battery_type")}
        for name, info in data.items()
    }


def load_base_topic() -> str:
    _log("---- load_base_topic ----")
    path = resolve_path("config.json")
    data = _read_json_at(path)
    mosq = data.get("mosquitto") or {}
    if not isinstance(mosq, dict):
        mosq = {}
    topic = mosq.get("base_topic")
    if isinstance(topic, str) and topic:
        _log(f"  base_topic = {topic!r}")
        return topic
    _log("  base_topic missing, using 'zigduck'")
    return "zigduck"


def load_house_devices() -> list[dict]:
    _log("---- load_house_devices ----")
    path = resolve_path("config.json")
    data = _read_json_at(path)
    devices = data.get("devices") if isinstance(data.get("devices"), dict) else {}
    out = []
    for name, dev in devices.items():
        if not isinstance(dev, dict) or dev.get("enable") is False:
            continue
        has_controls = bool(dev.get("controls") or {})
        out.append({
            "id": f"house:{name}",
            "hostKey": name,
            "friendly_name": name,
            "type": dev.get("type", "host"),
            "room": dev.get("room", "other"),
            "icon": dev.get("icon"),
            "ip": dev.get("ip"),
            "controls": dev.get("controls") or {},
            "stateEndpoint": (dev.get("state") or {}).get("endpoint")
                             or ("/api/sensors" if has_controls else None),
        })
    _log(f"  house devices: {len(out)}")
    return out


def load_tvs() -> list[dict]:
    _log("---- load_tvs ----")
    path = resolve_path("tv-defaults.json")
    data = _read_json_at(path)
    tvs = data.get("tvs") if isinstance(data.get("tvs"), dict) else {}
    out = []
    for name, tv in tvs.items():
        if not isinstance(tv, dict):
            continue
        out.append({
            "id": f"tv:{name}",
            "tvKey": name,
            "friendly_name": name,
            "type": "tv",
            "room": tv.get("room", "other"),
            "ip": tv.get("ip"),
            "is_default": bool(tv.get("is_default")),
            "apps": tv.get("apps") or {},
            "keymap": tv.get("keymap") or {},
            "channels": tv.get("channels") or {},
            "icon": "mdi:television",
        })
    _log(f"  TVs: {len(out)}")
    return out


def load_tv_icons() -> dict:
    data = _read_json_at(resolve_path("tv-defaults.json"))
    tvs = data.get("tvs") if isinstance(data.get("tvs"), dict) else {}
    icons = {}
    for tv in tvs.values():
        if not isinstance(tv, dict):
            continue
        for key, ch in (tv.get("channels") or {}).items():
            if not isinstance(ch, dict):
                continue
            cid = str(ch.get("id", key))
            if ch.get("icon"):
                icons[cid] = ch["icon"]
    return icons


def load_status_cards_config() -> dict:
    data = _read_json_at(resolve_path("status-cards-config.json"))
    return data if isinstance(data, dict) else {}
