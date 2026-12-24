from __future__ import annotations

import base64
import gc
import io
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata
import uuid
import wave
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from jarvis_core import API_MODEL, GeminiClient, JarvisTools, function_declarations

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
VOICE_MODEL = RES_DIR / "voice" / "vosk-model-small-pl-0.22"
PIPER_VOICE = RES_DIR / "voices" / "pl_PL-darkman-medium.onnx"
PIPER_CONFIG = RES_DIR / "voices" / "pl_PL-darkman-medium.onnx.json"
PHONON_MODEL = "hf://gradium/phonon-40m-pl"
PHONON_DEFAULT_VOICE = "Michał"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "JARVIS"
CONFIG_PATH = DATA_DIR / "settings.json"
HISTORY_PATH = DATA_DIR / "history.dpapi"
REMINDERS_PATH = DATA_DIR / "reminders.dpapi"

BG = "#071421"
PANEL = "#0C1E30"
PANEL2 = "#10283B"
PANEL3 = "#16344B"
BORDER = "#1C5870"
TEXT = "#E8F7FF"
MUTED = "#7FA4B7"
CYAN = "#38DDF3"
CYAN2 = "#12AFC8"
GREEN = "#49E6B1"
YELLOW = "#F3C96A"
RED = "#FF7185"
FONT = "Segoe UI"

def _normal(text: str) -> str:
    value = unicodedata.normalize("NFKD", str(text).casefold())
    return "".join(ch for ch in value if not unicodedata.combining(ch))

def parse_offline_intent(prompt: str) -> dict | None:
    """Deterministic local command router. It never uploads text to the API."""
    value = _normal(prompt).strip().rstrip(" .!?")
    if value in {"hej", "czesc", "dzien dobry", "dobry wieczor", "witaj"}:
        return {"kind": "reply", "text": "Dzień dobry, proszę pana. Jestem na miejscu i czekam na polecenia."}
    if value in {"jak sie nazywasz", "jak masz na imie", "kim jestes"}:
        return {"kind": "reply", "text": "Nazywam się JARVIS, proszę pana. Nasłuch i głos działają lokalnie. Pełne rozumowanie online wymaga połączenia z API."}
    if value in {"co potrafisz", "co mozesz robic", "jakie masz funkcje"}:
        return {"kind": "reply", "text": "W trybie offline mogę otwierać wybrane programy, foldery i ustawienia Windows, sprawdzać zasoby komputera, wyszukiwać w internecie i ustawiać lokalne przypomnienia. Do swobodnej rozmowy, analizy i wieloetapowego planowania potrzebuję API."}
    apps = {
        "chrome": "Chrome", "google chrome": "Chrome", "edge": "Edge",
        "firefox": "Firefox", "notatnik": "Notatnik", "kalkulator": "Kalkulator",
        "paint": "Paint", "eksplorator": "Eksplorator", "eksplorator plikow": "Eksplorator",
        "menedzer zadan": "Menedżer zadań", "steam": "Steam", "spotify": "Spotify",
        "discord": "Discord", "vs code": "Visual Studio Code", "visual studio code": "Visual Studio Code",
        "word": "Word", "excel": "Excel",
    }
    match = re.fullmatch(r"(?:otworz|uruchom|odpal)(?: mi)?\s+(.+)", value)
    if match and match.group(1).strip() in apps:
        return {"kind": "open_app", "name": apps[match.group(1).strip()]}
    sites = {
        "google": "https://www.google.com", "youtube": "https://www.youtube.com",
        "wikipedia": "https://pl.wikipedia.org", "github": "https://github.com",
        "gmail": "https://mail.google.com", "mapy": "https://maps.google.com",
    }
    match = re.fullmatch(r"(?:otworz|wejdz na|uruchom)(?: mi)?\s+(.+)", value)
    if match and match.group(1).strip() in sites:
        return {"kind": "open_url", "url": sites[match.group(1).strip()]}
    folders = {
        "pulpit": "Desktop", "desktop": "Desktop", "dokumenty": "Documents",
        "dokumentow": "Documents", "pobrane": "Downloads", "obrazy": "Pictures",
        "zdjecia": "Pictures", "muzyka": "Music", "muzyke": "Music",
        "wideo": "Videos", "filmy": "Videos",
    }
    match = re.fullmatch(r"(?:otworz|pokaz)(?: mi)?\s+(.+)", value)
    if match and match.group(1).strip() in folders:
        return {"kind": "open_folder", "folder": folders[match.group(1).strip()]}
    settings_map = {
        "ustawienia ekranu": "display", "ustawienia dzwieku": "sound",
        "ustawienia sieci": "network", "ustawienia bluetooth": "bluetooth",
        "aktualizacje windows": "update", "ustawienia prywatnosci": "privacy",
        "ustawienia pamieci": "storage",
    }
    if value in settings_map:
        return {"kind": "settings", "section": settings_map[value]}
    if value in {"stan systemu", "status komputera", "ile ramu", "ile pamieci", "sprawdz zuzycie pamieci"}:
        return {"kind": "status"}
    reminder = re.search(
        r"(?:przypomnij(?: mi)?|powiadom(?: mnie)?|ustaw przypomnienie)\s+(?:za|po)\s+(\d{1,5})\s+(sekund\w*|minut\w*|godzin\w*)\s*(.*)$",
        value,
    )
    if reminder:
        amount = float(reminder.group(1))
        unit = reminder.group(2)
        delay = amount / 60.0 if unit.startswith("sekund") else amount if unit.startswith("minut") else amount * 60.0
        message = re.sub(r"^(?:o|ze)\s+", "", reminder.group(3).strip(" .,:;")).strip()
        return {"kind": "reminder", "delay_minutes": delay, "message": message or "Czas minął."}
    search_prefix = re.match(r"^(wyszukaj|poszukaj|szukaj w internecie|znajdz w internecie)\s+(.+)$", value)
    if search_prefix:
        return {"kind": "search", "query": search_prefix.group(2).strip()}
    if "pogoda" in value or any(term in value for term in ("kurs walut", "najnowsze wiadomosci", "wiadomosci dzisiaj")):
        return {"kind": "search", "query": prompt.strip()}
    if value in {"pokaz pulpit", "zminimalizuj wszystkie okna"}:
        return {"kind": "show_desktop"}
    return None

def load_settings() -> dict:
    defaults = {"gemini_free_tier_ack": False, "voice_enabled": True, "wake_enabled": True, "autostart": True, "offline_mode": False, "voice_name": PHONON_DEFAULT_VOICE}
    try:
        stored = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(stored, dict):
            defaults.update({k: v for k, v in stored.items() if k in defaults})
            if stored.get("voice_name") == "Paweł":
                defaults["voice_name"] = "Michał"
    except (OSError, json.JSONDecodeError):
        pass
    return defaults

def save_settings(settings: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp = CONFIG_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(CONFIG_PATH)

def _windows_credential_store():
    if os.name != "nt":
        raise RuntimeError("Klucz JARVIS jest przechowywany w Windows Credential Manager.")
    import keyring
    from keyring.backends.Windows import WinVaultKeyring
    backend = keyring.get_keyring()
    if not isinstance(backend, WinVaultKeyring):
        backend = WinVaultKeyring()
        keyring.set_keyring(backend)
    return keyring

def get_api_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    try:
        keyring = _windows_credential_store()
        return keyring.get_password("JARVIS-Windows", "gemini_api_key") or ""
    except Exception:
        return ""

def store_api_key(api_key: str) -> None:
    if not api_key.strip():
        raise ValueError("Klucz API jest pusty.")
    keyring = _windows_credential_store()
    keyring.set_password("JARVIS-Windows", "gemini_api_key", api_key.strip())
    check = keyring.get_password("JARVIS-Windows", "gemini_api_key")
    if check != api_key.strip():
        raise RuntimeError("Windows Credential Manager nie potwierdził bezpiecznego zapisu klucza.")

def delete_api_key() -> None:
    keyring = _windows_credential_store()
    try:
        keyring.delete_password("JARVIS-Windows", "gemini_api_key")
    except keyring.errors.PasswordDeleteError:
        pass

def get_hf_token() -> str:
    try:
        keyring = _windows_credential_store()
        return keyring.get_password("JARVIS-Windows", "phonon_hf_token") or ""
    except Exception:
        return ""

def store_hf_token(token: str) -> None:
    if not token.strip():
        raise ValueError("Token Hugging Face jest pusty.")
    keyring = _windows_credential_store()
    keyring.set_password("JARVIS-Windows", "phonon_hf_token", token.strip())
    if keyring.get_password("JARVIS-Windows", "phonon_hf_token") != token.strip():
        raise RuntimeError("Windows Credential Manager nie potwierdził zapisu tokenu Hugging Face.")

def delete_hf_token() -> None:
    keyring = _windows_credential_store()
    try:
        keyring.delete_password("JARVIS-Windows", "phonon_hf_token")
    except keyring.errors.PasswordDeleteError:
        pass

def set_windows_autostart(enabled: bool) -> None:
    if os.name != "nt":
        return
    import winreg
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    if getattr(sys, "frozen", False):
        command = f'"{sys.executable}" --startup'
    else:
        command = f'"{sys.executable}" "{Path(__file__).resolve()}" --startup'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, "JARVIS", 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, "JARVIS")
            except FileNotFoundError:
                pass

class PhononSpeaker:
    """Naturalny polski TTS Phonon 40M; lokalny i bez chmurowego TTS API."""
    def __init__(self, voice_getter):
        self.voice_getter = voice_getter
        self.tts = None
        self.tts_lock = threading.RLock()
        self.piper_voice = None
        self.last_engine = "Phonon 40M / PL"
        self.last_error = ""

    def _load_phonon(self):
        if self.tts is not None:
            return self.tts
        with self.tts_lock:
            if self.tts is not None:
                return self.tts
            token = get_hf_token()
            if not token:
                raise RuntimeError(
                    "Aby używać naturalnego głosu Phonon, zaakceptuj warunki modelu "
                    "gradium/phonon-40m-pl na Hugging Face i zapisz token HF w Ustawieniach głosu."
                )
            os.environ["HF_TOKEN"] = token
            import ptts
            ptts.set_num_threads(4)
            self.tts = ptts.TTS(PHONON_MODEL, lang="pl", quant="q8")
            available = {str(v).casefold() for v in getattr(self.tts, "voices", [])}
            voice = str(self.voice_getter() or PHONON_DEFAULT_VOICE)
            if available and voice.casefold() not in available:
                # The catalog is accent-insensitive; a first synthesis can fetch the selected voice.
                pass
            return self.tts

    def _speak_phonon(self, text: str):
        import sounddevice as sd
        tts = self._load_phonon()
        voice = str(self.voice_getter() or PHONON_DEFAULT_VOICE)
        pcm = tts.synth(text, voice=voice)
        sd.play(pcm, tts.sample_rate)
        sd.wait()
        self.last_engine = "Phonon 40M / " + voice
        self.last_error = ""

    def _speak_piper_fallback(self, text: str):
        import numpy as np
        import sounddevice as sd
        from piper_tts import PiperVoice, SynthesisConfig
        with self.tts_lock:
            if self.piper_voice is None:
                if not PIPER_VOICE.is_file() or not PIPER_CONFIG.is_file():
                    raise FileNotFoundError("Brakuje awaryjnego głosu Piper.")
                self.piper_voice = PiperVoice.load(str(PIPER_VOICE))
            voice = self.piper_voice
        buffer = io.BytesIO()
        config = SynthesisConfig(length_scale=0.96, noise_scale=0.58, noise_w_scale=0.72, volume=1.0, sentence_silence=0.18)
        with wave.open(buffer, "wb") as target:
            voice.synthesize_wav(text, target, syn_config=config)
        buffer.seek(0)
        with wave.open(buffer, "rb") as wav:
            rate, channels, width = wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
            frames = wav.readframes(wav.getnframes())
        if width != 2:
            raise RuntimeError("Nieobsługiwany format próbek głosu.")
        audio = np.frombuffer(frames, dtype="<i2")
        if channels > 1:
            audio = audio.reshape(-1, channels)
        sd.play(audio, rate)
        sd.wait()
        self.last_engine = "Piper / tryb awaryjny"
    
    def speak(self, text: str) -> None:
        text = re.sub(r"https?://\S+", "adres internetowy", text)
        text = re.sub(r"[*_#]", "", text)
        text = re.sub(r"\s+", " ", text).strip()[:1400]
        if not text:
            return
        try:
            self._speak_phonon(text)
        except Exception as phonon_error:
            self.last_error = str(phonon_error)
            try:
                self._speak_piper_fallback(text)
            except Exception as piper_error:
                raise RuntimeError(
                    "Nie udało się uruchomić głosu Phonon ani awaryjnego Piper. "
                    + str(phonon_error) + " / " + str(piper_error)
                ) from piper_error

    def stop(self):
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass

    def unload(self):
        with self.tts_lock:
            self.tts = None
            self.piper_voice = None
        gc.collect()

