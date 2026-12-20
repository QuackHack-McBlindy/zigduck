import asyncio
import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMainWindow, QMenu, QPushButton, QScrollArea,
    QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from ..controller import Controller
from .alarms_view import AlarmsView
from .card_detail_dialog import CardDetailDialog
from .cards_panel import CardsPanel
from .chat_view import ChatView
from .device_row import DeviceRow
from .device_detail import DeviceDetailDialog
from .room_strip import RoomStrip
from .scene_draft_dialog import SceneDraftDialog
from .scene_grid import SceneGrid
from .sync_section import SyncSection
from .tv_detail_dialog import TvDetailDialog
from .tv_guide_view import TvGuideView


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller):
        super().__init__()
        self.controller = controller
        self._selected_room: str | None = None
        self._device_rows: dict[str, DeviceRow] = {}
        self._brightness_debounce: QTimer | None = None

        self._chat_active = False
        self._alarms_view = False
        self._tv_view = False
        self._placeholder_page: str | None = None
        self._rooms: list[str] = []
        self._cards_collapsed = False
        self._scenes_collapsed = False

        self.setWindowTitle("Zigduck")
        self.resize(840, 940)
        self.setMinimumSize(360, 400)

        self._cards_panel = CardsPanel()
        self._cards_panel.card_clicked.connect(self._open_card_detail)

        self._scene_grid = SceneGrid()
        self._scene_grid.scene_selected.connect(self._on_scene_clicked)

        self._chat_view = ChatView(controller)
        self._alarms_widget = AlarmsView(controller)
        self._tv_guide_widget = TvGuideView(controller)

        self._persistent = {self._cards_panel, self._scene_grid,
                            self._chat_view, self._alarms_widget,
                            self._tv_guide_widget}

        self._build_ui()
        self._connect_signals()

        self._auto_refresh = QTimer(self)
        self._auto_refresh.setInterval(15_000)
        self._auto_refresh.timeout.connect(self._do_refresh)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        if hasattr(self, "_status_info"):
            self._status_info.setVisible(w >= 550)


    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_topbar())

        self._room_strip = RoomStrip()
        self._room_strip.room_selected.connect(self._on_room_selected)

        room_scroll = QScrollArea()
        room_scroll.setWidget(self._room_strip)
        room_scroll.setWidgetResizable(True)
        room_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        room_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        room_scroll.setFrameShape(QFrame.NoFrame)
        room_scroll.setFixedHeight(76)
        root.addWidget(room_scroll)

        root.addWidget(self._build_brightness_bar())
        root.addWidget(self._build_search_bar())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setFrameShape(QFrame.NoFrame)

        self._content = QWidget()
        self._content_lay = QVBoxLayout(self._content)
        self._content_lay.setContentsMargins(16, 14, 16, 14)
        self._content_lay.setSpacing(10)
        scroll.setWidget(self._content)
        root.addWidget(scroll, 1)

        self._status = QLabel("Ready")
        self._status.setObjectName("statusBar")
        root.addWidget(self._status)

    def _build_topbar(self):
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(56)

        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(8)

        self._bell_btn = QPushButton("🔔")
        self._bell_btn.setObjectName("iconBtn")
        self._bell_btn.setFixedSize(36, 36)
        self._bell_btn.setCursor(Qt.PointingHandCursor)
        self._bell_btn.setToolTip("Notifications")
        self._bell_btn.clicked.connect(self._show_notifications)
        row.addWidget(self._bell_btn)

        self._gear_btn = QPushButton("⚙")
        self._gear_btn.setObjectName("iconBtn")
        self._gear_btn.setFixedSize(36, 36)
        self._gear_btn.setCursor(Qt.PointingHandCursor)
        self._gear_btn.setToolTip("Settings")
        self._gear_btn.clicked.connect(self._show_settings_menu)
        row.addWidget(self._gear_btn)

        duck = QLabel("🦆")
        duck.setStyleSheet("font-size: 20px;")
        row.addWidget(duck)

        self._title_lbl = QLabel("ZIGDUCK")
        self._title_lbl.setObjectName("appTitle")
        self._title_lbl.setMinimumWidth(75)
        self._title_lbl.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        row.addWidget(self._title_lbl)

        row.addStretch(1)

        self._status_info = QLabel("")
        self._status_info.setObjectName("statusInfo")
        self._status_info.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        row.addWidget(self._status_info)

        refresh = QPushButton("↻")
        refresh.setObjectName("iconBtn")
        refresh.setFixedSize(36, 36)
        refresh.setCursor(Qt.PointingHandCursor)
        refresh.setToolTip("Refresh")
        refresh.clicked.connect(self._do_refresh)
        row.addWidget(refresh)

        return bar

    def _build_brightness_bar(self):
        bar = QFrame()
        bar.setObjectName("brightnessBar")
        bar.setFixedHeight(48)

        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 6, 16, 6)
        row.setSpacing(12)

        icon = QLabel("☀")
        icon.setStyleSheet("font-size: 18px;")
        icon.setFixedWidth(24)
        row.addWidget(icon)

        self._brightness_slider = QSlider(Qt.Horizontal)
        self._brightness_slider.setRange(0, 100)
        self._brightness_slider.setValue(100)
        self._brightness_slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._brightness_slider.valueChanged.connect(self._on_brightness_changed)
        row.addWidget(self._brightness_slider, 1)

        self._brightness_label = QLabel("100%")
        self._brightness_label.setObjectName("brightnessLabel")
        self._brightness_label.setFixedWidth(44)
        self._brightness_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self._brightness_label)

        return bar

    def _build_search_bar(self):
        bar = QFrame()
        bar.setObjectName("searchBar")
        bar.setFixedHeight(48)

        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 6, 16, 6)
        row.setSpacing(8)

        self._search = QLineEdit()
        self._search.setPlaceholderText(
            "Search devices / chat with devices…")
        self._search.setClearButtonEnabled(True)
        self._search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._search.textChanged.connect(self._on_search_changed)
        self._search.returnPressed.connect(self._on_search_submit)
        row.addWidget(self._search)

        return bar

    def _section_header(self, title, collapsed, on_toggle):
        btn = QPushButton()
        btn.setObjectName("sectionLabel")
        btn.setFlat(True)
        btn.setCursor(Qt.PointingHandCursor)
        arrow = "▸" if collapsed else "▾"
        btn.setText(f"{arrow} {title}")
        btn.clicked.connect(on_toggle)
        return btn

    def _connect_signals(self):
        self.controller.status_changed.connect(self._status.setText)
        self.controller.devices_changed.connect(self._on_devices)
        self.controller.states_changed.connect(self._on_states)
        self.controller.rooms_changed.connect(self._on_rooms)
        self.controller.scenes_changed.connect(self._on_scenes)
        self.controller.cards_changed.connect(self._cards_panel.set_cards)
        self.controller.notifications_changed.connect(self._on_notifications)

    def start(self):
        if self.controller.devices:
            self._on_devices(self.controller.devices)
            self._on_states(self.controller.states)
            self._on_rooms(self.controller.rooms())
            self._on_scenes(self.controller.scenes)
            self._on_notifications(self.controller.notifications)
            self._cards_panel.set_cards(self.controller.cards)

        QTimer.singleShot(0, self._do_refresh)
        self._auto_refresh.start()

    def _do_refresh(self):
        asyncio.create_task(self.controller.refresh())

    def _on_rooms(self, rooms):
        print(f"Zigduck[rooms]: {list(rooms or [])}", file=sys.stderr)
        self._rooms = list(rooms or [])
        self._room_strip.set_rooms(
            self._rooms,
            self.controller.devices,
            self.controller.states,
            self.controller.room_meta,
        )
        self._update_status_info()

    def _on_scenes(self, scenes):
        self._scene_grid.set_scenes(scenes)

    def _on_devices(self, _devices):
        self._update_status_info()
        self._rebuild_content()

    def _on_states(self, _states):
        for name, row in self._device_rows.items():
            row.update_state(self.controller.states.get(name, {}))

    def _on_notifications(self, notifs):
        n = len(notifs)
        self._bell_btn.setText(f"🔔 {n}" if n else "🔔")
        self._bell_btn.setFixedWidth(52 if n else 36)
        self._bell_btn.setToolTip(f"{n} notification(s)" if n else "Notifications")

    def _on_room_selected(self, room):
        self._selected_room = room
        self._placeholder_page = None
        self._chat_active = False
        self._alarms_view = False
        self._tv_view = False
        if self._search.text():
            self._search.blockSignals(True)
            self._search.clear()
            self._search.blockSignals(False)
        self._rebuild_content()

    def _on_scene_clicked(self, name):
        asyncio.create_task(self.controller.run_scene(name))

    def _open_card_detail(self, card):
        dlg = CardDetailDialog(card, self)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.open()

    def _open_device_detail(self, device):
        if device.get("type") == "tv":
            dlg = TvDetailDialog(self.controller, device, self)
        else:
            dlg = DeviceDetailDialog(self.controller, device, self)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.open()

    def _on_toggle(self, device, state):
        asyncio.create_task(self.controller.set_device_state(device, state))

    def _update_status_info(self):
        n = len(self.controller.devices)
        r = len(self._rooms)
        t = datetime.now().strftime("%H:%M")
        self._status_info.setText(f"{n} dev · {r} rooms · {t}")

    def _on_search_changed(self, _text):
        self._rebuild_content()

    def _on_search_submit(self):
        q = self._search.text().strip()
        if not q:
            return

        matches = [
            d for d in self.controller.devices
            if q.lower() in d.get("friendly_name", "").lower()
        ]
        if matches:
            return

        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)

        self._chat_active = True
        self._alarms_view = False
        self._tv_view = False
        self._placeholder_page = None
        self._selected_room = None
        self._rebuild_content()
        asyncio.create_task(self.controller.chat_yo_do(q))

    def _on_brightness_changed(self, v):
        self._brightness_label.setText(f"{v}%")
        if self._brightness_debounce:
            self._brightness_debounce.stop()
        self._brightness_debounce = QTimer(self)
        self._brightness_debounce.setSingleShot(True)
        self._brightness_debounce.setInterval(400)
        self._brightness_debounce.timeout.connect(
            lambda: self._apply_brightness(v))
        self._brightness_debounce.start()

    def _apply_brightness(self, pct):
        asyncio.create_task(
            self.controller.set_brightness(pct, self._selected_room))

    def _rebuild_content(self):
        for w in self._persistent:
            w.setParent(None)

        while self._content_lay.count():
            item = self._content_lay.takeAt(0)
            w = item.widget()
            if w is not None and w not in self._persistent:
                w.deleteLater()

        for row in self._device_rows.values():
            row.deleteLater()
        self._device_rows.clear()

        q = self._search.text().strip().lower()

        if q and not self._chat_active:
            self._build_search_results(q)
        elif self._alarms_view:
            self._build_alarms()
        elif self._tv_view:
            self._build_tv_guide()
        elif self._placeholder_page:
            self._build_placeholder_page(self._placeholder_page)
        elif self._chat_active:
            self._build_chat()
        elif self._selected_room:
            self._build_room_view()
        else:
            self._build_home_view()

        if not self._tv_view:
            self._content_lay.addStretch(1)

        for w in self._persistent:
            if w.parent() is not None:
                w.show()

    def _build_back_header(self, title, on_back):
        row = QHBoxLayout()
        back = QPushButton("←")
        back.setObjectName("iconBtn")
        back.setFixedSize(30, 30)
        back.setCursor(Qt.PointingHandCursor)
        back.clicked.connect(on_back)
        row.addWidget(back)

        t = QLabel(title)
        t.setObjectName("centerTitle")
        row.addWidget(t)
        row.addStretch(1)

        w = QWidget()
        w.setLayout(row)
        return w

    def _build_search_results(self, q):
        matches = [
            d for d in self.controller.devices
            if q in d.get("friendly_name", "").lower()
        ]

        title = QLabel(f"SEARCH: {q.upper()}")
        title.setObjectName("centerTitle")
        title.setWordWrap(True)
        self._content_lay.addWidget(title)

        if not matches:
            hint = QLabel(
                f"No devices match “{q}”.\n"
                f"Press Enter to chat with devices."
            )
            hint.setObjectName("emptyHint")
            hint.setWordWrap(True)
            hint.setStyleSheet(
                "font-style: italic; padding: 20px; font-size: 13px;")
            self._content_lay.addWidget(hint)
            return

        self._content_lay.addWidget(self._device_list(matches))

    def _device_list(self, devices):
        host = QWidget()
        v = QVBoxLayout(host)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        for d in devices:
            row = DeviceRow(d, self.controller.state_for(d), self.controller)
            row.clicked.connect(self._open_device_detail)
            row.toggled.connect(self._on_toggle)
            self._device_rows[d["friendly_name"]] = row
            v.addWidget(row)
        return host

    def _build_alarms(self):
        self._content_lay.addWidget(
            self._build_back_header("ALARMS / TIMERS", self._close_alarms))
        self._content_lay.addWidget(self._alarms_widget)

    def _close_alarms(self):
        self._alarms_view = False
        self._rebuild_content()

    def _build_tv_guide(self):
        self._content_lay.addWidget(
            self._build_back_header("TV GUIDE", self._close_tv_guide))
        self._tv_guide_widget.refresh_epg()
        self._content_lay.addWidget(self._tv_guide_widget, 1)

    def _close_tv_guide(self):
        self._tv_view = False
        self._rebuild_content()

    def _build_placeholder_page(self, title):
        self._content_lay.addWidget(
            self._build_back_header(title.upper(), self._close_placeholder_page))
        hint = QLabel(f"{title} page coming soon.")
        hint.setObjectName("emptyHint")
        hint.setWordWrap(True)
        hint.setStyleSheet("padding: 20px; font-size: 13px;")
        self._content_lay.addWidget(hint)

    def _close_placeholder_page(self):
        self._placeholder_page = None
        self._rebuild_content()

    def _open_placeholder_page(self, title):
        self._selected_room = None
        self._chat_active = False
        self._alarms_view = False
        self._tv_view = False
        self._placeholder_page = title
        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        self._rebuild_content()

    def _build_chat(self):
        self._content_lay.addWidget(
            self._build_back_header("💬 CHAT", self._close_chat))
        self._content_lay.addWidget(self._chat_view, 1)

    def _close_chat(self):
        self._chat_active = False
        self.controller.clear_chat()
        self._rebuild_content()

    def _build_room_view(self):
        title = QLabel(self._selected_room.upper())
        title.setObjectName("centerTitle")
        title.setWordWrap(True)
        self._content_lay.addWidget(title)

        if self.controller.room_is_entertainment(self._selected_room):
            sync = SyncSection(self.controller)
            self._content_lay.addWidget(sync)

        devs = self.controller.devices_in_room(self._selected_room)
        if not devs:
            hint = QLabel("No devices in this room.")
            hint.setObjectName("emptyHint")
            self._content_lay.addWidget(hint)
            return

        self._content_lay.addWidget(self._device_list(devs))

    def _toggle_cards(self):
        self._cards_collapsed = not self._cards_collapsed
        self._rebuild_content()

    def _toggle_scenes(self):
        self._scenes_collapsed = not self._scenes_collapsed
        self._rebuild_content()

    def _build_home_view(self):
        if not self.controller.devices:
            hint = QLabel(
                "No devices yet.\n\n"
                "Check that zigduck-cli is working:\n"
                "    zigduck-cli --list devices --json-output\n\n"
                "And check the devices file:\n"
                "    cat /etc/zigduck/devices.json\n"
                "    cat /etc/devices.json"
            )
            hint.setObjectName("emptyHint")
            hint.setWordWrap(True)
            hint.setStyleSheet(
                "padding: 20px; font-size: 13px; line-height: 1.6;")
            self._content_lay.addWidget(hint)
            return

        self._content_lay.addWidget(self._section_header(
            "CARDS", self._cards_collapsed, self._toggle_cards))
        if not self._cards_collapsed:
            self._content_lay.addWidget(self._cards_panel)

        self._content_lay.addWidget(self._section_header(
            "SCENES", self._scenes_collapsed, self._toggle_scenes))
        if not self._scenes_collapsed:
            self._content_lay.addWidget(self._scene_grid)

    def _show_settings_menu(self):
        menu = QMenu(self)

        act = QAction("⏰ Alarms / Timers", menu)
        act.triggered.connect(self._open_alarms)
        menu.addAction(act)

        act = QAction("📺 TV Guide", menu)
        act.triggered.connect(self._open_tv_guide)
        menu.addAction(act)

        act = QAction("🎬 Media", menu)
        act.triggered.connect(lambda: self._open_placeholder_page("Media"))
        menu.addAction(act)

        act = QAction("🎙 Microphones", menu)
        act.triggered.connect(lambda: self._open_placeholder_page("Microphones"))
        menu.addAction(act)

        menu.addSeparator()

        act = QAction("➕ New device", menu)
        act.triggered.connect(lambda: self._open_placeholder_page("New device"))
        menu.addAction(act)

        act = QAction("➕ New scene", menu)
        act.triggered.connect(self._open_scene_draft)
        menu.addAction(act)

        menu.addSeparator()

        act = QAction("📖 Changelog", menu)
        act.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(
            "https://github.com/QuackHack-McBlindy/zigduck/blob/main/CHANGELOG.md")))
        menu.addAction(act)

        act = QAction("📚 Documentation", menu)
        act.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(
            "https://quackhack-mcblindy.github.io/zigduck/")))
        menu.addAction(act)

        act = QAction("🌐 QuackHack-McBlindy.com", menu)
        act.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(
            "https://quackhack-mcblindy.com")))
        menu.addAction(act)

        menu.exec(self._gear_btn.mapToGlobal(self._gear_btn.rect().bottomLeft()))

    def _open_alarms(self):
        self._selected_room = None
        self._chat_active = False
        self._tv_view = False
        self._placeholder_page = None
        self._alarms_view = True
        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        asyncio.create_task(self.controller.load_alarms_and_timers())
        self._rebuild_content()

    def _open_tv_guide(self):
        self._selected_room = None
        self._chat_active = False
        self._alarms_view = False
        self._placeholder_page = None
        self._tv_view = True
        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        self._rebuild_content()

    def _open_scene_draft(self):
        draft = self.controller.generate_scene_draft()
        count = draft.count('state = "ON"')
        dlg = SceneDraftDialog(draft, count, self)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.open()

    def _show_notifications(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Notifications")
        dlg.resize(420, 500)

        lay = QVBoxLayout(dlg)
        lst = QListWidget()
        for n in reversed(self.controller.notifications):
            ts = (n.get("timestamp", "") or "")[:19].replace("T", " ")
            msg = n.get("message", "")
            lst.addItem(f"{ts}   {msg}")
        lay.addWidget(lst)

        clear = QPushButton("Clear all")
        clear.clicked.connect(lambda: self._clear_notifications(dlg))
        lay.addWidget(clear)

        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.open()

    def _clear_notifications(self, dlg):
        asyncio.create_task(self.controller.clear_notifications())
        dlg.accept()
