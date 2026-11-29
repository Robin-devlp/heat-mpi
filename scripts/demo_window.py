#!/usr/bin/env python3
"""demo_window.py - small window for the live demo, run on the laptop (Windows).

Pick the case, N, P and the split, press Run. It runs scripts/demo.sh on the VM heat-robin,
shows the progress text and then the picture.

Usage:  python scripts\\demo_window.py
"""
import ctypes
import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

VM = "heat-robin"
DEMO = "/home/mpi/heat-mpi/scripts/demo.sh"
REMOTE = "/home/mpi/heat-mpi/results/demo"
LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "demo")


def final_time(n):
    """t = 0.02 up to N = 64. For bigger N, shorter, so the number of time steps stays the same."""
    return "0.02" if n <= 64 else f"{0.02 * (64 / n) ** 2:.6g}"


def multipass(*args):
    # stdin=DEVNULL: on Windows, multipass may otherwise wait for a key press before it returns
    return subprocess.Popen(["multipass", *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def run_demo(case, n, p, split, say):
    """Runs the demo and returns the path of the picture, or None if it failed."""
    t = final_time(n)
    proc = multipass("exec", VM, "--", "sudo", "-iu", "mpi", "bash", DEMO, case, str(n), str(p), t, split)
    for line in proc.stdout:
        say(line.rstrip())
    if proc.wait() != 0:
        return None
    name = f"case{case}_N{n}_P{p}_{split}.png"
    picture = os.path.join(LOCAL, name)
    os.makedirs(LOCAL, exist_ok=True)
    if os.path.exists(picture):
        os.remove(picture)
    multipass("exec", VM, "--", "sudo", "install", "-m", "644", f"{REMOTE}/{name}", f"/tmp/{name}").communicate()
    # multipass may print a harmless "cannot set permissions" warning here, so check the file itself
    multipass("transfer", f"{VM}:/tmp/{name}", picture).communicate()
    return picture if os.path.exists(picture) and os.path.getsize(picture) > 0 else None


# colours
BG, CARD, FIELD = "#0f172a", "#1e293b", "#334155"
TEXT, MUTED, ACCENT, ACCENT_DARK = "#f1f5f9", "#94a3b8", "#f97316", "#c2410c"
FONT, BOLD, SMALL = ("Segoe UI", 11), ("Segoe UI Semibold", 11), ("Segoe UI", 9)


def heading(parent, text):
    tk.Label(parent, text=text.upper(), bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 9)).pack(anchor="w", pady=(14, 6))


def choices(parent, variable, options):
    """A row of buttons where one is selected."""
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill="x")
    for text, value in options:
        tk.Radiobutton(row, text=text, variable=variable, value=value, indicatoron=False, font=BOLD, bd=0,
                       relief="flat", offrelief="flat", bg=FIELD, fg=TEXT, selectcolor=ACCENT,
                       activebackground=ACCENT_DARK, activeforeground=TEXT, cursor="hand2",
                       pady=7).pack(side="left", fill="x", expand=True, padx=(0, 4))


