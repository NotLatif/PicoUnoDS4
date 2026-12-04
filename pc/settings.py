"""Saved preferences and the remapping window for the desktop controller."""
import copy
import json
import os
import tkinter as tk
from tkinter import ttk

import gamepad
from protocol import BUTTONS, DPAD

OUTPUTS = list(DPAD) + list(BUTTONS)
DEFAULT_KEYS = {"Up": "Up", "Down": "Down", "Left": "Left", "Right": "Right",
                "Cross": "z", "Circle": "x", "Square": "a", "Triangle": "s",
                "L1": "q", "R1": "w", "L2": "1", "R2": "2", "Share": "BackSpace",
                "Options": "Return", "L3": "", "R3": "", "PS": "p", "Touchpad": "t"}
DEFAULTS = {"share_as_ps": False, "keys": DEFAULT_KEYS, "pad": gamepad.DEFAULT_MAP}
PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                    "picods4", "settings.json")
RESERVED_KEYS = {"escape"}  # Escape always releases everything


def load():
    settings = copy.deepcopy(DEFAULTS)
    try:
        with open(PATH) as file:
            saved = json.load(file)
    except (OSError, ValueError):
        return settings
    if isinstance(saved.get("share_as_ps"), bool):
        settings["share_as_ps"] = saved["share_as_ps"]
    for output in OUTPUTS:
        key = saved.get("keys", {}).get(output)
        if isinstance(key, str):
            settings["keys"][output] = key
        inputs = saved.get("pad", {}).get(output)
        if isinstance(inputs, list) and all(isinstance(i, str) for i in inputs):
            settings["pad"][output] = inputs
    return settings


def save(settings):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    temporary = PATH + ".tmp"
    with open(temporary, "w") as file:
        json.dump(settings, file, indent=2)
    os.replace(temporary, PATH)


def key_label(keysym):
    return {"": "—", "BackSpace": "Backspace", "Return": "Enter"}.get(
        keysym, keysym.upper() if len(keysym) == 1 else keysym)


class RemapWindow:
    """Bind each PS4 button to one controller input and one keyboard key."""

    def __init__(self, app):
        self.app = app
        self.waiting = None  # ("pad" | "key", output) while capturing
        self.window = tk.Toplevel(app.root)
        self.window.title("Remap buttons")
        self.window.transient(app.root)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        frame = ttk.Frame(self.window, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Click Bind, then press the controller button or key to use. "
                  "Esc cancels. Changes apply and save immediately.",
                  wraplength=520, justify="left").grid(row=0, column=0, columnspan=6, sticky="w")
        self.prompt = tk.StringVar()
        ttk.Label(frame, textvariable=self.prompt, foreground="#2f6fd6").grid(
            row=1, column=0, columnspan=6, sticky="w", pady=(6, 8))
        for column, title in enumerate(("PS4 button", "Controller", "", "", "Keyboard", "")):
            ttk.Label(frame, text=title, font=("TkDefaultFont", 10, "bold")).grid(
                row=2, column=column, sticky="w", padx=4)
        self.pad_labels, self.key_labels = {}, {}
        for row, output in enumerate(OUTPUTS, start=3):
            ttk.Label(frame, text=output, width=10).grid(row=row, column=0, sticky="w", padx=4)
            self.pad_labels[output] = tk.StringVar()
            ttk.Label(frame, textvariable=self.pad_labels[output], width=20).grid(row=row, column=1, sticky="w")
            ttk.Button(frame, text="Bind", width=6,
                       command=lambda o=output: self.start("pad", o)).grid(row=row, column=2, padx=2)
            ttk.Button(frame, text="Clear", width=6,
                       command=lambda o=output: self.assign("pad", o, None)).grid(row=row, column=3, padx=(2, 16))
            self.key_labels[output] = tk.StringVar()
            ttk.Label(frame, textvariable=self.key_labels[output], width=12).grid(row=row, column=4, sticky="w")
            ttk.Button(frame, text="Bind", width=6,
                       command=lambda o=output: self.start("key", o)).grid(row=row, column=5, padx=2)
        ttk.Label(frame, text="LT/RT always also send analog L2/R2 pressure. "
                  "One input can drive only one PS4 button.", wraplength=520).grid(
            row=len(OUTPUTS) + 3, column=0, columnspan=6, sticky="w", pady=(10, 4))
        bottom = ttk.Frame(frame)
        bottom.grid(row=len(OUTPUTS) + 4, column=0, columnspan=6, sticky="ew", pady=(6, 0))
        ttk.Button(bottom, text="Reset to defaults", command=self.reset).pack(side="left")
        ttk.Button(bottom, text="Close", command=self.close).pack(side="right")
        self.window.bind("<KeyPress>", self.key_press)
        self.refresh()

    def refresh(self):
        settings = self.app.settings
        for output in OUTPUTS:
            inputs = settings["pad"].get(output, [])
            self.pad_labels[output].set(", ".join(gamepad.input_label(i) for i in inputs) or "—")
            self.key_labels[output].set(key_label(settings["keys"].get(output, "")))
        if not self.waiting:
            self.prompt.set("")

    def start(self, kind, output):
        if kind == "pad" and not self.app.pad:
            self.prompt.set("No gamepad connected: plug one in and tick Use gamepad.")
            return
        self.waiting = (kind, output)
        self.baseline = set(self.app.pad.active_inputs) if kind == "pad" else set()
        device = "controller button (or D-pad / pull a trigger)" if kind == "pad" else "key"
        self.prompt.set(f"Press the {device} for {output}…  (Esc to cancel)")
        self.window.focus_set()

    def pad_tick(self, active):
        """Called by the app each tick while waiting for a controller input."""
        new = sorted(active - self.baseline)
        self.baseline &= active  # inputs held when Bind was clicked count once released
        if new:
            self.assign("pad", self.waiting[1], new[0])

    def key_press(self, event):
        if not self.waiting:
            return
        if event.keysym.lower() in RESERVED_KEYS:
            self.waiting = None
            self.refresh()
        elif self.waiting[0] == "key":
            self.assign("key", self.waiting[1], event.keysym)
        return "break"

    def assign(self, kind, output, value):
        settings = self.app.settings
        if kind == "pad":
            for other in OUTPUTS:  # one physical input drives one PS4 button
                settings["pad"][other] = [i for i in settings["pad"].get(other, []) if i != value]
            settings["pad"][output] = [value] if value else []
        else:
            for other in OUTPUTS:
                if settings["keys"].get(other, "").lower() == value.lower():
                    settings["keys"][other] = ""
            settings["keys"][output] = value
        self.waiting = None
        self.app.settings_changed()
        self.refresh()
        if value:
            label = gamepad.input_label(value) if kind == "pad" else key_label(value)
            self.prompt.set(f"{output} ← {label}")

    def reset(self):
        self.app.settings["keys"] = copy.deepcopy(DEFAULT_KEYS)
        self.app.settings["pad"] = copy.deepcopy(gamepad.DEFAULT_MAP)
        self.waiting = None
        self.app.settings_changed()
        self.refresh()
        self.prompt.set("Defaults restored.")

    def close(self):
        self.waiting = None
        self.app.remap_window = None
        self.window.destroy()