class WakeListener:
    """Lokalny, ciągły nasłuch hasła Jarvis. Audio nigdy nie trafia do API."""
    def __init__(self, model_path: Path, on_state, on_wake, on_command, on_error):
        self.model_path = model_path
        self.on_state = on_state
        self.on_wake = on_wake
        self.on_command = on_command
        self.on_error = on_error
        self.running = threading.Event()
        self.enabled = threading.Event()
        self.command_requested = threading.Event()
        self.audio_queue: queue.Queue[bytes] = queue.Queue(maxsize=24)
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            self.enabled.set()
            return
        self.running.set()
        self.enabled.set()
        self.thread = threading.Thread(target=self._run, daemon=True, name="JARVIS-WakeWord")
        self.thread.start()

    def _flush_audio_queue(self):
        try:
            while True:
                self.audio_queue.get_nowait()
        except queue.Empty:
            pass

    def pause(self):
        self.enabled.clear()

    def resume(self):
        if self.running.is_set():
            self.enabled.clear()
            self._flush_audio_queue()
            time.sleep(0.08)
            self._flush_audio_queue()
            self.enabled.set()

    def arm_command(self):
        if self.running.is_set():
            # Drop microphone frames containing JARVIS's own wake acknowledgement.
            self.enabled.clear()
            self._flush_audio_queue()
            time.sleep(0.08)
            self._flush_audio_queue()
            self.command_requested.set()
            self.enabled.set()

    def stop(self):
        self.running.clear()
        self.enabled.clear()
        self.command_requested.clear()

    def _is_wake_word(self, phrase: str) -> bool:
        return bool(re.search(r"\b(jarvis|jarwis|dżarwis|dżarvis)\b", _normal(phrase)))

    def _run(self):
        model = None
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer, SetLogLevel
            SetLogLevel(-1)
            if not self.model_path.is_dir():
                raise FileNotFoundError("Brak lokalnego modelu polskiej mowy Vosk.")
            self.on_state("loading")
            model = Model(str(self.model_path))
            grammar = json.dumps(["jarvis", "jarwis", "dżarwis", "dżarvis", "[unk]"], ensure_ascii=False)
            wake_rec = KaldiRecognizer(model, 16000, grammar)

            def callback(indata, frames, timing, status):
                # Do not queue microphone audio while JARVIS is speaking or processing a turn.
                if not self.running.is_set() or not self.enabled.is_set():
                    return
                try:
                    self.audio_queue.put_nowait(bytes(indata))
                except queue.Full:
                    pass

            with sd.RawInputStream(samplerate=16000, blocksize=4000, device=None, dtype="int16", channels=1, callback=callback):
                self.on_state("ready")
                command_rec = None
                command_deadline = 0.0
                while self.running.is_set():
                    if not self.enabled.is_set():
                        command_rec = None
                        try:
                            while True:
                                self.audio_queue.get_nowait()
                        except queue.Empty:
                            pass
                        time.sleep(0.06)
                        continue

                    if self.command_requested.is_set():
                        self.command_requested.clear()
                        command_rec = KaldiRecognizer(model, 16000)
                        command_deadline = time.monotonic() + 13.0
                        self.on_state("command")

                    try:
                        audio = self.audio_queue.get(timeout=0.35)
                    except queue.Empty:
                        if command_rec is not None and time.monotonic() >= command_deadline:
                            phrase = json.loads(command_rec.FinalResult()).get("text", "").strip()
                            command_rec = None
                            if phrase:
                                self.on_command(phrase)
                            else:
                                self.on_state("ready")
                        continue

                    if command_rec is not None:
                        if command_rec.AcceptWaveform(audio):
                            phrase = json.loads(command_rec.Result()).get("text", "").strip()
                            command_rec = None
                            if phrase:
                                self.on_command(phrase)
                            else:
                                self.on_state("ready")
                        elif time.monotonic() >= command_deadline:
                            phrase = json.loads(command_rec.FinalResult()).get("text", "").strip()
                            command_rec = None
                            if phrase:
                                self.on_command(phrase)
                            else:
                                self.on_state("ready")
                        continue

                    if wake_rec.AcceptWaveform(audio):
                        phrase = json.loads(wake_rec.Result()).get("text", "").strip()
                        if self._is_wake_word(phrase):
                            self.on_state("wake")
                            self.enabled.clear()
                            self.on_wake()
        except Exception as exc:
            if self.running.is_set():
                self.on_error(str(exc))
        finally:
            self.running.clear()
            self.enabled.clear()
            self.command_requested.clear()
            model = None
            gc.collect()

    def join(self, timeout=3.0):
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=timeout)

class JarvisApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = load_settings()
        self.root.title("J.A.R.V.I.S. — Personal Computer Intelligence")
        self.root.geometry("1440x900")
        self.root.minsize(1100, 720)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_background)

        self.speaker = PhononSpeaker(lambda: self.settings.get("voice_name", PHONON_DEFAULT_VOICE))
        self.listener: WakeListener | None = None
        self.tools = JarvisTools(self)
        self.client: GeminiClient | None = None
        self.api_key = get_api_key()
        self.api_ready = False
        self.busy = False
        self.mic_enabled = bool(self.settings.get("wake_enabled", True))
        self.voice_enabled = tk.BooleanVar(value=bool(self.settings.get("voice_enabled", True)))
        self.free_tier_ack = tk.BooleanVar(value=bool(self.settings.get("gemini_free_tier_ack", False)))
        self.offline_mode = tk.BooleanVar(value=bool(self.settings.get("offline_mode", False)))
        self.status_text = tk.StringVar(value="INICJALIZACJA SYSTEMU")
        self.api_status = tk.StringVar(value="BRAK POŁĄCZENIA")
        self.mic_status = tk.StringVar(value="MIKROFON: START")
        self.control_status = tk.StringVar(value="STEROWANIE: WYŁĄCZONE")
        self.ram_status = tk.StringVar(value="RAM JARVIS: —")
        self.pending_attachments: list[dict] = []
        self._closing = False
        self._ram_restart_pending = False
        self._chat_history: list[dict[str, str]] = []
        self._history_loaded = False
        self.reminders: list[dict[str, Any]] = []
        self._reminder_lock = threading.RLock()
        self.notification_log: list[dict[str, str]] = []
        self.cpu_percent = 0.0
        self.ram_usage_mb = 0.0

        self.tray_icon = None
        self.tray_thread = None
        self.fullscreen = True
        self._style()
        self._build_ui()
        self._setup_tray()
        self._load_chat_history()
        self._load_reminders()
        self.root.after(4000, self._reminder_tick)
        if self._chat_history:
            self.add_message("JARVIS", "Witaj ponownie. Jestem gotowy do pracy.")
        else:
            self.add_message("JARVIS", "Dzień dobry, proszę pana. Dodaj bezpłatny klucz Gemini, gdy chcesz prowadzić swobodną rozmowę online. Tryb offline obsługuje lokalne polecenia, przypomnienia i wyszukiwanie bez podsumowania AI. Mikrofon działa lokalnie i nie wysyła nagrań do chmury.")
        self._configure_api()
        self._setup_autostart()
        self._start_wake_listener()
        self._animate_hud()
        self._monitor_memory()
        if "--startup" in sys.argv:
            self.root.after_idle(self.hide_to_background)

    def _style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Jarvis.Horizontal.TProgressbar", troughcolor=PANEL2, background=CYAN, bordercolor=PANEL2, lightcolor=CYAN, darkcolor=CYAN)

    def _button(self, parent, text, command, primary=False, width=None):
        return tk.Button(parent, text=text, command=command, bg=CYAN if primary else PANEL3, fg="#04212B" if primary else TEXT,
                         activebackground="#76F0FF" if primary else "#20506A", activeforeground="#04212B" if primary else TEXT,
                         disabledforeground="#496373", relief="flat", bd=0, cursor="hand2", font=(FONT, 9, "bold"),
                         padx=14, pady=10, width=width)

    def _card(self, parent, title=None):
        card = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        if title:
            tk.Label(card, text=title.upper(), bg=PANEL, fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w", padx=14, pady=(12, 8))
        return card

    def _build_ui(self):
        # Full-screen holographic HUD inspired by the supplied reference.
        self.root.configure(bg=BG)
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-fullscreen", True)
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Escape>", self.leave_fullscreen)

        self.hud_canvas = tk.Canvas(self.root, bg="#020914", highlightthickness=0, bd=0)
        self.hud_canvas.pack(fill="both", expand=True)
        self.hud_canvas.bind("<Configure>", lambda _e: self._draw_hud())

        # Independent communications window; the main HUD stays clean.
        self.chat_window = tk.Toplevel(self.root)
        self.chat_window.title("JARVIS — komunikacja")
        self.chat_window.geometry("760x560")
        self.chat_window.configure(bg=BG)
        self.chat_window.protocol("WM_DELETE_WINDOW", self.chat_window.withdraw)
        chat_top = tk.Frame(self.chat_window, bg=PANEL)
        chat_top.pack(fill="x", padx=12, pady=(12, 6))
        tk.Label(chat_top, text="J.A.R.V.I.S.  /  LOGI KOMUNIKACJI", bg=PANEL, fg=CYAN, font=(FONT, 10, "bold")).pack(side="left")
        tk.Button(chat_top, text="ZAMKNIJ", command=self.chat_window.withdraw, bg=PANEL3, fg=TEXT, relief="flat", padx=12).pack(side="right")
        chat_frame = tk.Frame(self.chat_window, bg=PANEL)
        chat_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        chat_frame.rowconfigure(0, weight=1)
        chat_frame.columnconfigure(0, weight=1)
        self.chat_text = tk.Text(chat_frame, bg="#06111E", fg=TEXT, insertbackground=CYAN, relief="flat", wrap="word",
                                 font=(FONT, 10), padx=14, pady=12, spacing1=5, spacing3=8, state="disabled")
        self.chat_text.grid(row=0, column=0, sticky="nsew")
        chat_scroll = ttk.Scrollbar(chat_frame, orient="vertical", command=self.chat_text.yview)
        chat_scroll.grid(row=0, column=1, sticky="ns")
        self.chat_text.configure(yscrollcommand=chat_scroll.set)
        self.chat_text.tag_configure("jarvis", foreground=CYAN, font=(FONT, 10, "bold"))
        self.chat_text.tag_configure("user", foreground="#C8F6FF", font=(FONT, 10, "bold"))
        self.chat_text.tag_configure("body", foreground=TEXT, font=(FONT, 10))
        self.chat_text.tag_configure("meta", foreground=MUTED, font=(FONT, 8, "italic"))
        self.chat_window.withdraw()

        # Settings are separate from the HUD so the interface remains cinematic.
        self.settings_window = tk.Toplevel(self.root)
        self.settings_window.title("JARVIS — konfiguracja systemu")
        self.settings_window.geometry("560x760")
        self.settings_window.configure(bg=BG)
        self.settings_window.protocol("WM_DELETE_WINDOW", self.settings_window.withdraw)
        settings_shell = tk.Frame(self.settings_window, bg=BG)
        settings_shell.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(settings_shell, text="SYSTEM CONFIGURATION", bg=BG, fg=CYAN, font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(settings_shell, text="Google Gemini Free Tier — bez aktywowania płatności", bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(2, 12))
        api_card = self._card(settings_shell, "Mózg JARVIS / Gemini API")
        api_card.pack(fill="x", pady=(0, 12))
        tk.Label(api_card, text="Klucz API — zapis w Windows Credential Manager", bg=PANEL, fg=MUTED, font=(FONT, 8)).pack(anchor="w", padx=14)
        self.api_entry = tk.Entry(api_card, bg=PANEL2, fg=TEXT, insertbackground=CYAN, relief="flat", show="•", font=(FONT, 10))
        self.api_entry.pack(fill="x", padx=12, pady=7, ipady=8)
        row = tk.Frame(api_card, bg=PANEL)
        row.pack(fill="x", padx=12, pady=(0, 10))
        self._button(row, "ZAPISZ I TESTUJ", self.save_api_key, primary=True).pack(side="left", fill="x", expand=True, padx=(0, 5))
        self._button(row, "USUŃ KLUCZ", self.delete_api_key).pack(side="left", fill="x", expand=True, padx=(5, 0))
        key_link = tk.Label(api_card, text="Utwórz bezpłatny klucz: Google AI Studio ↗", bg=PANEL, fg=CYAN, cursor="hand2", font=(FONT, 8, "underline"))
        key_link.pack(anchor="w", padx=14, pady=(0, 10))
        key_link.bind("<Button-1>", lambda _e: __import__("webbrowser").open("https://aistudio.google.com/apikey"))
        privacy = self._card(settings_shell, "Zasady bezpłatnego API")
        privacy.pack(fill="x", pady=(0, 12))
        tk.Label(privacy, text="Free Tier ma limity i może być niedostępny dla części projektów. Google może wykorzystywać treści do ulepszania usług. JARVIS nie włącza billing i nie przechodzi automatycznie na płatne API.", bg=PANEL, fg=YELLOW, font=(FONT, 8), wraplength=500, justify="left").pack(anchor="w", padx=14, pady=(0, 8))
        tk.Checkbutton(privacy, text="Rozumiem limity, zasady prywatności i zgadzam się na wysyłanie tekstu do Gemini.",
                       variable=self.free_tier_ack, command=self._consent_changed, bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=TEXT, wraplength=500, justify="left", font=(FONT, 8)).pack(anchor="w", padx=10, pady=(0, 10))

        voice_card = self._card(settings_shell, "Naturalny polski głos / Phonon 40M")
        voice_card.pack(fill="x", pady=(0, 12))
        tk.Label(voice_card, text="Wybierz męski głos:", bg=PANEL, fg=MUTED, font=(FONT, 8)).pack(anchor="w", padx=14)
        self.voice_combo = ttk.Combobox(voice_card, values=("Michał", "Łukasz", "Paweł"), state="readonly", font=(FONT, 10))
        self.voice_combo.set(self.settings.get("voice_name", "Paweł"))
        self.voice_combo.pack(fill="x", padx=12, pady=7)
        self.voice_combo.bind("<<ComboboxSelected>>", self._save_voice_name)
        tk.Label(voice_card, text="Domyślnie Michał — niski, spokojny, męski głos. Phonon PL 40M / q8 (~75 MB) działa lokalnie na CPU.",
                 bg=PANEL, fg=GREEN, font=(FONT, 8), wraplength=500, justify="left").pack(anchor="w", padx=14, pady=(0, 8))
        tk.Label(voice_card, text="Pierwsze uruchomienie wymaga zaakceptowania licencji modelu na Hugging Face. Model jest bezpłatny do użytku niekomercyjnego (CC BY-NC 4.0).",
                 bg=PANEL, fg=YELLOW, font=(FONT, 8), wraplength=500, justify="left").pack(anchor="w", padx=14, pady=(0, 8))
        hf_link = tk.Label(voice_card, text="1. Otwórz model i zaakceptuj warunki ↗", bg=PANEL, fg=CYAN, cursor="hand2", font=(FONT, 8, "underline"))
        hf_link.pack(anchor="w", padx=14)
        hf_link.bind("<Button-1>", lambda _e: __import__("webbrowser").open("https://huggingface.co/gradium/phonon-40m-pl"))
        hf_voices_link = tk.Label(voice_card, text="Sprawdź też warunki katalogu głosów ↗", bg=PANEL, fg=CYAN, cursor="hand2", font=(FONT, 8, "underline"))
        hf_voices_link.pack(anchor="w", padx=14, pady=(3, 0))
        hf_voices_link.bind("<Button-1>", lambda _e: __import__("webbrowser").open("https://huggingface.co/gradium/phonon-voices"))
        tk.Label(voice_card, text="2. Wklej token Hugging Face (tylko do pobrania modelu)", bg=PANEL, fg=MUTED, font=(FONT, 8)).pack(anchor="w", padx=14, pady=(8, 0))
        self.hf_token_entry = tk.Entry(voice_card, bg=PANEL2, fg=TEXT, insertbackground=CYAN, relief="flat", show="•", font=(FONT, 9))
        self.hf_token_entry.pack(fill="x", padx=12, pady=7, ipady=8)
        hf_buttons = tk.Frame(voice_card, bg=PANEL)
        hf_buttons.pack(fill="x", padx=12, pady=(0, 10))
        self._button(hf_buttons, "ZAPISZ TOKEN HF", self.save_hf_token, primary=True).pack(side="left", expand=True, fill="x", padx=(0, 5))
        self._button(hf_buttons, "TEST GŁOSU", self.test_voice).pack(side="left", expand=True, fill="x", padx=5)
        self._button(hf_buttons, "USUŃ TOKEN", self.delete_hf_token).pack(side="left", expand=True, fill="x", padx=(5, 0))
        voice_status = tk.Label(voice_card, text="Token zapisany lokalnie w Windows Credential Manager. Audio nie trafia do chmury.",
                                bg=PANEL, fg=MUTED, font=(FONT, 8), wraplength=500, justify="left")
        voice_status.pack(anchor="w", padx=14, pady=(0, 10))

        bottom_settings = tk.Frame(settings_shell, bg=BG)
        bottom_settings.pack(fill="x", side="bottom")
        tk.Checkbutton(bottom_settings, text="Mów odpowiedzi na głos", variable=self.voice_enabled, command=self._save_voice_setting,
                       bg=BG, fg=TEXT, selectcolor=PANEL2, activebackground=BG, activeforeground=TEXT, font=(FONT, 9)).pack(side="left")
        tk.Checkbutton(bottom_settings, text="Tryb offline — nie wysyłaj tekstu do Gemini", variable=self.offline_mode,
                       command=self._save_offline_mode, bg=BG, fg=TEXT, selectcolor=PANEL2,
                       activebackground=BG, activeforeground=TEXT, font=(FONT, 9)).pack(side="left", padx=(14, 0))
        self._button(bottom_settings, "ZAMKNIJ USTAWIENIA", self.settings_window.withdraw).pack(side="right")
        self.settings_window.withdraw()

        # HUD controls are embedded as lightweight canvas widgets.
        self.header_pill = tk.Label(self.root, text="● SYSTEM ONLINE", bg="#061B2B", fg=CYAN, font=(FONT, 8, "bold"), padx=12, pady=7)
        self.header_window = self.hud_canvas.create_window(0, 0, window=self.header_pill, anchor="ne")

        control_frame = tk.Frame(self.root, bg="#071D2B", highlightthickness=1, highlightbackground="#1D6685")
        self.mic_button = self._button(control_frame, "MIKROFON: ON", self.toggle_mic, primary=True)
        self.mic_button.pack(side="left", padx=4, pady=4)
        self.control_button = self._button(control_frame, "STEROWANIE", self.toggle_control)
        self.control_button.pack(side="left", padx=4, pady=4)
        self.left_controls_window = self.hud_canvas.create_window(0, 0, window=control_frame, anchor="nw")

        actions = tk.Frame(self.root, bg="#071D2B", highlightthickness=1, highlightbackground="#1D6685")
        self._button(actions, "USTAWIENIA", self.open_settings).pack(side="left", padx=3, pady=3)
        self._button(actions, "LOGI", self.open_chat_log).pack(side="left", padx=3, pady=3)
        self._button(actions, "ALERTY", self.open_notifications).pack(side="left", padx=3, pady=3)
        self._button(actions, "EKRAN", self.share_screen).pack(side="left", padx=3, pady=3)
        self._button(actions, "ZASOBNIK", self.hide_to_background).pack(side="left", padx=3, pady=3)
        self._button(actions, "WYJŚCIE", self.confirm_exit).pack(side="left", padx=3, pady=3)
        self.right_actions_window = self.hud_canvas.create_window(0, 0, window=actions, anchor="ne")

        composer = tk.Frame(self.root, bg="#071D2B", highlightthickness=1, highlightbackground="#1D6685")
        composer.columnconfigure(0, weight=1)
        self.input = tk.Text(composer, height=2, bg="#0B2A3E", fg=TEXT, insertbackground=CYAN, relief="flat",
                             wrap="word", font=(FONT, 10), padx=12, pady=8)
        self.input.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)
        self.input.bind("<Return>", self._enter_send)
        self._button(composer, "PLIK", self.attach_file).grid(row=0, column=1, padx=3, pady=8)
        self.send_button = self._button(composer, "WYŚLIJ  ➤", self.send_message, primary=True, width=12)
        self.send_button.grid(row=0, column=2, padx=(3, 8), pady=8)
        self.composer_window = self.hud_canvas.create_window(0, 0, window=composer, anchor="s")
        self.hud_canvas.bind("<Configure>", self._on_hud_resize)

        self._chat_history = getattr(self, "_chat_history", [])
        self._hud_phase = 0

    def _status_label(self, parent, label, variable):
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=14, pady=4)
        tk.Label(row, text=label, bg=PANEL, fg=MUTED, font=(FONT, 7, "bold")).pack(side="left")
        tk.Label(row, textvariable=variable, bg=PANEL, fg=CYAN, font=(FONT, 8, "bold")).pack(side="right")

    def _on_hud_resize(self, _event=None):
        self._draw_hud()

    def _draw_hud(self):
        canvas = self.hud_canvas
        canvas.delete("hud")
        width = max(canvas.winfo_width(), 900)
        height = max(canvas.winfo_height(), 600)
        phase = getattr(self, "_hud_phase", 0)
        import math
        from datetime import datetime

        cx, cy = width * 0.51, height * 0.47
        scale = min(width / 1600.0, height / 900.0)
        R = lambda value: max(1, int(value * scale))

        # Subtle frame rails and curved glass edges.
        canvas.create_arc(-width*0.08, -height*0.48, width*1.08, height*0.23,
                          start=190, extent=160, style="arc", outline="#123D5D", width=R(2), tags="hud")
        canvas.create_arc(-width*0.08, height*0.80, width*1.08, height*1.46,
                          start=8, extent=164, style="arc", outline="#123D5D", width=R(2), tags="hud")
        canvas.create_line(20, 50*scale, width-20, 50*scale, fill="#0B3554", width=R(1), tags="hud")
        canvas.create_text(28*scale, 25*scale, text="J.A.R.V.I.S.  /  PERSONAL INTELLIGENCE SYSTEM",
                           anchor="w", fill="#6CB4D5", font=(FONT, max(8, R(9)), "bold"), tags="hud")
        now = datetime.now()
        self._hud_clock_id = canvas.create_text(width-28*scale, 25*scale, text=now.strftime("%H:%M:%S   •   %d.%m.%Y"),
                           anchor="e", fill="#6CB4D5", font=(FONT, max(8, R(9)), "bold"), tags="hud")

        # Centre: animated neural reactor and precision reticles.
        for radius, color, weight in [
            (158, "#0B3658", 1), (144, "#155379", 1), (128, "#1B6C96", 2),
            (111, "#0D4269", 1), (92, "#1C6F9B", 2), (74, "#0E426C", 1),
            (55, "#2A8ABB", 2), (34, "#1F6B96", 1),
        ]:
            rr = R(radius)
            canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr, outline=color, width=R(weight), tags="hud")
        self._hud_arc1 = canvas.create_arc(cx-R(145), cy-R(145), cx+R(145), cy+R(145),
                          start=phase*2 % 360, extent=74, style="arc", outline=CYAN, width=R(2), tags="hud")
        self._hud_arc2 = canvas.create_arc(cx-R(126), cy-R(126), cx+R(126), cy+R(126),
                          start=(-phase*3) % 360, extent=46, style="arc", outline="#3B91C7", width=R(3), tags="hud")
        self._hud_arc3 = canvas.create_arc(cx-R(91), cy-R(91), cx+R(91), cy+R(91),
                          start=(phase*4) % 360, extent=112, style="arc", outline="#4EADE0", width=R(2), tags="hud")
        for i in range(96):
            angle = i * math.tau / 96 + phase * 0.004
            inner = R(151)
            outer = R(161 if i % 4 == 0 else 156)
            x1, y1 = cx+math.cos(angle)*inner, cy+math.sin(angle)*inner
            x2, y2 = cx+math.cos(angle)*outer, cy+math.sin(angle)*outer
            canvas.create_line(x1, y1, x2, y2, fill="#2C87B7" if i % 4 == 0 else "#14486D",
                               width=R(2 if i % 4 == 0 else 1), tags="hud")
        canvas.create_line(cx-R(224), cy, cx+R(224), cy, fill="#154A72", width=R(1), tags="hud")
        canvas.create_line(cx, cy-R(196), cx, cy+R(196), fill="#154A72", width=R(1), tags="hud")
        canvas.create_oval(cx-R(42), cy-R(42), cx+R(42), cy+R(42), fill="#061C31", outline=CYAN, width=R(2), tags="hud")
        canvas.create_oval(cx-R(22), cy-R(22), cx+R(22), cy+R(22), fill="#0C5B83", outline="#70D8F7", width=R(2), tags="hud")
        canvas.create_oval(cx-R(8), cy-R(8), cx+R(8), cy+R(8), fill="#B5F3FF", outline="", tags="hud")
        self._hud_status_id = canvas.create_text(cx, cy+R(188), text=self.status_text.get().upper(),
                           fill=CYAN, font=(FONT, max(8, R(10)), "bold"), tags="hud")
        canvas.create_text(cx, cy-R(185), text="RDZEŃ JARVIS  //  AKTYWNY", fill="#5FAED8",
                           font=(FONT, max(7, R(8)), "bold"), tags="hud")

        # Left: rotary system selector and vertical sensor rail.
        lx, ly, lr = width*0.205, height*0.55, R(112)
        for radius, color in [(112,"#12476C"),(100,"#1C6D9A"),(82,"#0E3D63"),(58,"#1F7DAA"),(34,"#124D78")]:
            rr=R(radius)
            canvas.create_oval(lx-rr,ly-rr,lx+rr,ly+rr,outline=color,width=R(2),tags="hud")
        for i in range(32):
            a=i*math.tau/32
            r1,r2=R(88),R(106 if i%4==0 else 98)
            canvas.create_line(lx+math.cos(a)*r1,ly+math.sin(a)*r1,
                               lx+math.cos(a)*r2,ly+math.sin(a)*r2,
                               fill="#43A6D6" if i%4==0 else "#174E75",width=R(2 if i%4==0 else 1),tags="hud")
        for i in range(6):
            a=(phase*0.015+i*math.tau/6)
            x=lx+math.cos(a)*R(69); y=ly+math.sin(a)*R(69)
            canvas.create_oval(x-R(8),y-R(8),x+R(8),y+R(8),outline="#4FB9E8",width=R(2),tags="hud")
        canvas.create_oval(lx-R(25),ly-R(25),lx+R(25),ly+R(25),fill="#0A2B48",outline=CYAN,width=R(2),tags="hud")
        canvas.create_oval(lx-R(12),ly-R(12),lx+R(12),ly+R(12),fill="#54BDEB",outline="",tags="hud")
        canvas.create_text(lx, ly+R(136), text="MODUŁY SYSTEMU", fill="#66BCE7", font=(FONT,max(7,R(8)),"bold"), tags="hud")
        for idx,label in enumerate(("APLIKACJE","PLIKI","SIEĆ","OKNA","DŹWIĘK")):
            yy=ly-R(74)+idx*R(28)
            tag="module_"+str(idx)
            canvas.create_text(lx-R(172),yy,text=label,anchor="w",fill="#75B4D3",font=(FONT,max(7,R(8))),tags=("hud",tag))
            canvas.create_line(lx-R(111),yy,lx-R(79),yy,fill="#174E74",width=R(1),tags=("hud",tag))
            canvas.tag_bind(tag,"<Button-1>",lambda _e,module=label:self._handle_hud_module(module))
            canvas.tag_bind(tag,"<Enter>",lambda _e:canvas.configure(cursor="hand2"))
            canvas.tag_bind(tag,"<Leave>",lambda _e:canvas.configure(cursor=""))

        # Left edge vertical telemetry bar.
        railx=R(42)
        canvas.create_line(railx,R(105),railx,height-R(130),fill="#1D6792",width=R(2),tags="hud")
        for i in range(17):
            yy=R(105)+i*(height-R(235))/16
            tick=R(28 if i%4==0 else 13)
            canvas.create_line(railx,yy,railx+tick,yy,fill="#2D8FC0" if i%4==0 else "#194D70",width=R(1),tags="hud")
        canvas.create_text(railx+R(40),R(88),text="SENSORS",anchor="w",fill="#5EA6CA",font=(FONT,max(7,R(7))),tags="hud")

        # Right: globe and human-system silhouette.
        gx,gy,gr=width*0.835,height*0.265,R(82)
        canvas.create_oval(gx-gr,gy-gr,gx+gr,gy+gr,outline="#2784B8",width=R(2),tags="hud")
        canvas.create_oval(gx-R(65),gy-R(82),gx+R(65),gy+R(82),outline="#1A628F",width=R(1),tags="hud")
        canvas.create_oval(gx-R(30),gy-R(82),gx+R(30),gy+R(82),outline="#1A628F",width=R(1),tags="hud")
        canvas.create_oval(gx-gr,gy-R(30),gx+gr,gy+R(30),outline="#1A628F",width=R(1),tags="hud")
        canvas.create_line(gx-gr,gy,gx+gr,gy,fill="#1A628F",width=R(1),tags="hud")
        # Stylized continent polygons, decorative only.
        continents=[
            [(-.62,-.18),(-.42,-.45),(-.16,-.50),(-.08,-.28),(-.28,-.12),(-.34,.08),(-.52,.04)],
            [(-.18,.08),(.02,.14),(.12,.42),(-.04,.68),(-.20,.42)],
            [(.12,-.36),(.38,-.50),(.62,-.32),(.50,-.08),(.26,-.04),(.16,.12),(.04,-.08)],
            [(.28,.18),(.48,.12),(.58,.34),(.38,.54),(.24,.38)],
        ]
        for poly in continents:
            pts=[]
            for px,py in poly:
                pts.extend([gx+px*gr,gy+py*gr])
            canvas.create_polygon(*pts,fill="#0E4D78",outline="#2C8FBD",width=R(1),tags="hud")
        canvas.create_text(gx,gy+gr+R(17),text="SIEĆ GLOBALNA",fill="#5CB2DE",font=(FONT,max(7,R(8)),"bold"),tags="hud")

        # Human outline visualizer.
        hx,hy=width*0.835,height*0.59
        canvas.create_oval(hx-R(13),hy-R(64),hx+R(13),hy-R(38),outline="#62C6EC",width=R(2),tags="hud")
        canvas.create_line(hx,hy-R(38),hx,hy+R(24),fill="#62C6EC",width=R(3),tags="hud")
        canvas.create_line(hx,hy-R(22),hx-R(23),hy+R(3),fill="#62C6EC",width=R(2),tags="hud")
        canvas.create_line(hx,hy-R(22),hx+R(23),hy+R(3),fill="#62C6EC",width=R(2),tags="hud")
        canvas.create_line(hx,hy+R(24),hx-R(17),hy+R(65),fill="#62C6EC",width=R(3),tags="hud")
        canvas.create_line(hx,hy+R(24),hx+R(17),hy+R(65),fill="#62C6EC",width=R(3),tags="hud")
        canvas.create_oval(hx-R(31),hy-R(69),hx+R(31),hy+R(69),outline="#164C70",width=R(1),tags="hud")
        canvas.create_text(hx,hy+R(86),text="OPERATOR",fill="#5CAED6",font=(FONT,max(7,R(7)),"bold"),tags="hud")

        # Right-side system nodes.
        nodes=[("NET",.74,.65),("FILES",.79,.74),("AUDIO",.88,.74),("APPS",.93,.65)]
        for label,nx,ny in nodes:
            x,y=width*nx,height*ny
            rr=R(23)
            tag="node_"+label.casefold()
            canvas.create_oval(x-rr,y-rr,x+rr,y+rr,outline="#2686B8",width=R(2),tags=("hud",tag))
            canvas.create_oval(x-R(7),y-R(7),x+R(7),y+R(7),fill="#1E78A8",outline="#65C8EC",width=R(1),tags=("hud",tag))
            canvas.create_text(x,y+R(34),text=label,fill="#69B7DA",font=(FONT,max(6,R(7)),"bold"),tags=("hud",tag))
            canvas.tag_bind(tag,"<Button-1>",lambda _e,module=label:self._handle_hud_module(module))
            canvas.tag_bind(tag,"<Enter>",lambda _e:canvas.configure(cursor="hand2"))
            canvas.tag_bind(tag,"<Leave>",lambda _e:canvas.configure(cursor=""))

        # Bottom telemetry bands like the reference control console.
        by=height-R(108)
        left=width*0.36; right=width*0.66
        canvas.create_rectangle(left,by,right,by+R(62),outline="#1B719F",width=R(1),fill="#061A2B",tags="hud")
        canvas.create_line(left,by+R(20),right,by+R(20),fill="#16527A",width=R(1),tags="hud")
        canvas.create_text(left+R(14),by+R(11),text="MONITOR SYSTEMU",anchor="w",fill="#70C6EA",font=(FONT,max(7,R(8)),"bold"),tags="hud")
        canvas.create_text(left+R(16),by+R(40),text=f"CPU   {getattr(self,'cpu_percent',0):.0f}%     RAM   {self.ram_status.get()}",
                           anchor="w",fill="#91C8E1",font=(FONT,max(7,R(8))),tags="hud")
        canvas.create_text(right-R(14),by+R(40),text=f"API   {self.api_status.get()}    MIC   {self.mic_status.get()}",
                           anchor="e",fill="#91C8E1",font=(FONT,max(7,R(8))),tags="hud")
        canvas.create_oval(cx-R(36),by-R(8),cx+R(36),by+R(64),fill="#061A2B",outline="#2B8EB9",width=R(2),tags="hud")
        canvas.create_oval(cx-R(22),by+R(6),cx+R(22),by+R(50),outline=CYAN,width=R(2),tags="hud")
        for i in range(11):
            x=width*0.28+i*width*0.044
            yy=by+R(75)
            canvas.create_line(x,yy,x,yy-R(6 if i%2==0 else 3),fill="#195A80",width=R(1),tags="hud")
        canvas.create_text(width/2,height-R(15),text="NASŁUCH AKTYWNY  •  LOKALNE WYBUDZANIE  •  INTELIGENCJA CHMUROWA",
                           fill="#3E86AA",font=(FONT,max(7,R(7)),"bold"),tags="hud")

        # Static info panels and live status labels.
        canvas.create_text(width*0.115,height*0.18,text="SYSTEM LOKALNY",anchor="w",fill="#65B6DD",font=(FONT,max(7,R(8)),"bold"),tags="hud")
        canvas.create_text(width*0.115,height*0.21,text="WINDOWS 11  /  i5-13450HX",anchor="w",fill="#7AB8D3",font=(FONT,max(7,R(8))),tags="hud")
        canvas.create_text(width*0.115,height*0.245,text="GŁOS  /  PHONON PL 40M",anchor="w",fill="#7AB8D3",font=(FONT,max(7,R(8))),tags="hud")
        canvas.create_text(width*0.91,height*0.16,text="SIEĆ",anchor="w",fill="#65B6DD",font=(FONT,max(7,R(8)),"bold"),tags="hud")
        canvas.create_text(width*0.91,height*0.19,text="GEMINI / FREE TIER",anchor="w",fill="#7AB8D3",font=(FONT,max(7,R(7))),tags="hud")
        canvas.create_text(width*0.91,height*0.22,text="LOKALNE AUDIO / PRYWATNE",anchor="w",fill="#7AB8D3",font=(FONT,max(6,R(7))),tags="hud")

        # Embed functional controls into the hologram.
        canvas.coords(self.header_window,width-20,58)
        canvas.coords(self.left_controls_window,22,height-R(70))
        canvas.coords(self.right_actions_window,width-22,100)
        canvas.coords(self.composer_window,width*0.50,height-R(58))
        canvas.itemconfigure(self.composer_window,width=int(width*0.62))
        self._hud_phase = (phase+3) % 10000

    def toggle_fullscreen(self, _event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)
        if not self.fullscreen:
            self.root.state("zoomed")
        return "break"

    def leave_fullscreen(self, _event=None):
        self.fullscreen = False
        self.root.attributes("-fullscreen", False)
        self.root.state("zoomed")
        return "break"

    def open_settings(self):
        self.settings_window.deiconify()
        self.settings_window.lift()
        self.settings_window.focus_force()

    def open_chat_log(self):
        self.chat_window.deiconify()
        self.chat_window.lift()
        self.chat_window.focus_force()

    def _save_voice_name(self, _event=None):
        if hasattr(self, "voice_combo"):
            self.settings["voice_name"] = self.voice_combo.get() or PHONON_DEFAULT_VOICE
            save_settings(self.settings)

    def save_hf_token(self):
        token = self.hf_token_entry.get().strip()
        if not token:
            messagebox.showwarning("Brak tokenu", "Wklej token Hugging Face z prawem pobrania modelu Phonon.")
            return
        try:
            store_hf_token(token)
            self.hf_token_entry.delete(0, "end")
            self.speaker.unload()
            messagebox.showinfo("Token zapisany", "Token zapisano w Windows Credential Manager. Przy pierwszym użyciu JARVIS pobierze model Phonon PL 40M i głos.")
            self.add_message("JARVIS", "Token Hugging Face zapisany. Naturalny głos Phonon będzie pobrany przy pierwszej wypowiedzi.")
        except Exception as exc:
            messagebox.showerror("Nie udało się zapisać tokenu", str(exc))

    def delete_hf_token(self):
        if not messagebox.askyesno("Usunąć token Hugging Face?", "JARVIS usunie zapisany token HF. Naturalny głos Phonon nie będzie mógł pobrać modelu, jeśli nie jest już w cache. Czy potwierdzasz?"):
            return
        try:
            delete_hf_token()
            self.speaker.unload()
            messagebox.showinfo("Usunięto", "Token Hugging Face został usunięty.")
        except Exception as exc:
            messagebox.showerror("Błąd", str(exc))

    def test_voice(self):
        self._save_voice_name()
        def work():
            try:
                self.speaker.speak("Dzień dobry. Jestem Jarvis. System głosowy działa poprawnie.")
                result = self.speaker.last_engine
                self.root.after(0, lambda: self.add_message("JARVIS", "Test głosu zakończony: " + result))
            except Exception as exc:
                error = str(exc)
                self.root.after(0, lambda: messagebox.showerror("Test głosu", error))
        threading.Thread(target=work, daemon=True, name="JARVIS-Voice-Test").start()

    def _setup_tray(self):
        if self.tray_icon is not None:
            return
        try:
            import pystray
            from PIL import Image, ImageDraw
            image=Image.new("RGBA",(64,64),(3,12,22,255))
            draw=ImageDraw.Draw(image)
            draw.ellipse((4,4,60,60),outline=(43,180,232,255),width=3)
            draw.ellipse((12,12,52,52),outline=(22,104,151,255),width=2)
            draw.ellipse((25,25,39,39),fill=(160,238,255,255))
            draw.text((21,3),"J",fill=(80,207,242,255))
            menu=pystray.Menu(
                pystray.MenuItem("Pokaż JARVIS",lambda icon,item:self.root.after(0,self.show_from_tray),default=True),
                pystray.MenuItem("Wstrzymaj / wznów nasłuch",lambda icon,item:self.root.after(0,self.toggle_mic)),
                pystray.MenuItem("Otwórz komunikację",lambda icon,item:self.root.after(0,self.open_chat_log)),
                pystray.MenuItem("Zakończ JARVIS",lambda icon,item:self.root.after(0,self._tray_exit)),
            )
            self.tray_icon=pystray.Icon("JARVIS",image,"JARVIS aktywny — nasłuchuje hasła",menu)
            self.tray_thread=threading.Thread(target=self.tray_icon.run,daemon=True,name="JARVIS-Tray")
            self.tray_thread.start()
        except Exception as exc:
            self.tray_icon=None
            self.add_message("JARVIS","Nie udało się uruchomić ikony zasobnika Windows: "+str(exc))

    def show_from_tray(self):
        if self._closing:
            return
        self.root.deiconify()
        self.fullscreen=True
        self.root.attributes("-fullscreen",True)
        self.root.lift()
        self.root.focus_force()
        self._draw_hud()

    def _tray_exit(self):
        self.show_from_tray()
        self.root.after(180, self.confirm_exit)

    def _animate_hud(self):
        if self._closing:
            return
        # Animate only a few existing canvas arcs; do not rebuild hundreds of HUD primitives every frame.
        self._hud_phase = (getattr(self, "_hud_phase", 0) + 2) % 3600
        try:
            phase = self._hud_phase
            self.hud_canvas.itemconfigure(self._hud_arc1, start=(phase * 2) % 360)
            self.hud_canvas.itemconfigure(self._hud_arc2, start=(-phase * 3) % 360)
            self.hud_canvas.itemconfigure(self._hud_arc3, start=(phase * 4) % 360)
            from datetime import datetime
            self.hud_canvas.itemconfigure(self._hud_clock_id, text=datetime.now().strftime("%H:%M:%S   •   %d.%m.%Y"))
            self.hud_canvas.itemconfigure(self._hud_status_id, text=self.status_text.get().upper())
        except (tk.TclError, AttributeError):
            pass
        self.root.after(120, self._animate_hud)

    def add_message(self, speaker: str, message: str, meta: str | None = None):
        def draw():
            if self._closing:
                return
            self.chat_text.configure(state="normal")
            if meta:
                self.chat_text.insert("end", meta + "\n", "meta")
            tag = "user" if speaker.upper() in ("TY", "UŻYTKOWNIK") else "jarvis"
            self.chat_text.insert("end", speaker.upper() + "\n", tag)
            self.chat_text.insert("end", message.strip() + "\n\n", "body")
            self.chat_text.configure(state="disabled")
            self.chat_text.see("end")
            if self._history_loaded and speaker.upper() in ("TY", "JARVIS"):
                self._chat_history.append({"role": "user" if speaker.upper() == "TY" else "jarvis", "text": message.strip()[:5000]})
                self._chat_history = self._chat_history[-30:]
                self._save_chat_history()
        if threading.current_thread() is threading.main_thread():
            draw()
        else:
            self.root.after(0, draw)

    def _save_chat_history(self):
        try:
            import win32crypt
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            plain = json.dumps(self._chat_history[-30:], ensure_ascii=False).encode("utf-8")
            encrypted = win32crypt.CryptProtectData(
                plain, "JARVIS local conversation history", None, None, None, 0
            )
            temp = HISTORY_PATH.with_suffix(".tmp")
            temp.write_bytes(encrypted)
            temp.replace(HISTORY_PATH)
        except Exception:
            # Never write conversation history as plaintext if Windows encryption is unavailable.
            pass

    def _set_status(self, text: str, api: str | None = None, mic: str | None = None):
        if self._closing:
            return
        self.status_text.set(text.upper())
        self.header_pill.configure(text="● " + text.upper())
        if api:
            self.api_status.set(api.upper())
        if mic:
            self.mic_status.set(mic.upper())

    def _configure_api(self):
        if self.api_key and self.settings.get("gemini_free_tier_ack"):
            self.client = GeminiClient(self.api_key)
            self.api_status.set("KLUCZ ZAPISANY / TEST…")
            threading.Thread(target=self._test_api_background, daemon=True).start()
        elif self.api_key:
            self.api_status.set("OCZEKUJE NA ZGODĘ DANYCH")
        else:
            self.api_status.set("BRAK KLUCZA — USTAWIENIA")

    def _test_api_background(self):
        try:
            result = self.client.test_connection() if self.client else ""
            self.root.after(0, lambda: self._api_test_result(True, result))
        except Exception as exc:
            error = str(exc)
            self.root.after(0, lambda: self._api_test_result(False, error))

    def _api_test_result(self, ok: bool, detail: str):
        if ok:
            self.api_ready = True
            self.api_status.set("ONLINE / GEMINI")
            self._set_status("GOTOWY DO PRACY", api="ONLINE / GEMINI")
            self.add_message("JARVIS", "Połączenie z Gemini działa. Jestem gotowy. Powiedz „Jarvis” albo napisz polecenie.")
        else:
            self.api_ready = False
            self.api_status.set("BŁĄD API")
            self._set_status("API NIEDOSTĘPNE", api="BŁĄD API")
            self.add_message("JARVIS", "Test połączenia nie powiódł się: " + detail)

    def save_api_key(self):
        if not self.free_tier_ack.get():
            messagebox.showwarning("Wymagana zgoda", "Przeczytaj informację o darmowym Gemini i zaznacz zgodę na wysyłanie wiadomości tekstowych.")
            return
        key = self.api_entry.get().strip()
        if not key:
            messagebox.showwarning("Brak klucza", "Wklej klucz API utworzony w Google AI Studio.")
            return
        try:
            store_api_key(key)
            self.api_key = key
            self.settings["gemini_free_tier_ack"] = True
            save_settings(self.settings)
            self.client = GeminiClient(key)
            self.api_ready = False
            self.api_status.set("TESTOWANIE…")
            self.add_message("JARVIS", "Klucz zapisany w Menedżerze poświadczeń Windows. Sprawdzam połączenie z darmowym Gemini.")
            threading.Thread(target=self._test_api_background, daemon=True).start()
        except Exception as exc:
            messagebox.showerror("Nie udało się zapisać klucza", str(exc))

    def delete_api_key(self):
        if not messagebox.askyesno(
            "Usunąć klucz API?",
            "Klucz Gemini zostanie usunięty z Windows Credential Manager. JARVIS przestanie łączyć się z API. Czy potwierdzasz?"
        ):
            return
        try:
            if os.environ.get("GEMINI_API_KEY"):
                messagebox.showwarning(
                    "Klucz środowiskowy",
                    "Wykryto GEMINI_API_KEY w zmiennych środowiskowych Windows. Usuń tę zmienną samodzielnie w ustawieniach systemu."
                )
            delete_api_key()
            self.api_key = ""
            self.client = None
            self.api_ready = False
            self.api_entry.delete(0, "end")
            self.api_status.set("KLUCZ USUNIĘTY")
            self.add_message("JARVIS", "Usunąłem zapisany klucz z Windows Credential Manager.")
        except Exception as exc:
            messagebox.showerror("Nie udało się usunąć klucza", str(exc))

    def _consent_changed(self):
        self.settings["gemini_free_tier_ack"] = bool(self.free_tier_ack.get())
        save_settings(self.settings)
        if not self.free_tier_ack.get():
            self.client = None
            self.api_ready = False
            self.api_status.set("ZGODA WYŁĄCZONA")
        elif self.api_key:
            self.client = GeminiClient(self.api_key)
            self.api_status.set("TESTOWANIE…")
            threading.Thread(target=self._test_api_background, daemon=True).start()

    def _setup_autostart(self):
        if self.settings.get("autostart", True):
            try:
                set_windows_autostart(True)
            except Exception:
                pass

    def _save_voice_setting(self):
        self.settings["voice_enabled"] = bool(self.voice_enabled.get())
        save_settings(self.settings)

    def _start_wake_listener(self):
        if not self.mic_enabled or self._closing:
            return
        self.listener = WakeListener(
            VOICE_MODEL,
            on_state=lambda s: self.root.after(0, lambda state=s: self._voice_state(state)),
            on_wake=lambda: self.root.after(0, self._wake_detected),
            on_command=lambda text: self.root.after(0, lambda phrase=text: self._voice_command(phrase)),
            on_error=lambda err: self.root.after(0, lambda error=err: self._voice_error(error)),
        )
        self.listener.start()
        self.mic_status.set("ŁADOWANIE VOSK…")

    def _voice_state(self, state: str):
        mapping = {
            "loading": ("ŁADOWANIE NASŁUCHU", "ŁADOWANIE MODELU"),
            "ready": ("SŁUCHAM HASŁA JARVIS", "ALWAYS-ON"),
            "wake": ("JESTEM, SŁUCHAM", "WYBUDZONY"),
            "command": ("ROZPOZNAJĘ POLECENIE", "SŁUCHAM POLECENIA"),
        }
        status, mic = mapping.get(state, (state.upper(), state.upper()))
        self._set_status(status, mic=mic)

    def _voice_error(self, error: str):
        self.mic_enabled = False
        self.mic_status.set("BŁĄD MIKROFONU")
        self._set_status("MIKROFON NIEDOSTĘPNY", mic="BŁĄD")
        self.add_message("JARVIS", "Nie udało się uruchomić mikrofonu: " + error)

    def _wake_detected(self):
        if self.busy or not self.mic_enabled:
            return
        if self.listener:
            self.listener.pause()
        self._set_status("JARVIS WYBUDZONY", mic="SŁUCHAM POLECENIA")
        def acknowledge():
            try:
                self.speaker.speak("Tak, proszę pana, słucham.")
            except Exception:
                pass
            if self.listener and self.mic_enabled and not self.busy:
                self.listener.arm_command()
        threading.Thread(target=acknowledge, daemon=True).start()

    def _voice_command(self, phrase: str):
        cleaned = phrase.strip()
        if not cleaned:
            if self.listener and self.mic_enabled:
                self.listener.resume()
            return
        self.submit(cleaned, source="voice")

    def toggle_mic(self):
        self.mic_enabled = not self.mic_enabled
        self.settings["wake_enabled"] = self.mic_enabled
        save_settings(self.settings)
        if self.mic_enabled:
            self.mic_button.configure(text="WSTRZYMAJ NASŁUCH")
            if self.listener is None or not self.listener.running.is_set():
                self._start_wake_listener()
            elif self.listener:
                self.listener.resume()
            self.mic_status.set("ALWAYS-ON")
        else:
            self.mic_button.configure(text="WŁĄCZ NASŁUCH")
            if self.listener:
                self.listener.stop()
                self.listener = None
            self.mic_status.set("WSTRZYMANY")
            self._set_status("NASŁUCH WSTRZYMANY", mic="OFF")

    def toggle_control(self):
        if self.tools.control_active():
            self.tools.revoke_control()
            self.control_button.configure(text="ZEZWÓL NA PEŁNE STEROWANIE")
            self.control_status.set("STEROWANIE: WYŁĄCZONE")
            self.add_message("JARVIS", "Sesja sterowania komputerem została wyłączona.")
            return
        approved = messagebox.askyesno(
            "Zezwolić JARVIS-owi na pełne sterowanie?",
            "JARVIS będzie mógł używać myszy, klawiatury, okien i aplikacji aż do ręcznego wyłączenia tej zgody lub zakończenia programu. "
            "Ważne działania (usuwanie, nadpisywanie, instalowanie, wysyłanie, zakupy i płatności) nadal wymagają osobnego potwierdzenia. "
            "Nie omija zabezpieczeń Windows ani okien UAC. Czy zezwalasz?",
        )
        if approved:
            self.tools.grant_control(None)
            self.control_button.configure(text="ZATRZYMAJ STEROWANIE")
            self.control_status.set("STEROWANIE: PEŁNE / AKTYWNE")
            self.add_message("JARVIS", "Pełne sterowanie myszą, klawiaturą i oknami jest aktywne do ręcznego wyłączenia. Ważne operacje nadal wymagają potwierdzenia.")

    def on_control_granted(self):
        if self._closing:
            return
        self.control_button.configure(text="ZATRZYMAJ STEROWANIE")
        self.control_status.set("STEROWANIE: PEŁNE / AKTYWNE")
        self.add_message("JARVIS", "Zgoda zapisana. Pełne sterowanie jest aktywne do ręcznego wyłączenia.")

    def ask_permission(self, title: str, detail: str) -> bool:
        if self._closing:
            return False
        event = threading.Event()
        result = {"approved": False}
        was_hidden = {"value": False}
        def show():
            if self._closing:
                event.set()
                return
            try:
                was_hidden["value"] = self.root.state() == "withdrawn"
                if was_hidden["value"]:
                    self.root.deiconify()
                    self.root.lift()
                    self.root.focus_force()
                result["approved"] = messagebox.askyesno(title, detail, parent=self.root)
            finally:
                if was_hidden["value"] and not self._closing:
                    self.root.withdraw()
                event.set()
        self.root.after(0, show)
        if not event.wait(timeout=180):
            return False
        return bool(result["approved"])

    def _enter_send(self, event):
        if event.state & 0x0001:
            return
        self.send_message()
        return "break"

    def send_message(self):
        prompt = self.input.get("1.0", "end-1c").strip()
        if not prompt and not self.pending_attachments:
            return
        if not prompt:
            prompt = "Przeanalizuj załączone materiały i powiedz, co zawierają."
        self.input.delete("1.0", "end")
        attachments = self.pending_attachments[:]
        self.pending_attachments.clear()
        self.submit(prompt, source="text", attachments=attachments)

    def _save_offline_mode(self):
        self.settings["offline_mode"]=bool(self.offline_mode.get())
        save_settings(self.settings)
        if self.offline_mode.get():
            self.api_status.set("OFFLINE / TEKST LOKALNIE")
            self._set_status("TRYB OFFLINE — BRAK WYSYŁANIA")
            self.add_message("JARVIS","Włączyłem tryb offline, proszę pana. Treść wiadomości nie trafia do Gemini.")
        else:
            self.api_status.set("ONLINE / GEMINI" if self.api_ready else "API NIEDOSTĘPNE")
            self._set_status("GOTOWY DO PRACY" if self.api_ready else "TRYB LOKALNY")
            self.add_message("JARVIS","Tryb online przywrócony, proszę pana.")

    def _run_offline_prompt(self,prompt:str,source:str="text",attachments:list[dict]|None=None):
        if self.busy:
            self.add_message("JARVIS","Kończę poprzednie zadanie, proszę pana.")
            return
        self.busy=True
        if self.listener:
            self.listener.pause()
        self.send_button.configure(state="disabled")
        self.add_message("TY",prompt,meta=("GŁOS / OFFLINE" if source=="voice" else "OFFLINE"))
        voice_on=bool(self.voice_enabled.get())

        def work():
            try:
                if attachments:
                    answer="Załączniki wymagają trybu online. Nie wysłałem ich, proszę pana."
                else:
                    intent=parse_offline_intent(prompt)
                    if not intent:
                        answer=("Jestem w trybie offline, proszę pana. Mogę otwierać programy, strony, foldery i ustawienia Windows, "
                                "sprawdzać zasoby komputera, wyszukiwać w internecie bez podsumowania AI i ustawiać przypomnienia. "
                                "Do swobodnej rozmowy, analizy i wieloetapowego planowania potrzebuję API.")
                    elif intent["kind"]=="reply":
                        answer=intent["text"]
                    elif intent["kind"]=="open_app":
                        answer=self.tools.execute("open_app",{"name":intent["name"]})["result"]
                    elif intent["kind"]=="open_url":
                        answer=self.tools.execute("open_url",{"url":intent["url"]})["result"]
                    elif intent["kind"]=="open_folder":
                        folder=Path.home()/intent["folder"]
                        if not folder.is_dir():
                            raise FileNotFoundError("Nie znaleziono folderu "+str(folder))
                        answer=self.tools.execute("open_folder",{"path":str(folder)})["result"]
                    elif intent["kind"]=="settings":
                        answer=self.tools.execute("open_windows_settings",{"section":intent["section"]})["result"]
                    elif intent["kind"]=="status":
                        import psutil
                        process=psutil.Process(os.getpid())
                        vm=psutil.virtual_memory()
                        cpu=psutil.cpu_percent(interval=0.15)
                        answer=(f"Stan systemu, proszę pana: JARVIS używa {process.memory_info().rss//(1024*1024)} MB RAM. "
                                f"Cały Windows wykorzystuje {vm.percent}% pamięci. Procesor: {cpu:.0f}%.")
                    elif intent["kind"]=="search":
                        from jarvis_core import web_search
                        results=web_search(intent["query"],limit=5)
                        answer="Znalazłem w internecie, proszę pana:\n"+"\n".join(
                            f"{idx+1}. {item['title']}\n{item['url']}\n{item.get('snippet','')}"
                            for idx,item in enumerate(results)
                        )
                    elif intent["kind"]=="reminder":
                        reminder=self.schedule_reminder(intent["delay_minutes"],intent["message"])
                        answer=(f"Przypomnienie ustawione, proszę pana. Powiadomię za "
                                f"{intent['delay_minutes']:g} minut. Identyfikator: {reminder['id']}.")
                    elif intent["kind"]=="show_desktop":
                        answer=self.tools.execute("press_keys",{"keys":["win","d"]})["result"]
                    else:
                        answer="Nie znam jeszcze tej lokalnej komendy, proszę pana."
            except Exception as exc:
                answer="Nie udało mi się wykonać lokalnej komendy: "+str(exc)
            speech_error=None
            if voice_on:
                try:
                    self.speaker.speak(answer)
                except Exception as exc:
                    speech_error=str(exc)
            try:
                self.root.after(0,lambda a=answer,se=speech_error:self._finish(a,se))
            except tk.TclError:
                pass
        threading.Thread(target=work,daemon=True,name="JARVIS-Offline").start()

    def submit(self, prompt: str, source: str = "text", attachments: list[dict] | None = None):
        if self.busy:
            self.add_message("JARVIS", "Kończę poprzednie zadanie. Poczekaj chwilę.")
            return
        if self.offline_mode.get() or not self.client or not self.api_ready:
            self._run_offline_prompt(prompt,source=source,attachments=attachments)
            return
        self.busy = True
        if self.listener:
            self.listener.pause()
        self.send_button.configure(state="disabled")
        self.add_message("TY", prompt, meta=("GŁOS" if source == "voice" else "TEKST"))
        if attachments:
            for attachment in attachments:
                self.add_message("JARVIS", "Załącznik do bieżącego zapytania: " + attachment.get("name", "plik") + " (wysyłany jednorazowo po zgodzie).")
        client = self.client
        voice_on = bool(self.voice_enabled.get())

        def work():
            try:
                answer = client.chat(
                    prompt,
                    self.tools,
                    on_status=lambda text: self.root.after(0, lambda s=text: self._set_status(s)),
                    attachments=attachments,
                )
                speech_error = None
                if voice_on:
                    self.root.after(0, lambda: self._set_status("ODPOWIADAM GŁOSEM"))
                    try:
                        self.speaker.speak(answer)
                    except Exception as exc:
                        speech_error = str(exc)
                self.root.after(0, lambda: self._finish(answer, speech_error))
            except Exception as exc:
                error = str(exc)
                error_answer = "Nie udało mi się dokończyć zadania: " + error
                speech_error = None
                if voice_on:
                    try:
                        self.root.after(0, lambda: self._set_status("INFORMACJA O BŁĘDZIE"))
                        self.speaker.speak(error_answer)
                    except Exception as voice_exc:
                        speech_error = str(voice_exc)
                try:
                    self.root.after(0, lambda a=error_answer, se=speech_error: self._finish(a, se))
                except tk.TclError:
                    pass
        threading.Thread(target=work, daemon=True, name="JARVIS-Agent").start()

    def _finish(self, answer: str, speech_error: str | None = None):
        self.add_message("JARVIS", answer)
        if speech_error:
            self.add_message("JARVIS", "Uwaga: nie udało się odtworzyć odpowiedzi głosowej: " + speech_error)
        self.busy = False
        self.send_button.configure(state="normal")
        self._set_status("GOTOWY DO PRACY" if self.api_ready else "API NIEDOSTĘPNE")
        if self.listener and self.mic_enabled:
            self.listener.resume()

    def attach_file(self):
        path = filedialog.askopenfilename(
            title="Wybierz plik do jednorazowego udostępnienia Gemini",
            filetypes=[
                ("Dokumenty i pliki tekstowe", "*.txt *.md *.py *.json *.csv *.log *.xml *.html *.yaml *.yml *.ini *.pdf *.docx"),
                ("Obrazy", "*.png *.jpg *.jpeg *.webp"),
                ("Wszystkie pliki", "*.*"),
            ],
        )
        if not path:
            return
        target = Path(path)
        if target.stat().st_size > 12_000_000:
            messagebox.showerror("Plik zbyt duży", "Limit pojedynczego załącznika to 12 MB.")
            return
        if not messagebox.askyesno(
            "Wyślij plik do Google Gemini?",
            f"Plik zostanie wysłany do usługi Google Gemini (darmowy poziom może używać treści do ulepszania usług):\n\n{target}\n\nCzy potwierdzasz jednorazowe wysłanie?",
        ):
            return
        try:
            extension = target.suffix.casefold()
            if extension in (".png", ".jpg", ".jpeg", ".webp"):
                from PIL import Image
                image = Image.open(target).convert("RGB")
                image.thumbnail((1800, 1800))
                buf = io.BytesIO()
                image.save(buf, format="JPEG", quality=86)
                item = {"name": target.name, "mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}
            elif extension == ".pdf":
                from pypdf import PdfReader
                reader = PdfReader(str(target))
                text = "\n".join(page.extract_text() or "" for page in reader.pages[:40])
                item = {"name": target.name, "text": text[:100_000], "mime_type": "text/plain"}
            elif extension == ".docx":
                from docx import Document
                doc = Document(str(target))
                text = "\n".join(paragraph.text for paragraph in doc.paragraphs)
                item = {"name": target.name, "text": text[:100_000], "mime_type": "text/plain"}
            else:
                text = target.read_text(encoding="utf-8", errors="replace")
                item = {"name": target.name, "text": text[:100_000], "mime_type": "text/plain"}
            self.pending_attachments.append(item)
            self.add_message("JARVIS", "Dołączono „" + target.name + "”. Plik zostanie wysłany tylko przy następnym zapytaniu.")
        except Exception as exc:
            messagebox.showerror("Nie udało się odczytać pliku", str(exc))

    def share_screen(self):
        if not messagebox.askyesno(
            "Udostępnić ekran Google Gemini?",
            "Zrzut pokaże widoczny ekran i zostanie wysłany do Google Gemini. Zamknij poufne okna, wiadomości i dane logowania. Czy potwierdzasz?",
        ):
            return
        try:
            import pyautogui
            from PIL import Image
            image = pyautogui.screenshot()
            image.thumbnail((1600, 1000))
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=78)
            item = {"name": "Zrzut ekranu", "mime_type": "image/jpeg", "data": base64.b64encode(buffer.getvalue()).decode("ascii")}
            self.submit("Przeanalizuj mój ekran i powiedz, co widzisz. Nie klikaj niczego bez mojego polecenia.", source="screen", attachments=[item])
        except Exception as exc:
            messagebox.showerror("Błąd zrzutu ekranu", str(exc))

    def _monitor_memory(self):
        if self._closing:
            return
        try:
            import psutil
            process = psutil.Process(os.getpid())
            rss = process.memory_info().rss / (1024 * 1024)
            self.cpu_percent = psutil.cpu_percent(interval=None)
            self.ram_status.set(f"{rss:.0f} / 1000 MB")
            if rss > 930 and self.listener and self.listener.running.is_set():
                self.add_message("JARVIS", "Osiągam limit pamięci. Wstrzymuję nasłuch i zwalniam model mowy, aby ograniczyć RAM.")
                self.listener.stop()
                old = self.listener
                self.listener = None
                threading.Thread(target=old.join, daemon=True).start()
                self._ram_restart_pending = True
                self.speaker.unload()
                self.mic_status.set("WSTRZYMANY / RAM")
            elif self._ram_restart_pending and rss < 760 and self.mic_enabled:
                self._ram_restart_pending = False
                self._start_wake_listener()
        except Exception:
            pass
        self.root.after(3000, self._monitor_memory)

    def _load_chat_history(self):
        try:
            import win32crypt
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            encrypted = HISTORY_PATH.read_bytes()
            _description, plain = win32crypt.CryptUnprotectData(encrypted, None, None, None, 0)
            data = json.loads(plain.decode("utf-8"))
            for entry in data[-14:]:
                if isinstance(entry, dict) and entry.get("role") in ("user", "jarvis") and isinstance(entry.get("text"), str):
                    self._chat_history.append(entry)
                    self._insert_history_message("TY" if entry["role"] == "user" else "JARVIS", entry["text"])
        except Exception:
            # History is encrypted with Windows DPAPI. Never fall back to plaintext.
            self._chat_history = []
        finally:
            self._history_loaded = True

    def _insert_history_message(self, speaker: str, message: str):
        self.chat_text.configure(state="normal")
        tag = "user" if speaker == "TY" else "jarvis"
        self.chat_text.insert("end", speaker + "\n", tag)
        self.chat_text.insert("end", message + "\n\n", "body")
        self.chat_text.configure(state="disabled")
        self.chat_text.see("end")

    def hide_to_background(self):
        if self._closing:
            return
        self._setup_tray()
        if self.tray_icon is None:
            messagebox.showwarning(
                "Zasobnik Windows niedostępny",
                "Nie udało się utworzyć ikony JARVIS w zasobniku. Pozostawiam HUD widoczny, abyś nie stracił dostępu do programu."
            )
            return
        self.status_text.set("JARVIS DZIAŁA W TLE")
        try:
            self.header_pill.configure(text="● JARVIS ACTIVE IN BACKGROUND")
            self.tray_icon.title = "JARVIS aktywny — nasłuchuje hasła"
        except Exception:
            pass
        self.root.withdraw()

    def confirm_exit(self):
        if self._closing:
            return
        self.root.deiconify()
        if messagebox.askyesno(
            "Zakończyć JARVIS?",
            "Zatrzymam nasłuch mikrofonu, głos, ikonę zasobnika i wszystkie sesje sterowania. "
            "Po zakończeniu program nie będzie słuchał hasła „Jarvis”, dopóki nie uruchomisz go ponownie. Czy na pewno zakończyć?",
            parent=self.root,
        ):
            self.close()
        else:
            if self.tray_icon is not None:
                self.root.withdraw()
            else:
                self.root.deiconify()
                self.root.lift()

    def notify_user(self,title:str,message:str,speak:bool=False):
        title=str(title or "JARVIS").strip()[:90]
        message=str(message or "").strip()[:700]
        if not message:
            return
        def display():
            if self._closing:
                return
            record={"time":time.strftime("%H:%M:%S"),"title":title,"message":message}
            self.notification_log.append(record)
            self.notification_log=self.notification_log[-80:]
            notified=False
            try:
                if self.tray_icon is not None:
                    self.tray_icon.notify(message,title)
                    notified=True
            except Exception:
                pass
            if not notified:
                try:
                    popup=tk.Toplevel(self.root)
                    popup.title(title)
                    popup.configure(bg=PANEL)
                    popup.attributes("-topmost",True)
                    popup.geometry("420x130")
                    tk.Label(popup,text=title,bg=PANEL,fg=CYAN,font=(FONT,11,"bold")).pack(anchor="w",padx=14,pady=(12,4))
                    tk.Label(popup,text=message,bg=PANEL,fg=TEXT,font=(FONT,9),wraplength=390,justify="left").pack(anchor="w",padx=14,pady=(0,10))
                    popup.after(9000,popup.destroy)
                except Exception:
                    try:
                        self.root.bell()
                    except Exception:
                        pass
            self.add_message("JARVIS",f"Powiadomienie — {title}: {message}")
            if speak and self.voice_enabled.get() and not self.busy:
                threading.Thread(target=self._speak_notification,args=(f"Proszę pana, {message}",),daemon=True,name="JARVIS-Notification").start()
        if threading.current_thread() is threading.main_thread():
            display()
        else:
            try:
                self.root.after(0,display)
            except tk.TclError:
                pass

    def _speak_notification(self,text):
        listener=self.listener
        if listener and self.mic_enabled:
            listener.pause()
        try:
            self.speaker.speak(text)
        except Exception:
            pass
        finally:
            if listener and self.mic_enabled and self.listener is listener:
                listener.resume()

    def schedule_reminder(self,delay_minutes:float,message:str):
        delay=float(delay_minutes)
        text=str(message or "").strip()[:500]
        if not text:
            raise ValueError("Treść przypomnienia jest pusta.")
        if delay<0.1 or delay>43200:
            raise ValueError("Przypomnienie musi być ustawione od 6 sekund do 30 dni.")
        reminder={"id":uuid.uuid4().hex[:8],"due_at":time.time()+delay*60.0,"message":text}
        with self._reminder_lock:
            self.reminders.append(reminder)
            self._save_reminders()
        return {"id":reminder["id"],
                "due_at_local":time.strftime("%Y-%m-%d %H:%M:%S",time.localtime(reminder["due_at"])),
                "message":text}

    def list_reminders(self):
        with self._reminder_lock:
            return [{"id":x["id"],"due_at_local":time.strftime("%Y-%m-%d %H:%M:%S",time.localtime(x["due_at"])),"message":x["message"]}
                    for x in sorted(self.reminders,key=lambda item:item["due_at"])]

    def cancel_reminder(self,reminder_id:str):
        with self._reminder_lock:
            before=len(self.reminders)
            self.reminders=[item for item in self.reminders if item.get("id")!=reminder_id]
            changed=len(self.reminders)!=before
            if changed:
                self._save_reminders()
            return changed

    def _save_reminders(self):
        import win32crypt
        DATA_DIR.mkdir(parents=True,exist_ok=True)
        plain=json.dumps(self.reminders,ensure_ascii=False).encode("utf-8")
        encrypted=win32crypt.CryptProtectData(plain,"JARVIS reminders",None,None,None,0)
        temp=REMINDERS_PATH.with_suffix(".tmp")
        temp.write_bytes(encrypted)
        temp.replace(REMINDERS_PATH)

    def _load_reminders(self):
        try:
            import win32crypt
            encrypted=REMINDERS_PATH.read_bytes()
            _description,plain=win32crypt.CryptUnprotectData(encrypted,None,None,None,0)
            data=json.loads(plain.decode("utf-8"))
            if isinstance(data,list):
                now=time.time()
                self.reminders=[item for item in data
                                if isinstance(item,dict) and item.get("id") and item.get("message")
                                and isinstance(item.get("due_at"),(int,float)) and item["due_at"]>now-60][:200]
        except Exception:
            self.reminders=[]

    def _reminder_tick(self):
        if self._closing:
            return
        due=[]
        with self._reminder_lock:
            now=time.time()
            due=[item for item in self.reminders if item["due_at"]<=now]
            if due:
                due_ids={item["id"] for item in due}
                self.reminders=[item for item in self.reminders if item["id"] not in due_ids]
                try:
                    self._save_reminders()
                except Exception as exc:
                    self.add_message("JARVIS","Nie mogłem zapisać stanu przypomnień: "+str(exc))
        for item in due:
            self.notify_user("Przypomnienie",item["message"],speak=True)
        try:
            self.root.after(4000,self._reminder_tick)
        except tk.TclError:
            pass

    def open_notifications(self):
        window=tk.Toplevel(self.root)
        window.title("JARVIS — powiadomienia")
        window.geometry("600x520")
        window.configure(bg=BG)
        top=tk.Frame(window,bg=PANEL)
        top.pack(fill="x",padx=12,pady=12)
        tk.Label(top,text="CENTRUM POWIADOMIEŃ",bg=PANEL,fg=CYAN,font=(FONT,11,"bold")).pack(side="left",padx=12,pady=10)
        text=tk.Text(window,bg="#06111E",fg=TEXT,relief="flat",wrap="word",font=(FONT,9),padx=12,pady=12)
        text.pack(fill="both",expand=True,padx=12,pady=(0,12))
        reminders=self.list_reminders()
        text.insert("end","ZAPLANOWANE PRZYPOMNIENIA\n")
        if reminders:
            for item in reminders:
                text.insert("end",f"• {item['due_at_local']} [{item['id']}] {item['message']}\n")
        else:
            text.insert("end","Brak zaplanowanych przypomnień.\n")
        text.insert("end","\nOSTATNIE POWIADOMIENIA\n")
        for item in reversed(self.notification_log[-40:]):
            text.insert("end",f"• {item['time']} {item['title']}: {item['message']}\n")
        text.configure(state="disabled")

    def _handle_hud_module(self,label:str):
        module=_normal(label)
        if module in {"aplikacje","apps"}:
            self.show_app_launcher()
        elif module in {"pliki","files"}:
            folder=filedialog.askdirectory(title="Wybierz folder")
            if folder:
                try:
                    os.startfile(folder)
                except Exception as exc:
                    messagebox.showerror("Folder",str(exc))
        elif module in {"siec","web","net"}:
            self.open_chat_log()
            self.input.focus_force()
            self.input.insert("end","Wyszukaj w internecie: ")
        elif module in {"okna","windows"}:
            try:
                self.tools.execute("open_windows_settings",{"section":"system"})
            except Exception as exc:
                messagebox.showerror("Ustawienia Windows",str(exc))
        elif module in {"dzwiek","audio"}:
            self.toggle_mic()

    def show_app_launcher(self):
        window=tk.Toplevel(self.root)
        window.title("JARVIS — aplikacje")
        window.geometry("430x360")
        window.configure(bg=BG)
        tk.Label(window,text="SZYBKIE URUCHAMIANIE",bg=BG,fg=CYAN,font=(FONT,12,"bold")).pack(anchor="w",padx=18,pady=18)
        grid=tk.Frame(window,bg=BG)
        grid.pack(fill="both",expand=True,padx=12,pady=(0,12))
        apps=["Chrome","Edge","Firefox","Notatnik","Kalkulator","Paint","Eksplorator","Steam","Spotify"]
        for idx,name in enumerate(apps):
            self._button(grid,name,lambda app=name:self._launch_app_from_hud(app)).grid(row=idx//3,column=idx%3,padx=5,pady=5,sticky="nsew")
        for col in range(3):
            grid.columnconfigure(col,weight=1)
        for row in range(3):
            grid.rowconfigure(row,weight=1)

    def _launch_app_from_hud(self,name):
        try:
            result=self.tools.execute("open_app",{"name":name})
            self.add_message("JARVIS",result["result"])
        except Exception as exc:
            messagebox.showerror("Uruchamianie programu",str(exc))

    def close(self):
        self._closing = True
        if self.listener:
            self.listener.stop()
            self.listener.join(2)
        self.speaker.stop()
        self.tools.revoke_control()
        try:
            if self.tray_icon:
                self.tray_icon.stop()
                self.tray_icon = None
        except Exception:
            pass
        self.root.destroy()

def self_test():
    from jarvis_core import (
        GeminiClient, function_declarations, _parse_ddg, _validate_public_url
    )
    declarations = function_declarations()
    names = {item["name"] for item in declarations}
    required = {
        "web_search", "read_webpage", "open_app", "browser_action",
        "mouse_move", "mouse_click", "type_text", "capture_screen",
        "read_text_file", "create_text_file", "create_directory", "open_folder",
        "copy_file", "move_file", "delete_file", "mouse_drag",
        "install_app", "list_windows", "focus_window", "inspect_window",
        "uia_click", "uia_set_value", "window_action",
        "open_file", "media_control", "computer_power",
        "copy_folder", "move_folder", "delete_folder", "rename_path",
        "notify_user", "schedule_reminder", "list_reminders", "cancel_reminder",
    }
    assert required.issubset(names)
    assert API_MODEL == "gemini-3.8-flash"
    assert _normal("JARVIS") == "jarvis"
    assert re.search(r"\b(jarvis|jarwis)\b", _normal("Jarvis"))
    assert len(declarations) >= 32
    assert parse_offline_intent("otwórz kalkulator") == {"kind": "open_app", "name": "Kalkulator"}
    assert parse_offline_intent("otwórz dokumenty") == {"kind": "open_folder", "folder": "Documents"}
    offline_reminder=parse_offline_intent("przypomnij mi za 5 minut o herbacie")
    assert offline_reminder and offline_reminder["kind"]=="reminder"
    assert offline_reminder["delay_minutes"]==5
    assert offline_reminder["message"]=="herbacie"

    parsed = _parse_ddg(
        '<a class="result__a" href="https://example.com/a">Wynik <b>pierwszy</b></a>'
        '<div class="result__snippet">Opis <b>strony</b></div>'
    )
    assert parsed and parsed[0]["url"] == "https://example.com/a"
    assert "pierwszy" in parsed[0]["title"]

    try:
        _validate_public_url("http://127.0.0.1/private")
    except ValueError:
        pass
    else:
        raise AssertionError("Private URL must be blocked")

    class FakeTools:
        def execute(self, name, args):
            assert name == "web_search"
            assert args["query"] == "test jarvis"
            return {"result": '[{"title":"Test","url":"https://example.com"}]'}

    fake_responses = [
        {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "web_search", "id": "test-search-1", "args": {"query": "test jarvis"}}}
        ]}}]},
        {"candidates": [{"content": {"role": "model", "parts": [
            {"text": "Znalazłem wynik testowy."}
        ]}}]},
    ]
    search_bodies = []
    client = GeminiClient("test-key")
    def fake_search_post(body):
        search_bodies.append(body)
        return fake_responses.pop(0)
    client._post = fake_search_post
    answer = client.chat("Wyszukaj test jarvis", FakeTools())
    assert answer == "Znalazłem wynik testowy."
    assert search_bodies[1]["contents"][-1]["parts"][0]["functionResponse"]["id"] == "test-search-1"
    assert not fake_responses

    class FakeScreenTools:
        def execute(self, name, args):
            assert name == "capture_screen"
            return {
                "result": "Zrzut ekranu zatwierdzony przez użytkownika.",
                "attachment": {"mime_type": "image/jpeg", "data": "dGVzdA=="},
            }

    screenshot_responses = [
        {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "capture_screen", "id": "screen-test-1", "args": {"purpose": "test ekranu"}}}
        ]}}]},
        {"candidates": [{"content": {"role": "model", "parts": [
            {"text": "Widzę testowy ekran."}
        ]}}]},
    ]
    sent_bodies = []
    screen_client = GeminiClient("test-key")
    def fake_screen_post(body):
        sent_bodies.append(body)
        return screenshot_responses.pop(0)
    screen_client._post = fake_screen_post
    screen_answer = screen_client.chat("Co jest na ekranie?", FakeScreenTools())
    assert screen_answer == "Widzę testowy ekran."
    sent_contents = sent_bodies[1]["contents"]
    assert sent_contents[-1]["role"] == "user"
    assert any("inlineData" in part for part in sent_contents[-1]["parts"])
    assert any("functionResponse" in part for part in sent_contents[-2]["parts"])
    assert sent_contents[-2]["parts"][0]["functionResponse"]["id"] == "screen-test-1"
    assert not screenshot_responses
    print("JARVIS_SELF_TEST_OK")

