from sa7bi.core.i18n import tr
import sys
import threading
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QColor, QIcon
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QFileDialog

from sa7bi.core.config import ConfigManager
from sa7bi.core.memory import LocalMemoryEngine
from sa7bi.core.hotkey import GlobalHotkeyFilter, grab_selected_text_windows
from sa7bi.core.llm_providers import LLMRouter, parse_ai_response, sanitize_error
from sa7bi.core.voice import VoiceManager
from sa7bi.tools.gmail_tool import GmailTool
from sa7bi.tools.web_tool import open_website, fetch_webpage_text, search_web
from sa7bi.tools.system_tool import open_app_or_path
from sa7bi.tools.skills_engine import read_pdf_text, encode_image_to_base64, capture_screen_base64
from sa7bi.ui.orb_widget import Sa7biOrbWidget
from sa7bi.ui.dock_widget import Sa7biDockWidget
from sa7bi.ui.settings_dialog import SettingsDialog
from sa7bi.ui.approval_dialog import ActionApprovalDialog
from sa7bi.ui.quick_launcher import QuickLauncherWidget
from sa7bi.ui.privacy_center import PrivacyMemoryDialog

PROFILE_HINTS = {
    "general": "ملف المستخدم: رفيق يومي عام (تنظيم، شرح، تشجيع، ومهام سريعة).",
    "student": "ملف المستخدم: طالب (ركّز على التبسيط، شرح الدروس وملفات PDF، والتلخيص والاختبارات السريعة).",
    "work": "ملف المستخدم: عمل وإنتاجية (صياغة بريد احترافي، تلخيص سريع، قوائم مهام ومتابعة).",
    "developer": "ملف المستخدم: مبرمج وتقني (إجابات دقيقة، شرح الأخطاء البرمجية، أوامر مختصرة وموثوقة).",
}


def _make_tray_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor(245, 245, 248))
    p.setPen(QColor(30, 30, 35))
    p.drawEllipse(8, 16, 48, 44)
    p.setBrush(QColor(200, 32, 42))
    p.drawRoundedRect(18, 4, 28, 18, 5, 5)
    p.setBrush(QColor(20, 20, 24))
    p.drawRoundedRect(22, 30, 6, 12, 3, 3)
    p.drawRoundedRect(36, 30, 6, 12, 3, 3)
    p.end()
    return QIcon(pix)


