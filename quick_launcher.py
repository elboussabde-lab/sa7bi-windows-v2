from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QLabel,
    QFrame,
    QApplication,
)


class QuickLauncherWidget(QWidget):
    """لوحة الوصول السريع (Alt+Space) — Quick Ask + أوامر فورية على النص المحدد."""

    quick_prompt_submitted = pyqtSignal(str)
    open_full_chat_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(560)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self._selected_context = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: rgba(13, 13, 18, 248); border: 1px solid #334155; border-radius: 18px; }"
        )
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        top = QHBoxLayout()
        self.badge = QLabel("⚡ sa7bi Quick Ask (Alt+Space)")
        self.badge.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold; border: none;")
        close_btn = QPushButton("Esc ✕")
        close_btn.setStyleSheet("QPushButton { background: transparent; color: #94A3B8; border: none; font-size: 11px; }")
        close_btn.clicked.connect(self.hide)
        top.addWidget(self.badge)
        top.addStretch()
        top.addWidget(close_btn)
        cl.addLayout(top)

        self.ctx_preview = QLabel("")
        self.ctx_preview.setWordWrap(True)
        self.ctx_preview.setStyleSheet(
            "background-color: #1B1B24; color: #CBD5E1; border-radius: 8px; padding: 6px 10px; font-size: 11px;"
        )
        self.ctx_preview.hide()
        cl.addWidget(self.ctx_preview)

        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("اسأل سريعاً، أو اطلب تلخيصاً / ترجمة / مهمة / فتح تطبيق...")
        self.input_box.setStyleSheet(
            "QLineEdit { background-color: #181822; color: #FFFFFF; border: 1px solid #3B82F6; "
            "border-radius: 12px; padding: 11px 14px; font-size: 14px; }"
        )
        self.input_box.returnPressed.connect(self._submit)
        cl.addWidget(self.input_box)

        # Quick action chips
        chips = QHBoxLayout()
        for label, prefix in (
            ("📝 تلخيص", "لخّص النص التالي باختصار واضح:\n"),
            ("🌍 ترجمة", "ترجم النص التالي إلى العربية بأسلوب طبيعي:\n"),
            ("✨ إعادة صياغة", "أعد صياغة النص التالي بأسلوب احترافي وواضح:\n"),
            ("💡 شرح", "اشرح لي النص أو الفكرة التالية ببساطة:\n"),
            ("✅ حفظ كمهمة", "أضف هذه المهمة إلى قائمة مهامي: "),
        ):
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background-color: #1E1E28; color: #E2E8F0; border: 1px solid #313142; "
                "border-radius: 9px; padding: 6px 10px; font-size: 11px; }"
                "QPushButton:hover { background-color: #2563EB; color: #FFFFFF; }"
            )
            btn.clicked.connect(lambda _=False, p=prefix: self._run_chip(p))
            chips.addWidget(btn)
        cl.addLayout(chips)

        root.addWidget(card)

    def open_centered(self, selected_text: str = "") -> None:
        self._selected_context = (selected_text or "").strip()
        if self._selected_context:
            preview = self._selected_context[:180] + ("..." if len(self._selected_context) > 180 else "")
            self.ctx_preview.setText(f"النص المحدد: {preview}")
            self.ctx_preview.show()
        else:
            self.ctx_preview.hide()

        self.input_box.clear()
        self.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - self.width() // 2, screen.top() + int(screen.height() * 0.22))
        self.show()
        self.raise_()
        self.activateWindow()
        self.input_box.setFocus()

    def _run_chip(self, prefix: str) -> None:
        base = self._selected_context or self.input_box.text().strip()
        if not base:
            self.input_box.setText(prefix)
            self.input_box.setFocus()
            return
        self.hide()
        self.quick_prompt_submitted.emit(prefix + base)

    def _submit(self) -> None:
        txt = self.input_box.text().strip()
        if not txt:
            return
        full = f"{txt}\n\nالنص المرفق:\n{self._selected_context}" if self._selected_context else txt
        self.hide()
        self.quick_prompt_submitted.emit(full)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)