def keyring_test():
    import keyring
    from keyring.backends.Windows import WinVaultKeyring
    keyring.set_keyring(WinVaultKeyring())
    service = "JARVIS-CI-TEST"
    username = "credential-roundtrip"
    value = "jarvis-ci-keyring-roundtrip"
    keyring.set_password(service, username, value)
    if keyring.get_password(service, username) != value:
        raise RuntimeError("Windows Credential Manager nie zwrócił zapisanego testowego sekretu.")
    keyring.delete_password(service, username)
    (APP_DIR / "JARVIS_KEYRING_TEST_OK.txt").write_text("OK", encoding="utf-8")

def voice_test():
    output = APP_DIR / "JARVIS_VOICE_TEST.wav"
    text = "Dzień dobry. Jestem Jarvis. W czym mogę pomóc?"
    # In CI there is no Hugging Face consent token, so verify the small offline fallback.
    # The Phonon runtime is import-checked separately; users enable its gated Polish checkpoint in Settings.
    import ptts
    from piper_tts import PiperVoice, SynthesisConfig
    if os.environ.get("HF_TOKEN"):
        speaker = PhononSpeaker(lambda: "Michał")
        tts = speaker._load_phonon()
        tts.save(str(output), text, voice="Michał")
    else:
        voice = PiperVoice.load(str(PIPER_VOICE))
        with wave.open(str(output), "wb") as wav:
            voice.synthesize_wav(text, wav, syn_config=SynthesisConfig())
    data = output.read_bytes()
    if len(data) < 1000 or data[:4] != b"RIFF":
        raise RuntimeError("Syntezator nie wygenerował prawidłowego WAV.")
    (APP_DIR / "JARVIS_VOICE_TEST_OK.txt").write_text("OK", encoding="utf-8")

