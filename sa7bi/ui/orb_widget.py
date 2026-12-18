import math
import random
from PyQt6.QtCore import Qt, QTimer, QPoint, QPointF, QRectF, pyqtSignal
from PyQt6.QtGui import (
    QPainter,
    QColor,
    QRadialGradient,
    QLinearGradient,
    QPen,
    QBrush,
    QPainterPath,
    QFont,
    QCursor,
)
from PyQt6.QtWidgets import QWidget, QMenu, QApplication


class Sa7biOrbWidget(QWidget):
    """الشخصية العائمة المتحركة sa7bi مع تخصيص الحجم، اللون، القبعات (طربوش/كاسكيت/بيريه/سانتا)، والنظارات."""

    clicked = pyqtSignal()
    double_clicked = pyqtSignal()
    open_settings_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    EMOTIONS = ("neutral", "happy", "laughing", "sad", "angry", "surprised", "thinking", "listening")

    def __init__(self, config_manager):
        super().__init__()
        self.cfg = config_manager

        self._apply_window_flags()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.refresh_appearance()

        # Animation state
        self.emotion = "neutral"
        self.is_speaking = False
        self.time_sec = 0.0
        self.blink_progress = 0.0
        self._next_blink_in = random.uniform(2.2, 5.0)
        self._is_blinking = False
        self._blink_dir = 1

        # Gaze tracking
        self.gaze_x = 0.0
        self.gaze_y = 0.0
        self.target_gaze_x = 0.0
        self.target_gaze_y = 0.0
        self.talk_open = 0.0

        # Dragging, wandering, command glide & mouse dodging
        self._drag_pos: QPoint | None = None
        self._moved_during_drag = False
        self._wander_target: QPoint | None = None
        self._command_target: QPoint | None = None
        self._wander_pause = 2.5
        self._dodge_velocity_x = 0.0
        self._dodge_velocity_y = 0.0

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 45, screen.bottom() - self.height() - 50)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def refresh_appearance(self) -> None:
        mode = self.cfg.get("behavior", "display_mode", default="free")
        scale = float(self.cfg.get("appearance", "scale", default=0.8))
        scale = max(0.55, min(1.5, scale))
        if mode == "menubar":
            # Compact Dynamic-Notch pill docked cleanly at the top menu bar
            self.setFixedSize(int(170 * max(0.75, min(1.15, scale))), int(106 * max(0.75, min(1.15, scale))))
            screen = QApplication.primaryScreen().availableGeometry()
            self.move(screen.center().x() - self.width() // 2, screen.top())
        else:
            self.setFixedSize(int(200 * scale), int(265 * scale))
        self.update()

    def _apply_window_flags(self) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        if self.cfg.get("behavior", "click_through", default=False):
            flags |= Qt.WindowType.WindowTransparentForInput
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def set_click_through(self, enabled: bool) -> None:
        self.cfg.set(enabled, "behavior", "click_through")
        self._apply_window_flags()

    def set_emotion(self, emotion: str) -> None:
        if emotion in self.EMOTIONS:
            self.emotion = emotion
            self.update()

    def set_speaking(self, speaking: bool) -> None:
        self.is_speaking = speaking
        if not speaking:
            self.talk_open = 0.0
        self.update()

    def move_to_zone(self, zone: str) -> str:
        z = (zone or "").strip().lower()
        if z == "stay":
            self.cfg.set(False, "behavior", "autonomous_wander")
            self._wander_target = None
            self._command_target = None
            return "حسناً، سأبقى ثابتاً في مكاني هنا."
        if z == "wander":
            self.cfg.set(True, "behavior", "autonomous_wander")
            self._wander_pause = 0.2
            return "حسناً، سأتحرك بحرية في الشاشة!"

        screen = QApplication.primaryScreen().availableGeometry()
        m = 36
        left_x = screen.left() + m
        center_x = screen.center().x() - self.width() // 2
        right_x = screen.right() - self.width() - m
        top_y = screen.top() + m
        mid_y = screen.center().y() - self.height() // 2
        bottom_y = screen.bottom() - self.height() - m

        zones = {
            "center": (center_x, mid_y, "وسط الشاشة"),
            "left": (left_x, mid_y, "الجهة اليسرى"),
            "right": (right_x, mid_y, "الجهة اليمنى"),
            "top": (center_x, top_y, "أعلى الشاشة"),
            "bottom": (center_x, bottom_y, "أسفل الشاشة"),
            "top_left": (left_x, top_y, "أعلى اليسار"),
            "top_right": (right_x, top_y, "أعلى اليمين"),
            "bottom_left": (left_x, bottom_y, "أسفل اليسار"),
            "bottom_right": (right_x, bottom_y, "أسفل اليمين"),
        }
        tx, ty, label = zones.get(z, (center_x, mid_y, "وسط الشاشة"))
        self._command_target = QPoint(int(tx), int(ty))
        self._wander_target = None
        return f"حاضر! أنا في طريقي إلى {label}."

    def _tick(self) -> None:
        dt = 0.016
        self.time_sec += dt

        if not self._is_blinking:
            self._next_blink_in -= dt
            if self._next_blink_in <= 0:
                self._is_blinking = True
                self._blink_dir = 1
        else:
            self.blink_progress += dt * 11.0 * self._blink_dir
            if self.blink_progress >= 1.0:
                self.blink_progress = 1.0
                self._blink_dir = -1
            elif self.blink_progress <= 0.0:
                self.blink_progress = 0.0
                self._is_blinking = False
                self._next_blink_in = random.uniform(2.5, 5.5)

        cursor_pos = QCursor.pos()
        center_global = self.mapToGlobal(QPoint(self.width() // 2, int(self.height() * 0.48)))
        dx = cursor_pos.x() - center_global.x()
        dy = cursor_pos.y() - center_global.y()
        dist = math.hypot(dx, dy) + 1e-5
        scale = min(1.0, dist / 320.0)
        if self.emotion == "thinking":
            self.target_gaze_x = 0.35 * math.sin(self.time_sec * 1.5)
            self.target_gaze_y = -0.55
        else:
            self.target_gaze_x = (dx / dist) * scale
            self.target_gaze_y = (dy / dist) * scale

        self.gaze_x += (self.target_gaze_x - self.gaze_x) * 0.14
        self.gaze_y += (self.target_gaze_y - self.gaze_y) * 0.14

        if self.is_speaking:
            self.talk_open = 0.35 + 0.65 * abs(math.sin(self.time_sec * 13.5)) * (
                0.7 + 0.3 * math.sin(self.time_sec * 5.2)
            )
        else:
            self.talk_open *= 0.8

        mode = self.cfg.get("behavior", "display_mode", default="free")
        dodge_enabled = self.cfg.get("behavior", "dodge_mouse", default=True)
        alt_held = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier)

        if mode == "menubar":
            # Docked at top menu bar: slides smoothly LEFT or RIGHT away from mouse so browser tabs/buttons are never blocked!
            screen = QApplication.primaryScreen().availableGeometry()
            home_x = screen.center().x() - self.width() // 2
            target_x = home_x
            if dodge_enabled and not alt_held and self._drag_pos is None:
                # If cursor is near top bar and close horizontally, slide cleanly out of the way
                if cursor_pos.y() < screen.top() + self.height() + 55:
                    horiz_dist = cursor_pos.x() - (self.x() + self.width() // 2)
                    if abs(horiz_dist) < self.width() * 0.85:
                        shift = self.width() + 70
                        if cursor_pos.x() >= screen.center().x():
                            target_x = max(screen.left() + 20, cursor_pos.x() - shift - self.width() // 2)
                        else:
                            target_x = min(screen.right() - self.width() - 20, cursor_pos.x() + shift - self.width() // 2)
            if self._drag_pos is None:
                nx = int(self.x() + (target_x - self.x()) * 0.22)
                self.move(nx, screen.top())
        else:
            if dodge_enabled and self._drag_pos is None and not alt_held and mode != "pinned":
                self._update_mouse_dodge(dx, dy, dist)

            if self._command_target is not None and self._drag_pos is None:
                cur = self.pos()
                cdx = self._command_target.x() - cur.x()
                cdy = self._command_target.y() - cur.y()
                cdist = math.hypot(cdx, cdy)
                if cdist < 6:
                    self.move(self._command_target)
                    self._command_target = None
                    self._wander_pause = 8.0
                    self.set_emotion("happy")
                else:
                    step = min(cdist, max(5.5, cdist * 0.14))
                    self.move(int(cur.x() + (cdx / cdist) * step), int(cur.y() + (cdy / cdist) * step))
            elif abs(self._dodge_velocity_x) > 0.2 or abs(self._dodge_velocity_y) > 0.2:
                screen = QApplication.primaryScreen().availableGeometry()
                nx = int(self.x() + self._dodge_velocity_x)
                ny = int(self.y() + self._dodge_velocity_y)
                nx = max(screen.left() + 10, min(screen.right() - self.width() - 10, nx))
                ny = max(screen.top() + 10, min(screen.bottom() - self.height() - 10, ny))
                self.move(nx, ny)
                self._dodge_velocity_x *= 0.86
                self._dodge_velocity_y *= 0.86
            elif mode == "free" and self.cfg.get("behavior", "autonomous_wander", default=True) and self._drag_pos is None:
                self._update_wander(dt)

        self.update()

    def _update_mouse_dodge(self, dx: float, dy: float, dist: float) -> None:
        scale = float(self.cfg.get("appearance", "scale", default=0.8))
        dodge_radius = 105.0 * max(0.75, scale)
        if dist < dodge_radius:
            push_strength = ((dodge_radius - dist) / dodge_radius) * 14.0 + 4.5
            ux = -dx / dist
            uy = -dy / dist
            screen = QApplication.primaryScreen().availableGeometry()
            if (self.x() <= screen.left() + 25 and ux < 0) or (
                self.x() >= screen.right() - self.width() - 25 and ux > 0
            ):
                ux = -ux * 1.4
                uy = -0.8 if self.y() > screen.center().y() else 0.8
            self._dodge_velocity_x = ux * push_strength
            self._dodge_velocity_y = uy * push_strength * 0.75
            self._wander_target = None
            self._wander_pause = 3.5

    def _update_wander(self, dt: float) -> None:
        if self.emotion in ("listening", "thinking") or self.is_speaking:
            return
        if self._wander_pause > 0:
            self._wander_pause -= dt
            return

        screen = QApplication.primaryScreen().availableGeometry()
        if self._wander_target is None:
            margin = 35
            tx = random.randint(
                screen.left() + margin,
                max(screen.left() + margin, screen.right() - self.width() - margin),
            )
            ty = random.randint(
                screen.top() + margin,
                max(screen.top() + margin, screen.bottom() - self.height() - margin),
            )
            self._wander_target = QPoint(tx, ty)

        cur = self.pos()
        dx = self._wander_target.x() - cur.x()
        dy = self._wander_target.y() - cur.y()
        dist = math.hypot(dx, dy)
        if dist < 6:
            self._wander_target = None
            self._wander_pause = random.uniform(4.5, 10.0)
        else:
            speed = 2.1
            self.move(int(cur.x() + (dx / dist) * speed), int(cur.y() + (dy / dist) * speed))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        mode = self.cfg.get("behavior", "display_mode", default="free")
        if mode == "menubar":
            self._paint_menubar_notch(p)
            return

        # Scale entire virtual 200x265 canvas cleanly
        sx = self.width() / 200.0
        sy = self.height() / 265.0
        p.scale(sx, sy)

        cx = 100.0
        bob = math.sin(self.time_sec * 2.4) * 5.0
        if self.emotion == "laughing":
            bob += abs(math.sin(self.time_sec * 11.0)) * -6.5
        shake_x = math.sin(self.time_sec * 38.0) * 2.2 if self.emotion == "angry" else 0.0

        cy = 128.0 + bob
        radius = 62.0

        # 1. Soft ground shadow
        shadow_w = 88.0 - bob * 1.4
        shadow_grad = QRadialGradient(cx, 204.0, shadow_w / 2.0)
        shadow_grad.setColorAt(0.0, QColor(0, 0, 0, 95))
        shadow_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(shadow_grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - shadow_w / 2.0, 196.0, shadow_w, 16.0))

        # 2. Outer status glow ring
        if self.emotion == "listening":
            pulse = 6.0 + 5.0 * math.sin(self.time_sec * 7.0)
            p.setPen(QPen(QColor(56, 189, 248, 170), 3.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx + shake_x, cy), radius + pulse, radius + pulse)
        elif self.emotion == "thinking":
            p.setPen(QPen(QColor(168, 85, 247, 150), 2.5, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx + shake_x, cy), radius + 7.0, radius + 7.0)
        elif self.emotion == "angry":
            p.setPen(QPen(QColor(239, 68, 68, 125), 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx + shake_x, cy), radius + 5.0, radius + 5.0)

        # 3. Customizable 3D Sphere
        base_col = QColor(self.cfg.get("appearance", "body_color", default="#F0F2F5"))
        if not base_col.isValid():
            base_col = QColor("#F0F2F5")

        sphere_center = QPointF(cx + shake_x, cy)
        sphere_grad = QRadialGradient(
            QPointF(cx + shake_x - radius * 0.32, cy - radius * 0.35),
            radius * 1.45,
        )
        sphere_grad.setColorAt(0.0, base_col.lighter(112))
        sphere_grad.setColorAt(0.55, base_col)
        sphere_grad.setColorAt(0.85, base_col.darker(118))
        sphere_grad.setColorAt(1.0, base_col.darker(145))

        p.setBrush(QBrush(sphere_grad))
        p.setPen(QPen(QColor(255, 255, 255, 130), 1.2))
        p.drawEllipse(sphere_center, radius, radius)

        # 4. Expressive Eyes, Mouth & Glasses
        face_cx = cx + shake_x + self.gaze_x * 12.5
        face_cy = cy + self.gaze_y * 8.5
        is_dark_body = base_col.lightness() < 110
        feature_color = QColor(245, 247, 250) if is_dark_body else QColor(18, 18, 22)
        self._draw_eyes(p, face_cx, face_cy, feature_color, base_col)
        self._draw_mouth(p, face_cx, face_cy, feature_color)
        self._draw_glasses(p, face_cx, face_cy)

        # 5. Customizable Hat (Fez / Cap / Flatcap / Santa / None)
        self._draw_hat(p, cx + shake_x, cy, radius)

        # 6. Sleek matte-black "sa7bi" pill badge
        self._draw_badge(p, cx, 222.0)

    def _paint_menubar_notch(self, p: QPainter) -> None:
        """يرسم sa7bi مثبتاً بأناقة في الشريط العلوي (Dynamic Notch) مع حركة عيونه وفمه وقبعته."""
        p.scale(self.width() / 170.0, self.height() / 106.0)
        cx = 85.0

        # Sleek dark Dynamic-Island notch backing descending smoothly from top edge
        notch = QPainterPath()
        notch.moveTo(14.0, 0.0)
        notch.lineTo(156.0, 0.0)
        notch.quadTo(152.0, 62.0, 126.0, 62.0)
        notch.lineTo(44.0, 62.0)
        notch.quadTo(18.0, 62.0, 14.0, 0.0)
        notch.closeSubpath()
        p.setBrush(QColor(12, 12, 16, 238))
        p.setPen(QPen(QColor(255, 255, 255, 38), 1.2))
        p.drawPath(notch)

        # Mini animated sa7bi orb peeking down from the notch
        bob = math.sin(self.time_sec * 2.5) * 2.5
        shake_x = math.sin(self.time_sec * 38.0) * 1.6 if self.emotion == "angry" else 0.0
        cy = 56.0 + bob
        radius = 35.0

        base_col = QColor(self.cfg.get("appearance", "body_color", default="#F0F2F5"))
        if not base_col.isValid():
            base_col = QColor("#F0F2F5")

        grad = QRadialGradient(QPointF(cx + shake_x - 11.0, cy - 12.0), radius * 1.45)
        grad.setColorAt(0.0, base_col.lighter(112))
        grad.setColorAt(0.55, base_col)
        grad.setColorAt(1.0, base_col.darker(142))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 130), 1.0))
        p.drawEllipse(QPointF(cx + shake_x, cy), radius, radius)

        # Scale down facial features cleanly to fit the compact notch orb
        p.save()
        p.translate(cx + shake_x, cy)
        p.scale(0.57, 0.57)
        fcx = self.gaze_x * 11.0
        fcy = self.gaze_y * 7.5
        is_dark = base_col.lightness() < 110
        feat_col = QColor(245, 247, 250) if is_dark else QColor(18, 18, 22)
        self._draw_eyes(p, fcx, fcy, feat_col, base_col)
        self._draw_mouth(p, fcx, fcy, feat_col)
        self._draw_glasses(p, fcx, fcy)
        self._draw_hat(p, 0.0, 0.0, 62.0)
        p.restore()

    def _draw_hat(self, p: QPainter, cx: float, cy: float, radius: float) -> None:
        style = self.cfg.get("appearance", "hat_style", default="fez")
        if style == "none":
            return
        hat_col = QColor(self.cfg.get("appearance", "hat_color", default="#C8202A"))
        if not hat_col.isValid():
            hat_col = QColor("#C8202A")

        if style == "fez":
            self._draw_fez(p, cx, cy, radius, hat_col)
        elif style == "cap":
            self._draw_baseball_cap(p, cx, cy, radius, hat_col)
        elif style == "flatcap":
            self._draw_flatcap(p, cx, cy, radius, hat_col)
        elif style == "santa":
            self._draw_santa_hat(p, cx, cy, radius, hat_col)

    def _draw_fez(self, p: QPainter, cx: float, cy: float, radius: float, col: QColor) -> None:
        p.save()
        p.translate(cx - 16.0, cy - radius + 6.0)
        tilt = -16.0 + math.sin(self.time_sec * 2.4) * 1.5
        if self.emotion == "laughing":
            tilt += math.sin(self.time_sec * 11.0) * 3.5
        p.rotate(tilt)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawEllipse(QRectF(-29.0, -4.0, 58.0, 14.0))

        fez_body = QPainterPath()
        fez_body.moveTo(-26.0, 2.0)
        fez_body.lineTo(-22.0, -34.0)
        fez_body.quadTo(0.0, -40.0, 22.0, -34.0)
        fez_body.lineTo(26.0, 2.0)
        fez_body.quadTo(0.0, 10.0, -26.0, 2.0)
        fez_body.closeSubpath()

        body_grad = QLinearGradient(-26.0, -16.0, 26.0, -16.0)
        body_grad.setColorAt(0.0, col.darker(145))
        body_grad.setColorAt(0.35, col.lighter(115))
        body_grad.setColorAt(0.75, col)
        body_grad.setColorAt(1.0, col.darker(160))
        p.setBrush(QBrush(body_grad))
        p.setPen(QPen(col.darker(180), 0.9))
        p.drawPath(fez_body)

        top_grad = QRadialGradient(QPointF(-4.0, -35.0), 24.0)
        top_grad.setColorAt(0.0, col.lighter(125))
        top_grad.setColorAt(1.0, col.darker(120))
        p.setBrush(QBrush(top_grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(-22.0, -40.0, 44.0, 11.0))

        sway = math.sin(self.time_sec * 3.1) * 3.5 - self._dodge_velocity_x * 0.45
        if self.emotion == "laughing":
            sway += math.sin(self.time_sec * 12.0) * 5.0

        cord = QPainterPath()
        cord.moveTo(0.0, -34.5)
        cord.quadTo(-16.0, -34.0, -21.0, -22.0)
        cord.quadTo(-23.0 + sway * 0.4, -8.0, -22.0 + sway, 10.0)
        p.setPen(QPen(QColor(22, 22, 26), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(cord)

        knot_x = -21.5 + sway * 0.45
        knot_y = -11.0
        p.setBrush(QColor(18, 18, 22))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(knot_x, knot_y), 3.6, 3.6)

        fringe_pen = QPen(QColor(16, 16, 20), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(fringe_pen)
        for offset in (-3.2, -1.6, 0.0, 1.6, 3.2):
            p.drawLine(
                QPointF(knot_x + offset * 0.4, knot_y + 2.0),
                QPointF(knot_x + offset + sway * 0.75, knot_y + 24.0),
            )
        p.restore()

    def _draw_baseball_cap(self, p: QPainter, cx: float, cy: float, radius: float, col: QColor) -> None:
        # Sleek black/colored luxury baseball cap (inspired by user's attached cap)
        cap_col = col if col.name().lower() != "#c8202a" else QColor("#18181D")
        p.save()
        p.translate(cx, cy - radius + 16.0)
        p.rotate(-6.0)

        # Dome
        dome = QPainterPath()
        dome.moveTo(-48.0, 4.0)
        dome.cubicTo(-48.0, -40.0, 48.0, -40.0, 48.0, 4.0)
        dome.quadTo(0.0, 12.0, -48.0, 4.0)
        dome.closeSubpath()

        dome_grad = QRadialGradient(QPointF(-10.0, -20.0), 55.0)
        dome_grad.setColorAt(0.0, cap_col.lighter(145))
        dome_grad.setColorAt(0.7, cap_col)
        dome_grad.setColorAt(1.0, cap_col.darker(150))
        p.setBrush(QBrush(dome_grad))
        p.setPen(QPen(cap_col.darker(180), 1.2))
        p.drawPath(dome)

        # Top button
        p.setBrush(cap_col.lighter(130))
        p.drawEllipse(QPointF(0.0, -28.0), 5.0, 3.2)

        # Curved visor brim extending right-forward
        visor = QPainterPath()
        visor.moveTo(-36.0, 5.0)
        visor.quadTo(12.0, 18.0, 62.0, 8.0)
        visor.quadTo(44.0, -4.0, 36.0, -2.0)
        visor.quadTo(0.0, 7.0, -36.0, 5.0)
        visor.closeSubpath()
        p.setBrush(cap_col.darker(125))
        p.setPen(QPen(QColor(255, 255, 255, 35), 1.0))
        p.drawPath(visor)
        p.restore()

    def _draw_flatcap(self, p: QPainter, cx: float, cy: float, radius: float, col: QColor) -> None:
        # Classic beige/textured newsboy flat cap (inspired by user's attached flatcap)
        cap_col = col if col.name().lower() != "#c8202a" else QColor("#BFA892")
        p.save()
        p.translate(cx, cy - radius + 16.0)
        p.rotate(-5.0)

        # Soft rounded flat crown
        crown = QPainterPath()
        crown.moveTo(-52.0, 4.0)
        crown.cubicTo(-54.0, -32.0, 54.0, -32.0, 52.0, 4.0)
        crown.quadTo(0.0, 15.0, -52.0, 4.0)
        crown.closeSubpath()

        grad = QRadialGradient(QPointF(-12.0, -16.0), 60.0)
        grad.setColorAt(0.0, cap_col.lighter(118))
        grad.setColorAt(0.75, cap_col)
        grad.setColorAt(1.0, cap_col.darker(135))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(cap_col.darker(150), 1.1))
        p.drawPath(crown)

        # Subtle stitched panel seams
        p.setPen(QPen(cap_col.darker(130), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(0.0, -22.0), QPointF(0.0, 8.0))
        p.drawLine(QPointF(-24.0, -18.0), QPointF(-30.0, 6.0))
        p.drawLine(QPointF(24.0, -18.0), QPointF(30.0, 6.0))

        # Short classic front lip
        lip = QPainterPath()
        lip.moveTo(-36.0, 7.0)
        lip.quadTo(0.0, 18.0, 38.0, 7.0)
        lip.quadTo(0.0, 12.0, -36.0, 7.0)
        p.setBrush(cap_col.darker(120))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(lip)
        p.restore()

    def _draw_santa_hat(self, p: QPainter, cx: float, cy: float, radius: float, col: QColor) -> None:
        # Plush red & white winter Santa hat (inspired by user's attached hat)
        p.save()
        p.translate(cx, cy - radius + 14.0)
        p.rotate(-8.0)

        # Red drooping cone
        cone = QPainterPath()
        cone.moveTo(-46.0, 4.0)
        cone.cubicTo(-30.0, -52.0, 32.0, -56.0, 56.0, -8.0)
        cone.quadTo(38.0, -24.0, 38.0, 4.0)
        cone.closeSubpath()

        cgrad = QLinearGradient(-40.0, -40.0, 48.0, 0.0)
        cgrad.setColorAt(0.0, col.lighter(115))
        cgrad.setColorAt(0.6, col)
        cgrad.setColorAt(1.0, col.darker(145))
        p.setBrush(QBrush(cgrad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(cone)

        # Fluffy white fur cuff
        p.setBrush(QColor(250, 250, 252))
        p.setPen(QPen(QColor(210, 215, 224), 1.0))
        p.drawRoundedRect(QRectF(-50.0, -3.0, 96.0, 18.0), 9.0, 9.0)

        # Fluffy white pom-pom swaying
        sway = math.sin(self.time_sec * 3.0) * 3.0
        p.drawEllipse(QPointF(56.0 + sway, -4.0), 11.0, 11.0)
        p.restore()

    def _draw_glasses(self, p: QPainter, fcx: float, fcy: float) -> None:
        style = self.cfg.get("appearance", "glasses", default="none")
        if style == "none":
            return
        gy = fcy - 7.0
        left_x = fcx - 20.0
        right_x = fcx + 20.0

        p.save()
        if style == "round":
            p.setPen(QPen(QColor(25, 25, 32), 2.8))
            p.setBrush(QColor(200, 230, 255, 45))
            p.drawEllipse(QPointF(left_x, gy), 15.0, 15.0)
            p.drawEllipse(QPointF(right_x, gy), 15.0, 15.0)
            p.drawLine(QPointF(left_x + 15.0, gy), QPointF(right_x - 15.0, gy))
        elif style == "sunglasses":
            p.setPen(QPen(QColor(15, 15, 18), 2.4))
            p.setBrush(QColor(14, 14, 18, 232))
            p.drawRoundedRect(QRectF(left_x - 17.0, gy - 12.0, 32.0, 23.0), 7.0, 7.0)
            p.drawRoundedRect(QRectF(right_x - 15.0, gy - 12.0, 32.0, 23.0), 7.0, 7.0)
            p.drawLine(QPointF(left_x + 15.0, gy - 3.0), QPointF(right_x - 15.0, gy - 3.0))
            # Glossy reflection streak
            p.setPen(QPen(QColor(255, 255, 255, 110), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(left_x - 10.0, gy - 6.0), QPointF(left_x - 2.0, gy + 4.0))
            p.drawLine(QPointF(right_x - 8.0, gy - 6.0), QPointF(right_x, gy + 4.0))
        elif style == "cyber":
            p.setPen(QPen(QColor(56, 189, 248), 2.4))
            p.setBrush(QColor(14, 165, 233, 65))
            p.drawRoundedRect(QRectF(fcx - 40.0, gy - 11.0, 80.0, 21.0), 8.0, 8.0)
        p.restore()

    def _draw_eyes(self, p: QPainter, fcx: float, fcy: float, eye_color: QColor, lid_col: QColor) -> None:
        eye_spacing = 20.0
        eye_y = fcy - 7.0
        left_x = fcx - eye_spacing
        right_x = fcx + eye_spacing

        if self.emotion == "laughing":
            pen = QPen(eye_color, 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for ex in (left_x, right_x):
                path = QPainterPath()
                path.moveTo(ex - 9.0, eye_y + 3.0)
                path.quadTo(ex, eye_y - 10.0, ex + 9.0, eye_y + 3.0)
                p.drawPath(path)
            return

        eye_w = 12.5
        eye_h = 23.0
        if self.emotion == "surprised":
            eye_w = 14.5
            eye_h = 26.0
        elif self.emotion == "happy":
            eye_h = 20.5

        cur_h = max(3.2, eye_h * (1.0 - self.blink_progress * 0.88))

        p.setBrush(QBrush(eye_color))
        p.setPen(Qt.PenStyle.NoPen)

        for idx, ex in enumerate((left_x, right_x)):
            p.save()
            p.translate(ex, eye_y)
            tilt = -12.0 if self.emotion == "neutral" else 0.0
            p.rotate(tilt)
            rect = QRectF(-eye_w / 2.0, -cur_h / 2.0, eye_w, cur_h)
            p.drawRoundedRect(rect, eye_w / 2.0, min(eye_w / 2.0, cur_h / 2.0))

            if self.emotion == "angry":
                p.setBrush(lid_col)
                lid = QPainterPath()
                if idx == 0:
                    lid.moveTo(-12, -16); lid.lineTo(12, -16); lid.lineTo(12, -2); lid.lineTo(-12, -11)
                else:
                    lid.moveTo(-12, -16); lid.lineTo(12, -16); lid.lineTo(12, -11); lid.lineTo(-12, -2)
                lid.closeSubpath()
                p.drawPath(lid)
            elif self.emotion == "sad":
                p.setBrush(lid_col)
                lid = QPainterPath()
                if idx == 0:
                    lid.moveTo(-12, -16); lid.lineTo(12, -16); lid.lineTo(12, -12); lid.lineTo(-12, -2)
                else:
                    lid.moveTo(-12, -16); lid.lineTo(12, -16); lid.lineTo(12, -2); lid.lineTo(-12, -12)
                lid.closeSubpath()
                p.drawPath(lid)
            p.restore()

    def _draw_mouth(self, p: QPainter, fcx: float, fcy: float, mouth_color: QColor) -> None:
        my = fcy + 20.0
        if self.is_speaking and self.talk_open > 0.12:
            mw = 19.0 + self.talk_open * 8.0
            mh = 6.0 + self.talk_open * 15.0
            p.setBrush(QBrush(mouth_color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(fcx - mw / 2.0, my - mh / 2.0, mw, mh), mh / 2.0, mh / 2.0)
            return

        if self.emotion == "laughing":
            path = QPainterPath()
            path.moveTo(fcx - 16.5, my - 3.0)
            path.quadTo(fcx, my + 2.0, fcx + 16.5, my - 3.0)
            path.quadTo(fcx + 14.5, my + 16.0, fcx, my + 16.0)
            path.quadTo(fcx - 14.5, my + 16.0, fcx - 16.5, my - 3.0)
            p.setBrush(QBrush(mouth_color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(path)
            return

        if self.emotion == "surprised":
            p.setBrush(QBrush(mouth_color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(fcx, my + 2.0), 7.0, 9.0)
            return

        pen = QPen(mouth_color, 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        if self.emotion == "happy":
            path.moveTo(fcx - 13.5, my - 1.0); path.quadTo(fcx, my + 11.5, fcx + 13.5, my - 1.0)
        elif self.emotion == "sad":
            path.moveTo(fcx - 11.5, my + 7.0); path.quadTo(fcx, my - 4.0, fcx + 11.5, my + 7.0)
        elif self.emotion == "angry":
            path.moveTo(fcx - 13.5, my + 6.0); path.quadTo(fcx, my - 3.5, fcx + 13.5, my + 6.0)
        elif self.emotion == "thinking":
            path.moveTo(fcx - 8.0, my + 2.0); path.lineTo(fcx + 8.0, my + 1.0)
        else:
            path.moveTo(fcx - 10.5, my); path.quadTo(fcx, my + 8.0, fcx + 10.5, my)
        p.drawPath(path)

    def _draw_badge(self, p: QPainter, cx: float, y: float) -> None:
        bw, bh = 86.0, 28.0
        rect = QRectF(cx - bw / 2.0, y, bw, bh)
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, QColor(36, 36, 40, 245))
        grad.setColorAt(1.0, QColor(14, 14, 16, 250))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
        p.drawRoundedRect(rect, bh / 2.0, bh / 2.0)
        p.setPen(QColor(248, 250, 252))
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "sa7bi")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved_during_drag = False
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self._drag_pos
            if (new_pos - self.pos()).manhattanLength() > 4:
                self._moved_during_drag = True
            self.move(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
            if not self._moved_during_drag:
                self.clicked.emit()
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
            event.accept()

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #141418; color: #F1F5F9; border: 1px solid #2A2A32; border-radius: 8px; padding: 6px; }"
            "QMenu::item { padding: 6px 18px; border-radius: 5px; }"
            "QMenu::item:selected { background-color: #272730; }"
        )
        act_chat = menu.addAction("💬 فتح / إخفاء المحادثة")
        act_voice = menu.addAction("🎤 تحدث معي الآن")
        menu.addSeparator()

        mood_menu = menu.addMenu("🎭 تجربة التعبيرات")
        moods_ar = [("😊 سعيد", "happy"), ("😂 يضحك", "laughing"), ("😢 حزين", "sad"), ("😠 غاضب", "angry"), ("😮 متفاجئ", "surprised"), ("🙂 عادي", "neutral")]
        mood_actions = {mood_menu.addAction(lbl): code for lbl, code in moods_ar}

        move_menu = menu.addMenu("📍 انتقل إلى جهة...")
        move_choices = [("🎯 وسط الشاشة", "center"), ("⬅ اليسار", "left"), ("➡ اليمين", "right"), ("⬇ الأسفل", "bottom"), ("⬆ الأعلى", "top"), ("📌 اثبت هنا", "stay")]
        move_actions = {move_menu.addAction(lbl): z for lbl, z in move_choices}

        wander_on = self.cfg.get("behavior", "autonomous_wander", default=True)
        dodge_on = self.cfg.get("behavior", "dodge_mouse", default=True)
        act_wander = menu.addAction(f"{'⏸ إيقاف' if wander_on else '▶ تفعيل'} التجول الحر")
        act_dodge = menu.addAction(f"{'⏸ إيقاف' if dodge_on else '▶ تفعيل'} الابتعاد عن الماوس")
        act_click_through = menu.addAction("👻 وضع تخطي النقر")
        act_settings = menu.addAction("⚙ الإعدادات والمظهر")
        menu.addSeparator()
        act_quit = menu.addAction("❌ إغلاق sa7bi")

        chosen = menu.exec(event.globalPos())
        if chosen == act_chat:
            self.clicked.emit()
        elif chosen == act_voice:
            self.double_clicked.emit()
        elif chosen in mood_actions:
            self.set_emotion(mood_actions[chosen])
        elif chosen in move_actions:
            self.move_to_zone(move_actions[chosen])
        elif chosen == act_wander:
            self.cfg.set(not wander_on, "behavior", "autonomous_wander")
        elif chosen == act_dodge:
            self.cfg.set(not dodge_on, "behavior", "dodge_mouse")
        elif chosen == act_click_through:
            self.set_click_through(True)
        elif chosen == act_settings:
            self.open_settings_requested.emit()
        elif chosen == act_quit:
            self.quit_requested.emit()
