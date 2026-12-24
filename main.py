import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import scrolledtext, messagebox

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
MODEL = BASE / "models" / "Qwen2.5-0.5B-Instruct-Q4_K_M.gguf"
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

        self.add("MiniAI", "Uruchamiam lokalny model…")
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
