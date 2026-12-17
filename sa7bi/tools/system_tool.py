import os
import subprocess
import sys
from pathlib import Path

SAFE_APPS = {
    "notepad": "notepad.exe",
    "المفكرة": "notepad.exe",
    "calculator": "calc.exe",
    "الحاسبة": "calc.exe",
    "explorer": "explorer.exe",
    "الملفات": "explorer.exe",
    "paint": "mspaint.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "vscode": "code",
}


def open_app_or_path(target: str) -> str:
    t = (target or "").strip()
    if not t:
        return "لم يتم تحديد تطبيق أو مسار لفتحه."
    mapped = SAFE_APPS.get(t.lower())
    if mapped:
        subprocess.Popen(mapped, shell=True)
        return f"تم فتح التطبيق: {t}"

    p = Path(t).expanduser()
    if p.exists():
        if sys.platform == "win32":
            os.startfile(str(p))
        return f"تم فتح المسار: {p}"
    return f"لم أتعرف على التطبيق أو المسار '{t}'. يمكنك فتح تطبيقات مثل notepad أو calculator أو مسار مجلد صحيح."
