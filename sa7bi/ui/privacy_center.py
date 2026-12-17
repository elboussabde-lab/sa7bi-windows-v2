from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QWidget,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QLabel,
    QLineEdit,
    QMessageBox,
)


class PrivacyMemoryDialog(QDialog):
    """مركز الشفافية: إدارة الذاكرة (حذف عنصر أو الكل)، قائمة المهام، وسجل العمليات."""

    def __init__(self, memory_engine, parent=None):
        super().__init__(parent)
        self.memory = memory_engine
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setWindowTitle("الذاكرة والمهام وسجل العمليات — sa7bi")
        self.setMinimumSize(560, 440)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(
            """
            QDialog { background-color: #0E0E12; color: #F8FAFC; font-family: 'Segoe UI'; }
            QTabWidget::pane { border: 1px solid #262630; border-radius: 10px; background: #121218; padding: 8px; }
            QTabBar::tab { background: #1A1A22; color: #94A3B8; padding: 8px 14px; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-left: 4px; }
            QTabBar::tab:selected { background: #2563EB; color: #FFFFFF; font-weight: bold; }
            QListWidget { background-color: #09090D; color: #E2E8F0; border: 1px solid #22222C; border-radius: 8px; padding: 4px; }
            QLineEdit { background-color: #18181F; color: #FFFFFF; border: 1px solid #2E2E3A; border-radius: 6px; padding: 6px 10px; }
            QPushButton { background-color: #2563EB; color: white; border: none; border-radius: 7px; padding: 7px 14px; font-weight: bold; }
            QPushButton:hover { background-color: #1D4ED8; }
            QPushButton#dangerBtn { background-color: #DC2626; }
            QPushButton#dangerBtn:hover { background-color: #B91C1C; }
            """
        )

        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # --- Tab 1: Local Tasks ---
        tab_tasks = QWidget()
        tl = QVBoxLayout(tab_tasks)
        add_row = QHBoxLayout()
        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText("أضف مهمة جديدة ليومك...")
        add_btn = QPushButton("إضافة")
        add_btn.clicked.connect(self._add_task)
        add_row.addWidget(self.task_input)
        add_row.addWidget(add_btn)
        tl.addLayout(add_row)

        self.tasks_list = QListWidget()
        tl.addWidget(self.tasks_list)

        t_btns = QHBoxLayout()
        done_btn = QPushButton("✅ تم إنجاز المهمة")
        del_t_btn = QPushButton("🗑 حذف المهمة")
        del_t_btn.setObjectName("dangerBtn")
        done_btn.clicked.connect(self._complete_task)
        del_t_btn.clicked.connect(self._delete_task)
        t_btns.addWidget(done_btn)
        t_btns.addWidget(del_t_btn)
        tl.addLayout(t_btns)
        tabs.addTab(tab_tasks, "✅ قائمة المهام")

        # --- Tab 2: Memory & Clipboard Control ---
        tab_mem = QWidget()
        ml = QVBoxLayout(tab_mem)
        ml.addWidget(QLabel("الملاحظات والأهداف المحفوظة عنك محلياً:"))
        self.notes_list = QListWidget()
        ml.addWidget(self.notes_list)

        m_btns = QHBoxLayout()
        del_note_btn = QPushButton("حذف العنصر المحدد")
        clear_clip_btn = QPushButton("مسح الحافظة")
        clear_all_btn = QPushButton("مسح كل الذاكرة")
        clear_all_btn.setObjectName("dangerBtn")
        del_note_btn.clicked.connect(self._delete_selected_note)
        clear_clip_btn.clicked.connect(self._clear_clipboard)
        clear_all_btn.clicked.connect(self._clear_all_memory)
        m_btns.addWidget(del_note_btn)
        m_btns.addWidget(clear_clip_btn)
        m_btns.addWidget(clear_all_btn)
        ml.addLayout(m_btns)
        tabs.addTab(tab_mem, "🧠 إدارة الذاكرة")

        # --- Tab 3: Transparent Action Audit Log ---
        tab_logs = QWidget()
        ll = QVBoxLayout(tab_logs)
        ll.addWidget(QLabel("سجل جميع الطلبات والإجراءات (محلي أم سحابي):"))
        self.logs_list = QListWidget()
        ll.addWidget(self.logs_list)

        clear_logs_btn = QPushButton("مسح سجل العمليات")
        clear_logs_btn.setObjectName("dangerBtn")
        clear_logs_btn.clicked.connect(self._clear_logs)
        ll.addWidget(clear_logs_btn)
        tabs.addTab(tab_logs, "📜 سجل العمليات")

        layout.addWidget(tabs)
        self._reload()

    def _reload(self) -> None:
        self.tasks_list.clear()
        for tid, title, done, ts in self.memory.list_tasks(include_done=True):
            mark = "✅" if done else "⬜"
            item = QListWidgetItem(f"{mark} {title}  ({ts})")
            item.setData(Qt.ItemDataRole.UserRole, tid)
            self.tasks_list.addItem(item)

        self.notes_list.clear()
        for nid, cat, content, ts in self.memory.list_notes():
            item = QListWidgetItem(f"[{cat}] {content}  ({ts})")
            item.setData(Qt.ItemDataRole.UserRole, nid)
            self.notes_list.addItem(item)

        self.logs_list.clear()
        for _, ts, act, tgt, mode, status, detail in self.memory.list_action_logs():
            self.logs_list.addItem(f"[{ts}] ({mode}) {act} → {tgt} | {status} {detail[:90]}")

    def _add_task(self) -> None:
        t = self.task_input.text().strip()
        if t:
            self.memory.add_task(t)
            self.task_input.clear()
            self._reload()

    def _complete_task(self) -> None:
        cur = self.tasks_list.currentItem()
        if cur:
            self.memory.complete_task(cur.data(Qt.ItemDataRole.UserRole))
            self._reload()

    def _delete_task(self) -> None:
        cur = self.tasks_list.currentItem()
        if cur:
            self.memory.delete_task(cur.data(Qt.ItemDataRole.UserRole))
            self._reload()

    def _delete_selected_note(self) -> None:
        cur = self.notes_list.currentItem()
        if cur:
            self.memory.delete_note(cur.data(Qt.ItemDataRole.UserRole))
            self._reload()

    def _clear_clipboard(self) -> None:
        self.memory.clear_clipboard()
        QMessageBox.information(self, "تم", "تم مسح ذاكرة الحافظة المحلية.")

    def _clear_all_memory(self) -> None:
        ans = QMessageBox.question(
            self, "تأكيد مسح الذاكرة", "هل تريد مسح جميع الملاحظات والأهداف وذاكرة الحافظة نهائياً؟"
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.memory.clear_all_memory()
            self._reload()

    def _clear_logs(self) -> None:
        self.memory.clear_action_logs()
        self._reload()
