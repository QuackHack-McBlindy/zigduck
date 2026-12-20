import asyncio
import json
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QSlider,
    QVBoxLayout, QWidget,
)

from ..icons import icon_widget
from .toggle_style import apply_toggle_appearance
from ..utils import (
    LIGHT_TYPES, ONOFF_TYPES, battery_color, is_offline,
    is_truthy, last_seen_ms, time_ago,
)


def _format_sensor(key, value):
    if value is None or value == "":
        return "—"
    if value is True or value == "true":  return "yes"
    if value is False or value == "false": return "no"
    s = str(value)
    import re
    if key == "battery" or re.search(r"battery_percent", key, re.I):
        try: return f"{float(s):.0f}%"
        except ValueError: pass
    if re.search(r"battery_voltage|^voltage$", key, re.I):
        try: return f"{float(s):.0f} mV"
        except ValueError: pass
    if re.search(r"temp(erature)?$", key, re.I):
        try: return f"{float(s):.1f}°C"
        except ValueError: pass
    if key == "rssi" or re.search(r"wifi_signal", key, re.I):
        try: return f"{int(s)} dBm"
        except ValueError: pass
    return s


class DeviceDetailDialog(QDialog):
    def __init__(self, controller, device, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.device = device
        self.setWindowTitle(device.get("friendly_name", "Device"))
        self.setMinimumWidth(460)
        self._brightness_timer = None
        self._control_timers: dict[str, QTimer] = {}
        self._ping_label = None
        self._toggle_button = None

        self._build()
        controller.states_changed.connect(self._on_states_changed)
        controller.ping_updated.connect(self._on_ping_updated)

    def _build(self):
        state = self.controller.state_for(self.device)
        offline = is_offline(state)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)


        header = QHBoxLayout()
        header.addWidget(icon_widget(self.device.get("icon"), 26))
        title = QLabel(self.device.get("friendly_name", "?"))
        title.setObjectName("detailTitle")
        header.addWidget(title, 1)
        if offline:
            warn = QLabel("OFFLINE")
            warn.setStyleSheet("color: #e74c3c; font-weight: 700;")
            header.addWidget(warn)
        root.addLayout(header)

        summary = QHBoxLayout()
        for part in filter(None, [self.device.get("type"),
                                   self.device.get("room")]):
            lbl = QLabel(part); lbl.setObjectName("detailMuted")
            summary.addWidget(lbl)
        ms = last_seen_ms(state)
        if ms:
            seen = datetime.fromtimestamp(ms / 1000).isoformat()
            sl = QLabel(f"seen {time_ago(seen)}")
            sl.setObjectName("detailMuted")
            summary.addWidget(sl)
        summary.addStretch(1)
        root.addLayout(summary)


        badges = QHBoxLayout()
        try:
            b = int(state.get("battery"))
            lbl = QLabel(f"🔋 {b}%")
            lbl.setStyleSheet(f"color: {battery_color(b)}; font-weight: 600;")
            badges.addWidget(lbl)
        except (TypeError, ValueError):
            pass
        if state.get("temperature"):
            badges.addWidget(QLabel(f"🌡 {state['temperature']}°C"))
        try:
            p = float(state.get("power"))
            badges.addWidget(QLabel(f"⚡ {p:.0f} W"))
        except (TypeError, ValueError):
            pass
        if state.get("occupancy") is not None:
            occ = is_truthy(state["occupancy"])
            lbl = QLabel("👁 motion" if occ else "👁 clear")
            if occ:
                lbl.setStyleSheet("font-weight: 700;")
            badges.addWidget(lbl)
        if state.get("water_leak") is not None:
            leak = is_truthy(state["water_leak"])
            lbl = QLabel("💧 LEAK" if leak else "💧 dry")
            if leak:
                lbl.setStyleSheet("color: #e74c3c; font-weight: 700;")
            badges.addWidget(lbl)
        if state.get("contact") is not None:
            closed = is_truthy(state["contact"])
            badges.addWidget(QLabel("🚪 closed" if closed else "🚪 OPEN"))
        if badges.count():
            root.addLayout(badges)

        if self.device.get("type") == "host" and self.device.get("ip"):
            prow = QHBoxLayout()
            pb = QPushButton("Ping")
            pb.setObjectName("togglePillOff")
            pb.setFixedHeight(30)
            pb.clicked.connect(
                lambda: asyncio.create_task(
                    self.controller.ping_host(self.device)))
            prow.addWidget(pb)
            self._ping_label = QLabel("")
            self._ping_label.setObjectName("detailMuted")
            prow.addWidget(self._ping_label)
            prow.addStretch(1)
            root.addLayout(prow)
            self._update_ping_display()

        if self.device.get("type") in ONOFF_TYPES:
            self._toggle_button = QPushButton()
            apply_toggle_appearance(self._toggle_button, self.device, state)
            self._toggle_button.setFixedHeight(32)
            self._toggle_button.clicked.connect(self._toggle)
            root.addWidget(self._toggle_button)


        if self.device.get("type") == "blind" or state.get("position") is not None:
            blind_row = QHBoxLayout()
            up = QPushButton("▲ Up")
            up.setObjectName("togglePillOff")
            up.setFixedHeight(28)
            up.clicked.connect(lambda: asyncio.create_task(
                self.controller.set_device_state(self.device, "OPEN")))
            down = QPushButton("▼ Down")
            down.setObjectName("togglePillOff")
            down.setFixedHeight(28)
            down.clicked.connect(lambda: asyncio.create_task(
                self.controller.set_device_state(self.device, "CLOSE")))
            blind_row.addWidget(up)
            blind_row.addWidget(down)
            blind_row.addStretch(1)
            root.addLayout(blind_row)
            

        if self.device.get("type") in LIGHT_TYPES or \
           isinstance(state.get("brightness"), (str, int)):
            self._add_brightness(root, state)


        if self.device.get("supports_color"):
            self._add_color(root)

        controls = self.device.get("controls") or {}
        if controls:
            root.addWidget(QLabel("Controls"))
            for key, ctl in controls.items():
                root.addWidget(self._render_control(key, ctl, state.get(key)))

        self._add_details(root, state)

        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        root.addLayout(row)


    def _add_brightness(self, root, state):
        try:
            bri = int(state.get("brightness", 254))
        except (TypeError, ValueError):
            bri = 254
        is_on = state.get("state") == "ON"
        start = 0 if not is_on else max(0, min(254, bri))

        row = QHBoxLayout()
        row.addWidget(QLabel("☀"))
        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 254)
        slider.setValue(start)
        row.addWidget(slider, 1)
        pct = QLabel(f"{round(start / 254 * 100)}%")
        pct.setFixedWidth(44)
        pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(pct)

        def _changed(v):
            pct.setText(f"{round(v / 254 * 100)}%")
            if self._brightness_timer:
                self._brightness_timer.stop()
            self._brightness_timer = QTimer(self)
            self._brightness_timer.setSingleShot(True)
            self._brightness_timer.setInterval(300)
            self._brightness_timer.timeout.connect(
                lambda: asyncio.create_task(
                    self.controller.set_device_brightness(self.device, v)))
            self._brightness_timer.start()

        slider.valueChanged.connect(_changed)
        root.addLayout(row)


    def _add_color(self, root):
        root.addWidget(QLabel("Color"))
        row = QHBoxLayout()
        palette = ["#FF0000", "#FF8C00", "#FFD700", "#00FF00",
                   "#00CED1", "#0000FF", "#8A2BE2", "#FF69B4", "#FFFFFF"]
        for hex_val in palette:
            b = QPushButton()
            b.setFixedSize(28, 28)
            b.setStyleSheet(
                f"background-color: {hex_val};"
                f" border: 1px solid rgba(255,255,255,0.25);"
                f" border-radius: 14px;")
            b.clicked.connect(
                lambda _=False, h=hex_val: asyncio.create_task(
                    self.controller.set_device_color(self.device, h)))
            row.addWidget(b)
        row.addStretch(1)
        root.addLayout(row)


    def _render_control(self, key, ctl, current):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 2, 0, 2)
        h.setSpacing(8)

        h.addWidget(QLabel(key))
        h.addStretch(1)

        t = ctl.get("type")
        if t == "sensor":
            v = QLabel(_format_sensor(key, current))
            v.setStyleSheet("font-weight: 600;")
            h.addWidget(v)
            return row

        if t == "bool":
            values = ctl.get("values") if isinstance(ctl.get("values"), list) else None
            has_list = values and len(values) == 2
            if has_list:
                on_payload = str(values[0])
                off_payload = str(values[1])
                is_on = str(current) == on_payload
            else:
                on_payload = True
                off_payload = False
                is_on = is_truthy(current)

            b = QPushButton("On" if is_on else "Off")
            b.setObjectName("togglePillOn" if is_on else "togglePillOff")
            b.setFixedHeight(26)
            b.clicked.connect(
                lambda _=False, k=key, c=ctl, on=is_on, op=on_payload, of=off_payload:
                asyncio.create_task(
                    self.controller.set_control(
                        self.device, k, c, of if on else op)))
            h.addWidget(b)
            return row

        if t == "slider":
            values = ctl.get("values") if isinstance(ctl.get("values"), list) else None
            if values:
                n = len(values)
                try:
                    idx = [str(v) for v in values].index(str(current))
                except (ValueError, TypeError):
                    idx = 0
                slider = QSlider(Qt.Horizontal)
                slider.setRange(0, n - 1)
                slider.setValue(idx)
                slider.setFixedWidth(180)
                lbl = QLabel(str(values[idx]) if idx < n else "—")
                lbl.setFixedWidth(80)

                def _changed(v, k=key, c=ctl, vals=values, label=lbl):
                    label.setText(str(vals[v]))
                    self._schedule_control(k, c, str(vals[v]))

                slider.valueChanged.connect(_changed)
                h.addWidget(slider)
                h.addWidget(lbl)
                return row
            else:
                mn = ctl.get("min", 0)
                mx = ctl.get("max", 100)
                try:
                    cur = int(current)
                except (TypeError, ValueError):
                    cur = mn
                slider = QSlider(Qt.Horizontal)
                slider.setRange(int(mn), int(mx))
                slider.setValue(cur)
                slider.setFixedWidth(180)
                lbl = QLabel(str(cur))
                lbl.setFixedWidth(50)

                def _changed(v, k=key, c=ctl, label=lbl):
                    label.setText(str(v))
                    self._schedule_control(k, c, v)

                slider.valueChanged.connect(_changed)
                h.addWidget(slider)
                h.addWidget(lbl)
                return row

        return row

    def _schedule_control(self, key, ctl, value):
        timer = self._control_timers.get(key)
        if timer:
            timer.stop()
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(400)
        timer.timeout.connect(
            lambda: asyncio.create_task(
                self.controller.set_control(self.device, key, ctl, value)))
        timer.start()
        self._control_timers[key] = timer


    def _add_details(self, root, state):
        merged = {**state}
        meta = self.controller.device_meta.get(
            self.device["friendly_name"], {})
        for k in ("ieee", "hue_id", "endpoint", "battery_type", "ip"):
            v = meta.get(k) if k != "ip" else (self.device.get("ip") or meta.get("ip"))
            if v and k not in merged:
                merged[k] = v

        if not merged:
            return

        root.addWidget(QLabel("Details"))
        import re
        is_na = lambda s: bool(re.match(r"^n/?a$", str(s).strip(), re.I))
        for k, v in merged.items():
            if v is None or is_na(v):
                continue
            display = str(v)
            if k == "last_seen":
                display = time_ago(v)
            elif k == "last_updated":
                try:
                    display = time_ago(
                        datetime.fromtimestamp(int(v)).isoformat())
                except (TypeError, ValueError):
                    pass
            elif k == "battery":
                display = f"{v}%"
            if len(display) > 60:
                display = display[:57] + "…"
            row = QHBoxLayout()
            kl = QLabel(str(k)); kl.setObjectName("detailMuted")
            vl = QLabel(display); vl.setObjectName("detailValue")
            row.addWidget(kl); row.addStretch(1); row.addWidget(vl)
            root.addLayout(row)


    def _toggle(self):
        asyncio.create_task(
            self.controller.set_device_state(self.device, "toggle"))

    def _update_ping_display(self):
        if not self._ping_label:
            return
        r = self.controller.ping_results.get(self.device["friendly_name"])
        if not r:
            self._ping_label.setText("")
            return
        age = datetime.now().timestamp() - r.get("pinged_at", 0)
        if age > 10:
            self._ping_label.setText("")
            return
        if r.get("ok"):
            ms = r.get("ms")
            self._ping_label.setText(f"✓ {ms:.1f} ms" if ms else "✓ reachable")
            self._ping_label.setStyleSheet("color: #2ecc71; font-weight: 600;")
        else:
            self._ping_label.setText("✗ unreachable")
            self._ping_label.setStyleSheet("color: #e74c3c; font-weight: 600;")

    def _on_ping_updated(self, name, result):
        if name != self.device["friendly_name"]:
            return
        self._update_ping_display()
        QTimer.singleShot(10_000, self._update_ping_display)

    def _on_states_changed(self, states):
        if self._toggle_button is None:
            return
        state = states.get(self.device.get('friendly_name'), {})
        apply_toggle_appearance(self._toggle_button, self.device, state)
