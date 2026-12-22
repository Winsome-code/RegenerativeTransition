"""Windows GUI: python photo_processor.py"""
import json
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import requests

import manifest_generator as manifest
from image_tools import EXTENSIONS
from pipeline import Pipeline
from release_uploader import ReleaseUploader

SETTINGS = Path.home() / ".gallery_tool.json"  # never stores the token


class App:
    def __init__(self, root):
        self.root, self.files, self.failed, self.busy = root, [], [], False
        self.messages = queue.Queue()
        root.title("Event Gallery Processor")
        saved = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
        here = Path(__file__).resolve().parent.parent
        self.v = {
            "repo_dir": tk.StringVar(value=saved.get("repo_dir", str(here))),
            "work_dir": tk.StringVar(value=saved.get("work_dir", str(here.parent / "gallery-work"))),
            "repo": tk.StringVar(value=saved.get("repo", "owner/repository")),
            "token": tk.StringVar(value=os.environ.get("GITHUB_TOKEN", "")),
            "category": tk.StringVar(), "caption": tk.StringVar(),
            "keywords": tk.StringVar(), "credit": tk.StringVar()}
        frame = ttk.Frame(root, padding=12)
        frame.grid(sticky="nsew")
        labels = [("repo_dir", "Repository folder"), ("work_dir", "Work folder"),
                  ("repo", "GitHub owner/repo"), ("token", "GitHub token"),
                  ("category", "Category"), ("caption", "Caption (optional)"),
                  ("keywords", "Keywords (; separated)"), ("credit", "Photographer (optional)")]
        for row, (key, text) in enumerate(labels):
            ttk.Label(frame, text=text).grid(row=row, column=0, sticky="w", pady=2)
            if key == "category":
                self.combo = ttk.Combobox(frame, textvariable=self.v[key], state="readonly",
                                          postcommand=self.load_categories)
                widget = self.combo
            else:
                widget = ttk.Entry(frame, textvariable=self.v[key], width=52,
                                   show="•" if key == "token" else "")
            widget.grid(row=row, column=1, sticky="ew")
        bars = [[("Add photos", self.add_files), ("Add folder", self.add_folder),
                 ("Clear", self.clear), ("Upload", self.start), ("Retry failed", self.retry)],
                [("Rebuild ZIPs", self.zips), ("Export CSV", self.export),
                 ("Import CSV", self.import_), ("Verify links", self.verify)]]
        for i, bar in enumerate(bars):
            box = ttk.Frame(frame)
            box.grid(row=8 + i, column=0, columnspan=2, pady=4)
            for text, command in bar:
                ttk.Button(box, text=text, command=command).pack(side="left", padx=3)
        self.bar = ttk.Progressbar(frame)
        self.bar.grid(row=10, column=0, columnspan=2, sticky="ew", pady=6)
        self.out = tk.Text(frame, height=14, width=80)
        self.out.grid(row=11, column=0, columnspan=2)
        self.load_categories()
        self.poll()

    def log(self, text):
        self.messages.put(("log", text))

    def poll(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "log":
                self.out.insert("end", value + "\n")
                self.out.see("end")
            else:
                self.bar["value"] = value
        self.root.after(100, self.poll)

    def load_categories(self):
        try:
            data = manifest.load(Path(self.v["repo_dir"].get()))
            self.categories = {c["name"]: c["id"] for c in data["categories"]}
            self.combo["values"] = list(self.categories)
        except (OSError, ValueError) as e:
            self.categories = {}
            self.log(f"Cannot read gallery.json: {e}")

    def add(self, paths):
        new = [p for p in paths if Path(p).suffix.lower() in EXTENSIONS and p not in self.files]
        self.files += new
        self.log(f"{len(new)} added, {len(self.files)} selected (JPEG, PNG or WebP only).")

    def add_files(self):
        self.add(list(filedialog.askopenfilenames()))

    def add_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.add([str(p) for p in sorted(Path(folder).rglob("*")) if p.is_file()])

    def clear(self):
        self.files = []
        self.log("Selection cleared.")

    def run(self, job):
        """Runs job(pipeline) in the background, one at a time."""
        if self.busy:
            return
        s = {k: v.get().strip() for k, v in self.v.items()}
        repo_dir, work = Path(s["repo_dir"]).resolve(), Path(s["work_dir"]).resolve()
        if not s["token"] or s["repo"].count("/") != 1:
            return messagebox.showerror("Missing", "Enter the GitHub owner/repo and token.")
        if work == repo_dir or repo_dir in work.parents:
            return messagebox.showerror("Work folder", "Keep the work folder outside the repository.")
        SETTINGS.write_text(json.dumps({k: s[k] for k in ("repo_dir", "work_dir", "repo")}))
        pipe = Pipeline(repo_dir, work, ReleaseUploader(s["repo"], s["token"]), self.log)
        self.busy = True

        def worker():
            try:
                job(pipe)
                self.log("Done. Commit and push the repository to publish.")
            except Exception as e:
                self.log(f"ERROR: {e}")
            finally:
                self.busy = False
        threading.Thread(target=worker, daemon=True).start()

    def upload(self, files):
        category = self.categories.get(self.v["category"].get())
        if not files or not category:
            return messagebox.showerror("Missing", "Select photos and a category.")
        details = dict(caption=self.v["caption"].get().strip(), credit=self.v["credit"].get().strip(),
                       keywords=[k.strip() for k in self.v["keywords"].get().split(";") if k.strip()])

        def job(pipe):
            self.failed = []
            failed = pipe.process(files, category, **details,
                                  progress=lambda n, t: self.messages.put(("bar", 100 * n / t)))
            self.failed = [(category, details, failed)] if failed else []
            self.log(f"{len(failed)} failed.")
        self.run(job)

    def start(self):
        self.upload(list(self.files))

    def retry(self):
        if not self.failed:
            return self.log("Nothing to retry.")
        category, details, files = self.failed[0]

        def job(pipe):
            left = pipe.process(files, category, **details)
            self.failed = [(category, details, left)] if left else []
            self.log(f"{len(left)} still failing.")
        self.run(job)

    def zips(self):
        def job(pipe):
            for c in {p["category"] for p in manifest.load(pipe.repo)["images"]}:
                pipe.rebuild_zip(c)
        self.run(job)

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if path:
            manifest.export_csv(manifest.load(Path(self.v["repo_dir"].get())), path)
            self.log(f"Exported {path}")

    def import_(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if path and messagebox.askyesno("Apply CSV", "Rows marked remove=yes will be deleted. Continue?"):
            self.run(lambda pipe: pipe.apply_csv(path))

    def verify(self):
        def job(pipe):
            data = manifest.load(pipe.repo)
            urls = [p["original"] for p in data["images"]]
            urls += [z["url"] for parts in data["zips"].values() for z in parts]
            bad = 0
            for url in urls:
                try:  # no token: same view as a signed-out visitor
                    ok = requests.head(url, allow_redirects=True, timeout=30).ok
                except requests.RequestException:
                    ok = False
                if not ok:
                    bad += 1
                    self.log(f"Broken: {url}")
            self.log(f"Checked {len(urls)} links, {bad} broken.")
        self.run(job)


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
