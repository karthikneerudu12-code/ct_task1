import hashlib
import json
import os
import threading
import time
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

STATE_FILE = "file_monitor_state.json"
CHECK_INTERVAL = 2.0  # seconds

def calculate_hash(path):
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None

class MonitorBackend:
    def __init__(self):
        self.files = {}
        self.running = False
        self.lock = threading.Lock()
        self._load_state()

    def _load_state(self):
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    self.files = json.load(f)
            except:
                self.files = {}

    def _save_state(self):
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(self.files, f, indent=2)

    def add_file(self, path):
        path = os.path.abspath(path)
        if path not in self.files:
            file_hash = calculate_hash(path)
            status = "OK" if file_hash else "MISSING"
            self.files[path] = {
                "hash": file_hash,
                "status": status,
                "last_checked": None
            }
            self._save_state()
            return True
        return False

    def remove_file(self, path):
        if path in self.files:
            del self.files[path]
            self._save_state()

    def start(self):
        if not self.running:
            self.running = True
            threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self.running = False

    def get_snapshot(self):
        return dict(self.files)

    def _loop(self):
        while self.running:
            with self.lock:
                for path, info in self.files.items():
                    if not os.path.exists(path):
                        info["status"] = "MISSING"
                        info["hash"] = None
                        info["last_checked"] = datetime.now().isoformat()
                        continue

                    new_hash = calculate_hash(path)
                    if info["hash"] is None:
                        info["hash"] = new_hash
                        info["status"] = "OK"
                    elif info["hash"] != new_hash:
                        info["hash"] = new_hash
                        info["status"] = "MODIFIED"
                    else:
                        info["status"] = "OK"

                    info["last_checked"] = datetime.now().isoformat()

            self._save_state()
            time.sleep(CHECK_INTERVAL)

class GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("File Integrity Checker - GUI")
        self.backend = MonitorBackend()
        self.build_ui()
        self.update_ui()

    def build_ui(self):
        frame = ttk.Frame(self.root, padding=10)
        frame.grid(row=0, column=0, sticky="nsew")

        btn_add = ttk.Button(frame, text="Add File", command=self.add_file)
        btn_add.grid(row=0, column=0, padx=5)

        btn_remove = ttk.Button(frame, text="Remove Selected", command=self.remove_selected)
        btn_remove.grid(row=0, column=1, padx=5)

        btn_start = ttk.Button(frame, text="Start Monitor", command=self.backend.start)
        btn_start.grid(row=0, column=2, padx=5)

        btn_stop = ttk.Button(frame, text="Stop Monitor", command=self.backend.stop)
        btn_stop.grid(row=0, column=3, padx=5)

        columns = ("file", "status", "hash", "checked")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        for col in columns:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=180 if col != "hash" else 350)

        self.tree.grid(row=1, column=0, columnspan=4)

    def add_file(self):
        paths = filedialog.askopenfilenames()
        if not paths:
            return
        for p in paths:
            self.backend.add_file(p)

    def remove_selected(self):
        selected = self.tree.selection()
        for item in selected:
            file = self.tree.item(item)["values"][0]
            self.backend.remove_file(file)

    def update_ui(self):
        for i in self.tree.get_children():
            self.tree.delete(i)

        snapshot = self.backend.get_snapshot()
        for file, info in snapshot.items():
            self.tree.insert(
                "", "end",
                values=(
                    file,
                    info["status"],
                    info["hash"][:40] if info["hash"] else "",
                    info["last_checked"]
                )
            )

        self.root.after(1000, self.update_ui)

def main():
    root = tk.Tk()
    GUI(root)
    root.geometry("900x420")
    root.mainloop()

if __name__ == "__main__":
    main()
