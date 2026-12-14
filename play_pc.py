"""Plays Root the Jungle in a Windows window. Run: python play_pc.py"""
import array
import ctypes
import math
import os
import struct
import sys
import tempfile
import time
import tkinter as tk
import winsound
from ctypes import wintypes

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "library", "user", "games", "RootTheJungle", "game"))

import world as st
from game import Game
from play_pager import load_progress, save_progress
from sounds import RANK, TUNES

W, H = 480, 222
SAVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.txt")
KEYS = {"Up": st.UP, "w": st.UP, "Down": st.DOWN, "s": st.DOWN, "Left": st.LEFT, "a": st.LEFT,
        "Right": st.RIGHT, "d": st.RIGHT, "space": st.A, "z": st.A, "Return": st.A,
        "x": st.B, "p": st.B, "Escape": st.B}


class Buzzer:
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix="rootthejungle_")
        self.until, self.rank = 0.0, -1
        self.len = {}
        rate = 22050
        for name, notes in TUNES.items():
            out = array.array("h")
            for hz, ms in notes:
                n = rate * ms // 1000
                out.extend(0 if not hz else (2600 if int(i * hz * 2 / rate) % 2 else -2600) for i in range(n))
            data = out.tobytes()
            with open(self.path(name), "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt "
                        + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
                        + b"data" + struct.pack("<I", len(data)) + data)
            self.len[name] = len(out) / rate

    def path(self, name):
        return os.path.join(self.dir, name + ".wav")

    def play(self, names):
        if not names:
            return
        name = max(names, key=RANK.get)
        now = time.perf_counter()
        if now < self.until and RANK[name] < self.rank:
            return
        winsound.PlaySound(self.path(name), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        self.until, self.rank = now + self.len[name], RANK[name]

    def close(self):
        winsound.PlaySound(None, 0)
        for name in TUNES:
            os.remove(self.path(name))
        os.rmdir(self.dir)


class Header(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("planes", wintypes.WORD),
                ("bits", wintypes.WORD), ("compression", wintypes.DWORD), ("image", wintypes.DWORD),
                ("xppm", wintypes.LONG), ("yppm", wintypes.LONG), ("used", wintypes.DWORD),
                ("important", wintypes.DWORD), ("masks", wintypes.DWORD * 3)]


class Window:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)      # keep the pixels sharp
        except (AttributeError, OSError):
            pass
        self.root = tk.Tk()
        self.root.title("Root the Jungle")
        self.root.resizable(False, False)
        self.scale = max(2, min(3, self.root.winfo_screenwidth() // 600))
        self.frame = tk.Frame(self.root, bg="black")
        self.frame.pack()
        self.resize(0)
        self.held = self.pressed = 0
        self.down = set()
        self.root.bind("<KeyPress>", self.key_down)
        self.root.bind("<KeyRelease>", self.key_up)
        self.root.bind("<FocusOut>", self.drop_keys)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.gdi, self.user = ctypes.windll.gdi32, ctypes.windll.user32
        self.user.GetDC.restype = wintypes.HDC
        self.user.GetDC.argtypes = [wintypes.HWND]
        self.user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        self.gdi.StretchDIBits.argtypes = [wintypes.HDC] + [ctypes.c_int] * 8 + [
            ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, wintypes.DWORD]
        self.head = Header(40, W, H, 1, 16, 3, W * H * 2, 0, 0, 0, 0, (0xF800, 0x07E0, 0x001F))
        self.pixels = array.array("H", bytes(W * H * 2))
        self.open = True
        self.buzzer = Buzzer()
        self.game = Game(load_progress(SAVE))
        self.saved, self.b_for = self.game.keep(), 0
        self.root.focus_force()
        self.next = time.perf_counter()
        self.tick()

    def resize(self, change):
        self.scale = max(1, min(6, self.scale + change))
        self.frame.config(width=W * self.scale, height=H * self.scale)

    def key_down(self, e):
        k = e.keysym if len(e.keysym) > 1 else e.keysym.lower()
        if k in ("plus", "equal", "minus"):
            self.resize(-1 if k == "minus" else 1)
        elif k in KEYS and k not in self.down:
            self.down.add(k)
            self.held |= KEYS[k]
            self.pressed |= KEYS[k]

    def key_up(self, e):
        k = e.keysym if len(e.keysym) > 1 else e.keysym.lower()
        self.down.discard(k)
        self.held = 0
        for d in self.down:
            self.held |= KEYS[d]

    def drop_keys(self, _):
        self.down.clear()
        self.held = 0

    def show(self):
        start = time.perf_counter()
        parts = self.game.draw()
        self.game.measured(self.game.mode, 0, time.perf_counter() - start, 0)
        for column, part in parts:              # screen columns to Windows' bottom-up rows
            native = array.array("H", bytes(part))
            for i in range(len(native) // H):
                self.pixels[column + i::W] = native[i * H:(i + 1) * H]
        hwnd = self.frame.winfo_id()
        dc = self.user.GetDC(hwnd)
        self.gdi.StretchDIBits(dc, 0, 0, W * self.scale, H * self.scale, 0, 0, W, H,
                               self.pixels.buffer_info()[0], ctypes.byref(self.head), 0, 0x00CC0020)
        self.user.ReleaseDC(hwnd, dc)

    def tick(self):
        if not self.open:
            return
        sounds = self.game.update(self.held | self.pressed, self.pressed)
        self.pressed = 0
        self.buzzer.play(sounds)
        self.show()
        if self.game.keep() != self.saved:
            self.saved = self.game.keep()
            save_progress(SAVE, self.saved)
        self.b_for = self.b_for + 1 if self.held & st.B else 0
        if self.game.quit or self.b_for > 2 * st.FPS:       # holding B always exits, as on the Pager
            self.close()
            return
        self.next = max(self.next + 1 / st.FPS, time.perf_counter() - 0.1)
        self.root.after(max(1, math.ceil((self.next - time.perf_counter()) * 1000)), self.tick)

    def close(self):
        self.open = False
        self.game.bank()
        if self.game.keep() != self.saved:
            save_progress(SAVE, self.game.keep())
        self.buzzer.close()
        self.root.destroy()


if __name__ == "__main__":
    Window().root.mainloop()
