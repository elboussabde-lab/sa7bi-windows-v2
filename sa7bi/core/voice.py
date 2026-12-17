import asyncio
import io
import os
import tempfile
import threading
import wave
from PyQt6.QtCore import QObject, pyqtSignal

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    import sounddevice as sd
    import numpy as np
except ImportError:
    sd = None
    np = None

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import pygame
except ImportError:
    pygame = None


VOICE_PERSONAS = {
    "moroccan_friend": {
        "label": "1. رفيق مغربي (جمال - دافئ وطبيعي)",
        "voice": "ar-MA-JamalNeural",
        "rate": "+0%",
        "pitch": "+0Hz",
        "style_hint": "ودود، طبيعي، قريب من القلب كصديق مغربي.",
    },
    "kind_sister": {
        "label": "2. حنين ولطيف (منى - هادئة ومشجعة)",
        "voice": "ar-MA-MounaNeural",
        "rate": "-4%",
        "pitch": "+2Hz",
        "style_hint": "حنون، مشجع، هادئ ومطمئن.",
    },
    "strong_confident": {
        "label": "3. قوي وواثق (حامد - عميق وحازم)",
        "voice": "ar-SA-HamedNeural",
        "rate": "-5%",
        "pitch": "-6Hz",
        "style_hint": "قوي، واثق، حازم وملهم.",
    },
    "calm_caring": {
        "label": "4. هادئ ومريح (زارية - نبرة مريحة)",
        "voice": "ar-SA-ZariyahNeural",
        "rate": "-8%",
        "pitch": "+0Hz",
        "style_hint": "هادئ، متعاطف ومريح للأعصاب.",
    },
    "playful_tease": {
        "label": "5. مشاكس ومرح (شاكر - حيوي وخفيف الظل)",
        "voice": "ar-EG-ShakirNeural",
        "rate": "+12%",
        "pitch": "+5Hz",
        "style_hint": "مشاكس، مرح، خفيف الظل ويحب المزاح اللطيف.",
    },
    "pro_assistant": {
        "label": "6. مساعد احترافي (تيم - منظم وعملي)",
        "voice": "ar-JO-TaimNeural",
        "rate": "+2%",
        "pitch": "-1Hz",
        "style_hint": "احترافي، دقيق، منظم ومباشر.",
    },
    "energetic_coach": {
        "label": "7. مشجع وحماسي (حمدان - طاقة إيجابية)",
        "voice": "ar-AE-HamdanNeural",
        "rate": "+9%",
        "pitch": "+3Hz",
        "style_hint": "حماسي جداً، مدرب شخصي يدفعك لتحقيق أهدافك.",
    },
    "wise_mentor": {
        "label": "8. حكيم ووقور (ليث - عميق ومفكر)",
        "voice": "ar-SY-LaithNeural",
        "rate": "-10%",
        "pitch": "-5Hz",
        "style_hint": "حكيم، متأمل، يقدم نصائح عميقة وواعية.",
    },
    "english_modern": {
        "label": "9. إنجليزي عصري (Andrew - Clear EN)",
        "voice": "en-US-AndrewNeural",
        "rate": "+0%",
        "pitch": "+0Hz",
        "style_hint": "Clear, modern, friendly English companion.",
    },
    "french_classic": {
        "label": "10. فرنسي أنيق (Henri - Naturel FR)",
        "voice": "fr-FR-HenriNeural",
        "rate": "+0%",
        "pitch": "+0Hz",
        "style_hint": "Chaleureux, clair et naturel en français.",
    },
}


