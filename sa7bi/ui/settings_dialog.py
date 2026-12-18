from sa7bi.core.i18n import tr
import copy
from PyQt6.QtCore import Qt, pyqtSignal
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
    appearance_preview_changed = pyqtSignal()

    def __init__(self, config_manager, parent=None):
        super().__init__(parent)
        self.cfg = config_manager
        self._initial_appearance = copy.deepcopy(self.cfg.get("appearance", default={}))
        self._initial_mode = self.cfg.get("behavior", "display_mode", default="free")

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self._lang = self.cfg.get("language", default="en")
        self.setWindowTitle(tr(self._lang, "settings_title"))
        self.setMinimumWidth(480)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._lang == "ar" else Qt.LayoutDirection.LeftToRight)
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

        self.lang_combo = QComboBox()
        self._langs = [("English (Default)", "en"), ("العربية (Arabic)", "ar"), ("中文 (Chinese)", "zh")]
        for lbl, code in self._langs:
            self.lang_combo.addItem(lbl, code)
        for i, (_, code) in enumerate(self._langs):
            if code == self._lang:
                self.lang_combo.setCurrentIndex(i)
                break
        ai_form.addRow(tr(self._lang, "lbl_lang"), self.lang_combo)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["gemini", "claude", "openai", "ollama"])
        self.provider_combo.setCurrentText(self.cfg.get("provider", default="gemini"))
        ai_form.addRow(tr(self._lang, "lbl_provider"), self.provider_combo)

        self.gemini_key = QLineEdit(self.cfg.get("api_keys", "gemini", default=""))
        self.gemini_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key.setPlaceholderText("AIza...")
        ai_form.addRow(tr(self._lang, "lbl_gemini"), self.gemini_key)

        self.claude_key = QLineEdit(self.cfg.get("api_keys", "claude", default=""))
        self.claude_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.claude_key.setPlaceholderText("sk-ant-...")
        ai_form.addRow(tr(self._lang, "lbl_claude"), self.claude_key)

        self.openai_key = QLineEdit(self.cfg.get("api_keys", "openai", default=""))
        self.openai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_key.setPlaceholderText("sk-...")
        ai_form.addRow(tr(self._lang, "lbl_openai"), self.openai_key)

        self.ollama_model = QLineEdit(self.cfg.get("models", "ollama", default="qwen2.5:7b"))
        ai_form.addRow(tr(self._lang, "lbl_ollama"), self.ollama_model)

        self.voice_enabled = QCheckBox(tr(self._lang, "chk_voice"))
        self.voice_enabled.setChecked(self.cfg.get("voice", "enabled", default=True))
        ai_form.addRow(self.voice_enabled)

        self.persona_combo = QComboBox()
        self._persona_keys = list(VOICE_PERSONAS.keys())
        for k in self._persona_keys:
            self.persona_combo.addItem(VOICE_PERSONAS[k]["label"], k)
        cur_persona = self.cfg.get("voice", "persona", default="moroccan_friend")
        if cur_persona in self._persona_keys:
            self.persona_combo.setCurrentIndex(self._persona_keys.index(cur_persona))
        ai_form.addRow(tr(self._lang, "lbl_persona"), self.persona_combo)

        self.stt_lang = QComboBox()
        self.stt_lang.addItems(["en-US", "ar-MA", "ar-SA", "zh-CN", "fr-FR"])
        self.stt_lang.setCurrentText(self.cfg.get("voice", "stt_language", default="ar-MA"))
        ai_form.addRow(tr(self._lang, "lbl_stt"), self.stt_lang)

        self.test_api_btn = QPushButton(tr(self._lang, "btn_test_gemini"))
        self.test_api_btn.clicked.connect(self._test_gemini_key)
        self.test_status_lbl = QLabel("")
        self.test_status_lbl.setWordWrap(True)
        self.test_status_lbl.setStyleSheet("color: #38BDF8; font-size: 11px;")
        ai_form.addRow(self.test_api_btn, self.test_status_lbl)

        tabs.addTab(tab_ai, tr(self._lang, "tab_ai"))

        # --- Tab 2: Live Appearance Preview (Size, Color, Hat, Glasses) ---
        tab_look = QWidget()
        look_form = QFormLayout(tab_look)

        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(55, 145)
        self.scale_slider.setValue(int(float(self.cfg.get("appearance", "scale", default=0.8)) * 100))
        self.scale_lbl = QLabel(f"{self.scale_slider.value()}%")
        self.scale_slider.valueChanged.connect(self._on_scale_changed)
        scale_row = QHBoxLayout()
        scale_row.addWidget(self.scale_slider)
        scale_row.addWidget(self.scale_lbl)
        look_form.addRow(tr(self._lang, "lbl_size"), scale_row)

        self.body_color_btn = QPushButton(tr(self._lang, "btn_body_col"))
        self._style_color_btn(self.body_color_btn, self._body_color)
        self.body_color_btn.clicked.connect(self._pick_body_color)
        look_form.addRow(tr(self._lang, "lbl_body_col"), self.body_color_btn)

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
        self.hat_combo.currentIndexChanged.connect(self._apply_live_preview)
        look_form.addRow(tr(self._lang, "lbl_hat"), self.hat_combo)

        self.hat_color_btn = QPushButton(tr(self._lang, "btn_hat_col"))
        self._style_color_btn(self.hat_color_btn, self._hat_color)
        self.hat_color_btn.clicked.connect(self._pick_hat_color)
        look_form.addRow(tr(self._lang, "lbl_hat_col"), self.hat_color_btn)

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
        self.glasses_combo.currentIndexChanged.connect(self._apply_live_preview)
        look_form.addRow(tr(self._lang, "lbl_glasses"), self.glasses_combo)

        tabs.addTab(tab_look, tr(self._lang, "tab_look"))

        # --- Tab 3: Smart Skills & Movement ---
        tab_skills = QWidget()
        sk_form = QFormLayout(tab_skills)

        self.mode_combo = QComboBox()
        self._modes = [
            (tr(self._lang, "mode_free"), "free"),
            (tr(self._lang, "mode_menubar"), "menubar"),
            (tr(self._lang, "mode_pinned"), "pinned"),
        ]
        for lbl, code in self._modes:
            self.mode_combo.addItem(lbl, code)
        cur_mode = self.cfg.get("behavior", "display_mode", default="free")
        for i, (_, code) in enumerate(self._modes):
            if code == cur_mode:
                self.mode_combo.setCurrentIndex(i)
                break
        self.mode_combo.currentIndexChanged.connect(self._apply_live_preview)
        sk_form.addRow(tr(self._lang, "lbl_mode"), self.mode_combo)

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
        sk_form.addRow(tr(self._lang, "lbl_profile"), self.profile_combo)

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
        sk_form.addRow(tr(self._lang, "lbl_perm"), self.perm_combo)

        self.clip_chk = QCheckBox(tr(self._lang, "chk_clip"))
        self.clip_chk.setChecked(self.cfg.get("skills", "clipboard_memory", default=True))
        sk_form.addRow(self.clip_chk)

        self.learn_chk = QCheckBox(tr(self._lang, "chk_learn"))
        self.learn_chk.setChecked(self.cfg.get("skills", "companion_learning", default=True))
        sk_form.addRow(self.learn_chk)

        self.wander_chk = QCheckBox(tr(self._lang, "chk_wander"))
        self.wander_chk.setChecked(self.cfg.get("behavior", "autonomous_wander", default=True))
        sk_form.addRow(self.wander_chk)

        self.dodge_chk = QCheckBox(tr(self._lang, "chk_dodge"))
        self.dodge_chk.setChecked(self.cfg.get("behavior", "dodge_mouse", default=True))
        sk_form.addRow(self.dodge_chk)

        tabs.addTab(tab_skills, tr(self._lang, "tab_skills"))

        layout.addWidget(tabs)

        btn_row = QHBoxLayout()
        save_btn = QPushButton(tr(self._lang, "btn_save"))
        cancel_btn = QPushButton(tr(self._lang, "btn_cancel"))
        cancel_btn.setObjectName("cancelBtn")
        save_btn.clicked.connect(self._save)
        cancel_btn.clicked.connect(self._cancel)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _on_scale_changed(self, value: int) -> None:
        self.scale_lbl.setText(f"{value}%")
        self._apply_live_preview()

    def _apply_live_preview(self) -> None:
        """يطبّق تغييرات الشكل مباشرة على المجسم العائم قبل الضغط على حفظ."""
        app_cfg = self.cfg.data.setdefault("appearance", {})
        app_cfg["scale"] = self.scale_slider.value() / 100.0
        app_cfg["body_color"] = self._body_color
        app_cfg["hat_style"] = self.hat_combo.currentData()
        app_cfg["hat_color"] = self._hat_color
        app_cfg["glasses"] = self.glasses_combo.currentData()
        if hasattr(self, "mode_combo"):
            self.cfg.data.setdefault("behavior", {})["display_mode"] = self.mode_combo.currentData()
        self.appearance_preview_changed.emit()

    def _cancel(self) -> None:
        self.cfg.data["appearance"] = copy.deepcopy(self._initial_appearance)
        self.cfg.data.setdefault("behavior", {})["display_mode"] = self._initial_mode
        self.appearance_preview_changed.emit()
        self.reject()

    def closeEvent(self, event) -> None:
        if self.result() != QDialog.DialogCode.Accepted:
            self.cfg.data["appearance"] = copy.deepcopy(self._initial_appearance)
            self.cfg.data.setdefault("behavior", {})["display_mode"] = self._initial_mode
            self.appearance_preview_changed.emit()
        super().closeEvent(event)

    def _style_color_btn(self, btn: QPushButton, hex_col: str) -> None:
        c = QColor(hex_col)
        fg = "#0B0B0E" if c.lightness() > 140 else "#FFFFFF"
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {hex_col}; color: {fg}; border: 1px solid #475569; border-radius: 6px; padding: 6px 12px; }}"
        )

    def _test_gemini_key(self) -> None:
        key = self.gemini_key.text().strip()
        if not key:
            self.test_status_lbl.setText("⚠ أدخل مفتاح Gemini أولاً.")
            return
        try:
            import requests
            r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={key}", timeout=12)
            if r.status_code == 200:
                models = [
                    m.get("name", "").replace("models/", "")
                    for m in r.json().get("models", [])
                    if "generateContent" in m.get("supportedGenerationMethods", [])
                ]
                best = next(
                    (m for m in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash") if m in models),
                    models[0] if models else "gemini-2.0-flash",
                )
                self.cfg.set(best, "models", "gemini")
                self.test_status_lbl.setText(f"✅ المفتاح يعمل! النموذج: {best}")
            else:
                msg = r.json().get("error", {}).get("message", f"HTTP {r.status_code}")
                self.test_status_lbl.setText(f"❌ خطأ: {msg[:90]}")
        except Exception as e:
            self.test_status_lbl.setText(f"❌ تعذر الاتصال: {str(e)[:80]}")

    def _pick_body_color(self) -> None:
        col = QColorDialog.getColor(QColor(self._body_color), self, "اختر لون جسم sa7bi")
        if col.isValid():
            self._body_color = col.name()
            self._style_color_btn(self.body_color_btn, self._body_color)
            self._apply_live_preview()

    def _pick_hat_color(self) -> None:
        col = QColorDialog.getColor(QColor(self._hat_color), self, "اختر لون القبعة أو الطربوش")
        if col.isValid():
            self._hat_color = col.name()
            self._style_color_btn(self.hat_color_btn, self._hat_color)
            self._apply_live_preview()

    def _save(self) -> None:
        self.cfg.set(self.lang_combo.currentData(), "language")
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
        self.cfg.set(self.mode_combo.currentData(), "behavior", "display_mode")
        self.cfg.set(self.wander_chk.isChecked(), "behavior", "autonomous_wander")
        self.cfg.set(self.dodge_chk.isChecked(), "behavior", "dodge_mouse")
        self.accept()
