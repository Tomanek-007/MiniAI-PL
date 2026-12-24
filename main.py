import os
import sys
import threading
import urllib.parse
import urllib.request
import re
import html
import tkinter as tk
from pathlib import Path
from tkinter import scrolledtext, messagebox

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
MODEL = BASE / "models" / "Qwen2.5-0.5B-Instruct-Q4_K_M.gguf"
def web_search(query):
    """Optional DuckDuckGo HTML search, used only when /szukaj is entered."""
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 MiniAI-PL/1.0"})
    with urllib.request.urlopen(req, timeout=12) as response:
        page = response.read(1500000).decode("utf-8", errors="replace")
    results = []
    pattern = r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>'
    for match in re.finditer(pattern, page, re.S):
        link = html.unescape(match.group(1))
        title = html.unescape(re.sub(r"<.*?>", "", match.group(2))).strip()
        tail = page[match.end():match.end()+1800]
        sm = re.search(r'class="result__snippet"[^>]*>(.*?)</', tail, re.S)
        snippet = html.unescape(re.sub(r"<.*?>", "", sm.group(1))).strip() if sm else ""
        if link.startswith("//"):
            link = "https:" + link
        if title and link.startswith("http"):
            results.append("- " + title + "\n  " + snippet + "\n  " + link)
        if len(results) >= 5:
            break
    if not results:
        raise RuntimeError("Brak wyników wyszukiwania. Sprawdź internet lub spróbuj ponownie.")
    return "\n".join(results)

SYSTEM = (
    "Jesteś MiniAI PL, pomocnym asystentem działającym lokalnie. "
    "Odpowiadaj po polsku, jasno i konkretnie. Nie wymyślaj faktów; "
    "gdy czegoś nie wiesz, powiedz to wprost."
)

class LocalChat:
    def __init__(self):
        if not MODEL.is_file():
            raise FileNotFoundError(f"Nie znaleziono modelu: {MODEL}")
        from llama_cpp import Llama
        # Tryb oszczędny: CPU-only, dwa wątki, mały kontekst i batch.
        self.llm = Llama(
            model_path=str(MODEL),
            n_ctx=768,
            n_threads=2,
            n_threads_batch=2,
            n_batch=32,
            n_gpu_layers=0,
            use_mmap=True,
            use_mlock=False,
            verbose=False,
        )
        self.history = []
        self.lock = threading.Lock()

    def ask(self, prompt):
        with self.lock:
            messages = [{"role": "system", "content": SYSTEM}]
            messages += self.history[-8:]
            messages.append({"role": "user", "content": prompt})
            result = self.llm.create_chat_completion(
                messages=messages,
                max_tokens=192,
                temperature=0.65,
                top_p=0.9,
            )
            answer = result["choices"][0]["message"]["content"].strip()
            self.history += [
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": answer},
            ]
            return answer

class App:
    def __init__(self, root):
        self.root = root
        root.title("MiniAI PL — lokalny asystent")
        root.geometry("720x520")
        root.minsize(480, 360)

        self.view = scrolledtext.ScrolledText(
            root, wrap=tk.WORD, state="disabled", font=("Segoe UI", 10)
        )
        self.view.pack(fill="both", expand=True, padx=10, pady=10)

        bar = tk.Frame(root)
        bar.pack(fill="x", padx=10, pady=(0, 10))
        self.entry = tk.Entry(bar, font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda _event: self.send())
        self.send_button = tk.Button(bar, text="Wyślij", command=self.send)
        self.send_button.pack(side="left", padx=(8, 0))

        self.add("MiniAI", "Uruchamiam lokalny model…\nOffline: zwykły czat. Internet: wpisz /szukaj fraza.")
        threading.Thread(target=self.load_model, daemon=True).start()

    def add(self, who, text):
        self.view.configure(state="normal")
        self.view.insert(tk.END, f"{who}:\n{text}\n\n")
        self.view.configure(state="disabled")
        self.view.see(tk.END)

    def load_model(self):
        try:
            self.chat = LocalChat()
            message = "Gotowe. Działam lokalnie, bez API i bez GPU."
        except Exception as exc:
            self.chat = None
            message = f"Nie udało się uruchomić modelu: {exc}"
        self.root.after(0, lambda: self.add("MiniAI", message))

    def send(self):
        prompt = self.entry.get().strip()
        if not prompt:
            return
        if not getattr(self, "chat", None):
            self.add("MiniAI", "Model jeszcze się uruchamia albo wystąpił błąd.")
            return
        self.entry.delete(0, tk.END)
        self.add("Ty", prompt)
        self.send_button.configure(state="disabled")

        def work():
            try:
                if prompt.lower().startswith("/szukaj "):
                    query = prompt[8:].strip()
                    if not query:
                        raise ValueError("Wpisz frazę po /szukaj.")
                    results = web_search(query)
                    answer = self.chat.ask(
                        "Streść po polsku wyniki wyszukiwania, podaj źródłowe URL-e i zaznacz, że są to krótkie wyniki, nie pełna weryfikacja.\n"
                        + "Pytanie: " + query + "\nWyniki:\n" + results
                    )
                else:
                    answer = self.chat.ask(prompt)
            except Exception as exc:
                answer = f"Błąd generowania odpowiedzi: {exc}"
            def finish():
                self.add("MiniAI", answer)
                self.send_button.configure(state="normal")
            self.root.after(0, finish)

        threading.Thread(target=work, daemon=True).start()

if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
