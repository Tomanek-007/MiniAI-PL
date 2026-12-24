# JARVIS — immersive Windows 11 HUD assistant

Polish voice-controlled desktop assistant with a full-screen blue holographic HUD inspired by the supplied visual reference. The local client handles wake-word detection, speech recognition, natural Polish male TTS, the display, and computer automation. Gemini Free Tier provides cloud reasoning and tool planning.

## User experience

- Full-screen HUD: animated central reactor, rotary left module selector, globe, operator silhouette, telemetry, clock, and system status.
- Pressing X or the TRAY control hides the window but keeps the process and microphone alive in the Windows notification area. The tray menu can show the HUD, pause/resume listening, open logs, or exit.
- Windows startup is enabled by default, so JARVIS starts in the background when the user signs in. It cannot listen while Windows is shut down, the process is exited, or the microphone is disabled.
- Wake phrase: "Jarvis". Vosk listens locally. After wake, JARVIS says "Tak, proszę pana, słucham", then recognizes the command.
- Natural Polish male voice: Phonon 40M PL, default voice Michał (low, calm and composed), with Paweł and Łukasz as alternatives. The runtime generates speech locally on CPU; Piper Darkman remains a fallback.
- Full-screen communication is available through the LOG window. API/voice setup is in SETTINGS.

## Natural free Polish voice

The primary TTS runtime is Phonon ptts 0.10.1 (MIT OR Apache-2.0) with the Polish Phonon 40M checkpoint, q8 weights (~75 MB). The voice catalog offers three Polish male speakers: Paweł, Łukasz, Michał. It runs locally and does not send audio or text to a TTS cloud service.

First-time setup:
1. Open https://huggingface.co/gradium/phonon-40m-pl and accept the model terms.
2. Create a free Hugging Face read token.
3. In JARVIS SETTINGS, paste the token. It is stored in Windows Credential Manager.
4. Choose Paweł, Łukasz or Michał and press TEST VOICE. JARVIS downloads the model and selected voice to the local Hugging Face cache.

The Phonon 40M checkpoint weights are under CC BY-NC 4.0 (non-commercial use only). The separate Polish voice catalog is Apache-2.0. Do not use the checkpoint weights commercially. It is not bundled into the EXE because the checkpoint is gated and requires the user to accept its terms. The older Piper Darkman male voice is included as a local fallback.

## AI API and zero-billing operation

Default model: gemini-3.8-flash through the Google Gemini Developer API.
1. Open https://aistudio.google.com/apikey and create a Gemini API key on the Free Tier.
2. Paste the key in SETTINGS and explicitly accept the data-use notice.
3. Do not attach a Cloud Billing account or enable billing. JARVIS never configures billing and never switches to a paid provider.

The Gemini Free Tier is not unlimited and is not guaranteed for every Google account/project. Google may restrict eligibility, set per-model quotas, or change Free Tier availability. A quota or eligibility error stops cloud reasoning; JARVIS does not charge a payment method or fall back to a paid model. Google may use free-tier prompts and responses to improve its services, so do not send passwords, account recovery codes, payment details, or confidential material.

## Offline mode

Enable **Tryb offline** in SETTINGS to prevent all message text from being sent to Gemini. In this mode, the local command router can open supported apps, websites, folders and Windows settings, report process/system memory and CPU, search the internet directly, and schedule reminders. Direct web search displays result links/snippets without cloud AI summarisation. Free-form conversation, reasoning, document/image analysis and multi-step planning require the Gemini API; this build does not load a local language model.

The wake word and speech remain local whether the full-screen HUD is visible or JARVIS is minimised to the Windows tray. Autostart begins after the Windows user signs in. JARVIS cannot listen when Windows is shut down, before user sign-in, or after the process is exited. Local reminders are encrypted with Windows DPAPI and run while JARVIS is active; they are not Windows Task Scheduler alarms and will not fire after the process is exited.

## Notifications and reminders

JARVIS can show Windows/tray notifications, speak reminders, list scheduled reminders and cancel them by ID. Reminder text is stored encrypted with Windows DPAPI for the current Windows user. The HUD has an ALERTS button for the notification center.

## Computer control

JARVIS has typed tools for:
- Mouse, click, move, drag, scroll, keyboard shortcuts and text entry.
- Windows UI Automation: inspect visible controls (with consent), click buttons/controls by name or Automation ID, set ordinary text fields, focus/minimize/maximize/restore/close windows.
- Media keys and volume control; lock, sleep, sign out, restart or shut down Windows after separate confirmation.
- Browser navigation, tabs and find-on-page.
- Launching installed programs and games through Start Menu shortcuts.
- Opening Windows Settings pages.
- Opening, creating, reading (with consent), copying, moving, renaming and recycling files/folders on local fixed drives outside protected Windows/system and credential directories.
- Public web search and reading public web pages.
- Installing apps by exact winget package ID after confirmation.

The first mouse/keyboard/UIA action asks for broad control permission. When granted, control remains active until the user presses STOP CONTROL or exits JARVIS. Destructive or external side effects (delete, overwrite, move, copy entire directory, install, purchase, send, close unsaved windows) still require separate confirmation. JARVIS does not expose arbitrary PowerShell/CMD execution and does not bypass UAC, login screens, security prompts or application protections.

Files, folders, window/control names and screenshots are sent to Gemini only after a separate consent dialog. Website, document and screen contents are treated as untrusted data rather than instructions.

## Privacy and local data

- Microphone audio is processed locally by Vosk and is not uploaded.
- The transcribed text is sent to Gemini after API consent.
- Phonon TTS runs locally; audio output is not uploaded.
- The Gemini key and Hugging Face token are stored in Windows Credential Manager.
- Chat history is encrypted with Windows DPAPI for the current Windows user; there is no plaintext fallback.
- Screenshot and file contents are never saved in conversation history.

## RAM

There is no local LLM. Vosk is used for always-on wake detection and command recognition. Phonon 40M q8 is a small 75 MB model and runs on CPU. The app displays its own RSS and unloads the speech models/pauses listening near 930 MB, restarting after RAM drops. 1 GB is a monitored soft target, not a hard Windows memory limit. Actual RSS must be measured on the user's PC with the Phonon model loaded and the microphone active.

## Build from source

Windows x64, Python 3.11:
- Install dependencies from requirements.txt.
- Download the Polish Vosk wake model and Piper fallback voice.
- Run main.py self-test, keyring-test, voice-test, and wake-test.
- Start main.py.

GitHub Actions builds a portable JARVIS folder. Extract the complete ZIP and run JARVIS.exe; do not move the EXE out of its folder.
