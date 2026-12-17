from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame


class ActionApprovalDialog(QDialog):
    """بطاقة معاينة وموافقة واضحة قبل تنفيذ أي إجراء يؤثر على حسابات أو تطبيقات المستخدم."""

    def __init__(self, action_title: str, target: str, data_scope: str, expected_result: str, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setWindowTitle("معاينة الإجراء قبل التنفيذ — sa7bi")
        self.setMinimumWidth(440)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(
            """
            QDialog { background-color: #0E0E12; color: #F8FAFC; font-family: 'Segoe UI'; }
            QFrame#card { background-color: #16161E; border: 1px solid #2D2D3B; border-radius: 12px; padding: 10px; }
            QLabel#title { font-size: 15px; font-weight: bold; color: #F8FAFC; }
            QLabel#rowLbl { color: #94A3B8; font-size: 12px; font-weight: bold; }
            QLabel#rowVal { color: #E2E8F0; font-size: 13px; }
            QPushButton#approveBtn {
                background-color: #16A34A; color: white; border: none;
                border-radius: 8px; padding: 9px 18px; font-weight: bold;
            }
            QPushButton#approveBtn:hover { background-color: #15803D; }
            QPushButton#rejectBtn {
                background-color: #DC2626; color: white; border: none;
                border-radius: 8px; padding: 9px 18px; font-weight: bold;
            }
            QPushButton#rejectBtn:hover { background-color: #B91C1C; }
            """
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        hdr = QLabel(f"🛡 تأكيد الإجراء: {action_title}")
        hdr.setObjectName("title")
        layout.addWidget(hdr)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setSpacing(8)

        for label, value in (
            ("التطبيق / الجهة المتأثرة:", target),
            ("مسار البيانات (الخصوصية):", data_scope),
            ("النتيجة المتوقعة:", expected_result),
        ):
            l1 = QLabel(label)
            l1.setObjectName("rowLbl")
            l2 = QLabel(value)
            l2.setObjectName("rowVal")
            l2.setWordWrap(True)
            cl.addWidget(l1)
            cl.addWidget(l2)

        layout.addWidget(card)

        btns = QHBoxLayout()
        approve = QPushButton("✅ موافقة وتنفيذ")
        approve.setObjectName("approveBtn")
        reject = QPushButton("❌ رفض وإلغاء")
        reject.setObjectName("rejectBtn")
        approve.clicked.connect(self.accept)
        reject.clicked.connect(self.reject)
        btns.addWidget(approve)
        btns.addWidget(reject)
        layout.addLayout(btns)