class Window:
    def __init__(self, root):
        self.root, self.messages, self.image, self.photo, self.start = root, queue.Queue(), None, None, None
        root.title("2D heat diffusion with MPI over Tailscale")
        root.geometry("1200x700")
        root.configure(bg=BG)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Run.Horizontal.TProgressbar", background=ACCENT, troughcolor=FIELD, borderwidth=0,
                        lightcolor=ACCENT, darkcolor=ACCENT)

        header = tk.Frame(root, bg=CARD)
        header.pack(fill="x")
        tk.Frame(header, bg=ACCENT, height=4).pack(fill="x")
        tk.Label(header, text="2D Heat Diffusion", bg=CARD, fg=TEXT,
                 font=("Segoe UI Semibold", 18)).pack(side="left", padx=(20, 14), pady=10)
        tk.Label(header, text="MPI cluster over Tailscale  ·  heat-robin, heat-elio, heat-michel",
                 bg=CARD, fg=MUTED, font=FONT).pack(side="left")

        side = tk.Frame(root, bg=CARD, padx=18, pady=6)
        side.pack(side="left", fill="y", padx=(14, 0), pady=14)
        self.case = tk.StringVar(value="1")
        self.n = tk.StringVar(value="64")
        self.p = tk.StringVar(value="3")
        self.split = tk.StringVar(value="blocks")

        heading(side, "Case")
        choices(side, self.case, (("1 · four hot edges", "1"), ("2 · hot top and bottom", "2")))

        heading(side, "Size")
        form = tk.Frame(side, bg=CARD)
        form.pack(fill="x")
        look = dict(font=("Segoe UI", 13), width=9, bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat",
                    justify="center", highlightthickness=1, highlightbackground=FIELD, highlightcolor=ACCENT)
        for column, text in enumerate(("Grid N", "Processes P")):
            tk.Label(form, text=text, bg=CARD, fg=TEXT, font=SMALL).grid(row=0, column=column, sticky="w")
        tk.Entry(form, textvariable=self.n, **look).grid(row=1, column=0, sticky="we", padx=(0, 8), ipady=5)
        tk.Spinbox(form, from_=1, to=10, textvariable=self.p, buttonbackground=FIELD, **look).grid(
            row=1, column=1, sticky="we", ipady=5)
        form.columnconfigure((0, 1), weight=1)

        heading(side, "Split")
        choices(side, self.split, (("Blocks", "blocks"), ("Strips", "strips")))

        self.button = tk.Button(side, text="▶  Run on the cluster", command=self.run, bg=ACCENT, fg="white",
                                activebackground=ACCENT_DARK, activeforeground="white", relief="flat", bd=0,
                                disabledforeground=MUTED, font=("Segoe UI Semibold", 13), pady=9, cursor="hand2")
        self.button.pack(fill="x", pady=(22, 10))
        self.progress = ttk.Progressbar(side, mode="indeterminate", style="Run.Horizontal.TProgressbar")
        self.progress.pack(fill="x")
        self.status = tk.Label(side, text="Ready", bg=CARD, fg=TEXT, font=FONT, justify="left", anchor="w",
                               wraplength=340)
        self.status.pack(fill="x", pady=(8, 0))

        heading(side, "Output")
        self.log = tk.Text(side, width=46, height=10, font=("Consolas", 9), wrap="word", bg=BG, fg="#cbd5e1",
                           relief="flat", padx=10, pady=8, state="disabled")
        self.log.pack(fill="both", expand=True, pady=(0, 10))

        main = tk.Frame(root, bg=CARD, padx=12, pady=12)
        main.pack(side="right", fill="both", expand=True, padx=14, pady=14)
        self.picture = tk.Label(main, bg=CARD, fg=MUTED, font=("Segoe UI", 14),
                                text="Choose a case and press Run")
        self.picture.pack(fill="both", expand=True)
        self.picture.bind("<Configure>", lambda e: self.draw())
        root.bind("<Return>", lambda e: self.run())
        self.poll()

    def write(self, line):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def run(self):
        if str(self.button["state"]) == "disabled":
            return
        try:
            n, p = int(self.n.get()), int(self.p.get())
        except ValueError:
            self.status.configure(text="N and P must be whole numbers.")
            return
        if not (8 <= n <= 1024 and 1 <= p <= 10):
            self.status.configure(text="Use N from 8 to 1024 and P from 1 to 10.")
            return
        if self.split.get() == "strips" and p > n - 1:
            self.status.configure(text=f"Too many processes for this grid: strips need P <= N - 1 = {n - 1}.")
            return
        self.button.configure(state="disabled", bg=FIELD)
        self.progress.start(12)
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.image = None
        self.picture.configure(image="", text="Running on the cluster...")
        self.start = time.time()
        self.settings = f"Case {self.case.get()}, N = {n}, P = {p}, {self.split.get()}, t = {final_time(n)}"
        if p < 3:
            self.settings += "\nNote: with P below 3, not all three VMs take part."
        args = (self.case.get(), n, p, self.split.get())

        def work():                       # runs in the background so the window stays responsive
            try:
                result = run_demo(*args, lambda s: self.messages.put(("line", s)))
            except OSError as error:
                self.messages.put(("line", str(error)))
                result = None
            self.messages.put(("done", result))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "line":
                self.write(value)
                continue
            took = time.time() - self.start
            self.start = None
            self.button.configure(state="normal", bg=ACCENT)
            self.progress.stop()
            if value:
                self.image = Image.open(value).copy()
                self.status.configure(text=f"{self.settings}\nDone in {took:.0f} s")
                self.draw()
            else:
                self.status.configure(text="The run failed. See the text below.")
                self.picture.configure(text="No result")
        if self.start:
            self.status.configure(text=f"{self.settings}\nRunning... {time.time() - self.start:.0f} s")
        self.root.after(200, self.poll)

    def draw(self):
        if self.image is None:
            return
        w, h = self.picture.winfo_width() - 10, self.picture.winfo_height() - 10
        scale = min(w / self.image.width, h / self.image.height)
        if scale <= 0:
            return
        size = (int(self.image.width * scale), int(self.image.height * scale))
        self.photo = ImageTk.PhotoImage(self.image.resize(size, Image.LANCZOS))
        self.picture.configure(image=self.photo, text="")


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # sharp text on high-resolution screens
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    Window(root)
    root.state("zoomed")
    root.mainloop()
