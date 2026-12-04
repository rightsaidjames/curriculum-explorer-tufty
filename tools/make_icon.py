"""Generate the 24x24 menu icon (an open book with a list of lines)."""
import os
import struct
import zlib

ART = [
    "........................",
    "........................",
    "..xxxxxxxx....xxxxxxxx..",
    ".xxxxxxxxxx..xxxxxxxxxx.",
    ".xxooooooxxxxxxooooooxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxooooooxxxxxxoooooxxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxoooooxxxxxxxooooooxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxooooooxxxxxxooooxxxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxoooxxxxxxxxxooooooxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxooooooxxxxxxoooooxxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxxxxxxxxxxxxxxxxxxxxx.",
    ".xxxxxxxxxxooxxxxxxxxxx.",
    "..xxxxxxxxooooxxxxxxxx..",
    "........................",
    "........................",
    "........................",
    "........................",
    "........................",
]
COLOURS = {".": (0, 0, 0, 0), "x": (29, 78, 216, 255), "o": (250, 204, 21, 255)}


def png(path):
    rows = b"".join(b"\x00" + bytes(c for ch in line for c in COLOURS[ch]) for line in ART)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 24, 24, 8, 6, 0, 0, 0))
    out += chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(out)


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    png(os.path.join(root, "app", "curriculum_explorer", "icon.png"))
    print("wrote app/curriculum_explorer/icon.png")
