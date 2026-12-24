# MiniAI PL

Lekki asystent AI po polsku dla Windows. Model działa lokalnie i nie wymaga klucza API.

## Tryby pracy
- **Offline:** zwykła rozmowa na lokalnym modelu Qwen2.5-0.5B-Instruct Q4.
- **Online na żądanie:** wpisz \`/szukaj fraza\`; program pobiera krótkie wyniki DuckDuckGo i przekazuje je lokalnemu modelowi do streszczenia. Wyszukiwanie wymaga internetu.
- Brak sieci nie wyłącza lokalnego czatu.

## Oszczędzanie zasobów
- CPU-only, GPU wyłączone (\`n_gpu_layers=0\`).
- 2 wątki CPU.
- Kontekst 768 tokenów, batch 32, odpowiedź do 192 tokenów.
- Model GGUF Q4 oraz mmap.
- Lokalna baza wiedzy przeszukiwana prostym dopasowaniem słów — bez dodatkowego serwera lub bazy działającej w tle.

Mały model oszczędza zasoby, ale jest słabszy od dużych modeli i może popełniać błędy. Baza wiedzy jest dodatkiem kontekstowym, a nie treningiem modelu.

## Pobieranie gotowego programu
1. Otwórz zakładkę Actions.
2. Otwórz najnowszy zakończony sukcesem workflow „Buduj MiniAI PL EXE”.
3. W sekcji Artifacts pobierz \`MiniAI_PL_WINDOWS\`.
4. Rozpakuj folder i uruchom \`MiniAI_PL.exe\`.

Artefakt zawiera kompletny folder programu (EXE, biblioteki i model). Nie przenoś samego EXE poza folder.
