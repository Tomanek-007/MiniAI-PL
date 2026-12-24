# JARVIS — Windows 11 personal computer assistant

Cloud-powered Polish voice assistant for Windows 11. The local client handles wake-word detection, Polish speech recognition, male Polish speech synthesis, the HUD, and computer automation. The AI brain uses Google Gemini 3.8 Flash through the Gemini Developer API.

## What it does

- Always-on local wake word JARVIS (Polish Vosk model). Audio is processed on the PC and is not uploaded to Gemini.
- Local Polish male voice (Piper Darkman medium). Replies are spoken on the PC; no paid speech API.
- Gemini 3.8 Flash as the cloud reasoning engine. It uses function calling to plan multi-step computer tasks.
- Internet search via Bing RSS; results are returned to Gemini for summarization.
- Windows app launching, Start Menu shortcut discovery, Settings navigation, browser navigation and tab controls.
- Mouse, keyboard and window focus through a time-limited control session.
- File reading, creating, moving and sending to Recycle Bin. File reads and every sensitive file operation require confirmation.
- Screenshot and selected file upload to Gemini only after a separate consent dialog.
- Installer through Windows Package Manager (winget) only after confirming the exact package ID.
- Windows autostart, local conversation history and RAM monitoring.

## Configure the free API

1. Open Google AI Studio: https://aistudio.google.com/apikey
2. Create a Gemini API key on the Free Tier.
3. Start JARVIS and paste the key into the right-hand panel.
4. Read and accept the Free Tier data-use notice, then choose Save and test API.

The key is stored using Windows Credential Manager via Python keyring. It is never committed to this repository or written into the JARVIS settings JSON. The app does not enable billing and is configured to call gemini-3.8-flash.

Free API is not unlimited. Google applies project-specific request/token limits, and availability can vary. When quotas are reached, JARVIS reports the error and waits for quota reset; it does not switch to a paid provider or silently charge the user.

Google's Free Tier may use submitted prompts and responses to improve its products. Do not send passwords, account recovery codes, payment details, confidential work data or other secrets. The app requires explicit acknowledgement before enabling the Gemini connection. Files and screenshots are never uploaded automatically: each one has its own confirmation dialog.

## Privacy and permissions

- Wake-word detection and speech recognition run locally on the PC.
- The transcribed request text is sent to Gemini because the AI brain is cloud-based.
- A screenshot is sent only after the user presses Share screen or accepts the agent's screenshot prompt.
- Files and folder listings are sent only after a separate consent dialog. File and screenshot contents are not saved to chat history.
- The API key is stored in Windows Credential Manager, with a button in the GUI to delete it.
- Local chat history is encrypted with Windows DPAPI for the current Windows user; if encryption is unavailable, the app does not fall back to plaintext.
- Mouse and keyboard control is disabled by default. The user must explicitly enable a 15-minute control session; a tool can request this consent when needed. High-impact actions (install, move, overwrite, Recycle Bin) still require separate confirmation.
- The app does not expose arbitrary shell/PowerShell execution to the model. It uses a fixed set of typed tools instead.

## RAM target

There is no local large language model. Vosk is used for always-on wake-word detection and speech recognition, Piper is loaded for speech playback, and Gemini runs in the cloud. The app displays its own process RAM use and stops the wake-word listener if it approaches 930 MB, releasing the Vosk model; it restarts listening after memory drops. The 1 GB value is a monitored soft target, not a hard Windows process memory limit. Actual use depends on drivers, Windows, Python package versions, screen size and other loaded modules.

## Build from source

Requirements: Windows x64, Python 3.11, MSVC Build Tools.

Install dependencies with pip from requirements.txt. Then run the JARVIS self-test, voice-test, wake-test, and finally start main.py.

GitHub Actions builds a portable JARVIS folder containing JARVIS.exe, Vosk and Piper data. Extract the complete ZIP and run JARVIS.exe; do not move the EXE out of its folder.

## Supported actions and limits

JARVIS can interact with visible desktop applications using mouse/keyboard automation and Windows UI Automation. Not every app exposes controls to Windows UI Automation; protected login dialogs, elevated UAC prompts and some games may not be automatable. The assistant does not bypass those protections. For safety, the app has no arbitrary shell-execution tool.