class VoiceManager(QObject):
    listening_started = pyqtSignal()
    listening_finished = pyqtSignal(str)
    listening_error = pyqtSignal(str)
    speaking_started = pyqtSignal()
    speaking_finished = pyqtSignal()

    def __init__(self, config_manager):
        super().__init__()
        self.cfg = config_manager
        self._audio_initialized = False
        if pygame is not None:
            try:
                pygame.mixer.init()
                self._audio_initialized = True
            except Exception:
                self._audio_initialized = False

    def get_active_persona(self) -> dict:
        key = self.cfg.get("voice", "persona", default="moroccan_friend")
        return VOICE_PERSONAS.get(key, VOICE_PERSONAS["moroccan_friend"])

    def listen_once_async(self) -> None:
        threading.Thread(target=self._listen_worker, daemon=True).start()

    def _record_with_sounddevice(self, sample_rate: int = 16000, max_seconds: float = 6.5) -> bytes:
        """يسجل الصوت عبر sounddevice بدون الحاجة لـ PyAudio ويتوقف تلقائياً عند الصمت."""
        chunk_sec = 0.25
        chunk_frames = int(sample_rate * chunk_sec)
        max_chunks = int(max_seconds / chunk_sec)
        frames = []
        heard_speech = False
        silent_chunks = 0

        with sd.InputStream(samplerate=sample_rate, channels=1, dtype="int16") as stream:
            for _ in range(max_chunks):
                data, _ = stream.read(chunk_frames)
                frames.append(data.copy())
                energy = float(np.abs(data).mean())
                if energy > 380.0:
                    heard_speech = True
                    silent_chunks = 0
                elif heard_speech:
                    silent_chunks += 1
                    if silent_chunks >= 6:  # ~1.5s of silence after speech
                        break

        pcm = np.concatenate(frames, axis=0)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm.tobytes())
        return buf.getvalue()

    def _listen_worker(self) -> None:
        if sr is None:
            self.listening_error.emit("مكتبة SpeechRecognition غير مثبتة.")
            return
        self.listening_started.emit()
        recognizer = sr.Recognizer()
        lang = self.cfg.get("voice", "stt_language", default="ar-MA")
        try:
            if sd is not None and np is not None:
                wav_bytes = self._record_with_sounddevice()
                with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
                    audio = recognizer.record(source)
            else:
                with sr.Microphone() as source:
                    recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    audio = recognizer.listen(source, timeout=6, phrase_time_limit=12)

            text = recognizer.recognize_google(audio, language=lang)
            self.listening_finished.emit(text)
        except sr.UnknownValueError:
            self.listening_error.emit("لم أسمع كلاماً واضحاً، حاول التحدث بصوت أوضح.")
        except Exception as e:
            self.listening_error.emit(f"تعذر التقاط الصوت: {e}")

    def stop_speaking(self) -> None:
        if pygame is not None and self._audio_initialized:
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
        self.speaking_finished.emit()

    def speak_async(self, text: str) -> None:
        if not self.cfg.get("voice", "enabled", default=True):
            return
        clean = (text or "").strip()
        if not clean:
            return
        spoken = clean[:650]
        threading.Thread(target=self._speak_worker, args=(spoken,), daemon=True).start()

    def _speak_worker(self, text: str) -> None:
        self.speaking_started.emit()
        use_offline = self.cfg.get("voice", "use_offline_tts", default=False)
        persona = self.get_active_persona()

        try:
            if not use_offline and edge_tts is not None and self._audio_initialized:
                self._speak_edge_tts(text, persona["voice"], persona["rate"], persona["pitch"])
            elif pyttsx3 is not None:
                self._speak_offline(text)
        except Exception:
            if pyttsx3 is not None:
                try:
                    self._speak_offline(text)
                except Exception:
                    pass
        finally:
            self.speaking_finished.emit()

    def _speak_edge_tts(self, text: str, voice_name: str, rate: str, pitch: str) -> None:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp_path = tmp.name
        tmp.close()
        try:
            async def _gen():
                communicate = edge_tts.Communicate(text, voice_name, rate=rate, pitch=pitch)
                await communicate.save(tmp_path)

            asyncio.run(_gen())
            pygame.mixer.music.load(tmp_path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(20)
            pygame.mixer.music.unload()
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _speak_offline(self, text: str) -> None:
        engine = pyttsx3.init()
        engine.setProperty("rate", 170)
        engine.say(text)
        engine.runAndWait()
