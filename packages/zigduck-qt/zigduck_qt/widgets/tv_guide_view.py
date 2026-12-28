import asyncio
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..icons import icon_pixmap
from ..utils import fmt_hhmm, parse_epg_time
from .program_detail_dialog import ProgramDetailDialog


class TvGuideView(QWidget):
    program_selected = Signal(dict)

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.program_selected.connect(self._show_program_details)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 0, 0, 0)
        action_row.setSpacing(8)
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Search all EPG programs…")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.setMinimumWidth(160)
        self._search_input.textChanged.connect(self._render)
        action_row.addWidget(self._search_input, 1)

        self._scrape_btn = QPushButton()
        self._scrape_btn.setObjectName("iconBtn")
        self._scrape_btn.setFixedSize(30, 30)
        self._scrape_btn.setCursor(Qt.PointingHandCursor)
        self._scrape_btn.setToolTip("Scrape fresh EPG (tv-scraper)")
        shovel = icon_pixmap("mdi:shovel", 14)
        if shovel is not None:
            from PySide6.QtGui import QIcon
            self._scrape_btn.setIcon(QIcon(shovel))
        else:
            self._scrape_btn.setText("🪏")
        self._scrape_btn.clicked.connect(self._do_scrape)
        action_row.addWidget(self._scrape_btn)

        self._refresh_btn = QPushButton()
        self._refresh_btn.setObjectName("iconBtn")
        self._refresh_btn.setFixedSize(30, 30)
        self._refresh_btn.setCursor(Qt.PointingHandCursor)
        self._refresh_btn.setToolTip("Reload EPG from disk")
        refresh = icon_pixmap("mdi:refresh", 14)
        if refresh is not None:
            from PySide6.QtGui import QIcon
            self._refresh_btn.setIcon(QIcon(refresh))
        else:
            self._refresh_btn.setText("↻")
        self._refresh_btn.clicked.connect(self._do_reload)
        action_row.addWidget(self._refresh_btn)

        lay.addLayout(action_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        self._inner = QWidget()
        self._inner_lay = QVBoxLayout(self._inner)
        self._inner_lay.setContentsMargins(0, 0, 0, 0)
        self._inner_lay.setSpacing(6)
        scroll.setWidget(self._inner)
        lay.addWidget(scroll, 1)

    def refresh_epg(self):
        async def _load():
            await self.controller.load_epg()
            self._render()
        asyncio.create_task(_load())

    def _do_scrape(self):
        async def _run():
            self._scrape_btn.setEnabled(False)
            self._refresh_btn.setEnabled(False)
            try:
                ok = await self.controller.tv_scrape()
                if ok:
                    self._render()
            finally:
                self._scrape_btn.setEnabled(True)
                self._refresh_btn.setEnabled(True)
        asyncio.create_task(_run())

    def _do_reload(self):
        self.refresh_epg()

    def _render(self):
        while self._inner_lay.count():
            item = self._inner_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        data = self.controller.epg
        if (not isinstance(data, dict)
                or not isinstance(data.get("channels"), list)
                or not data["channels"]):
            hint = QLabel("No EPG data. Click 🪏 to scrape.")
            hint.setObjectName("emptyHint")
            self._inner_lay.addWidget(hint)
            return

        now = datetime.now().astimezone()
        icons = self.controller.tv_icons

        def _sort_key(ch):
            try:
                return (0, float(ch.get("id")))
            except (TypeError, ValueError):
                return (1, str(ch.get("id", "")))

        channels = [ch for ch in data["channels"] if isinstance(ch, dict)]
        if not channels:
            hint = QLabel("EPG contains no valid channel entries.")
            hint.setObjectName("emptyHint")
            self._inner_lay.addWidget(hint)
            return

        query = self._search_input.text().strip().casefold()
        if query:
            matches = []
            for ch in channels:
                channel_name = str(ch.get("name") or ch.get("id") or "")
                programs = ch.get("programs")
                if not isinstance(programs, list):
                    continue
                for program in programs:
                    if not isinstance(program, dict):
                        continue
                    searchable = " ".join(
                        str(value) for value in program.values()
                        if isinstance(value, (str, int, float))
                    )
                    if query in searchable.casefold():
                        start = parse_epg_time(program.get("start"))
                        stop = parse_epg_time(program.get("stop"))
                        if start and stop:
                            matches.append((ch, channel_name, {
                                **program, "_start": start, "_stop": stop,
                            }))

            count = len(matches)
            summary = QLabel(
                f"{count} matching program{'s' if count != 1 else ''}"
                if count else "No programs found."
            )
            summary.setObjectName("emptyHint")
            self._inner_lay.addWidget(summary)

            grouped = {}
            for ch, channel_name, program in matches:
                grouped.setdefault((str(ch.get("id")), channel_name), []).append(program)
            for (channel_id, channel_name), programs in sorted(
                grouped.items(), key=lambda item: _sort_key(
                    next(ch for ch in channels if str(ch.get("id")) == item[0][0])
                )
            ):
                self._inner_lay.addWidget(
                    self._program_search_card(channel_name, programs)
                )
        else:
            for ch in sorted(channels, key=_sort_key):
                self._inner_lay.addWidget(self._channel_card(ch, now, icons))
        self._inner_lay.addStretch(1)

    def _program_search_card(self, channel_name, programs):
        card = QFrame()
        card.setObjectName("cardRow")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        heading = QLabel(channel_name)
        heading.setStyleSheet("font-weight: 600;")
        layout.addWidget(heading)

        for program in sorted(programs, key=lambda p: p["_start"]):
            layout.addLayout(self._program_row(program, False, channel_name))
        return card

    def _channel_card(self, ch, now, icons):
        card = QFrame()
        card.setObjectName("cardRow")
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)

        head = QHBoxLayout()
        icon_path = icons.get(str(ch.get("id")))
        if icon_path:
            from PySide6.QtGui import QPixmap
            pix = QPixmap(icon_path)
            if not pix.isNull():
                ico = QLabel()
                ico.setPixmap(pix.scaledToHeight(20, Qt.SmoothTransformation))
                head.addWidget(ico)
        if head.count() == 0:
            head.addWidget(QLabel("📺"))

        name = QLabel(str(ch.get("name") or ch.get("id")))
        name.setStyleSheet("font-weight: 600;")
        head.addWidget(name, 1)
        v.addLayout(head)

        parsed = []
        programs = ch.get("programs")
        if not isinstance(programs, list):
            programs = []
        for p in programs:
            if not isinstance(p, dict):
                continue
            start = parse_epg_time(p.get("start"))
            stop = parse_epg_time(p.get("stop"))
            if start and stop:
                parsed.append({**p, "_start": start, "_stop": stop})

        current = None
        upcoming = []
        for p in parsed:
            if p["_start"] <= now < p["_stop"]:
                current = p
            elif p["_start"] > now and len(upcoming) < 2:
                upcoming.append(p)

        if not current and not upcoming:
            v.addWidget(QLabel("No more programs."))
            return card

        if current:
            channel_name = str(ch.get("name") or ch.get("id") or "Unknown channel")
            v.addLayout(self._program_row(current, True, channel_name))
        for p in upcoming:
            channel_name = str(ch.get("name") or ch.get("id") or "Unknown channel")
            v.addLayout(self._program_row(p, False, channel_name))
        return card

    def _show_program_details(self, program):
        dialog = ProgramDetailDialog(program, self)
        dialog.exec()

    def _program_row(self, prog, current, channel_name="Unknown channel"):
        row = QHBoxLayout()
        row.setSpacing(8)
        time_lbl = QLabel(f"{fmt_hhmm(prog['_start'])}–{fmt_hhmm(prog['_stop'])}")
        time_lbl.setObjectName("chatCommand")
        time_lbl.setFixedWidth(90)
        row.addWidget(time_lbl)

        if current:
            dot = QLabel("●")
            dot.setStyleSheet("color: #2ecc71;")
            row.addWidget(dot)

        title = QPushButton(str(prog.get("title") or "Untitled program"))
        title.setFlat(True)
        title.setCursor(Qt.PointingHandCursor)
        title.setToolTip("Show program details")
        weight = " font-weight: 600;" if current else ""
        title.setStyleSheet(
            "QPushButton { border: none; background: transparent; "
            f"padding: 0; text-align: left;{weight} }}"
            " QPushButton:hover { text-decoration: underline; }"
        )
        details = {
            **prog,
            "channel_name": channel_name,
        }
        title.clicked.connect(
            lambda checked=False, selected=details: self.program_selected.emit(selected)
        )
        row.addWidget(title, 1)
        return row