class Sa7biController(QObject):
    ai_reply_ready = pyqtSignal(int, str, str, list)
    ai_error = pyqtSignal(int, str)

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.cfg = ConfigManager()
        self.memory = LocalMemoryEngine()
        self.router = LLMRouter(self.cfg)
        self.voice = VoiceManager(self.cfg)
        self.gmail = GmailTool()
        self.history = []
        self._req_seq = 0

        self.orb = Sa7biOrbWidget(self.cfg)
        self.dock = Sa7biDockWidget(self.cfg)
        self.launcher = QuickLauncherWidget()

        # Global Windows Hotkeys: Alt+Space (Quick Ask), Ctrl+Alt+S (Selected Text)
        self.hotkey_filter = GlobalHotkeyFilter()
        self.hotkey_filter.launcher_triggered.connect(lambda: self.launcher.open_centered(""))
        self.hotkey_filter.selection_triggered.connect(self._open_launcher_with_selection)
        if self.hotkey_filter.register():
            self.app.installNativeEventFilter(self.hotkey_filter)

        self.launcher.quick_prompt_submitted.connect(self._handle_launcher_prompt)

        # Clipboard Watcher
        self.clipboard = QApplication.clipboard()
        self.clipboard.dataChanged.connect(self._on_clipboard_changed)

        # System Tray
        self.tray = QSystemTrayIcon(_make_tray_icon(), self)
        self.tray.setToolTip("sa7bi — Alt+Space للوصول السريع")
        self._build_tray_menu()
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

        # Wire UI events
        self.orb.clicked.connect(self.toggle_dock)
        self.orb.double_clicked.connect(self.start_voice_input)
        self.orb.open_settings_requested.connect(self.open_settings)
        self.orb.quit_requested.connect(self._quit_cleanly)

        self.dock.send_message_requested.connect(self.handle_user_message)
        self.dock.voice_listen_requested.connect(self.start_voice_input)
        self.dock.provider_changed.connect(self.on_provider_changed)
        self.dock.settings_requested.connect(self.open_settings)
        self.dock.quick_gmail_requested.connect(lambda: self.handle_user_message("اعرض لي آخر 5 رسائل في Gmail"))
        self.dock.quick_pdf_requested.connect(self.pick_and_explain_pdf)
        self.dock.quick_image_requested.connect(self.pick_and_analyze_image)
        self.dock.quick_screen_requested.connect(self.analyze_current_screen)
        self.dock.quick_clipboard_requested.connect(self.show_recent_clipboard)
        self.dock.quick_privacy_requested.connect(self.open_privacy_center)
        self.dock.stop_requested.connect(self.stop_current_action)
        self.dock.clear_chat_requested.connect(self.clear_chat_history)

        # Voice signals
        self.voice.listening_started.connect(self._on_listen_start)
        self.voice.listening_finished.connect(self._on_listen_done)
        self.voice.listening_error.connect(self._on_listen_err)
        self.voice.speaking_started.connect(lambda: self.orb.set_speaking(True))
        self.voice.speaking_finished.connect(lambda: self.orb.set_speaking(False))

        self.ai_reply_ready.connect(self._on_ai_reply)
        self.ai_error.connect(self._on_ai_error)

        if self.cfg.get("appearance", "show_character", default=True):
            self.orb.show()

        self.dock.append_message(
            "sa7bi",
            tr(self.cfg.get("language", default="en"), "welcome"),
            is_user=False,
        )

    def _quit_cleanly(self) -> None:
        self.hotkey_filter.unregister()
        self.app.quit()

    def _open_launcher_with_selection(self) -> None:
        selected = grab_selected_text_windows(self.clipboard)
        self.launcher.open_centered(selected)

    def _handle_launcher_prompt(self, prompt: str) -> None:
        if not self.dock.isVisible():
            self.dock.show()
            self.dock.raise_()
            self.dock.activateWindow()
        self.handle_user_message(prompt)

    def _on_clipboard_changed(self) -> None:
        if self.cfg.get("skills", "clipboard_memory", default=True):
            txt = self.clipboard.text()
            if txt:
                self.memory.save_clipboard(txt)

    def _build_tray_menu(self) -> None:
        menu = QMenu()
        menu.addAction(tr(self.cfg.get("language", default="en"), "tray_quick")).triggered.connect(lambda: self.launcher.open_centered(""))
        menu.addAction(tr(self.cfg.get("language", default="en"), "menu_chat")).triggered.connect(self.toggle_dock)
        menu.addAction(tr(self.cfg.get("language", default="en"), "menu_voice")).triggered.connect(self.start_voice_input)
        menu.addAction(tr(self.cfg.get("language", default="en"), "tray_tasks")).triggered.connect(self.open_privacy_center)
        menu.addSeparator()
        menu.addAction(tr(self.cfg.get("language", default="en"), "tray_char")).triggered.connect(self._toggle_character)
        menu.addAction(tr(self.cfg.get("language", default="en"), "tray_dnd")).triggered.connect(self._toggle_dnd)
        menu.addAction(tr(self.cfg.get("language", default="en"), "tray_dodge")).triggered.connect(self._toggle_dodge)
        menu.addAction(tr(self.cfg.get("language", default="en"), "tray_click")).triggered.connect(self._toggle_click_through)
        menu.addAction(tr(self.cfg.get("language", default="en"), "menu_settings")).triggered.connect(self.open_settings)
        menu.addSeparator()
        menu.addAction(tr(self.cfg.get("language", default="en"), "menu_quit")).triggered.connect(self._quit_cleanly)
        self.tray.setContextMenu(menu)

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_dock()

    def _toggle_character(self) -> None:
        vis = not self.orb.isVisible()
        self.cfg.set(vis, "appearance", "show_character")
        self.orb.setVisible(vis)

    def _toggle_dnd(self) -> None:
        dnd = not self.cfg.get("behavior", "do_not_disturb", default=False)
        self.cfg.set(dnd, "behavior", "do_not_disturb")
        self.cfg.set(not dnd, "behavior", "autonomous_wander")
        self.cfg.set(not dnd, "voice", "enabled")
        if dnd:
            self.voice.stop_speaking()

    def _toggle_dodge(self) -> None:
        cur = self.cfg.get("behavior", "dodge_mouse", default=True)
        self.cfg.set(not cur, "behavior", "dodge_mouse")

    def _toggle_click_through(self) -> None:
        cur = self.cfg.get("behavior", "click_through", default=False)
        self.orb.set_click_through(not cur)

    def clear_chat_history(self) -> None:
        self.history.clear()
        self.dock.append_message("sa7bi", tr(self.cfg.get("language", default="en"), "chat_cleared"), is_user=False)

    def stop_current_action(self) -> None:
        self._req_seq += 1
        self.voice.stop_speaking()
        self.orb.set_emotion("neutral")
        self.dock.refresh_provider_rings(self.router.usage_counts)
        self.dock.append_message("sa7bi", tr(self.cfg.get("language", default="en"), "stopped"), is_user=False)
        self.memory.log_action("stop", "user_cancel", "محلي", "تم الإيقاف", "أوقف المستخدم الإجراء الحالي")

    def toggle_dock(self) -> None:
        if self.dock.isVisible():
            self.dock.hide()
        else:
            self.dock.show()
            self.dock.raise_()
            self.dock.activateWindow()

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.cfg, None)
        dlg.appearance_preview_changed.connect(self.orb.refresh_appearance)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        if dlg.exec():
            self.orb.refresh_appearance()
            self.dock.apply_language()
            self._build_tray_menu()
            self.dock.refresh_provider_rings(self.router.usage_counts)
            self.orb.set_emotion("happy")

    def open_privacy_center(self) -> None:
        dlg = PrivacyMemoryDialog(self.memory, None)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        dlg.exec()

    def on_provider_changed(self, provider_id: str) -> None:
        self.dock.refresh_provider_rings(self.router.usage_counts)
        mode = "محلي 100%" if provider_id == "ollama" else "سحابي"
        self.dock.append_message("النظام", f"تم التبديل إلى المحرك: {provider_id} ({mode})", is_user=False)

    def start_voice_input(self) -> None:
        self.voice.listen_once_async()

    def _on_listen_start(self) -> None:
        self.orb.set_emotion("listening")
        self.dock.set_status("🎤 أستمع إليك الآن...")

    def _on_listen_done(self, text: str) -> None:
        self.orb.set_emotion("neutral")
        self.dock.refresh_provider_rings(self.router.usage_counts)
        if not self.dock.isVisible():
            self.dock.show()
        self.handle_user_message(text)

    def _on_listen_err(self, err: str) -> None:
        self.orb.set_emotion("sad")
        self.dock.set_status("تعذر الاستماع")
        self.dock.append_message("الصوت", err, is_user=False)

    def _privacy_mode_label(self) -> str:
        p = self.cfg.get("provider", default="gemini")
        return "محلي (Ollama)" if p == "ollama" else f"سحابي ({p})"

    # --- Quick Skill Handlers ---
    def show_recent_clipboard(self) -> None:
        items = self.memory.get_recent_clipboard(limit=8)
        if not items:
            self.dock.append_message("الحافظة", "ذاكرة الحافظة فارغة حالياً.", is_user=False)
            return
        lines = [f"{i+1}. [{ts}] {txt[:140]}" for i, (_, ts, txt) in enumerate(items)]
        self.dock.append_message("ذاكرة الحافظة", "\n".join(lines), is_user=False)

    def pick_and_explain_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self.dock, "اختر ملف PDF لشرحه", "", "PDF Files (*.pdf)")
        if not path:
            return
        try:
            content, pages = read_pdf_text(path)
            self.dock.append_message("PDF", f"تم فتح الملف ({pages} صفحات)، جاري القراءة والشرح...", is_user=False)
            self.memory.log_action("read_pdf", path, self._privacy_mode_label(), "نجح", f"{pages} صفحات")
            self._send_to_ai(f"قرأت ملف PDF ({pages} صفحات). اشرح أهم أفكاره ودروسه بوضوح:\n\n{content}")
        except Exception as exc:
            self.orb.set_emotion("sad")
            self.dock.append_message("PDF", f"تعذر قراءة الملف: {exc}", is_user=False)

    def pick_and_analyze_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.dock, "اختر صورة لتحليلها", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not path:
            return
        try:
            b64, mime = encode_image_to_base64(path)
            self.dock.append_message("صورة", "جاري فحص الصورة وشرح محتواها...", is_user=False)
            self.memory.log_action("analyze_image", path, self._privacy_mode_label(), "نجح", "تحليل صورة")
            self._send_to_ai(
                "صف هذه الصورة بدقة، اشرح ما فيها، واذكر مصدرها أو سياقها المحتمل إن كان معروفاً.",
                image_b64=b64,
                image_mime=mime,
            )
        except Exception as exc:
            self.orb.set_emotion("sad")
            self.dock.append_message("صورة", f"تعذر قراءة الصورة: {exc}", is_user=False)

    def analyze_current_screen(self) -> None:
        if not self._confirm_action(
            "التقاط الشاشة الحالية وتحليلها",
            "الشاشة الحالية",
            f"سيتم إرسال لقطة الشاشة إلى: {self._privacy_mode_label()}",
            "تحليل وشرح ما يظهر حالياً على شاشتك.",
            sensitive=True,
        ):
            return
        try:
            was_vis = self.dock.isVisible()
            if was_vis:
                self.dock.hide()
                QApplication.processEvents()
            b64, mime = capture_screen_base64()
            if was_vis:
                self.dock.show()
            self.dock.append_message("الشاشة", "التقطت نظرة على شاشتك، جاري التحليل...", is_user=False)
            self.memory.log_action("analyze_screen", "screen", self._privacy_mode_label(), "نجح", "لقطة عند الطلب")
            self._send_to_ai(
                "انظر إلى لقطة شاشتي الحالية واشرح لي باختصار ما يظهر عليها وكيف يمكنك مساعدتي.",
                image_b64=b64,
                image_mime=mime,
            )
        except Exception as exc:
            self.orb.set_emotion("sad")
            self.dock.append_message("الشاشة", f"تعذر التقاط الشاشة: {exc}", is_user=False)

    def _confirm_action(self, title: str, target: str, data_scope: str, expected: str, sensitive: bool = False) -> bool:
        perm = self.cfg.get("permissions", "level", default="ask_before_action")
        if perm == "read_only":
            self.dock.append_message("الصلاحيات", f"تم منع '{title}' لأن مستوى الصلاحيات مضبوط على (قراءة فقط).", is_user=False)
            self.memory.log_action(title, target, "محلي", "ممنوع", "وضع قراءة فقط")
            return False
        if perm == "auto_low_risk" and not sensitive:
            return True
        dlg = ActionApprovalDialog(title, target, data_scope, expected, None)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        approved = bool(dlg.exec())
        if not approved:
            self.dock.append_message("الموافقة", f"تم إلغاء الإجراء: {title}", is_user=False)
            self.memory.log_action(title, target, data_scope, "أُلغي", "رفض المستخدم المعاينة")
        return approved

    def _detect_direct_move_command(self, text: str) -> str | None:
        t = text.strip().lower()
        move_triggers = ("سير", "روح", "اذهب", "انتقل", "اجي", "تعال", "تحرك", "هبط", "طلع", "ابق", "ثبت", "وقف", "go ", "move ", "stay")
        if not any(w in t for w in move_triggers):
            return None
        if any(w in t for w in ("ثبت", "ابق", "وقف", "stay", "بقا هنا")):
            return "stay"
        if any(w in t for w in ("تحرك بحرية", "دور فالشاشة", "تجول", "wander")):
            return "wander"
        has_top = any(w in t for w in ("أعلى", "اعلى", "فوق", "لفوق", "top"))
        has_bottom = any(w in t for w in ("أسفل", "اسفل", "تحت", "لتحت", "bottom"))
        has_left = any(w in t for w in ("يسار", "اليسار", "ليسار", "يسرى", "left"))
        has_right = any(w in t for w in ("يمين", "اليمين", "ليمين", "يمنى", "right"))
        has_center = any(w in t for w in ("وسط", "الوسط", "لوسط", "نص", "center", "middle"))

        if has_top and has_left: return "top_left"
        if has_top and has_right: return "top_right"
        if has_bottom and has_left: return "bottom_left"
        if has_bottom and has_right: return "bottom_right"
        if has_center: return "center"
        if has_left: return "left"
        if has_right: return "right"
        if has_bottom: return "bottom"
        if has_top: return "top"
        return None

    def handle_user_message(self, text: str) -> None:
        self.dock.append_message("أنت", text, is_user=True)
        if self.cfg.get("skills", "companion_learning", default=True):
            self.memory.log_activity_from_message(text)

        direct_zone = self._detect_direct_move_command(text)
        if direct_zone is not None and len(text.split()) <= 7:
            msg = self.orb.move_to_zone(direct_zone)
            self.orb.set_emotion("happy")
            self.dock.append_message("sa7bi", msg, is_user=False)
            self.voice.speak_async(msg)
            return

        self._send_to_ai(text)

    def _send_to_ai(self, text: str, image_b64: str | None = None, image_mime: str = "image/jpeg") -> None:
        self.history.append({"role": "user", "content": text})
        self._req_seq += 1
        req_id = self._req_seq
        self.orb.set_emotion("thinking")
        self.dock.set_status("⏳ يفكر...")

        comp_ctx = (
            self.memory.build_companion_context()
            if self.cfg.get("skills", "companion_learning", default=True)
            else ""
        )
        prof_hint = PROFILE_HINTS.get(self.cfg.get("profile", default="general"), "")
        persona_hint = self.voice.get_active_persona().get("style_hint", "") + " " + prof_hint
        mode_lbl = self._privacy_mode_label()

        def _worker():
            try:
                raw = self.router.chat(
                    self.history,
                    companion_context=comp_ctx,
                    persona_hint=persona_hint.strip(),
                    image_b64=image_b64,
                    image_mime=image_mime,
                )
                mood, clean_text, tools = parse_ai_response(raw)
                self.memory.log_action("chat", text[:60], mode_lbl, "نجح", "")
                self.ai_reply_ready.emit(req_id, mood, clean_text, tools)
            except Exception as exc:
                safe = sanitize_error(exc)
                self.memory.log_action("chat", text[:60], mode_lbl, "خطأ", safe)
                self.ai_error.emit(req_id, safe)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_ai_reply(self, req_id: int, mood: str, text: str, tools: list) -> None:
        if req_id != self._req_seq:
            return
        self.history.append({"role": "assistant", "content": text})
        self.orb.set_emotion(mood)
        self.dock.refresh_provider_rings(self.router.usage_counts)
        if text:
            self.dock.append_message("sa7bi", text, is_user=False)
            self.voice.speak_async(text)

        for tool_name, params in tools:
            self._execute_tool(tool_name, params)

    def _on_ai_error(self, req_id: int, err: str) -> None:
        if req_id != self._req_seq:
            return
        self.orb.set_emotion("sad")
        self.dock.set_status("حدث خطأ")
        self.dock.append_message("خطأ", f"تعذر الاتصال بالمحرك: {err}", is_user=False)

    def _execute_tool(self, tool_name: str, params: dict) -> None:
        try:
            if tool_name == "move_to":
                res = self.orb.move_to_zone(params.get("zone", "center"))
                self.dock.append_message("sa7bi", res, is_user=False)
            elif tool_name == "task_add":
                title = params.get("title", "").strip()
                if title:
                    tid = self.memory.add_task(title)
                    self.dock.append_message("المهام", f"✅ تمت إضافة المهمة #{tid}: {title}", is_user=False)
                    self.memory.log_action("task_add", title, "محلي", "نجح", "")
            elif tool_name == "task_list":
                rows = self.memory.list_tasks(include_done=False)
                if not rows:
                    self.dock.append_message("المهام", "لا توجد مهام مفتوحة حالياً.", is_user=False)
                else:
                    lines = [f"⬜ #{tid} {title}" for tid, title, _, _ in rows]
                    self.dock.append_message("قائمة المهام", "\n".join(lines), is_user=False)
            elif tool_name == "clipboard_recent":
                self.show_recent_clipboard()
            elif tool_name == "clipboard_search":
                rows = self.memory.search_clipboard(params.get("query", ""))
                if not rows:
                    self.dock.append_message("الحافظة", "لم أجد نصاً مطابقاً في ذاكرة الحافظة.", is_user=False)
                else:
                    lines = [f"{i+1}. [{ts}] {txt[:140]}" for i, (_, ts, txt) in enumerate(rows)]
                    self.dock.append_message("الحافظة", "\n".join(lines), is_user=False)
            elif tool_name == "remember":
                self.memory.remember_note(params.get("category", "note"), params.get("content", ""))
                self.memory.log_action("remember", params.get("content", "")[:50], "محلي", "نجح", "")
            elif tool_name == "analyze_screen":
                self.analyze_current_screen()
            elif tool_name == "open_app":
                target = params.get("target", "")
                if self._confirm_action(
                    "فتح تطبيق أو مسار على الويندوز", target, "محلي 100%", f"سيتم فتح: {target}", sensitive=False
                ):
                    res = open_app_or_path(target)
                    self.dock.append_message("الويندوز", res, is_user=False)
                    self.memory.log_action("open_app", target, "محلي", "نجح", res)
            elif tool_name == "gmail_list":
                limit = int(params.get("limit", "5"))
                res = self.gmail.list_messages(limit=limit)
                self.dock.append_message("Gmail", res, is_user=False)
                self.memory.log_action("gmail_list", "Gmail", "سحابي (Gmail)", "نجح", f"قراءة {limit} رسائل")
            elif tool_name == "gmail_search":
                q = params.get("query", "")
                res = self.gmail.list_messages(query=q, limit=5)
                self.dock.append_message("Gmail", res, is_user=False)
                self.memory.log_action("gmail_search", q, "سحابي (Gmail)", "نجح", "")
            elif tool_name == "gmail_send":
                to_email = params.get("to", "")
                subject = params.get("subject", "")
                body = params.get("body", "")
                if self._confirm_action(
                    "إرسال بريد إلكتروني عبر Gmail",
                    f"إلى: {to_email} | الموضوع: {subject}",
                    "سحابي (حساب Gmail الخاص بك)",
                    f"سيتم إرسال الرسالة التالية:\n{body[:240]}",
                    sensitive=True,
                ):
                    res = self.gmail.send_message(to_email, subject, body)
                    self.dock.append_message("Gmail", res, is_user=False)
                    self.memory.log_action("gmail_send", to_email, "سحابي (Gmail)", "نجح", subject)
            elif tool_name == "web_open":
                url = params.get("url", "")
                if self._confirm_action("فتح موقع في المتصفح", url, "المتصفح الافتراضي", f"فتح الرابط: {url}", sensitive=False):
                    res = open_website(url)
                    self.dock.append_message("المتصفح", res, is_user=False)
                    self.memory.log_action("web_open", url, "محلي/متصفح", "نجح", "")
            elif tool_name == "web_fetch":
                url = params.get("url", "")
                res = fetch_webpage_text(url)
                self.dock.append_message("الويب", res, is_user=False)
                self.memory.log_action("web_fetch", url, "الويب", "نجح", "")
            elif tool_name == "web_search":
                q = params.get("query", "")
                res = search_web(q)
                self.dock.append_message("بحث الويب", res, is_user=False)
                self.memory.log_action("web_search", q, "الويب", "نجح", "")
        except Exception as exc:
            self.orb.set_emotion("sad")
            self.dock.append_message("الأداة", f"تنبيه أثناء تنفيذ {tool_name}: {exc}", is_user=False)
            self.memory.log_action(tool_name, str(params)[:80], "محلي/أداة", "خطأ", str(exc))


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    controller = Sa7biController(app)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