def phonon_test():
    token = get_hf_token()
    if not token:
        (APP_DIR / "JARVIS_PHONON_TEST_SKIPPED.txt").write_text(
            "Wymagany token Hugging Face i akceptacja licencji modelu.", encoding="utf-8"
        )
        return
    speaker = PhononSpeaker(lambda: "Paweł")
    output = APP_DIR / "JARVIS_PHONON_TEST.wav"
    try:
        import ptts
        tts = speaker._load_phonon()
        tts.save(str(output), "Cześć. Jestem Jarvis. System głosowy działa.", voice="Paweł")
        data = output.read_bytes()
        if len(data) < 1000 or data[:4] != b"RIFF":
            raise RuntimeError("Phonon nie wygenerował prawidłowego WAV.")
        (APP_DIR / "JARVIS_PHONON_TEST_OK.txt").write_text("OK", encoding="utf-8")
    finally:
        try:
            output.unlink(missing_ok=True)
        except OSError:
            pass


def wake_test():
    from vosk import Model, KaldiRecognizer, SetLogLevel
    SetLogLevel(-1)
    model = Model(str(VOICE_MODEL))
    grammar = json.dumps(["jarvis", "jarwis", "dżarwis", "[unk]"], ensure_ascii=False)
    recognizer = KaldiRecognizer(model, 16000, grammar)
    assert recognizer is not None
    del recognizer, model
    gc.collect()
    (APP_DIR / "JARVIS_WAKE_TEST_OK.txt").write_text("OK", encoding="utf-8")

if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    elif "--keyring-test" in sys.argv:
        keyring_test()
    elif "--voice-test" in sys.argv:
        voice_test()
    elif "--phonon-test" in sys.argv:
        phonon_test()
    elif "--wake-test" in sys.argv:
        wake_test()
    elif "--smoke" in sys.argv:
        assert API_MODEL == "gemini-3.8-flash"
        assert len(function_declarations()) >= 16
        (APP_DIR / "JARVIS_SMOKE_OK.txt").write_text("OK", encoding="utf-8")
    else:
        root = tk.Tk()
        app = JarvisApp(root)
        root.mainloop()
