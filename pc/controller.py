"""Native desktop controller. Run: python pc/controller.py [--demo]."""
import argparse
import time
import tkinter as tk
from tkinter import ttk

import gamepad
import settings as prefs
from protocol import BUTTONS, DPAD, packet


class Controller:
    def __init__(self, root, demo=False):
        self.root, self.demo, self.link = root, demo, None
        self.sources = set()
        self.last_rx = 0.0
        self.rx_buffer = bytearray()
        self.pad, self.pad_next_scan = None, 0.0
        self.settings = prefs.load()
        self.remap_window = None
        self.keymap = {}
        self.root.title("Pico PS4 controller — experimental")
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")  # the clam theme honours the colours below on Linux
        style.map("TButton", background=[("pressed", "#2f6fd6"), ("active", "#dfe8f7")],
                  foreground=[("pressed", "white")])
        self.root.minsize(630, 600)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        outer = ttk.Frame(root, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Pico PS4 controller", font=("TkDefaultFont", 18, "bold")).pack(anchor="w")
        ttk.Label(outer, text="1. Pico plugged into the PS4, Arduino plugged into this PC.\n"
                  "2. Connect (the Arduino is picked and connected automatically at start).\n"
                  "3. Play with your gamepad, or hold the buttons below / use the keyboard.",
                  wraplength=600, justify="left").pack(anchor="w", pady=(4, 12))
        connection = ttk.Frame(outer)
        connection.pack(fill="x")
        self.port = ttk.Combobox(connection, width=26)
        self.port.pack(side="left", padx=(0, 6))
        ttk.Button(connection, text="Refresh ports", command=self.refresh).pack(side="left")
        self.baud = ttk.Combobox(connection, values=(19200, 38400), width=8, state="readonly")
        self.baud.set(19200)  # Arduino USB bridge; direct UART adapter uses 38400.
        self.baud.pack(side="left", padx=6)
        self.connect_button = ttk.Button(connection, text="Connect", command=self.connect)
        self.connect_button.pack(side="left")
        self.status = tk.StringVar(value="Demo: no hardware needed" if demo else "Disconnected")
        ttk.Label(outer, textvariable=self.status, wraplength=600).pack(anchor="w", pady=8)
        self.feedback = tk.StringVar(value="")
        ttk.Label(outer, textvariable=self.feedback, wraplength=600).pack(anchor="w", pady=(0, 8))
        grid = ttk.Frame(outer)
        grid.pack(fill="x")
        labels = list(DPAD) + list(BUTTONS)
        self.button_widgets = {}
        for i, name in enumerate(labels):
            button = ttk.Button(grid, text=name)
            self.button_widgets[name] = button
            button.grid(row=i // 6, column=i % 6, padx=3, pady=4, sticky="ew")
            # Mouse grabs deliver releases even when the pointer leaves a button.
            button.bind("<ButtonPress-1>", lambda e, n=name: self.mouse_press(e, n))
            button.bind("<ButtonRelease-1>", lambda e, n=name: self.mouse_release(e, n))
        for col in range(6):
            grid.columnconfigure(col, weight=1)
        ttk.Button(outer, text="Tap PS (250 ms)", command=self.tap_ps).pack(fill="x", pady=8)
        pad_line = ttk.Frame(outer)
        pad_line.pack(fill="x", pady=(0, 8))
        self.use_pad = tk.BooleanVar(value=gamepad.available())
        ttk.Checkbutton(pad_line, text="Use gamepad", variable=self.use_pad).pack(side="left")
        self.pad_status = tk.StringVar(value="Searching for a gamepad…" if gamepad.available()
                                       else "Gamepad input needs Linux")
        ttk.Label(pad_line, textvariable=self.pad_status).pack(side="left", padx=8)
        options_line = ttk.Frame(outer)
        options_line.pack(fill="x", pady=(0, 8))
        self.share_as_ps = tk.BooleanVar(value=self.settings["share_as_ps"])
        ttk.Checkbutton(options_line, text="Share button acts as PS (any input)",
                        variable=self.share_as_ps, command=self.settings_changed).pack(side="left")
        ttk.Button(options_line, text="Remap buttons…", command=self.open_remap).pack(side="right")
        self.values = []
        for name, maximum, initial in (("Left X", 65535, 32768), ("Left Y", 65535, 32768),
                                       ("Right X", 65535, 32768), ("Right Y", 65535, 32768),
                                       ("L2 pressure", 255, 0), ("R2 pressure", 255, 0)):
            line = ttk.Frame(outer)
            line.pack(fill="x")
            ttk.Label(line, text=name, width=13).pack(side="left")
            value = tk.IntVar(value=initial)
            self.values.append(value)
            tk.Scale(line, variable=value, from_=0, to=maximum, orient="horizontal",
                     showvalue=False, resolution=1, highlightthickness=0).pack(side="left", fill="x", expand=True)
        ttk.Button(outer, text="Release all / center sticks (Escape)", command=self.release).pack(fill="x", pady=10)
        ttk.Label(outer, text="Keyboard keys work while this window is focused; see Remap buttons… for "
                  "the list (default: arrows, Z/X/A/S, Q/W, 1/2, Enter, Backspace, P, T). "
                  "Buttons light up while held, from any input.\n"
                  "The gamepad keeps working when this window is in the background.\n"
                  "PS4 first-time setup and authentication are not guaranteed (see README).",
                  wraplength=600, justify="left").pack(anchor="w")
        self.active = tk.StringVar()
        ttk.Label(outer, textvariable=self.active).pack(anchor="w", pady=6)
        root.bind("<KeyPress>", self.key_press)
        root.bind("<KeyRelease>", self.key_release)
        root.bind("<FocusOut>", lambda e: root.after_idle(self.focus_check))
        if self.refresh() and not demo:
            root.after(300, self.connect)  # an Arduino is present: connect right away
        self.settings_changed(save=False)
        root.after(20, self.tick)

    def settings_changed(self, save=True):
        self.settings["share_as_ps"] = bool(self.share_as_ps.get())
        self.keymap = {key.lower(): output for output, key in self.settings["keys"].items() if key}
        if save:
            try:
                prefs.save(self.settings)
            except OSError as error:
                self.status.set(f"Could not save settings: {error}")

    def open_remap(self):
        if self.remap_window:
            self.remap_window.window.lift()
        else:
            self.remap_window = prefs.RemapWindow(self)

    def refresh(self):
        if self.demo:
            return
        try:
            from serial.tools import list_ports
        except ImportError:
            self.status.set("Install dependencies: python -m pip install -r requirements.txt")
            return False
        found = list_ports.comports()
        # Only USB serial devices are useful here; Linux also lists dozens of unused /dev/ttyS*.
        usb = [p for p in found if p.vid is not None]
        usb.sort(key=lambda p: ("arduino" not in f"{p.manufacturer} {p.description}".lower(), p.device))
        ports = [p.device for p in (usb or found)]
        self.port["values"] = ports
        if self.port.get() not in ports:
            self.port.set(ports[0] if usb else "")
        if not usb:
            self.status.set("No Arduino found: plug it in, then click Refresh ports")
        return bool(usb)

    def connect(self):
        if self.link:
            self.disconnect()
            return
        if self.demo:
            self.status.set("Demo: showing local inputs only")
            return
        try:
            import serial
            self.release()
            self.link = serial.Serial(self.port.get(), int(self.baud.get()), timeout=0, write_timeout=0.1)
            self.last_rx = 0.0
            self.rx_buffer.clear()
            self.connect_button.configure(text="Disconnect")
            self.status.set(f"Connecting to {self.port.get()}… (the Arduino restarts for about two seconds)")
            self.connected_at = time.monotonic()
            self.root.focus_set()
        except (ImportError, OSError, ValueError) as error:
            self.status.set(str(error))

    def disconnect(self):
        self.release()
        if self.link:
            try:
                self.link.write(packet())
            except OSError:
                pass
            self.link.close()
        self.link = None
        self.connect_button.configure(text="Connect")
        self.feedback.set("")
        self.status.set("Disconnected (the Pico releases all inputs within 300 ms)")

    def mouse_press(self, event, name):
        event.widget.grab_set()
        self.sources.add(("mouse", name))

    def mouse_release(self, event, name):
        self.sources.discard(("mouse", name))
        event.widget.grab_release()

    def key_press(self, event):
        if event.keysym == "Escape":
            self.release()
        elif not isinstance(self.root.focus_get(), (ttk.Combobox, ttk.Entry)):
            # Stored by key, resolved each tick, so remapping applies even while held.
            self.sources.add(("key", event.keysym.lower()))

    def key_release(self, event):
        self.sources.discard(("key", event.keysym.lower()))

    def tap_ps(self):
        source = (time.monotonic_ns(), "PS")
        self.sources.add(source)
        self.root.after(250, lambda: self.sources.discard(source))

    def focus_check(self):
        if self.root.focus_get() is None:
            self.release()

    def release(self):
        self.sources.clear()
        for index, value in enumerate(self.values):
            value.set(32768 if index < 4 else 0)
        try:
            grabbed = self.root.grab_current()
        except KeyError:  # Tk's own combobox dropdown holds the grab; not ours to release
            grabbed = None
        if grabbed:
            grabbed.grab_release()

    def drop_pad(self, message):
        if self.pad:
            self.pad.close()
        self.pad = None
        self.pad_status.set(message)

    def poll_pad(self):
        """Return the live gamepad, (re)scanning every two seconds; works without window focus."""
        if not self.use_pad.get() or not gamepad.available():
            if self.pad:
                self.drop_pad("Gamepad off")
            return None
        if self.pad is None and time.monotonic() >= self.pad_next_scan:
            self.pad_next_scan = time.monotonic() + 2
            for path, name in gamepad.find_devices():
                try:
                    self.pad = gamepad.Gamepad(path, name)
                    self.pad_status.set(f"Gamepad: {name}")
                    break
                except OSError as error:
                    self.pad_status.set(f"Cannot open {name}: {error}")
            else:
                if not self.pad and not self.pad_status.get().startswith("Cannot"):
                    self.pad_status.set("No gamepad found; plug one in")
        if self.pad:
            try:
                self.pad.poll()
            except OSError:
                self.drop_pad("Gamepad disconnected; searching…")
        return self.pad

    def tick(self):
        pressed = {self.keymap.get(value) if kind == "key" else value for kind, value in self.sources}
        pressed.discard(None)
        axes = [v.get() for v in self.values[:4]]
        triggers = [v.get() for v in self.values[4:]]
        pad = self.poll_pad()
        remap = self.remap_window
        if pad and remap and remap.waiting and remap.waiting[0] == "pad":
            remap.pad_tick(pad.active_inputs)  # capturing a binding: don't send the press
        elif pad:
            pressed |= pad.pressed(self.settings["pad"])
            # Per axis, whichever input is further from centre wins (slider or stick).
            axes = [p if abs(p - 32768) > abs(a - 32768) else a for p, a in zip(pad.axes, axes)]
            triggers = [max(p, t) for p, t in zip(pad.triggers, triggers)]
        if self.share_as_ps.get() and "Share" in pressed:
            pressed.discard("Share")
            pressed.add("PS")
        for name, widget in self.button_widgets.items():
            widget.state(["pressed"] if name in pressed else ["!pressed"])
        held = sorted(pressed)
        for label, value in zip(("LX", "LY", "RX", "RY"), axes):
            if abs(value - 32768) > 1000:
                held.append(f"{label} {round((value - 32768) / 327.68):+d}%")
        for label, value in zip(("L2", "R2"), triggers):
            if value and label not in pressed:
                held.append(f"{label} {round(value / 2.55)}%")
        self.active.set("Sending: " + (", ".join(held) or "nothing pressed"))
        if self.link:
            try:
                data = packet(pressed, tuple(axes), tuple(triggers))
                if self.link.write(data) != len(data):
                    raise OSError("Incomplete serial write")
                self.rx_buffer.extend(self.link.read(512))
                while b"\n" in self.rx_buffer:
                    line, _, rest = self.rx_buffer.partition(b"\n")
                    self.rx_buffer[:] = rest
                    if line.startswith(b"PICO_DS4 "):
                        self.feedback.set(line.decode("ascii", errors="replace"))
                        self.last_rx = time.monotonic()
                if len(self.rx_buffer) > 1024:
                    self.rx_buffer.clear()
                if time.monotonic() - getattr(self, "connected_at", 0) > 2:
                    self.status.set(f"Connected to {self.link.port}: sending to the Pico 50 times a second")
                if self.last_rx and time.monotonic() - self.last_rx > 2:
                    self.feedback.set("")
            except (OSError, ValueError) as error:
                self.disconnect()
                self.status.set("Serial error: " + str(error))
        self.root.after(20, self.tick)

    def close(self):
        if self.remap_window:
            self.remap_window.close()
        self.disconnect()
        self.drop_pad("")
        self.root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Open without pyserial or hardware")
    args = parser.parse_args()
    app = tk.Tk()
    Controller(app, args.demo)
    app.mainloop()

