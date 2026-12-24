# MiniAI PL

Bezpłatny, lokalny asystent AI do Windows — bez abonamentu, konta w usłudze AI i klucza API.

## Funkcje

- Lokalny czat tekstowy na modelu Qwen2.5-0.5B-Instruct GGUF Q4.
- Działa offline po rozpakowaniu; standardowa rozmowa nie wysyła danych do internetu.
- Wyszukiwanie WWW na żądanie: wpisz /szukaj fraza.
- Rozmowa głosowa po polsku: przycisk Mów (5 s). Rozpoznawanie przez Vosk działa lokalnie.
- Czytanie odpowiedzi: zaznacz Odpowiadaj głosem. Używa syntezatora Windows; jakość polskiego głosu zależy od zainstalowanego głosu w Windows.
- Bezpieczne sterowanie komputerem: uruchamianie wybranych programów, otwieranie znanych folderów i stron, pokazanie pulpitu, sterowanie głośnością, pauza i blokada komputera.
- Historia ostatnich wiadomości jest zapisywana lokalnie w %LOCALAPPDATA%/MiniAI_PL/history.json.

## Komendy komputera

Wpisz /komendy lub kliknij przycisk Komendy. Przykłady:
- otwórz notatnik
- otwórz kalkulator
- otwórz eksplorator
- otwórz dokumenty
- otwórz youtube
- pokaż pulpit
- zwiększ głośność, ścisz, wycisz
- zablokuj komputer
- /url https://example.com

Działania są ograniczone do jawnej listy. Model nie może wykonać dowolnego polecenia PowerShell/CMD ani usuwać plików.

## Zużycie zasobów

- Model AI: Qwen2.5 0.5B Q4.
- Inference: CPU-only, 2 wątki, GPU wyłączone, kontekst 768, batch 32.
- Rozpoznawanie głosu jest ładowane dopiero po naciśnięciu przycisku. Polski model Vosk zajmuje ok. 50 MB na dysku; dokumentacja Vosk podaje ok. 300 MB RAM podczas działania modelu. Po rozpoznaniu model jest zwalniany.
- Synteza mowy korzysta z Windows, bez dodatkowego lokalnego modelu AI.
- Nie ma ciągłego nasłuchiwania mikrofonu.

Mały model 0.5B jest oszczędny, ale słabszy od dużych modeli. Mały model mowy może gorzej rozpoznawać hałas, akcent lub szybkie wypowiedzi.

## Czy to jest darmowe i nielimitowane?

Sam program nie ma abonamentu, płatnych funkcji, limitu wiadomości, licznika tokenów ani opłat za API. Model Qwen GGUF jest opublikowany na licencji Apache 2.0; Vosk i polski model mowy również mają licencję Apache 2.0; llama-cpp-python ma licencję MIT; sounddevice ma licencję MIT.

Wyszukiwanie WWW wymaga zwykłego dostępu do internetu i podlega zasadom serwisu wyszukiwarki. GitHub Actions na standardowych runnerach w publicznym repozytorium jest bezpłatne i bez limitu minut, ale przechowywanie artefaktów ma osobne limity. Ta aplikacja nie wymaga GitHub Actions do codziennego działania.

Koszt internetu, sprzętu, prądu lub opcjonalnego głosu systemowego nie jest opłatą za MiniAI.

## Instalacja

1. Pobierz asset MiniAI_PL_WINDOWS.zip z najnowszego wydania GitHub Releases.
2. Rozpakuj cały folder.
3. Uruchom MiniAI_PL.exe.
4. Nie przenoś samego EXE poza folder — potrzebuje bibliotek i modeli z podfolderów.
