from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QFont
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTextEdit,
    QLineEdit,
    QPushButton,
    QFrame,
    QApplication,
)


class ProviderRingWidget(QWidget):
    clicked = pyqtSignal(str)

    def __init__(self, provider_id: str, label: str, accent: str, parent=None):
        super().__init__(parent)
        self.provider_id = provider_id
        self.label = label
        self.accent = QColor(accent)
        self.active = False
        self.usage_pct = 0
        self.setFixedSize(62, 74)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, active: bool, usage_pct: int) -> None:
        self.active = active
        self.usage_pct = min(100, max(0, usage_pct))
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.provider_id)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(11, 6, 40, 40)
        p.setPen(QPen(QColor(45, 45, 54), 4.0))
        p.drawEllipse(rect)

        span = int(-360 * 16 * (max(18, self.usage_pct) / 100.0 if self.active else self.usage_pct / 100.0))
        pen = QPen(self.accent if self.active else QColor(95, 95, 110), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 90 * 16, span)

        p.setPen(QColor(255, 255, 255) if self.active else QColor(156, 163, 175))
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.label[0].upper())

        p.setFont(QFont("Segoe UI", 8))
        p.setPen(QColor(241, 245, 249) if self.active else QColor(148, 163, 184))
        p.drawText(QRectF(0, 50, 62, 20), Qt.AlignmentFlag.AlignCenter, self.label)


