import os
import re
from datetime import datetime, timezone
from pathlib import Path

OFFLINE_MS = 2 * 24 * 60 * 60 * 1000
STALE_MS = 24 * 2 * 60 * 60 * 1000

ONOFF_TYPES = {"light", "hue_light", "outlet", "pusher"}
LIGHT_TYPES = {"light", "hue_light"}

ROOM_ORDER = ["livingroom", "kitchen", "bedroom", "tv-area", "hallway", "wc", "other"]

ROOM_EMOJI = {
    "livingroom": "🛋️", "kitchen": "🍳", "bedroom": "🛏️", "tv-area": "📺",
    "hallway": "🚪", "wc": "🚽", "other": "⋯",
}


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def xy_to_hex(x: float, y: float) -> str:
    if not (y > 0):
        return "#808080"
    X, Y, Z = x / y, 1.0, (1 - x - y) / y
    r = 3.2406 * X - 1.5372 * Y - 0.4986 * Z
    g = -0.9689 * X + 1.8758 * Y + 0.0415 * Z
    b = 0.0557 * X - 0.2040 * Y + 1.0570 * Z

    def gam(c):
        return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055

    def byte(c):
        return max(0, min(255, round(gam(c) * 255)))

    return "#" + "".join(f"{byte(v):02x}" for v in (r, g, b))


def battery_color(pct: int) -> str:
    if pct >= 70:
        return "#2ecc71"
    if pct >= 30:
        return "#f39c12"
    return "#e74c3c"


def time_ago(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except Exception:
        return str(iso)
    s = max(0, int(datetime.now().timestamp() - t))
    if s < 60:
        return f"{s}s ago"
    if s < 3600:
        return f"{s // 60}m ago"
    if s < 86400:
        return f"{s // 3600}h ago"
    if s < 86400 * 30:
        return f"{s // 86400}d ago"
    return f"{s // (86400 * 30)}mo ago"


def parse_timestamp(iso: str | None) -> float:
    if not iso:
        return 0.0
    cleaned = re.sub(r"(\.\d{3})\d+", r"\1", str(iso))
    try:
        return datetime.fromisoformat(cleaned.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def last_seen_ms(state: dict) -> int:
    if not state:
        return 0
    if state.get("last_seen"):
        t = parse_timestamp(state["last_seen"])
        if t:
            return int(t * 1000)
    if state.get("last_updated"):
        try:
            return int(state["last_updated"]) * 1000
        except Exception:
            pass
    return 0


def is_offline(state: dict | None) -> bool:
    if not state:
        return False
    ms = last_seen_ms(state)
    if not ms:
        return False
    return (datetime.now().timestamp() * 1000 - ms) > OFFLINE_MS


def is_truthy(v) -> bool:
    if v is True:
        return True
    if v is False or v is None:
        return False
    return str(v).lower() == "true"


def color_from_state(state: dict) -> str | None:
    if not state or "color" not in state:
        return None
    c = state["color"]
    if isinstance(c, str):
        import json
        try:
            c = json.loads(c)
        except Exception:
            return None
    if not isinstance(c, dict):
        return None
    if isinstance(c.get("hex"), str):
        return c["hex"]

    xy = c.get("xy")
    if isinstance(xy, (list, tuple)) and len(xy) == 2:
        return xy_to_hex(float(xy[0]), float(xy[1]))
    if c.get("x") is not None and c.get("y") is not None:
        try:
            return xy_to_hex(float(c["x"]), float(c["y"]))
        except (TypeError, ValueError):
            return None
    return None


def sort_key(device: dict, state: dict) -> tuple:
    if is_offline(state):
        return (1000, device.get("friendly_name", ""))
    t = device.get("type", "")
    priority = {"host": -2, "tv": -1, "motion": 0, "sensor": 1,
                "dimmer": 2, "remote": 2, "light": 10, "hue_light": 10,
                "outlet": 11, "pusher": 12, "blind": 13}.get(t, 20)
    return (priority, device.get("friendly_name", ""))


def sort_devices(devices: list[dict], states: dict) -> list[dict]:
    return sorted(devices, key=lambda d: sort_key(d, states.get(d.get("friendly_name"), {})))



def parse_epg_time(s):
    """Parse 'YYYYMMDDHHMMSS' (UTC) to a timezone-aware datetime."""
    if not s:
        return None
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", str(s))
    if not m:
        return None
    try:
        return datetime(int(m[1]), int(m[2]), int(m[3]),
                        int(m[4]), int(m[5]), int(m[6]), tzinfo=timezone.utc)
    except ValueError:
        return None


def fmt_hhmm(dt):
    if not dt:
        return "--:--"
    local = dt.astimezone()
    return f"{local.hour:02d}:{local.minute:02d}"


def format_notify_time(iso):
    t = parse_timestamp(iso)
    if not t:
        return "--:--"
    d = datetime.fromtimestamp(t)
    now = datetime.now()
    if d.year == now.year and d.month == now.month and d.day == now.day:
        return f"{d.hour:02d}:{d.minute:02d}"
    return f"{d.month:02d}-{d.day:02d} {d.hour:02d}:{d.minute:02d}"


def is_card_stale(card):
    if not card or not card.get("last_updated"):
        return False
    t = parse_timestamp(card["last_updated"])
    if not t:
        return False
    return (datetime.now().timestamp() - t) * 1000 > STALE_MS
