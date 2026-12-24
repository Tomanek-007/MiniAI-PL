# MiniAI PL

Lekki, lokalny asystent po polsku dla Windows. Nie wymaga klucza API ani internetu podczas codziennego używania.

## Priorytet: niskie zużycie zasobów

- Model: Qwen2.5 0.5B Instruct, GGUF Q4_K_M.
- CPU-only: `n_gpu_layers=0` — GPU nie jest używane.
- Dwa wątki CPU.
- Kontekst 768 tokenów, batch 32, odpowiedź do 192 tokenów.
- Model jest ładowany z dysku z użyciem mmap.

Mały model i ograniczony kontekst zmniejszają zużycie zasobów, ale mogą obniżyć jakość i długość odpowiedzi. Szybkość zależy też od procesora i dostępnej pamięci.

## Gotowy program Windows

1. Otwórz zakładkę **Actions** w repozytorium.
2. Wybierz workflow **Buduj MiniAI PL EXE**.
3. Kliknij **Run workflow**.
4. Po zakończeniu pobierz artefakt **MiniAI_PL_GOTOWY_WINDOWS**.
5. Rozpakuj ZIP i uruchom `MiniAI_PL.exe` z folderu `MiniAI_PL`.

Pierwsze zbudowanie pobiera model AI. Po rozpakowaniu gotowego programu model znajduje się lokalnie w folderze `models`; do rozmów internet nie jest potrzebny.

## Wymagania

Windows 10/11 64-bit. Zalecane co najmniej 4 GB RAM; 8 GB zapewni większy komfort. Model zajmuje kilkaset MB na dysku.


## Tryb offline i wyszukiwanie internetu

- Zwykły czat działa lokalnie na dołączonym modelu GGUF. Nie wymaga internetu ani API.
- Program nie wykonuje zapytań sieciowych podczas zwykłej rozmowy.
- Gdy internet jest dostępny, wpisz komendę `/szukaj twoja fraza`. MiniAI pobierze krótkie wyniki DuckDuckGo i poprosi lokalny model o ich streszczenie wraz z adresami źródeł.
- Wyszukiwanie wymaga internetu. Gdy go nie ma, lokalny czat nadal działa; sama funkcja wyszukiwania zwróci błąd połączenia.
- Wyniki wyszukiwarki są krótkimi fragmentami, nie pełnym sprawdzeniem wiarygodności stron.

Przykład: `/szukaj najnowsza wersja Pythona`