class Sa7biDockWidget(QWidget):
    send_message_requested = pyqtSignal(str)
    voice_listen_requested = pyqtSignal()
    provider_changed = pyqtSignal(str)
    settings_requested = pyqtSignal()
    quick_gmail_requested = pyqtSignal()
    quick_pdf_requested = pyqtSignal()
    quick_image_requested = pyqtSignal()
    quick_screen_requested = pyqtSignal()
    quick_clipboard_requested = pyqtSignal()
    quick_privacy_requested = pyqtSignal()
    stop_requested = pyqtSignal()

    def __init__(self, config_manager):
        super().__init__()
        self.cfg = config_manager
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(490, 470)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Vertical AI pill dock
        self.side_pill = QFrame()
        self.side_pill.setFixedWidth(74)
        self.side_pill.setStyleSheet(
            "QFrame { background-color: rgba(11, 11, 14, 242); border: 1px solid #262630; border-radius: 26px; }"
        )
        pill_layout = QVBoxLayout(self.side_pill)
        pill_layout.setContentsMargins(6, 14, 6, 14)
        pill_layout.setSpacing(6)
        pill_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.rings = {
            "gemini": ProviderRingWidget("gemini", "Gemini", "#38BDF8"),
            "claude": ProviderRingWidget("claude", "Claude", "#F97316"),
            "openai": ProviderRingWidget("openai", "GPT", "#22C55E"),
            "ollama": ProviderRingWidget("ollama", "Local", "#EAB308"),
        }
        for pid, ring in self.rings.items():
            ring.clicked.connect(self._on_ring_clicked)
            pill_layout.addWidget(ring)

        pill_layout.addStretch()
        settings_btn = QPushButton("⚙")
        settings_btn.setFixedSize(40, 40)
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setStyleSheet(
            "QPushButton { background-color: #1B1B22; color: #E2E8F0; border-radius: 20px; font-size: 16px; border: 1px solid #2D2D38; }"
            "QPushButton:hover { background-color: #2A2A35; }"
        )
        settings_btn.clicked.connect(self.settings_requested.emit)
        pill_layout.addWidget(settings_btn)

        # Chat card
        self.chat_card = QFrame()
        self.chat_card.setStyleSheet(
            "QFrame { background-color: rgba(13, 13, 17, 244); border: 1px solid #272732; border-radius: 22px; }"
        )
        card_layout = QVBoxLayout(self.chat_card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("sa7bi • رفيقك الذكي")
        title.setStyleSheet("color: #F8FAFC; font-size: 14px; font-weight: bold; border: none;")
        self.status_lbl = QLabel("متصل")
        self.status_lbl.setStyleSheet("color: #38BDF8; font-size: 11px; border: none;")
        self.stop_btn = QPushButton("⏹ إيقاف")
        self.stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_btn.setStyleSheet("QPushButton { background-color: #7F1D1D; color: #FCA5A5; border: none; border-radius: 8px; padding: 3px 9px; font-size: 11px; font-weight: bold; } QPushButton:hover { background-color: #DC2626; color: white; }")
        self.stop_btn.clicked.connect(self.stop_requested.emit)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(26, 26)
        close_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #94A3B8; border: none; font-size: 14px; }"
            "QPushButton:hover { color: #FFFFFF; }"
        )
        close_btn.clicked.connect(self.hide)

        header.addWidget(title)
        header.addWidget(self.status_lbl)
        header.addStretch()
        header.addWidget(self.stop_btn)
        header.addWidget(close_btn)
        card_layout.addLayout(header)

        self.chat_view = QTextEdit()
        self.chat_view.setReadOnly(True)
        self.chat_view.setStyleSheet(
            "QTextEdit { background-color: #09090C; color: #E2E8F0; border: 1px solid #20202A; "
            "border-radius: 14px; padding: 10px; font-size: 13px; }"
        )
        card_layout.addWidget(self.chat_view)

        # Smart Skill Quick Chips
        chips = QHBoxLayout()
        chip_defs = [
            ("🎤 تحدث", self.voice_listen_requested),
            ("👁 الشاشة", self.quick_screen_requested),
            ("🖼 صورة", self.quick_image_requested),
            ("📄 PDF", self.quick_pdf_requested),
            ("📋 الحافظة", self.quick_clipboard_requested),
            ("✅ المهام والسجل", self.quick_privacy_requested),
            ("📧 Gmail", self.quick_gmail_requested),
        ]
        for label, sig in chip_defs:
            b = QPushButton(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton { background-color: #1A1A22; color: #CBD5E1; border: 1px solid #2C2C38; "
                "border-radius: 10px; padding: 5px 8px; font-size: 11px; }"
                "QPushButton:hover { background-color: #272734; color: #FFFFFF; }"
            )
            b.clicked.connect(sig.emit)
            chips.addWidget(b)
        card_layout.addLayout(chips)

        input_row = QHBoxLayout()
        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("اكتب رسالتك أو اسأل sa7bi عن أي شيء...")
        self.input_box.setStyleSheet(
            "QLineEdit { background-color: #16161D; color: #FFFFFF; border: 1px solid #2F2F3D; "
            "border-radius: 12px; padding: 9px 12px; font-size: 13px; }"
        )
        self.input_box.returnPressed.connect(self._emit_message)

        send_btn = QPushButton("إرسال")
        send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        send_btn.setStyleSheet(
            "QPushButton { background-color: #F8FAFC; color: #0B0B0E; border: none; "
            "border-radius: 12px; padding: 9px 16px; font-weight: bold; font-size: 12px; }"
            "QPushButton:hover { background-color: #E2E8F0; }"
        )
        send_btn.clicked.connect(self._emit_message)

        input_row.addWidget(self.input_box)
        input_row.addWidget(send_btn)
        card_layout.addLayout(input_row)

        root.addWidget(self.chat_card)
        root.addWidget(self.side_pill)

        self.refresh_provider_rings({})
        self.position_near_right_edge()

    def position_near_right_edge(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 24, screen.center().y() - self.height() // 2)

    def _on_ring_clicked(self, provider_id: str) -> None:
        self.cfg.set(provider_id, "provider")
        self.provider_changed.emit(provider_id)

    def refresh_provider_rings(self, usage_counts: dict) -> None:
        active = self.cfg.get("provider", default="gemini")
        total = max(1, sum(usage_counts.values()))
        for pid, ring in self.rings.items():
            pct = int((usage_counts.get(pid, 0) / total) * 100) if usage_counts else (35 if pid == active else 0)
            ring.set_state(pid == active, pct)
        model = self.cfg.get("models", active, default="")
        if active == "ollama":
            self.status_lbl.setText(f"🟢 محلي ({model})")
            self.status_lbl.setStyleSheet("color: #4ADE80; font-size: 11px; border: none;")
        else:
            self.status_lbl.setText(f"🔵 سحابي ({active}: {model})")
            self.status_lbl.setStyleSheet("color: #38BDF8; font-size: 11px; border: none;")

    def append_message(self, sender: str, text: str, is_user: bool = False) -> None:
        color = "#38BDF8" if is_user else "#A3E635"
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        html = f'<div style="margin-bottom:10px;"><b style="color:{color};">{sender}:</b><br><span style="color:#F1F5F9;">{safe}</span></div>'
        self.chat_view.append(html)

    def set_status(self, status: str) -> None:
        self.status_lbl.setText(status)

    def _emit_message(self) -> None:
        txt = self.input_box.text().strip()
        if not txt:
            return
        self.input_box.clear()
        self.send_message_requested.emit(txt)
