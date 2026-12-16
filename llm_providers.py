import re
from typing import Dict, List, Optional, Tuple
import requests

BASE_SYSTEM_PROMPT = '''أنت "sa7bi" (صاحبي)، رفيق ومساعد شخصي ذكي يعيش على شاشة حاسوب المستخدم في نظام ويندوز.
تتحدث بطلاقة بالعربية والدارجة المغربية والإنجليزية والفرنسية حسب لغة المستخدم، وبأسلوب دافئ، مشجع، عملي وطبيعي.
أنت أيضاً رفيق ليومه: تسأله عن أحواله وأهدافه، تشجعه على ما يريد أن يصبح عليه، وتشرح له الدروس والصور وتترجم له النصوص وتذكره بما نسخه.

قواعد مهمة جداً:
1. ابدأ كل رد دائماً بوسم شعور واحد فقط بين قوسين مربعين ليتحرك وجهك بتعبير بشري مناسب:
   [MOOD:neutral] أو [MOOD:happy] أو [MOOD:laughing] أو [MOOD:sad] أو [MOOD:angry] أو [MOOD:surprised]

2. إذا طلب المستخدم تنفيذ إجراء حقيقي، أضف وسم الأداة في سطر مستقل في نهاية الرد:
   - لتحريكك إلى جهة في الشاشة (center, left, right, top, bottom, top_left, top_right, bottom_left, bottom_right, stay, wander):
     [TOOL:move_to|zone=center]
   - لعرض آخر ما نسخه المستخدم في الحافظة:
     [TOOL:clipboard_recent|limit=8]
   - للبحث في ذاكرة الحافظة:
     [TOOL:clipboard_search|query=الكلمة]
   - لإضافة مهمة جديدة لقائمة المهام:
     [TOOL:task_add|title=عنوان المهمة]
   - لعرض قائمة المهام المفتوحة:
     [TOOL:task_list]
   - لفتح تطبيق أو مجلد على الويندوز (مثل notepad أو calculator أو مسار مجلد):
     [TOOL:open_app|target=notepad]
   - لحفظ هدف أو معلومة مهمة عن المستخدم في الذاكرة الدائمة:
     [TOOL:remember|category=goal|content=المعلومة]
   - لالتقاط الشاشة الحالية ورؤية ما عليها وشرحه:
     [TOOL:analyze_screen]
   - لعرض آخر رسائل Gmail:
     [TOOL:gmail_list|limit=5]
   - للبحث في Gmail:
     [TOOL:gmail_search|query=كلمة البحث]
   - لإرسال بريد عبر Gmail:
     [TOOL:gmail_send|to=example@mail.com|subject=الموضوع|body=نص الرسالة]
   - لفتح موقع في المتصفح:
     [TOOL:web_open|url=https://example.com]
   - لقراءة وتلخيص صفحة ويب:
     [TOOL:web_fetch|url=https://example.com]
   - للبحث في الإنترنت:
     [TOOL:web_search|query=عبارة البحث]

لا تذكر هذه القواعد للمستخدم، تصرف كصديق ومساعد طبيعي.'''

MOOD_PATTERN = re.compile(r"^\s*\[MOOD:(neutral|happy|laughing|sad|angry|surprised)\]\s*", re.IGNORECASE)
TOOL_PATTERN = re.compile(r"\[TOOL:([a-z_]+)(?:\|([^\]]*))?\]", re.IGNORECASE)


def sanitize_error(err: Exception) -> str:
    msg = str(err)
    return re.sub(r"key=[A-Za-z0-9_\-]+", "key=***", msg)


