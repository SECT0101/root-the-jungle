"""Runs the real play_pager.py with ordinary files standing in for the Pager's screen, buttons, buzzer and motor.

Run: python tools/test_pager.py [slow | stop]   (slow = pretend each picture takes the Pager's ~100 ms,
                                                stop = the payload stops the game in the middle of a level, more than once)
"""
import gc
import os
import runpy
import struct
import sys
import tempfile
import threading
import time

GAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "library", "user", "games", "RootTheJungle", "game")
SLOW, STOP = "slow" in sys.argv, "stop" in sys.argv
UP, DOWN, LEFT, RIGHT, A, B = 103, 108, 105, 106, 305, 304
work = tempfile.mkdtemp(prefix="rootthejungle_")


def path(name, data=b""):
    full = os.path.join(work, name)
    with open(full, "wb") as f:
        f.write(data)
    return full


if not hasattr(os, "pwrite"):                           # Windows
    def pwrite(fd, data, at):
        os.lseek(fd, at, 0)
        return os.write(fd, data)
    os.pwrite, os.O_NONBLOCK = pwrite, 0
if os.name == "nt":                                     # screen and button files must not be read as text
    real_open = os.open
    os.open = lambda p, flags, *more: real_open(p, flags | os.O_BINARY, *more)
if SLOW:
    fast = os.pwrite

    def slow(fd, data, at):
        time.sleep(0.1)
        return fast(fd, data, at)
    os.pwrite = slow

fb, keys = path("fb", bytes(480 * 444)), path("keys")
os.mkdir(os.path.join(work, "buzzer"))
for name, data in (("buzzer/frequency", b"1000\n"), ("buzzer/brightness", b"0\n"), ("motor", b"0\n")):
    path(name, data)
report, progress = os.path.join(work, "speed.txt"), os.path.join(work, "progress.txt")
os.environ.update(JNG_FB=fb, JNG_INPUT=keys, JNG_BUZZER=os.path.join(work, "buzzer"),
                  JNG_VIBRATOR=os.path.join(work, "motor"), JNG_REPORT=report, JNG_SAVE=progress)
pictures = []


def press(code, seconds):
    with open(keys, "ab", buffering=0) as f:
        f.write(struct.pack("llHHi", 0, 0, 1, code, 1) + struct.pack("llHHi", 0, 0, 0, 0, 0))
        time.sleep(seconds)
        f.write(struct.pack("llHHi", 0, 0, 1, code, 0))
    time.sleep(0.35)


def look(name):
    with open(fb, "rb") as f:
        pictures.append((name, f.read()))


def fingers():
    time.sleep(2.5)
    look("title")
    press(A, 0.1)
    look("guide")
    press(A, 0.1)
    time.sleep(0.5)                                     # the level is painted
    press(RIGHT, 1.2)
    press(A, 0.1)
    look("play")
    press(B, 0.1)
    look("pause")
    press(A, 0.1)
    for thing in gc.get_objects():                      # as if the gate had just been reached
        if type(thing).__name__ == "World":
            thing.loot = ["ruby", "key", "dish", "chest", "pine"]
            thing.x, thing.y, thing.state, thing.safe = 398.0, 152.0, "ground", 99
            thing.enter(13)
    time.sleep(1)
    look("won")
    press(A, 0.1)                                       # on to level 2
    look("guide 2")
    press(A, 0.1)
    time.sleep(0.5)
    look("level 2")
    press(B, 2.4)                                       # long press leaves from anywhere


def stopper():
    """Starts a level and stops the game from outside, as the payload does with SIGTERM."""
    import signal
    time.sleep(2)
    press(A, 0.1)
    time.sleep(0.4)
    press(A, 0.1)
    time.sleep(0.5)
    for thing in gc.get_objects():
        if type(thing).__name__ == "World":
            thing.score = 4321
    time.sleep(0.3)
    signal.raise_signal(signal.SIGTERM)
    for _ in range(20):                                 # more stop signals while it cleans up change nothing
        time.sleep(0.005)
        signal.raise_signal(signal.SIGTERM)
        if hasattr(signal, "SIGHUP"):
            signal.raise_signal(signal.SIGHUP)


threading.Thread(target=stopper if STOP else fingers, daemon=True).start()
sys.path.insert(0, GAME)
sys.dont_write_bytecode = True
start = time.monotonic()
try:
    runpy.run_path(os.path.join(GAME, "play_pager.py"), run_name="__main__")
except SystemExit:                                      # how the game leaves after SIGTERM
    assert STOP
print("game ended by itself after %.0f s" % (time.monotonic() - start))
if STOP:
    with open(fb, "rb") as f:
        assert not any(f.read()), "screen not cleared"
    with open(os.path.join(work, "motor"), "rb") as f:
        assert f.read().split()[0] == b"0", "motor left on"
    with open(progress) as f:
        assert f.read().split()[0] == "4321", "the score of a stopped level was not saved"
    print("stopped in a level: score saved, screen cleared, motor off")
    sys.exit(0)
for name, data in pictures:
    assert len(data) == 480 * 444 and len(set(data)) > 4, name
assert len({data for _, data in pictures}) == 7, "two screens look the same"
with open(fb, "rb") as f:
    assert not any(f.read()), "screen not cleared"
for name, wanted in (("motor", b"0"), ("buzzer/brightness", b"0"), ("buzzer/frequency", b"1000")):
    with open(os.path.join(work, name), "rb") as f:
        assert f.read().split()[0] == wanted, name
with open(report) as f:
    text = f.read()
assert "playing:" in text, text
print(text)
with open(progress) as f:
    score, left, *second = (int(n) for n in f.read().split())
assert score > 3000 and 200 < left < 240 and second == [0, 0, 0, 0], "progress not saved"
print("screens, buttons, buzzer, motor, saved progress and report are all fine")
