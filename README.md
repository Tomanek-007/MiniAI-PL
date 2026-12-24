# MiniAI PL

Bezpłatny, lokalny asystent AI do Windows — bez abonamentu, konta w usłudze AI i klucza API.

## Co robi

- Czat AI działa lokalnie i offline na modelu Qwen2.5-0.5B-Instruct GGUF Q4.
- Odświeżony ciemny interfejs z panelem stanu, historią rozmowy i polem wiadomości.
- Sam uruchamia wyszukiwanie WWW przy prośbach o szukanie oraz pytaniach o aktualne informacje, pogodę, kursy, wiadomości i bieżące osoby/funkcje. Nie trzeba wpisywać /szukaj.
- Wyszukiwanie próbuje DuckDuckGo HTML, DuckDuckGo Lite i Bing. Do wyszukiwania potrzebny jest internet; serwisy mogą ograniczać automatyczne zapytania.
- Głos: po uruchomieniu programu lokalny mikrofon nasłuchuje hasła „Hej Mini”. Po krótkim sygnale powiedz polecenie lub pytanie — nie trzeba naciskać przycisku.
- Nasłuch można wstrzymać/wznowić przełącznikiem w panelu po lewej.
- Odpowiedzi są domyślnie czytane na głos przez Windows System.Speech. Program wybiera polski głos Windows, jeżeli jest zainstalowany; w przeciwnym razie użyje domyślnego głosu systemowego.
- Sterowanie komputerem rozpoznaje zwykłe sformułowania, np. „otwórz notatnik”, „uruchom kalkulator”, „otwórz YouTube”, „zwiększ głośność”, „pokaż pulpit”.
- Historia ostatnich wiadomości jest zapisywana lokalnie w %LOCALAPPDATA%/MiniAI_PL/history.json.

## Głos i prywatność

Rozpoznawanie hasła i poleceń działa lokalnie przez Vosk. Dźwięk nie jest wysyłany do serwera i nie jest zapisywany jako nagranie. Mikrofon pozostaje aktywny po uruchomieniu aplikacji, aż do wstrzymania go w panelu. Możesz powiedzieć „Hej Mini”, zaczekać na sygnał i dopiero wtedy wypowiedzieć polecenie. Gdy asystent przetwarza odpowiedź i mówi, nasłuch jest czasowo wstrzymany, żeby nie rozpoznawał własnego głosu.

Ciągły nasłuch oznacza większe zużycie pamięci niż wcześniejszy tryb przycisku: model Vosk może wykorzystywać około 300 MB RAM, gdy jest załadowany. Jeśli zależy Ci na prywatności lub oszczędzaniu zasobów, wstrzymaj mikrofon przyciskiem z lewego panelu.

## Ograniczenia

Qwen2.5-0.5B jest małym modelem, dzięki czemu paczka i zużycie zasobów są niższe. Nie dorównuje większym modelom w złożonym rozumowaniu. Wyszukiwanie WWW poprawia odpowiedzi o aktualnych rzeczach, ale korzysta z publicznych stron wyszukiwarek i nie jest gwarantowane bez limitu ani odporne na blokady/rate limit.

Czytanie odpowiedzi korzysta z głosów Windows. Aby uzyskać naturalną polską wymowę, w systemie powinien być zainstalowany polski głos mowy. Jeżeli go nie ma, Windows może użyć innego głosu.

Sterowanie komputerem jest celowo ograniczone do jawnie dozwolonych działań. Aplikacja nie wykonuje dowolnych skryptów PowerShell/CMD, nie usuwa plików i nie pozwala modelowi samodzielnie uruchamiać dowolnych poleceń.

## Zużycie zasobów

- Model AI: Qwen2.5 0.5B Q4.
- Inference: CPU-only, 2 wątki, GPU wyłączone, kontekst 1024, batch 32.
- Polski model Vosk: około 50 MB na dysku; około 300 MB RAM podczas ciągłego nasłuchu.
- Synteza mowy korzysta z Windows, bez dodatkowego lokalnego modelu AI.
- Zwykła rozmowa nie wymaga internetu. Internet jest używany przy wyszukiwaniu.

## Czy to jest darmowe?

Program nie ma abonamentu, płatnych funkcji, limitu wiadomości, licznika tokenów ani opłat za API. Model Qwen GGUF jest opublikowany na licencji Apache 2.0; Vosk i polski model mowy również mają licencję Apache 2.0; llama-cpp-python ma licencję MIT; sounddevice ma licencję MIT.

Wyszukiwanie WWW wymaga zwykłego dostępu do internetu i podlega zasadom serwisów wyszukiwania. Koszt internetu, sprzętu i prądu nie jest opłatą za MiniAI.

## Instalacja

1. Pobierz MiniAI_PL_WINDOWS.zip z najnowszego wydania GitHub Releases.
2. Rozpakuj cały folder.
3. Uruchom MiniAI_PL.exe.
4. Nie przenoś samego EXE poza folder — potrzebuje bibliotek i modeli z podfolderów.
