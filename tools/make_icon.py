# -*- coding: utf-8 -*-
"""生成应用图标 assets/icon.ico（和托盘图标同一个画法：Teams 紫圆角方块 + 白色 ¥）。

用法：python tools/make_icon.py
"""
import ctypes
import importlib.util
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def load_app():
    spec = importlib.util.spec_from_file_location("salary_ticker", os.path.join(ROOT, "salary_ticker.pyw"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def png_bytes(size, bgra):
    """BGRA 像素 -> PNG（RGBA）"""
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # 无滤波
        for x in range(size):
            i = (y * size + x) * 4
            b, g, r, a = bgra[i:i + 4]
            rows += bytes((r, g, b, a))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
            + chunk(b"IEND", b""))


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    app = load_app()
    images = [png_bytes(s, app.make_tray_icon(s, pixels_only=True)) for s in SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    for s, data in zip(SIZES, images):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    out = os.path.join(ROOT, "assets", "icon.ico")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(header + entries + b"".join(images))
    print("wrote", out)


if __name__ == "__main__":
    main()
