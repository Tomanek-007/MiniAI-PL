# MiniAI PL — informacje o licencjach

Projekt jest udostępniany bez opłat za licencję i bez kluczy API. Zawiera następujące składniki osób trzecich:

- Qwen2.5-0.5B-Instruct Q4_K_M GGUF: Apache License 2.0. Model i quant: https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF
- llama-cpp-python: MIT. https://github.com/abetlen/llama-cpp-python
- Vosk API i polski model vosk-model-small-pl-0.22: Apache License 2.0. https://github.com/alphacep/vosk-api oraz https://alphacephei.com/vosk/models
- python-sounddevice: MIT. https://github.com/spatialaudio/python-sounddevice
- PyInstaller: GPL z wyjątkiem licencyjnym dla bootloadera; szczegóły: https://pyinstaller.org/en/stable/license.html
- Tkinter, ctypes, subprocess, urllib i pozostałe użyte moduły standardowe: biblioteka standardowa CPython.

Funkcje głosowe:
- Rozpoznawanie mowy działa lokalnie przez Vosk. Mały polski model ma ok. 50 MB na dysku i według dokumentacji Vosk może wykorzystywać ok. 300 MB RAM podczas działania.
- Synteza mowy korzysta z mechanizmu System.Speech/SAPI dostępnego w Windows. Polski głos zależy od bezpłatnego głosu języka polskiego zainstalowanego w systemie Windows.

Brak abonamentu, limitu zapytań lub API w samej aplikacji. Koszty dostępu do internetu, energii, sprzętu i ewentualnych opłat operatora nie są częścią programu. Usługi zewnętrzne, takie jak wyszukiwarka internetowa i GitHub, podlegają własnym regulaminom, limitom i zasadom przechowywania.
