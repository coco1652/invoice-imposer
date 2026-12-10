# -*- coding: utf-8 -*-
"""生成应用图标，纯标准库，不依赖 Pillow。

图形：蓝色圆角方块 + 上下两张白色「发票」+ 中间一条虚线，对应 A4 双联。

用法：
    python tools/make_icon.py

产出：
    build/app.ico       256/128/64/48/32/16 六尺寸，给 exe 用
    web/favicon.ico     48/32/16，给页面用（Edge --app 窗口的图标取自它）
"""

import os
import struct
import sys

SS = 512                                   # 超采样画布，之后降采样得到抗锯齿
BLUE = (37, 99, 235, 255)                  # #2563eb，与界面主色一致
WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)


def in_round_rect(u, v, x0, y0, x1, y1, r):
    if u < x0 or u > x1 or v < y0 or v > y1:
        return False
    cx = min(max(u, x0 + r), x1 - r)
    cy = min(max(v, y0 + r), y1 - r)
    dx, dy = u - cx, v - cy
    return dx * dx + dy * dy <= r * r


def in_dash(u, v):
    """中间那条裁切虚线：0.5 高度处，横向均分。"""
    if not (0.465 <= v <= 0.535):
        return False
    if not (0.14 <= u <= 0.86):
        return False
    phase = ((u - 0.14) / 0.72 * 7.0) % 1.0
    return phase < 0.55


def render():
    """返回 SS×SS 的像素行（每行是 (r,g,b,a) 元组列表）。"""
    rows = []
    for y in range(SS):
        v = (y + 0.5) / SS
        row = []
        for x in range(SS):
            u = (x + 0.5) / SS
            color = CLEAR
            if in_round_rect(u, v, 0.015, 0.015, 0.985, 0.985, 0.225):
                color = BLUE
                if in_round_rect(u, v, 0.195, 0.145, 0.805, 0.448, 0.042):
                    color = WHITE
                elif in_round_rect(u, v, 0.195, 0.552, 0.805, 0.855, 0.042):
                    color = WHITE
                elif in_dash(u, v):
                    color = WHITE
            row.append(color)
        rows.append(row)
    return rows


def downsample(rows, size):
    """箱式滤波降采样，顺带做抗锯齿。"""
    step = SS / size
    out = []
    for y in range(size):
        y0 = int(y * step)
        y1 = max(y0 + 1, int((y + 1) * step))
        line = []
        for x in range(size):
            x0 = int(x * step)
            x1 = max(x0 + 1, int((x + 1) * step))
            r = g = b = a = 0
            n = 0
            for yy in range(y0, min(y1, SS)):
                src = rows[yy]
                for xx in range(x0, min(x1, SS)):
                    px = src[xx]
                    r += px[0] * px[3]
                    g += px[1] * px[3]
                    b += px[2] * px[3]
                    a += px[3]
                    n += 1
            if a == 0:
                line.append((0, 0, 0, 0))
            else:
                line.append((r // a, g // a, b // a, a // n))
        out.append(line)
    return out


def dib_bytes(pixels, size):
    """单张图标的 BMP 数据：BITMAPINFOHEADER + 自下而上的 BGRA + AND 掩码。"""
    header = struct.pack(
        "<IiiHHIIiiII",
        40,               # biSize
        size,             # biWidth
        size * 2,         # biHeight（XOR + AND 两段）
        1,                # biPlanes
        32,               # biBitCount
        0,                # biCompression = BI_RGB
        size * size * 4,  # biSizeImage
        0, 0, 0, 0,
    )
    body = bytearray()
    for y in range(size - 1, -1, -1):
        for x in range(size):
            r, g, b, a = pixels[y][x]
            body += bytes((b, g, r, a))
    mask_row = ((size + 31) // 32) * 4
    body += b"\x00" * (mask_row * size)
    return header + bytes(body)


def write_ico(path, images):
    """images: [(size, pixels), ...]"""
    count = len(images)
    header = struct.pack("<HHH", 0, 1, count)
    entries = b""
    blobs = b""
    offset = 6 + 16 * count
    for size, pixels in images:
        data = dib_bytes(pixels, size)
        entries += struct.pack(
            "<BBBBHHII",
            size if size < 256 else 0,
            size if size < 256 else 0,
            0, 0, 1, 32, len(data), offset,
        )
        blobs += data
        offset += len(data)
    with open(path, "wb") as fh:
        fh.write(header + entries + blobs)
    return os.path.getsize(path)


def main():
    # CI 的 Windows 控制台默认 cp1252，直接 print 中文会 UnicodeEncodeError
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print("渲染中（%d×%d 超采样）…" % (SS, SS))
    rows = render()

    cache = {}
    def get(size):
        if size not in cache:
            cache[size] = downsample(rows, size)
        return cache[size]

    app_ico = os.path.join(root, "build", "app.ico")
    os.makedirs(os.path.dirname(app_ico), exist_ok=True)
    size_app = write_ico(app_ico, [(s, get(s)) for s in (256, 128, 64, 48, 32, 16)])
    print("build/app.ico      %6.1f KB" % (size_app / 1024.0))

    fav = os.path.join(root, "web", "favicon.ico")
    size_fav = write_ico(fav, [(s, get(s)) for s in (48, 32, 16)])
    print("web/favicon.ico    %6.1f KB" % (size_fav / 1024.0))


if __name__ == "__main__":
    main()
