import base64
import io
from pathlib import Path
from typing import Tuple

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from PIL import Image, ImageGrab
except ImportError:
    Image = None
    ImageGrab = None


def read_pdf_text(file_path: str, max_chars: int = 9000) -> Tuple[str, int]:
    if PdfReader is None:
        raise RuntimeError("مكتبة pypdf غير مثبتة. أعد تشغيل install_and_run.bat لتثبيتها.")
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"الملف غير موجود: {file_path}")
    reader = PdfReader(str(p))
    pages = len(reader.pages)
    chunks = []
    total = 0
    for idx, page in enumerate(reader.pages):
        txt = (page.extract_text() or "").strip()
        if txt:
            block = f"--- صفحة {idx + 1} ---\n{txt}"
            chunks.append(block)
            total += len(block)
            if total >= max_chars:
                break
    return "\n\n".join(chunks)[:max_chars], pages


def encode_image_to_base64(file_path: str, max_side: int = 1280) -> Tuple[str, str]:
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"الصورة غير موجودة: {file_path}")
    if Image is not None:
        with Image.open(p) as img:
            img = img.convert("RGB")
            img.thumbnail((max_side, max_side))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85)
            return base64.b64encode(buf.getvalue()).decode("utf-8"), "image/jpeg"
    raw = p.read_bytes()
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return base64.b64encode(raw).decode("utf-8"), mime


def capture_screen_base64(max_side: int = 1280) -> Tuple[str, str]:
    if ImageGrab is None:
        raise RuntimeError("مكتبة Pillow غير مثبتة لالتقاط الشاشة.")
    img = ImageGrab.grab().convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode("utf-8"), "image/jpeg"
