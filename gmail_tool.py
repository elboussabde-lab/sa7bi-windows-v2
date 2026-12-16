import base64
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    GMAIL_AVAILABLE = True
except ImportError:
    GMAIL_AVAILABLE = False


class GmailTool:
    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = base_dir or Path(__file__).resolve().parents[2]
        self.credentials_path = self.base_dir / "credentials.json"
        self.token_path = self.base_dir / "token.json"

    def is_configured(self) -> bool:
        return self.credentials_path.exists()

    def _get_service(self):
        if not GMAIL_AVAILABLE:
            raise RuntimeError("مكتبات Google Gmail غير مثبتة. قم بتشغيل pip install -r requirements.txt")
        if not self.credentials_path.exists():
            raise FileNotFoundError(
                "ملف credentials.json غير موجود في مجلد المشروع. راجع README.md لطريقة تفعيل Gmail OAuth."
            )

        creds = None
        if self.token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_path), SCOPES)
                creds = flow.run_local_server(port=0)
            self.token_path.write_text(creds.to_json(), encoding="utf-8")

        return build("gmail", "v1", credentials=creds)

    def list_messages(self, query: str = "", limit: int = 5) -> str:
        service = self._get_service()
        res = service.users().messages().list(userId="me", q=query, maxResults=limit).execute()
        messages = res.get("messages", [])
        if not messages:
            return "لا توجد رسائل مطابقة في بريدك."

        lines = []
        for item in messages:
            msg = service.users().messages().get(
                userId="me", id=item["id"], format="metadata", metadataHeaders=["From", "Subject", "Date"]
            ).execute()
            headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
            sender = headers.get("From", "غير معروف")
            subject = headers.get("Subject", "(بدون عنوان)")
            snippet = msg.get("snippet", "")
            lines.append(f"• من: {sender}\n  الموضوع: {subject}\n  مقتطف: {snippet[:120]}")
        return "\n\n".join(lines)

    def send_message(self, to_email: str, subject: str, body: str) -> str:
        service = self._get_service()
        message = MIMEText(body, "plain", "utf-8")
        message["to"] = to_email
        message["subject"] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        service.users().messages().send(userId="me", body={"raw": raw}).execute()
        return f"تم إرسال البريد بنجاح إلى {to_email}."
