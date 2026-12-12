import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from threading import Thread
from queue import Queue, Empty

from translate import (
    MODELS,
    EXTENSIONS,
    folder_videos,
    process_videos
)


class Application:
    def __init__(self, root):
        self.root = root
        self.root.title("Video Subtitle Generator")
        self.root.geometry("800x650")
        self.root.minsize(600, 500)

        self.files = []
        self.events = Queue()
        self.running = False

        self.model = tk.StringVar(value="small")
        self.language = tk.StringVar(value="All speech")
        self.device = tk.StringVar(value="Automatic")
        self.progress = tk.DoubleVar(value=0)
        self.status = tk.StringVar(value="Ready")

        self.build()
        self.root.after(100, self.poll)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def build(self):
        main = ttk.Frame(self.root, padding=15)
        main.pack(fill="both", expand=True)

        toolbar = ttk.Frame(main)
        toolbar.pack(fill="x", pady=(0, 8))

        self.controls = []

        for label, command in [
            ("Select Files", self.select_files),
            ("Select Folder", self.select_folder),
            ("Remove Selected", self.remove_selected),
            ("Clear", self.clear)
        ]:
            button = ttk.Button(toolbar, text=label, command=command)
            button.pack(side="left", padx=(0, 6))
            self.controls.append(button)

        queue_frame = ttk.LabelFrame(main, text="Video Queue", padding=8)
        queue_frame.pack(fill="both", expand=True)

        self.file_list = tk.Listbox(
            queue_frame,
            selectmode="extended",
            height=7
        )
        scrollbar = ttk.Scrollbar(
            queue_frame,
            orient="vertical",
            command=self.file_list.yview
        )
        self.file_list.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.file_list.pack(fill="both", expand=True)

        options = ttk.LabelFrame(main, text="Settings", padding=10)
        options.pack(fill="x", pady=10)

        settings = [
            ("Subtitle speech", self.language, ("All speech", "Spanish only")),
            ("Model", self.model, MODELS),
            ("Device", self.device, ("Automatic", "CPU", "NVIDIA GPU"))
        ]

        for row, (label, variable, values) in enumerate(settings):
            ttk.Label(options, text=label).grid(
                row=row, column=0, sticky="w", pady=4
            )
            combo = ttk.Combobox(
                options,
                textvariable=variable,
                values=values,
                state="readonly"
            )
            combo.grid(
                row=row, column=1, sticky="ew",
                padx=(15, 0), pady=4
            )
            self.controls.append(combo)

        options.columnconfigure(1, weight=1)

        self.start_button = ttk.Button(
            main,
            text="Start Processing",
            command=self.start
        )
        self.start_button.pack(fill="x", pady=(0, 10))

        ttk.Progressbar(
            main,
            variable=self.progress,
            maximum=100
        ).pack(fill="x")

        ttk.Label(main, textvariable=self.status).pack(
            anchor="w", pady=5
        )

        log_frame = ttk.LabelFrame(main, text="Processing Log", padding=8)
        log_frame.pack(fill="both", expand=True)

        self.log = tk.Text(
            log_frame,
            height=12,
            wrap="word",
            state="disabled"
        )
        log_scroll = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=self.log.yview
        )
        self.log.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)

    def add_files(self, paths):
        for path in paths:
            path = Path(path).expanduser().resolve()
            if path not in self.files:
                self.files.append(path)

        self.refresh()

    def select_files(self):
        patterns = " ".join(f"*{ext}" for ext in sorted(EXTENSIONS))
        paths = filedialog.askopenfilenames(
            title="Select videos",
            filetypes=[
                ("Video files", patterns),
                ("All files", "*.*")
            ]
        )
        self.add_files(paths)

    def select_folder(self):
        folder = filedialog.askdirectory(title="Select video folder")
        if folder:
            try:
                self.add_files(folder_videos(folder))
            except Exception as e:
                messagebox.showerror("Folder Error", str(e))

    def remove_selected(self):
        for index in reversed(self.file_list.curselection()):
            del self.files[index]
        self.refresh()

    def clear(self):
        self.files.clear()
        self.refresh()

    def refresh(self):
        self.file_list.delete(0, tk.END)

        for path in self.files:
            self.file_list.insert(tk.END, str(path))

        self.status.set(f"{len(self.files)} video(s) selected")

    def append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert(tk.END, text + "\n")
        self.log.see(tk.END)
        self.log.configure(state="disabled")

    def set_running(self, running):
        self.running = running

        for control in self.controls:
            if running:
                control.configure(state="disabled")
            elif isinstance(control, ttk.Combobox):
                control.configure(state="readonly")
            else:
                control.configure(state="normal")

        self.start_button.configure(
            state="disabled" if running else "normal"
        )

    def start(self):
        if not self.files:
            messagebox.showwarning(
                "No Videos", "Select at least one video."
            )
            return

        language = {
            "All speech": "both",
            "Spanish only": "es"
        }[self.language.get()]

        device = {
            "Automatic": "auto",
            "CPU": "cpu",
            "NVIDIA GPU": "cuda"
        }[self.device.get()]

        self.set_running(True)
        self.progress.set(0)
        self.status.set("Initializing model...")

        self.log.configure(state="normal")
        self.log.delete("1.0", tk.END)
        self.log.configure(state="disabled")

        Thread(
            target=self.worker,
            args=(
                list(self.files),
                self.model.get(),
                language,
                device
            ),
            daemon=True
        ).start()

    def worker(self, files, model, language, device):
        try:
            failures = process_videos(
                files,
                model_name=model,
                language=language,
                device=device,
                log=lambda text: self.events.put(("log", text)),
                progress=lambda value: self.events.put(
                    ("progress", value)
                )
            )
            self.events.put(("done", len(failures)))
        except Exception as e:
            self.events.put(("error", str(e)))

    def poll(self):
        try:
            for _ in range(200):
                kind, value = self.events.get_nowait()

                if kind == "log":
                    self.append_log(value)

                elif kind == "progress":
                    percent = value * 100
                    self.progress.set(percent)
                    self.status.set(f"Processing... {percent:.1f}%")

                elif kind == "done":
                    self.progress.set(100)
                    self.set_running(False)
                    self.status.set(
                        f"Finished with {value} failed video(s)"
                        if value else "Processing complete"
                    )

                elif kind == "error":
                    self.append_log(f"Error: {value}")
                    self.set_running(False)
                    self.status.set("Processing failed")
                    messagebox.showerror("Processing Error", value)

        except Empty:
            pass

        self.root.after(100, self.poll)

    def close(self):
        if self.running:
            messagebox.showwarning(
                "Processing",
                "Please wait for processing to finish before closing."
            )
            return

        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = Application(root)
    root.mainloop()
