"""Builds the ready-to-copy zip of the payload folder. Run: python tools/make_pager_zip.py"""
import os
import re
import zipfile

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
GAMES = os.path.join(REPO, "library", "user", "games")


def add(z, name, data, mode):
    info = zipfile.ZipInfo(name, (2026, 12, 14, 0, 0, 0))
    info.create_system = 3                              # Unix, so the permissions below are kept
    info.external_attr = mode << 16 | (0x10 if data is None else 0)
    info.compress_type = zipfile.ZIP_STORED if data is None else zipfile.ZIP_DEFLATED
    z.writestr(info, data or b"")


with open(os.path.join(GAMES, "RootTheJungle", "payload.sh"), "rb") as f:
    version = re.search(rb"^# Version: (\S+)", f.read(), re.M).group(1).decode()
os.makedirs(os.path.join(REPO, "dist"), exist_ok=True)
out = os.path.normpath(os.path.join(REPO, "dist", "RootTheJungle-%s.zip" % version))
with zipfile.ZipFile(out, "w") as z:
    for folder, dirs, files in os.walk(os.path.join(GAMES, "RootTheJungle")):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        rel = os.path.relpath(folder, GAMES).replace(os.sep, "/")
        add(z, rel + "/", None, 0o40755)
        for name in sorted(files):
            with open(os.path.join(folder, name), "rb") as f:
                data = f.read()
            assert b"\r" not in data, name + " has Windows line endings"
            add(z, rel + "/" + name, data, 0o100755 if name == "payload.sh" else 0o100644)
print(out)
