from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QCheckBox,
    QPushButton,
    QFormLayout,
    QSlider,
    QTabWidget,
    QWidget,
    QColorDialog,
)
from sa7bi.core.voice import VOICE_PERSONAS


class SettingsDialog(QDialog):
    def __init__(self, config_manager, parent=None):
        super().__init__(parent)
        self.cfg = config_manager
        # Always appear cleanly ON TOP of the floating chat dock and orb!
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setWindowTitle("إعدادات sa7bi")
        self.setMinimumWidth(470)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(
            """
            QDialog { background-color: #0E0E12; color: #F8FAFC; font-family: 'Segoe UI'; }
            QTabWidget::pane { border: 1px solid #262630; border-radius: 10px; background: #121218; padding: 10px; }
            QTabBar::tab {
                background: #1A1A22; color: #94A3B8; padding: 8px 16px;
                border-top-left-radius: 8px; border-top-right-radius: 8px; margin-left: 4px;
            }
            QTabBar::tab:selected { background: #2563EB; color: #FFFFFF; font-weight: bold; }
            QLineEdit, QComboBox {
                background-color: #18181F; border: 1px solid #2E2E3A;
                border-radius: 6px; padding: 6px 10px; color: #FFFFFF;
            }
            QPushButton {
                background-color: #2563EB; color: white; border: none;
                border-radius: 8px; padding: 8px 16px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1D4ED8; }
            QPushButton#cancelBtn { background-color: #272730; }
            QPushButton#cancelBtn:hover { background-color: #363642; }
            """
        )

        self._body_color = self.cfg.get("appearance", "body_color", default="#F0F2F5")
        self._hat_color = self.cfg.get("appearance", "hat_color", default="#C8202A")

        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # --- Tab 1: AI & Voice ---
        tab_ai = QWidget()
        ai_form = QFormLayout(tab_ai)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["gemini", "claude", "openai", "ollama"])
        self.provider_combo.setCurrentText(self.cfg.get("provider", default="gemini"))
        ai_form.addRow("المحرك النشط:", self.provider_combo)

        self.gemini_key = QLineEdit(self.cfg.get("api_keys", "gemini", default=""))
        self.gemini_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key.setPlaceholderText("AIza...")
        ai_form.addRow("مفتاح Gemini API:", self.gemini_key)

        self.claude_key = QLineEdit(self.cfg.get("api_keys", "claude", default=""))
        self.claude_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.claude_key.setPlaceholderText("sk-ant-...")
        ai_form.addRow("مفتاح Claude API:", self.claude_key)

        self.openai_key = QLineEdit(self.cfg.get("api_keys", "openai", default=""))
        self.openai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_key.setPlaceholderText("sk-...")
        ai_form.addRow("مفتاح ChatGPT API:", self.openai_key)

        self.ollama_model = QLineEdit(self.cfg.get("models", "ollama", default="qwen2.5:7b"))
        ai_form.addRow("نموذج Ollama المحلي:", self.ollama_model)

        self.voice_enabled = QCheckBox("تفعيل التحدث الصوتي")
        self.voice_enabled.setChecked(self.cfg.get("voice", "enabled", default=True))
        ai_form.addRow(self.voice_enabled)

        self.persona_combo = QComboBox()
        self._persona_keys = list(VOICE_PERSONAS.keys())
        for k in self._persona_keys:
            self.persona_combo.addItem(VOICE_PERSONAS[k]["label"], k)
        cur_persona = self.cfg.get("voice", "persona", default="moroccan_friend")
        if cur_persona in self._persona_keys:
            self.persona_combo.setCurrentIndex(self._persona_keys.index(cur_persona))
        ai_form.addRow("نبرة وشخصية الصوت (10 أصوات):", self.persona_combo)

        self.stt_lang = QComboBox()
        self.stt_lang.addItems(["ar-MA", "ar-SA", "ar-EG", "en-US", "fr-FR"])
        self.stt_lang.setCurrentText(self.cfg.get("voice", "stt_language", default="ar-MA"))
        ai_form.addRow("لغة الاستماع:", self.stt_lang)

        tabs.addTab(tab_ai, "الذكاء والصوت")

        # --- Tab 2: Appearance (Size, Color, Hat, Glasses) ---
        tab_look = QWidget()
        look_form = QFormLayout(tab_look)

        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(60, 145)
        self.scale_slider.setValue(int(float(self.cfg.get("appearance", "scale", default=1.0)) * 100))
        self.scale_lbl = QLabel(f"{self.scale_slider.value()}%")
        self.scale_slider.valueChanged.connect(lambda v: self.scale_lbl.setText(f"{v}%"))
        scale_row = QHBoxLayout()
        scale_row.addWidget(self.scale_slider)
        scale_row.addWidget(self.scale_lbl)
        look_form.addRow("حجم الوكيل:", scale_row)

        self.body_color_btn = QPushButton("اختر لون الجسم")
        self._style_color_btn(self.body_color_btn, self._body_color)
        self.body_color_btn.clicked.connect(self._pick_body_color)
        look_form.addRow("لون الوكيل:", self.body_color_btn)

        self.hat_combo = QComboBox()
        self._hats = [
            ("طربوش مغربي", "fez"),
            ("كاسكيت رياضية", "cap"),
            ("قبعة كلاسيكية (بيريه)", "flatcap"),
            ("قبعة شتوية / سانتا", "santa"),
            ("بدون قبعة", "none"),
        ]
        for lbl, code in self._hats:
            self.hat_combo.addItem(lbl, code)
        cur_hat = self.cfg.get("appearance", "hat_style", default="fez")
        for i, (_, code) in enumerate(self._hats):
            if code == cur_hat:
                self.hat_combo.setCurrentIndex(i)
                break
        look_form.addRow("شكل القبعة / الطربوش:", self.hat_combo)

        self.hat_color_btn = QPushButton("اختر لون القبعة")
        self._style_color_btn(self.hat_color_btn, self._hat_color)
        self.hat_color_btn.clicked.connect(self._pick_hat_color)
        look_form.addRow("لون القبعة:", self.hat_color_btn)

        self.glasses_combo = QComboBox()
        self._glasses = [
            ("بدون نظارات", "none"),
            ("نظارات دائرية ذكية", "round"),
            ("نظارات شمسية سوداء", "sunglasses"),
            ("نظارات مستقبلية (Cyber)", "cyber"),
        ]
        for lbl, code in self._glasses:
            self.glasses_combo.addItem(lbl, code)
        cur_g = self.cfg.get("appearance", "glasses", default="none")
        for i, (_, code) in enumerate(self._glasses):
            if code == cur_g:
                self.glasses_combo.setCurrentIndex(i)
                break
        look_form.addRow("النظارات:", self.glasses_combo)

        tabs.addTab(tab_look, "مظهر sa7bi")

        # --- Tab 3: Smart Skills & Movement ---
        tab_skills = QWidget()
        sk_form = QFormLayout(tab_skills)

        self.profile_combo = QComboBox()
        self._profiles = [
            ("عام / رفيق يومي", "general"),
            ("طالب (دروس وشرح وملخصات)", "student"),
            ("عمل وموظف (بريد ومهام)", "work"),
            ("مبرمج وتقني (أكواد وأخطاء)", "developer"),
        ]
        for lbl, code in self._profiles:
            self.profile_combo.addItem(lbl, code)
        cur_prof = self.cfg.get("profile", default="general")
        for i, (_, code) in enumerate(self._profiles):
            if code == cur_prof:
                self.profile_combo.setCurrentIndex(i)
                break
        sk_form.addRow("الملف الشخصي:", self.profile_combo)

        self.perm_combo = QComboBox()
        self._perms = [
            ("موافقة قبل كل إجراء (الأكثر أماناً)", "ask_before_action"),
            ("تلقائي للمهام المحلية + موافقة للحساسة", "auto_low_risk"),
            ("قراءة واقتراح فقط (بدون تنفيذ)", "read_only"),
        ]
        for lbl, code in self._perms:
            self.perm_combo.addItem(lbl, code)
        cur_perm = self.cfg.get("permissions", "level", default="ask_before_action")
        for i, (_, code) in enumerate(self._perms):
            if code == cur_perm:
                self.perm_combo.setCurrentIndex(i)
                break
        sk_form.addRow("مستوى الصلاحيات:", self.perm_combo)

        self.clip_chk = QCheckBox("حفظ ما أنسخه تلقائياً في الذاكرة المحلية (Clipboard)")
        self.clip_chk.setChecked(self.cfg.get("skills", "clipboard_memory", default=True))
        sk_form.addRow(self.clip_chk)

        self.learn_chk = QCheckBox("تفعيل خوارزمية التعلم من نشاطي وأهدافي اليومية")
        self.learn_chk.setChecked(self.cfg.get("skills", "companion_learning", default=True))
        sk_form.addRow(self.learn_chk)

        self.wander_chk = QCheckBox("السماح لـ sa7bi بالتجول الحر في الشاشة")
        self.wander_chk.setChecked(self.cfg.get("behavior", "autonomous_wander", default=True))
        sk_form.addRow(self.wander_chk)

        self.dodge_chk = QCheckBox("الابتعاد التلقائي عن مؤشر الماوس حتى لا يعيق الضغط")
        self.dodge_chk.setChecked(self.cfg.get("behavior", "dodge_mouse", default=True))
        sk_form.addRow(self.dodge_chk)

        tabs.addTab(tab_skills, "المهارات والحركة")

        layout.addWidget(tabs)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("حفظ التغييرات")
        cancel_btn = QPushButton("إلغاء")
        cancel_btn.setObjectName("cancelBtn")
        save_btn.clicked.connect(self._save)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _style_color_btn(self, btn: QPushButton, hex_col: str) -> None:
        c = QColor(hex_col)
        fg = "#0B0B0E" if c.lightness() > 140 else "#FFFFFF"
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {hex_col}; color: {fg}; border: 1px solid #475569; border-radius: 6px; padding: 6px 12px; }}"
        )

    def _pick_body_color(self) -> None:
        col = QColorDialog.getColor(QColor(self._body_color), self, "اختر لون جسم sa7bi")
        if col.isValid():
            self._body_color = col.name()
            self._style_color_btn(self.body_color_btn, self._body_color)

    def _pick_hat_color(self) -> None:
        col = QColorDialog.getColor(QColor(self._hat_color), self, "اختر لون القبعة أو الطربوش")
        if col.isValid():
            self._hat_color = col.name()
            self._style_color_btn(self.hat_color_btn, self._hat_color)

    def _save(self) -> None:
        self.cfg.set(self.provider_combo.currentText(), "provider")
        self.cfg.set(self.gemini_key.text().strip(), "api_keys", "gemini")
        self.cfg.set(self.claude_key.text().strip(), "api_keys", "claude")
        self.cfg.set(self.openai_key.text().strip(), "api_keys", "openai")
        self.cfg.set(self.ollama_model.text().strip(), "models", "ollama")

        self.cfg.set(self.voice_enabled.isChecked(), "voice", "enabled")
        self.cfg.set(self.persona_combo.currentData(), "voice", "persona")
        self.cfg.set(self.stt_lang.currentText(), "voice", "stt_language")

        self.cfg.set(self.scale_slider.value() / 100.0, "appearance", "scale")
        self.cfg.set(self._body_color, "appearance", "body_color")
        self.cfg.set(self.hat_combo.currentData(), "appearance", "hat_style")
        self.cfg.set(self._hat_color, "appearance", "hat_color")
        self.cfg.set(self.glasses_combo.currentData(), "appearance", "glasses")

        self.cfg.set(self.profile_combo.currentData(), "profile")
        self.cfg.set(self.perm_combo.currentData(), "permissions", "level")
        self.cfg.set(self.clip_chk.isChecked(), "skills", "clipboard_memory")
        self.cfg.set(self.learn_chk.isChecked(), "skills", "companion_learning")
        self.cfg.set(self.wander_chk.isChecked(), "behavior", "autonomous_wander")
        self.cfg.set(self.dodge_chk.isChecked(), "behavior", "dodge_mouse")
        self.accept()
