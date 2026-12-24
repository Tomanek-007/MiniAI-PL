# MiniAI PL

Bezpłatny, lokalny asystent AI do Windows — bez abonamentu, limitu wiadomości i klucza API.

## Co się zmieniło w wersji 1.3

- **Lepszy model rozmowy:** Qwen2.5-1.5B-Instruct Q4_K_M zamiast modelu 0.5B. Model zajmuje około 0,99 GB na dysku i potrzebuje więcej RAM, ale lepiej radzi sobie z instrukcjami i naturalną rozmową.
- **Polski męski głos:** Piper Darkman medium. Głos jest dołączony do programu i działa lokalnie; nie zależy od głosów zainstalowanych w Windows ani od internetu.
- **Automatyczne wyszukiwanie:** pytania o pogodę, aktualności, ceny, kursy i bieżące informacje uruchamiają wyszukiwanie. Próbuje Bing RSS, DuckDuckGo i DuckDuckGo Lite.
- **Lepsze komendy:** zwykłe sformułowania, np. „otwórz kalkulator”, „otwórz /google”, „otwórz losową muzykę”, „zamiałcz”, „pokaż pulpit”.
- **Rozmowa i proste odpowiedzi:** MiniAI zna swoje imię, nie udaje braku polskiego języka i potrafi rozpocząć grę w zgadywanie znanej osoby.
- Nowy test syntezy męskiego głosu i test startu EXE z modelem są częścią procesu budowania.

## Jak rozmawiać

- Wpisz pytanie w oknie rozmowy, albo po uruchomieniu powiedz **„Hej Mini”**.
- Poczekaj na sygnał i wypowiedz pytanie lub polecenie.
- MiniAI domyślnie odpowiada na głos męskim głosem Piper Darkman.
- Mikrofon można wstrzymać przyciskiem w lewym panelu.
- Przykłady: „Hej Mini, jaka jest dziś pogoda w Chojnicach?”, „Otwórz kalkulator”, „Wyszukaj mi informacje o…”, „Zagrajmy w zgadywanie znanej osoby”, „Zamiałcz”.

## Głos i prywatność

- Rozpoznawanie hasła i mowy działa lokalnie przez Vosk. Dźwięk nie jest wysyłany do serwera i nie jest zapisywany jako nagranie.
- Mikrofon pozostaje aktywny po uruchomieniu aplikacji, aż do wstrzymania go w panelu. Wybudzenie odbywa się hasłem „Hej Mini”.
- Synteza odpowiedzi działa lokalnie przez Piper i dołączony polski głos Darkman medium. Nie korzysta z głosu online ani API.
- Gdy MiniAI myśli i mówi, nasłuch jest czasowo wstrzymany, aby nie rozpoznawał własnego głosu.
- Polski model Vosk może wykorzystywać około 300 MB RAM podczas nasłuchu. Synteza głosu ładuje dodatkowy model ONNX dopiero przy mówieniu.

## Wyszukiwanie internetu

MiniAI sam uruchamia wyszukiwanie przy pytaniach o aktualną pogodę, kursy, wiadomości, bieżące osoby, ceny i przy zwykłych prośbach „wyszukaj mi”, „poszukaj”, „znajdź”. Nie trzeba wpisywać specjalnej komendy.

Aplikacja próbuje Bing RSS, DuckDuckGo HTML i DuckDuckGo Lite. Jeśli serwisy zablokują automatyczny odczyt, otwiera Google z pytaniem i wyraźnie informuje, że nie udało się odczytać wyników. Nie wymyśla wtedy odpowiedzi ani źródeł. Wyszukiwanie wymaga internetu.

## Sterowanie komputerem

MiniAI rozpoznaje dozwolone działania: otwieranie Notatnika, Kalkulatora, Painta, Menedżera zadań, Eksploratora, folderów i popularnych stron; regulację głośności; sterowanie multimediami; pokazanie pulpitu i blokowanie komputera. „Otwórz losową muzykę” pokazuje wyniki muzyki w YouTube.

Sterowanie jest celowo ograniczone do jawnej listy. Model nie uruchamia dowolnych skryptów PowerShell/CMD i nie usuwa plików.

## Zużycie zasobów

- Model AI: Qwen2.5 1.5B Q4_K_M, około 0,99 GB.
- Inference: CPU-only, 2 wątki, GPU wyłączone, kontekst 1536, batch 32.
- Rozpoznawanie głosu: Vosk small PL, około 50 MB na dysku i około 300 MB RAM podczas nasłuchu.
- Męska synteza głosu: Piper Darkman medium, około 63 MB na dysku; ładowany przy pierwszej odpowiedzi głosowej.
- Ponieważ MiniAI nasłuchuje hasła „Hej Mini” w tle, korzysta z dodatkowej pamięci w porównaniu z wersją bez trybu hands-free.

## Darmowość i licencje

Program nie ma abonamentu, płatnych funkcji, limitu wiadomości, licznika tokenów ani opłat za API. Kod MiniAI jest udostępniony na licencji GPL-3.0-or-later, ponieważ dołączony silnik syntezy Piper ma tę licencję.

- Qwen2.5-1.5B-Instruct GGUF: Apache 2.0.
- llama-cpp-python: MIT.
- Vosk: Apache 2.0.
- Piper TTS: GPL-3.0-or-later.
- Polski głos Piper Darkman medium: repozytorium głosów deklaruje licencję MIT; karta modelu wskazuje CC0 dla zbioru danych treningowych.
- sounddevice: MIT.

Wyszukiwanie WWW korzysta z publicznych serwisów i podlega ich regulaminom oraz ewentualnym ograniczeniom antybotowym. Koszty internetu, sprzętu i prądu nie są opłatą za MiniAI.

## Instalacja

1. Pobierz MiniAI_PL_WINDOWS.zip z najnowszego wydania GitHub Releases.
2. Rozpakuj cały folder.
3. Uruchom MiniAI_PL.exe.
4. Nie przenoś samego EXE poza folder — potrzebuje bibliotek i modeli z podfolderów.
