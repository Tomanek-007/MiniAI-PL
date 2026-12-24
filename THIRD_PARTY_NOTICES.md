# JARVIS — third-party notices

- JARVIS application code: GPL-3.0-or-later (see LICENSE).
- Google Gemini Developer API: cloud service, not bundled. Default model: gemini-3.8-flash. User-supplied key is stored in Windows Credential Manager. Free Tier quotas and data-use terms apply.
- Vosk API and vosk-model-small-pl-0.22: Apache License 2.0. https://github.com/alphacep/vosk-api and https://alphacephei.com/vosk/models
- Phonon Python/Rust runtime (ptts): MIT OR Apache-2.0. https://github.com/gradium-ai/xn-ptts
- Phonon Polish 40M checkpoint (gradium/phonon-40m-pl): CC BY-NC 4.0; weights are downloaded by the user after accepting Hugging Face terms. https://huggingface.co/gradium/phonon-40m-pl
- Phonon voice catalog (gradium/phonon-voices): Apache-2.0; the selected Polish male voice (Paweł, Łukasz or Michał) is downloaded after accepting the model terms. https://huggingface.co/gradium/phonon-voices
- Piper TTS engine fallback: GPL-3.0-or-later. https://github.com/OHF-Voice/piper1-gpl
- Piper Polish Darkman medium fallback voice: voice repository declares MIT; model card notes Polish (pl_PL), one speaker and CC0 training dataset. https://huggingface.co/rhasspy/piper-voices/tree/main/pl/pl_PL/darkman/medium
- python-sounddevice: MIT. https://github.com/spatialaudio/python-sounddevice
- NumPy: BSD 3-Clause. https://numpy.org/
- ONNX Runtime: MIT. https://github.com/microsoft/onnxruntime
- PyAutoGUI: BSD 3-Clause. https://github.com/asweigart/pyautogui
- pywinauto: BSD 3-Clause. https://github.com/pywinauto/pywinauto
- pystray: LGPL-3.0. https://github.com/moses-palmer/pystray
- keyring: MIT. https://github.com/jaraco/keyring
- psutil: BSD 3-Clause. https://github.com/giampaolo/psutil
- Pillow: HPND License. https://python-pillow.org/
- pypdf: BSD 3-Clause. https://github.com/py-pdf/pypdf
- python-docx: MIT. https://github.com/python-openxml/python-docx
- send2trash: BSD 3-Clause. https://github.com/arsenetar/send2trash
- PyInstaller: GPL with an exception allowing distribution of applications built with PyInstaller under a different license; see https://pyinstaller.org/en/stable/license.html
- Tkinter, ctypes, subprocess, urllib, winreg, wave and other Python standard modules: Python Software Foundation License.

Microphone processing and Phonon TTS are local. Only transcribed chat text is sent to Gemini after API consent. File/screenshot/window structure content requires one-time confirmation before upload. Keys are not included in this repository.

- Windows DPAPI is provided by Windows cryptographic APIs and is used to encrypt local chat history and reminder text for the current Windows user.
