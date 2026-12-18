import json
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "language": "en",  # en (default), ar, zh
    "provider": "gemini",
    "api_keys": {
        "gemini": "",
        "claude": "",
        "openai": "",
    },
    "models": {
        "gemini": "gemini-2.0-flash",
        "claude": "claude-sonnet-4-20250514",
        "openai": "gpt-4o-mini",
        "ollama": "qwen2.5:7b",
    },
    "ollama_url": "http://localhost:11434",
    "profile": "general",  # general, student, work, developer
    "permissions": {
        "level": "ask_before_action",  # read_only, ask_before_action, auto_low_risk
    },
    "appearance": {
        "scale": 0.8,
        "body_color": "#F0F2F5",
        "hat_style": "fez",
        "hat_color": "#C8202A",
        "glasses": "none",
        "show_character": True,
    },
    "voice": {
        "enabled": True,
        "stt_language": "ar-MA",
        "persona": "moroccan_friend",
        "use_offline_tts": False,
    },
    "skills": {
        "clipboard_memory": True,
        "companion_learning": True,
    },
    "behavior": {
        "display_mode": "free",  # free, menubar, pinned
        "autonomous_wander": True,
        "dodge_mouse": True,
        "click_through": False,
        "do_not_disturb": False,
        "always_on_top": True,
        "confirm_sensitive_actions": True,
    },
}


class ConfigManager:
    def __init__(self, path: Path | None = None):
        self.path = path or (Path(__file__).resolve().parents[2] / "config.json")
        self.data = self._load()

    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        result = dict(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                with self.path.open("r", encoding="utf-8") as f:
                    loaded = json.load(f)
                return self._deep_merge(DEFAULT_CONFIG, loaded)
            except Exception:
                pass
        return json.loads(json.dumps(DEFAULT_CONFIG))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def get(self, *keys: str, default: Any = None) -> Any:
        cur: Any = self.data
        for k in keys:
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                return default
        return cur

    def set(self, value: Any, *keys: str) -> None:
        cur = self.data
        for k in keys[:-1]:
            if k not in cur or not isinstance(cur[k], dict):
                cur[k] = {}
            cur = cur[k]
        cur[keys[-1]] = value
        self.save()
