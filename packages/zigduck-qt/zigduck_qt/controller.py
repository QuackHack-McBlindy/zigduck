import asyncio
import json
import re
import shutil
import sys
from datetime import datetime

from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest

from .cli import CliError, run_cli, run_cmd
from .config import (
    load_base_topic, load_device_meta, load_devices_json,
    load_house_devices, load_room_meta, load_scenes,
    load_tv_icons, load_tvs, resolve_path,
)
from .utils import LIGHT_TYPES, ONOFF_TYPES, ROOM_ORDER, sort_devices, color_from_state
from .yo import clean_cli_output, parse_yo_block
from .cache import load_devices, save_devices


async def _safe(coro, default=None, label=""):
    try:
        return await coro
    except Exception as e:
        if label:
            print(f"Zigduck: {label} failed: {e}", file=sys.stderr)
        return default


class Controller(QObject):
    status_changed = Signal(str)
    devices_changed = Signal(list)
    states_changed = Signal(dict)
    rooms_changed = Signal(list)
    scenes_changed = Signal(dict)
    notifications_changed = Signal(list)
    cards_changed = Signal(list)
    alarms_changed = Signal(list)
    timers_changed = Signal(list)
    sync_changed = Signal(dict)
    ping_updated = Signal(str, dict)
    chat_updated = Signal(list)

    def __init__(self):
        super().__init__()
        self._devices, self._states = load_devices()
        self._notifications: list = []
        self._cards: list = []
        self._scenes = load_scenes()
        self._room_meta = load_room_meta()
        self._device_meta: dict = {}
        self._base_topic = load_base_topic()
        self._refreshing = False
        self._net = QNetworkAccessManager()
        self._device_meta_loaded = False

        self._alarms: list = []
        self._timers: list = []
        self._sync_status: dict | None = None
        self._ping_results: dict = {}
        self._chat_messages: list = []
        self._tv_state: dict = {}
        self._tv_icons: dict | None = None
        self._epg: dict | None = None

    @property
    def devices(self): return self._devices
    @property
    def states(self): return self._states
    @property
    def notifications(self): return self._notifications
    @property
    def cards(self): return self._cards
    @property
    def scenes(self): return self._scenes
    @property
    def room_meta(self): return self._room_meta
    @property
    def device_meta(self): return self._device_meta
    @property
    def alarms(self): return self._alarms
    @property
    def timers(self): return self._timers
    @property
    def sync_status(self): return self._sync_status or {}
    @property
    def ping_results(self): return self._ping_results
    @property
    def chat_messages(self): return self._chat_messages
    @property
    def tv_icons(self):
        if self._tv_icons is None:
            self._tv_icons = load_tv_icons()
        return self._tv_icons
    @property
    def epg(self): return self._epg

    def state_for(self, device): return self._states.get(device.get("friendly_name"), {})
    def rooms(self): return self._compute_rooms()

    async def _load_states(self):
        out = await _safe(run_cli(["--state-json"], 30), "", "state-json")
        try:
            obj = json.loads(out)
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    async def _load_notifications(self):
        out = await _safe(run_cli(["--get-notify"], 15), "[]", "get-notify")
        try:
            obj = json.loads(out)
            return obj if isinstance(obj, list) else []
        except Exception:
            return []

    def _epg_path(self):
        from pathlib import Path
        return Path.home() / ".local" / "share" / "zigduck" / "epg.json"

    async def load_epg(self):
        path = self._epg_path()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("EPG root must be a JSON object")
            channels = data.get("channels")
            if not isinstance(channels, list):
                raise ValueError("EPG JSON has no 'channels' list")
            self._epg = data
            self.status_changed.emit(
                f"● EPG loaded · {len(channels)} channels")
        except (OSError, json.JSONDecodeError, ValueError) as e:
            print(f"Zigduck: could not read {path}: {e}", file=sys.stderr)
            self._epg = None
            self.status_changed.emit(f"✗ EPG: {str(e)[:70]}")
        return self._epg

    def _http_get(self, url, timeout=10):
        loop = asyncio.get_event_loop()
        fut = loop.create_future()
        reply = self._net.get(QNetworkRequest(QUrl(url)))

        def _done():
            if fut.done():
                return
            if reply.error():
                fut.set_exception(RuntimeError(reply.errorString()))
                return
            fut.set_result(bytes(reply.readAll()).decode("utf-8", "replace"))

        reply.finished.connect(_done)
        return fut

    async def _refresh_device_state(self, device):
        if not device.get("ip") or not device.get("stateEndpoint"):
            return
        url = f"http://{device['ip']}{device['stateEndpoint']}"
        try:
            body = await asyncio.wait_for(self._http_get(url), 10)
            parsed = json.loads(body)
            if not isinstance(parsed, dict):
                return
            updates = {}
            for k, v in parsed.items():
                if v is None:
                    continue
                updates[k] = json.dumps(v) if isinstance(v, (dict, list)) else str(v)
            if updates:
                self._states.setdefault(device["friendly_name"], {}).update(updates)
        except Exception:
            pass

    async def refresh(self):
        if self._refreshing:
            return
        self._refreshing = True
        self.status_changed.emit("… refreshing")
        try:
            dev_out, states, notif_arr, cards_out = await asyncio.gather(
                _safe(run_cli(["--list", "devices", "--json-output"]), "", "list"),
                self._load_states(),
                self._load_notifications(),
                _safe(run_cli(["--cards"], 20), "[]", "cards"),
            )

            devices = []
            try:
                parsed = json.loads(dev_out)
                if isinstance(parsed, list):
                    devices = parsed
            except Exception:
                pass

            merged = [*load_house_devices(), *devices, *load_tvs()]
            device_cfg = load_devices_json()

            for d in merged:
                fn = d.get("friendly_name")
                cfg = device_cfg.get(fn)
                if not cfg:
                    continue

                if not d.get("room") and cfg.get("room"):
                    d["room"] = cfg["room"]
                if not d.get("icon") and cfg.get("icon"):
                    d["icon"] = cfg["icon"]
                if not d.get("type") and cfg.get("type"):
                    d["type"] = cfg["type"]

                if cfg.get("controls") and not d.get("controls"):
                    d["controls"] = cfg["controls"]

            self._devices = merged


            for device in self._devices:
                hue_id = device.get("hue_id")
                name = device.get("friendly_name")
                if hue_id is None or not name:
                    continue
                hue_state = states.get(str(hue_id))
                if isinstance(hue_state, dict):
                    states[name] = hue_state

            for name, old_state in self._states.items():
                if not isinstance(old_state, dict) or "color" not in old_state:
                    continue
                new_state = states.setdefault(name, {})
                if isinstance(new_state, dict) and "color" not in new_state:
                    new_state["color"] = old_state["color"]

            self._states = states
            self._notifications = notif_arr

            try:
                c = json.loads(cards_out)
                self._cards = c if isinstance(c, list) else []
            except Exception:
                self._cards = []

            self._scenes = load_scenes()
            self._room_meta = load_room_meta()
            self._base_topic = load_base_topic()

            print(
                f"Zigduck[scenes]: {len(self._scenes.get('names', []))} "
                f"names · room_meta: {list(self._room_meta.keys())} "
                f"· cards: {len(self._cards)} · base_topic: {self._base_topic}",
                file=sys.stderr,
            )

            if not self._device_meta_loaded:
                self._device_meta = load_device_meta()
                self._device_meta_loaded = True

            await self.load_sync_status()

            http_devices = [d for d in self._devices
                            if d.get("stateEndpoint") or d.get("controls")]
            await asyncio.gather(
                *(self._refresh_device_state(d) for d in http_devices),
                return_exceptions=True,
            )

            rooms = self._compute_rooms()
            self.scenes_changed.emit(self._scenes)
            self.rooms_changed.emit(rooms)
            self.devices_changed.emit(self._devices)
            self.states_changed.emit(self._states)
            self.notifications_changed.emit(self._notifications)
            self.cards_changed.emit(self._cards)

            self.status_changed.emit(
                f"● {len(devices)} devices · {len(states)} states"
                f" · {datetime.now().strftime('%H:%M:%S')}"
            )
            save_devices(self._devices, self._states)
        except Exception as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")
            print(f"Zigduck refresh failed: {e}", file=sys.stderr)
        finally:
            self._refreshing = False

    def _compute_rooms(self):
        room_set = {d.get("room") or "other" for d in self._devices}
        def _k(r):
            return (ROOM_ORDER.index(r) if r in ROOM_ORDER else len(ROOM_ORDER), r)
        return sorted(room_set, key=_k)

    async def load_sync_status(self):
        try:
            out = await run_cli(["hue", "sync", "status"], 10)
            s = json.loads(out) if out else None
            self._sync_status = s if isinstance(s, dict) else None
        except (CliError, json.JSONDecodeError):
            self._sync_status = None
        self.sync_changed.emit(self._sync_status or {})

    async def _run_sync_cmd(self, args):
        try:
            await run_cli(["hue", "sync"] + args, 10)
            await self.load_sync_status()
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def sync_on(self):
        self.status_changed.emit("… sync on")
        await self._run_sync_cmd(["on"])
        self.status_changed.emit("● sync on")

    async def sync_off(self):
        self.status_changed.emit("… sync off")
        await self._run_sync_cmd(["off"])
        self.status_changed.emit("● sync off")

    async def sync_toggle(self):
        self.status_changed.emit("… sync toggle")
        await self._run_sync_cmd(["toggle"])

    async def sync_set_mode(self, ui_mode):
        cli = {"music": "music", "movie": "video", "gaming": "game"}.get(ui_mode, "music")
        await self._run_sync_cmd(["mode", cli])

    async def sync_set_intensity(self, ui_level):
        cli = {"low": "subtle", "medium": "moderate",
               "high": "high", "extreme": "intense"}.get(ui_level)
        if not cli:
            return
        await self._run_sync_cmd(["intensity", cli])

    async def sync_set_brightness(self, pct):
        await self._run_sync_cmd(["brightness", str(pct)])

    async def sync_set_hdmi_input(self, n):
        await self._run_sync_cmd(["hdmi-input", str(n)])

    def sync_is_on(self):
        return bool(self._sync_status and self._sync_status.get("syncActive"))

    def sync_live_mode_cli(self):
        m = (self._sync_status or {}).get("mode") or "video"
        return m if m in ("video", "music", "game") else "video"

    def sync_live_mode_ui(self):
        return {"video": "movie", "game": "gaming", "music": "music"}.get(
            self.sync_live_mode_cli(), "music")

    def sync_live_intensity_ui(self):
        m = self.sync_live_mode_cli()
        lvl = ((self._sync_status or {}).get(m) or {}).get("intensity")
        return {"subtle": "low", "moderate": "medium",
                "intense": "extreme", "high": "high"}.get(lvl)

    def sync_live_brightness(self):
        v = (self._sync_status or {}).get("brightness", 0)
        try:
            return max(0, min(100, int(v)))
        except (TypeError, ValueError):
            return 0

    def sync_live_hdmi(self):
        return (self._sync_status or {}).get("hdmiSource")

    def room_is_entertainment(self, room):
        if not room:
            return False
        meta = self._room_meta
        if not meta:
            return False
        if meta.get(room, {}).get("entertainment"):
            return True
        from .utils import slugify
        slug = slugify(room)
        return any(slugify(k) == slug and v.get("entertainment")
                   for k, v in meta.items())

    async def set_device_state(self, device, state):
        name = device["friendly_name"]
        cli_state = {
            "OPEN": "on",
            "CLOSE": "off",
        }.get(str(state).upper(), state)
        self.status_changed.emit(f"… {name} {cli_state}")
        try:
            await run_cli(["--device", name, "--state", cli_state])
            cur = self.state_for(device).get("state")
            new = ("ON" if cur != "ON" else "OFF") if cli_state == "toggle" else cli_state.upper()
            st = self._states.setdefault(name, {})
            st["state"] = new

            if new == "ON" and device.get("type") in LIGHT_TYPES:
                saved_color = color_from_state(st)
                if saved_color:
                    try:
                        await run_cli(["--device", name, "--color", saved_color])
                    except CliError as color_error:
                        print(
                            f"Zigduck: could not restore colour for {name}: "
                            f"{color_error}", file=sys.stderr)

            save_devices(self._devices, self._states)
            self.states_changed.emit(self._states)
            self.status_changed.emit("● done")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def set_room_state(self, room, state):
        self.status_changed.emit(f"… {room} {state}")
        try:
            await run_cli(["--room", room, "--state", state])
            for d in self._devices:
                if (d.get("room") or "other") != room or d.get("type") not in ONOFF_TYPES:
                    continue
                st = self._states.setdefault(d["friendly_name"], {})
                cur = st.get("state")
                st["state"] = (("OFF" if cur == "ON" else "ON")
                               if state == "toggle" else state.upper())
            self.states_changed.emit(self._states)
            self.status_changed.emit("● done")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def set_device_brightness(self, device, value):
        name = device["friendly_name"]
        try:
            await run_cli(["--device", name, "--brightness", str(value)])
            self._states.setdefault(name, {})["brightness"] = str(value)
            self.states_changed.emit(self._states)
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def set_device_color(self, device, hex_val):
        name = device["friendly_name"]
        try:
            await run_cli(["--device", name, "--color", hex_val])
            st = self._states.setdefault(name, {})
            st["state"] = "ON"
            st["color"] = json.dumps({"hex": hex_val})
            save_devices(self._devices, self._states)
            self.states_changed.emit(self._states)
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def set_brightness(self, pct, room=None):
        args = (["--room", room, "--brightness", str(pct)]
                if room else
                ["--all-lights", "true", "--brightness", str(pct)])
        self.status_changed.emit(f"… brightness {pct}%")
        try:
            await run_cli(args)
            self.status_changed.emit("● done")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def run_scene(self, name):
        self.status_changed.emit(f"… ✦ {name}")
        try:
            await run_cli(["--scene", name])
            self.status_changed.emit(f"● {name}")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def clear_notifications(self):
        try:
            await run_cli(["--clear-notify"])
            self._notifications = []
            self.notifications_changed.emit(self._notifications)
            self.status_changed.emit("🗑 cleared")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def set_control(self, device, key, ctl, value):
        if ctl.get("type") == "sensor":
            return
        if value is None:
            self.status_changed.emit(f"✗ {key} needs a value")
            return
        name = device["friendly_name"]
        topic = f"{self._base_topic}/{name}/set"
        payload = json.dumps({key: value})
        st = self._states.setdefault(name, {})
        st[key] = value if isinstance(value, bool) else str(value)
        self.states_changed.emit(self._states)
        self.status_changed.emit(f"… {name} {key}")
        try:
            await run_cli(["--publish", "--topic", topic, "--payload", payload], 8)
            self.status_changed.emit("● done")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def load_alarms_and_timers(self):
        a_out = await _safe(run_cli(["alarm", "list"], 15), "[]", "alarm list")
        t_out = await _safe(run_cli(["timer", "list"], 15), "[]", "timer list")
        try:
            self._alarms = json.loads(a_out) if a_out else []
            if not isinstance(self._alarms, list):
                self._alarms = []
        except Exception:
            self._alarms = []
        try:
            self._timers = json.loads(t_out) if t_out else []
            if not isinstance(self._timers, list):
                self._timers = []
        except Exception:
            self._timers = []
        self.alarms_changed.emit(self._alarms)
        self.timers_changed.emit(self._timers)

    async def toggle_alarm(self, alarm):
        try:
            await run_cli(["alarm", "toggle", str(alarm.get("id"))])
            await self.load_alarms_and_timers()
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def remove_alarm(self, alarm):
        hh = str(alarm.get("hour", 0)).zfill(2)
        mm = str(alarm.get("minute", 0)).zfill(2)
        try:
            await run_cli(["alarm", "remove", "--time", f"{hh}:{mm}"])
            await self.load_alarms_and_timers()
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def cancel_timer(self, timer):
        tid = timer.get("id")
        if tid is None:
            self.status_changed.emit("timer has no id — cannot cancel")
            return
        try:
            await run_cli(["timer", "cancel", str(tid)])
            await self.load_alarms_and_timers()
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")


    async def tv_scrape(self) -> bool:
        target = self._epg_path()
        self.status_changed.emit("… running zigduck-epg")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            await run_cmd(["zigduck-epg"], 120)
        except (CliError, OSError) as e:
            self.status_changed.emit(f"✗ zigduck-epg: {str(e)[:60]}")
            return False

        if not await self.load_epg():
            self.status_changed.emit(
                f"✗ scraper finished, but no valid EPG at {target}")
            return False
        self.status_changed.emit("● EPG updated")
        return True

    async def add_alarm(self, time_str: str, name: str = ""):
        self.status_changed.emit(f"… adding alarm {time_str}")
        try:
            alarm_time = datetime.strptime(time_str, "%H:%M")
        except ValueError:
            self.status_changed.emit("✗ invalid alarm time — use HH:MM")
            return
        args = [
            "alarm", "add",
            "--hours", str(alarm_time.hour),
            "--minutes", str(alarm_time.minute),
        ]
        if name:
            args += ["--name", name]
        try:
            await run_cli(args)
            await self.load_alarms_and_timers()
            self.status_changed.emit("● alarm added")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")

    async def add_timer(self, minutes: int, name: str = ""):
        self.status_changed.emit(f"… adding timer {minutes}m")
        args = ["timer", "set", "--minutes", str(minutes)]
        if name:
            args += ["--name", name]
        try:
            await run_cli(args)
            await self.load_alarms_and_timers()
            self.status_changed.emit("● timer added")
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")
            


    async def ping_host(self, device):
        ip = device.get("ip")
        if not ip:
            self.status_changed.emit("✗ no ip configured")
            return
        self.status_changed.emit(f"… ping {ip}")
        candidates = []
        found = shutil.which("ping")
        if found:
            candidates.append(found)
        candidates += ["/run/current-system/sw/bin/ping", "/usr/bin/ping", "/bin/ping"]
        seen = set()
        candidates = [c for c in candidates if not (c in seen or seen.add(c))]
        name = device["friendly_name"]
        last_err = None
        for binp in candidates:
            try:
                out = await run_cmd([binp, "-c", "1", "-W", "2", ip], 5)
                m = re.search(r"time[=<]\s*([\d.]+)\s*ms", out)
                ms = float(m[1]) if m else None
                self._ping_results[name] = {
                    "ok": True, "ms": ms,
                    "pinged_at": datetime.now().timestamp(),
                }
                try:
                    await run_cli([
                        "--publish", "--topic", f"{self._base_topic}/{name}",
                        "--payload", json.dumps({
                            "last_seen": datetime.utcnow().isoformat() + "Z",
                        }),
                    ], 5)
                except Exception:
                    pass
                self.ping_updated.emit(name, self._ping_results[name])
                self.status_changed.emit(
                    f"● {name} " + (f"{ms:.1f} ms" if ms is not None else "reachable"))
                return
            except CliError as e:
                if "Cannot launch" in str(e):
                    last_err = str(e)
                    continue
                ok = e.exit_code == 1
                self._ping_results[name] = {
                    "ok": False if ok else None,
                    "error": str(e),
                    "pinged_at": datetime.now().timestamp(),
                }
                self.ping_updated.emit(name, self._ping_results[name])
                self.status_changed.emit(
                    f"✗ {name} unreachable" if ok else f"✗ ping failed: {str(e)[:60]}")
                return
        self._ping_results[name] = {
            "ok": None,
            "error": last_err or "ping binary not found",
            "pinged_at": datetime.now().timestamp(),
        }
        self.ping_updated.emit(name, self._ping_results[name])
        self.status_changed.emit("✗ ping binary not found — add iputils to systemPackages")

    def tv_get_state(self, tv_key):
        return self._tv_state.setdefault(tv_key, {
            "power": False, "volume": 50,
            "channels_open": False, "remote_open": False,
        })

    async def tv_send(self, tv, typ, extra=None):
        args = ["tv", "--typ", typ, "--ip", tv["ip"]]
        if extra:
            args += extra
        self.status_changed.emit(f"… tv {typ}")
        try:
            await run_cmd(args, 15)
            self.status_changed.emit("● done")
            return True
        except CliError as e:
            self.status_changed.emit(f"✗ {str(e)[:60]}")
            return False

    async def tv_flush_volume(self, tv, tv_state, target):
        diff = target - tv_state["volume"]
        if diff == 0:
            return
        tv_state["volume"] = target
        typ = "up" if diff > 0 else "down"
        count = min(abs(diff), 30)
        self.status_changed.emit(f"… volume {typ} × {count}")
        await asyncio.gather(
            *(run_cmd(["tv", "--typ", typ, "--ip", tv["ip"]], 10)
              for _ in range(count)),
            return_exceptions=True,
        )
        self.status_changed.emit("● done")

    async def chat_preview(self, text):
        text = text.strip()
        if not text:
            return None
        try:
            out = await run_cmd(["env", "YO_PREVIEW=1", "yo", "do", text], 15)
            lines = [l.strip() for l in out.split("\n") if l.strip().startswith("yo ")]
            return lines[:5] if lines else None
        except CliError:
            return None

    async def chat_yo_do(self, text):
        text = text.strip()
        if not text:
            return
        self._chat_messages.append({"role": "user", "text": text})
        self.chat_updated.emit(self._chat_messages)
        self.status_changed.emit(f'… yo do "{text}"')
        try:
            out = await run_cmd(["yo", "do", text], 30)
            cleaned = clean_cli_output(out)
            parsed = parse_yo_block(cleaned)
            self._chat_messages.append({
                "role": "bot",
                "text": parsed["cleaned"] or "Done!",
                "command": parsed["command"],
                "ms": parsed["ms"],
            })
            self.status_changed.emit("● reply received")
        except CliError as e:
            full = e.stderr or str(e) or "command failed"
            cleaned = clean_cli_output(full)
            parsed = parse_yo_block(cleaned)
            self._chat_messages.append({
                "role": "bot",
                "text": f"⚠️ {parsed['cleaned'] or full}",
                "command": parsed["command"],
                "ms": parsed["ms"],
            })
            self.status_changed.emit("✗ yo do failed")
        self.chat_updated.emit(self._chat_messages)

    def clear_chat(self):
        self._chat_messages = []
        self.chat_updated.emit(self._chat_messages)

    def generate_scene_draft(self):
        on_lights = [
            d for d in self._devices
            if d.get("type") in LIGHT_TYPES
            and self.state_for(d).get("state") == "ON"
        ]
        if not on_lights:
            return "/* No lights are currently ON. */"

        def _esc(s):
            return str(s).replace("\\", "\\\\").replace('"', '\\"')

        on_lights.sort(key=lambda d: d["friendly_name"])
        lines = ['"New Scene" = {']
        for d in on_lights:
            st = self.state_for(d)
            parts = ['state = "ON"']
            try:
                bri = int(st.get("brightness"))
                if bri > 0:
                    parts.append(f"brightness = {bri}")
            except (TypeError, ValueError):
                pass
            c = st.get("color")
            if isinstance(c, str):
                try:
                    c = json.loads(c)
                except Exception:
                    c = None
            if isinstance(c, dict):
                if isinstance(c.get("hex"), str) and c["hex"]:
                    parts.append(f'color = {{ hex = "{c["hex"]}"; }}')
                elif isinstance(c.get("xy"), list) and len(c["xy"]) == 2:
                    parts.append(f'color = {{ xy = [ {c["xy"][0]} {c["xy"][1]} ]; }}')
            lines.append(f'    "{_esc(d["friendly_name"])}" = {{ {"; ".join(parts)}; }};')
        lines.append("};")
        return "\n".join(lines)

    def devices_in_room(self, room):
        if not room:
            return sort_devices(self._devices, self._states)
        return sort_devices(
            [d for d in self._devices if (d.get("room") or "other") == room],
            self._states,
        )