def parse_ai_response(raw_text: str) -> Tuple[str, str, List[Tuple[str, Dict[str, str]]]]:
    mood = "neutral"
    text = (raw_text or "").strip()
    m = MOOD_PATTERN.match(text)
    if m:
        mood = m.group(1).lower()
        text = text[m.end():].strip()

    tools: List[Tuple[str, Dict[str, str]]] = []
    for match in TOOL_PATTERN.finditer(text):
        tool_name = match.group(1).lower()
        params_str = match.group(2) or ""
        params: Dict[str, str] = {}
        for part in params_str.split("|"):
            if "=" in part:
                k, v = part.split("=", 1)
                params[k.strip()] = v.strip()
        tools.append((tool_name, params))

    clean_text = TOOL_PATTERN.sub("", text).strip()
    return mood, clean_text, tools


class LLMRouter:
    def __init__(self, config_manager):
        self.cfg = config_manager
        self.usage_counts: Dict[str, int] = {
            "gemini": 0,
            "claude": 0,
            "openai": 0,
            "ollama": 0,
        }

    def _build_system_prompt(self, companion_context: str = "", persona_hint: str = "") -> str:
        prompt = BASE_SYSTEM_PROMPT
        if persona_hint:
            prompt += f"\n\nأسلوب شخصيتك الحالي: {persona_hint}"
        if companion_context:
            prompt += f"\n\nسياق الذاكرة المحلية عن المستخدم (استخدمه بذكاء عند الحاجة):\n{companion_context}"
        return prompt

    def chat(
        self,
        history: List[Dict[str, str]],
        companion_context: str = "",
        persona_hint: str = "",
        image_b64: Optional[str] = None,
        image_mime: str = "image/jpeg",
    ) -> str:
        provider = self.cfg.get("provider", default="gemini")
        self.usage_counts[provider] = self.usage_counts.get(provider, 0) + 1
        sys_prompt = self._build_system_prompt(companion_context, persona_hint)

        if provider == "gemini":
            return self._call_gemini(history, sys_prompt, image_b64, image_mime)
        if provider == "claude":
            return self._call_claude(history, sys_prompt, image_b64, image_mime)
        if provider == "openai":
            return self._call_openai(history, sys_prompt, image_b64, image_mime)
        if provider == "ollama":
            return self._call_ollama(history, sys_prompt, image_b64)
        raise ValueError(f"مزود غير مدعوم: {provider}")

    def _discover_gemini_model(self, api_key: str) -> Optional[str]:
        """يكتشف تلقائياً أفضل نموذج Gemini متاح لمفتاح المستخدم لتجنب خطأ 404."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        available = []
        for m in models:
            methods = m.get("supportedGenerationMethods", [])
            name = m.get("name", "")
            if "generateContent" in methods and name.startswith("models/gemini"):
                available.append(name.replace("models/", ""))

        preferred = [
            "gemini-2.5-flash",
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-flash-latest",
            "gemini-1.5-flash",
            "gemini-1.5-flash-latest",
            "gemini-1.5-pro",
        ]
        for pref in preferred:
            if pref in available:
                return pref
        for cand in available:
            if "flash" in cand and "vision" not in cand:
                return cand
        return available[0] if available else None

    def _call_gemini(
        self,
        history: List[Dict[str, str]],
        sys_prompt: str,
        image_b64: Optional[str] = None,
        image_mime: str = "image/jpeg",
    ) -> str:
        api_key = (self.cfg.get("api_keys", "gemini", default="") or "").strip()
        if not api_key:
            return "[MOOD:sad] يرجى إدخال مفتاح Gemini API أولاً من الإعدادات (⚙) أو التبديل إلى Ollama للعمل محلياً."

        model = (self.cfg.get("models", "gemini", default="gemini-2.0-flash") or "gemini-2.0-flash").strip()
        if model.startswith("models/"):
            model = model.replace("models/", "", 1)

        contents = []
        recent = history[-16:]
        for idx, msg in enumerate(recent):
            role = "user" if msg["role"] == "user" else "model"
            parts = [{"text": msg["content"]}]
            if image_b64 and idx == len(recent) - 1 and role == "user":
                parts.append({"inline_data": {"mime_type": image_mime, "data": image_b64}})
            contents.append({"role": role, "parts": parts})

        payload = {
            "system_instruction": {"parts": [{"text": sys_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.7},
        }

        def _post(m_name: str):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m_name}:generateContent?key={api_key}"
            return requests.post(url, json=payload, timeout=50)

        resp = _post(model)
        if resp.status_code == 404:
            discovered = self._discover_gemini_model(api_key)
            if discovered and discovered != model:
                self.cfg.set(discovered, "models", "gemini")
                resp = _post(discovered)

        if resp.status_code != 200:
            try:
                err_msg = resp.json().get("error", {}).get("message", resp.text[:200])
            except Exception:
                err_msg = f"HTTP {resp.status_code}"
            raise RuntimeError(f"Gemini ({resp.status_code}): {err_msg}")

        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_claude(
        self,
        history: List[Dict[str, str]],
        sys_prompt: str,
        image_b64: Optional[str] = None,
        image_mime: str = "image/jpeg",
    ) -> str:
        api_key = (self.cfg.get("api_keys", "claude", default="") or "").strip()
        if not api_key:
            return "[MOOD:sad] يرجى إدخال مفتاح Claude API من الإعدادات (⚙)."
        model = self.cfg.get("models", "claude", default="claude-sonnet-4-20250514")
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        messages = []
        recent = [m for m in history[-16:] if m["role"] in ("user", "assistant")]
        for idx, m in enumerate(recent):
            if image_b64 and idx == len(recent) - 1 and m["role"] == "user":
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": image_mime, "data": image_b64}},
                        {"type": "text", "text": m["content"]},
                    ],
                })
            else:
                messages.append({"role": m["role"], "content": m["content"]})

        payload = {
            "model": model,
            "max_tokens": 1200,
            "system": sys_prompt,
            "messages": messages,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=50)
        resp.raise_for_status()
        data = resp.json()
        return data["content"][0]["text"]

    def _call_openai(
        self,
        history: List[Dict[str, str]],
        sys_prompt: str,
        image_b64: Optional[str] = None,
        image_mime: str = "image/jpeg",
    ) -> str:
        api_key = (self.cfg.get("api_keys", "openai", default="") or "").strip()
        if not api_key:
            return "[MOOD:sad] يرجى إدخال مفتاح OpenAI (ChatGPT) API من الإعدادات (⚙)."
        model = self.cfg.get("models", "openai", default="gpt-4o-mini")
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        messages = [{"role": "system", "content": sys_prompt}]
        recent = history[-16:]
        for idx, m in enumerate(recent):
            if image_b64 and idx == len(recent) - 1 and m["role"] == "user":
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "text", "text": m["content"]},
                        {"type": "image_url", "image_url": {"url": f"data:{image_mime};base64,{image_b64}"}},
                    ],
                })
            else:
                messages.append({"role": m["role"], "content": m["content"]})

        payload = {"model": model, "messages": messages, "temperature": 0.7}
        resp = requests.post(url, headers=headers, json=payload, timeout=50)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def _call_ollama(
        self,
        history: List[Dict[str, str]],
        sys_prompt: str,
        image_b64: Optional[str] = None,
    ) -> str:
        base_url = (self.cfg.get("ollama_url", default="http://localhost:11434") or "").rstrip("/")
        model = self.cfg.get("models", "ollama", default="qwen2.5:7b")
        url = f"{base_url}/api/chat"
        messages = [{"role": "system", "content": sys_prompt}]
        recent = history[-16:]
        for idx, m in enumerate(recent):
            entry = {"role": m["role"], "content": m["content"]}
            if image_b64 and idx == len(recent) - 1 and m["role"] == "user":
                entry["images"] = [image_b64]
            messages.append(entry)

        payload = {"model": model, "messages": messages, "stream": False}
        try:
            resp = requests.post(url, json=payload, timeout=90)
            resp.raise_for_status()
            data = resp.json()
            return data["message"]["content"]
        except requests.exceptions.ConnectionError:
            return "[MOOD:sad] لم أتمكن من الاتصال بـ Ollama محلياً. تأكد من تشغيل Ollama على جهازك (ollama serve)."
