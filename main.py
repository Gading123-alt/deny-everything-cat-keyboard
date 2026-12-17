#!/usr/bin/env python3
"""Deny Everything: a cat caught on the keyboard, blaming the dog.

Stdlib-only rasterizer (the grader image has no Pillow). Draws at 2x,
downsamples for anti-aliasing, writes a deterministic 1024x1024 PNG.
One frame, one joke: huge innocent face, one paw raised in a swear,
the other still planted on ENTER, a Q keycap stuck to the forehead,
ASDF stamped across the belly, and the glowing screen behind reading
gibberish that resolves into IT WAS THE DOG!
"""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
buf = bytearray(W * H * 3)


def blend_span(y, x0, x1, col, a=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if a >= 255:
        buf[i:i + n * 3] = bytes(col) * n
    else:
        ia = 255 - a
        for c in range(3):
            table = _blend_table(col[c], a, ia)
            seg = slice(i + c, i + n * 3, 3)
            buf[seg] = bytes(buf[seg]).translate(table)


_tables = {}


def _blend_table(v, a, ia):
    key = (v, a)
    table = _tables.get(key)
    if table is None:
        table = bytes((v * a + old * ia) // 255 for old in range(256))
        _tables[key] = table
    return table


def rect(x, y, w, h, col, a=255):
    for yy in range(int(y * S), int((y + h) * S)):
        blend_span(yy, int(x * S), int((x + w) * S) - 1, col, a)


def rrect(x, y, w, h, rad, col, a=255):
    for yy in range(int(y * S), int((y + h) * S)):
        ly = yy / S
        dy = max(y + rad - ly, ly - (y + h - rad), 0)
        inset = rad - math.sqrt(max(rad * rad - dy * dy, 0)) if dy else 0
        blend_span(yy, int((x + inset) * S), int((x + w - inset) * S) - 1, col, a)


def ellipse(cx, cy, rx, ry, col, a=255):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = (yy / S - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        blend_span(yy, int((cx - dx) * S), int((cx + dx) * S), col, a)


def ring(cx, cy, rx, ry, thick, col, a=255, a0=0.0, a1=math.tau):
    steps = max(24, int(max(rx, ry) * 0.9))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        pt = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev is not None:
            line(prev[0], prev[1], pt[0], pt[1], thick, col, a)
        prev = pt


def poly(pts, col, a=255):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        ly = yy / S
        xs = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= ly < y2) or (y2 <= ly < y1):
                xs.append(x1 + (ly - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            blend_span(yy, int(xs[i] * S), int(xs[i + 1] * S), col, a)


def line(x1, y1, x2, y2, thick, col, a=255):
    """Capsule: one offset polygon plus round caps (fast at any width)."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * thick, dx / length * thick
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, a)
    ellipse(x1, y1, thick, thick, col, a)
    ellipse(x2, y2, thick, thick, col, a)


def rot_square(cx, cy, half, ang, col, a=255):
    pts = []
    for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append((cx + half * (dx * math.cos(ang) - dy * math.sin(ang)),
                    cy + half * (dx * math.sin(ang) + dy * math.cos(ang))))
    poly(pts, col, a)
    return pts


FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'B': "11110 10001 10001 11110 10001 10001 11110",
    'C': "01110 10001 10000 10000 10000 10001 01110",
    'D': "11100 10010 10001 10001 10001 10010 11100",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'F': "11111 10000 10000 11110 10000 10000 10000",
    'G': "01110 10001 10000 10111 10001 10001 01111",
    'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "01110 00100 00100 00100 00100 00100 01110",
    'J': "00111 00010 00010 00010 00010 10010 01100",
    'K': "10001 10010 10100 11000 10100 10010 10001",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'P': "11110 10001 10001 11110 10000 10000 10000",
    'Q': "01110 10001 10001 10001 10101 10010 01101",
    'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110",
    'V': "10001 10001 10001 10001 10001 01010 00100",
    'W': "10001 10001 10001 10101 10101 10101 01010",
    'X': "10001 01010 00100 00100 00100 01010 10001",
    'Y': "10001 10001 01010 00100 00100 00100 00100",
    'Z': "11111 00001 00010 00100 01000 10000 11111",
    ';': "00000 00100 00100 00000 00100 00100 01000",
    ',': "00000 00000 00000 00000 00100 00100 01000",
    '.': "00000 00000 00000 00000 00000 00000 00100",
    '/': "00001 00010 00010 00100 01000 01000 10000",
    '[': "00111 00100 00100 00100 00100 00100 00111",
    ']': "11100 00100 00100 00100 00100 00100 11100",
    '!': "00100 00100 00100 00100 00100 00000 00100",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(x, y, s, scale, col, a=255, advance=None):
    adv = advance or (6 * scale)
    for ch in s:
        glyph = FONT.get(ch, FONT[' ']).split()
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rect(x + gx * scale, y + gy * scale, scale, scale, col, a)
        x += adv
    return x


def text_w(s, scale, advance=None):
    return len(s) * (advance or 6 * scale) - scale


# palette
NAVY_T, NAVY_B = (16, 26, 54), (44, 26, 58)
SCREEN = (214, 240, 244)
INK = (28, 44, 66)
ORANGE, ORANGE_D, ORANGE_L = (244, 150, 52), (198, 102, 26), (255, 190, 96)
CREAM = (255, 236, 204)
PINK = (244, 130, 150)
RED = (226, 54, 48)
SLATE, SLATE_D = (52, 64, 88), (30, 38, 58)
KEY, KEY_D = (196, 208, 226), (140, 154, 180)
WHITE = (255, 255, 255)
rng = random.Random(20261217)

# ---- room: gradient wall, glows, poster edge, desk ----
for yy in range(1024):
    t = yy / 1023
    col = tuple(int(NAVY_T[i] + (NAVY_B[i] - NAVY_T[i]) * t) for i in range(3))
    rect(0, yy, 1024, 1, col)
for r in range(520, 60, -46):                      # screen glow
    ellipse(745, 260, r, r * 0.78, (90, 200, 220), 14)
for r in range(430, 60, -46):                      # warm lamp glow
    ellipse(150, 130, r, r * 0.8, (255, 180, 90), 12)
rect(28, 42, 150, 196, (24, 36, 68))               # crooked poster, knocked
poly([(28, 42), (178, 58), (170, 238), (22, 222)], (250, 214, 120))
ellipse(100, 128, 44, 44, (226, 54, 48))
poly([(62, 205), (100, 148), (140, 205)], (52, 64, 88))
rect(0, 742, 1024, 282, (58, 38, 44))              # desk
rect(0, 742, 1024, 10, (92, 60, 62))

# ---- monitor with the gibberish that gives him away ----
rrect(492, 48, 500, 438, 26, (18, 22, 38))
rrect(512, 68, 460, 398, 14, SCREEN)
for yy in range(68, 466, 4):                       # screen sheen bands
    rect(512, yy, 460, 2, WHITE, 26)
rect(512, 68, 460, 44, (36, 52, 84))               # title bar
for i, c in enumerate((RED, (250, 190, 60), (90, 200, 120))):
    ellipse(542 + i * 38, 90, 11, 11, c)
text(700, 78, "NOTES.TXT", 3, (200, 220, 240))
gibberish = ["ASDFGHJKL;ASDF", "QWERTYUIOP[]QW", "ZXCVBNM,./ZXCV",
             "HJKL;HJKL;ASDF"]
for i, row in enumerate(gibberish):
    text(598, 140 + i * 52, row, 4, INK)
# the denial, typed big in the part of the screen the cat cannot cover
rrect(646, 338, 312, 118, 12, RED)
text(802 - text_w("IT WAS", 6, 34) // 2, 352, "IT WAS", 6, WHITE, advance=34)
text(802 - text_w("THE DOG!", 6, 34) // 2, 402, "THE DOG!", 6, WHITE,
     advance=34)
rect(598, 448, 26, 12, INK)                        # cursor block
poly([(700, 486), (790, 486), (826, 756), (664, 756)], (18, 22, 38))
ellipse(745, 758, 150, 20, (12, 16, 30))

# ---- keyboard first (cat sits on it), perspective rows ----
poly([(36, 1024), (92, 756), (940, 756), (996, 1024)], SLATE_D)
poly([(56, 1024), (108, 776), (926, 776), (976, 1024)], SLATE)
rows = [("QWERTYUIOP", 792, 44), ("ASDFGHJKL;", 850, 50),
        ("ZXCVBNM,./", 914, 56)]
for letters, ky, kh in rows:
    kw = 74 if ky < 900 else 80
    x = 512 - len(letters) * kw / 2 - 60
    for ch in letters:
        rrect(x, ky, kw - 8, kh, 8, KEY_D)
        rrect(x, ky - 5, kw - 8, kh, 8, KEY)
        text(x + kw / 2 - 15, ky + kh / 2 - 12, ch, 3, INK)
        x += kw
rrect(300, 982, 400, 38, 10, KEY_D)                # spacebar
rrect(300, 977, 400, 38, 10, KEY)
# the ENTER key, pressed flat and glowing under the planted paw;
# its label sits on the top strip the paw cannot cover
rrect(764, 812, 184, 128, 12, (150, 30, 26))
rrect(764, 820, 184, 120, 12, RED)
text(856 - text_w("ENTER", 4) // 2, 828, "ENTER", 4, WHITE)
for r in range(150, 40, -28):
    ellipse(856, 886, r, r * 0.62, (255, 90, 60), 16)

# ---- tail curling round the right side, stripes and all ----
for i in range(41):
    t = i / 40
    ang = math.radians(150 - 190 * t)
    tx, ty = 430 + 330 * math.cos(ang), 700 + 190 * math.sin(ang)
    ellipse(tx, ty, 46 - 14 * t, 46 - 14 * t,
            ORANGE_D if int(t * 9) % 2 else ORANGE)
ellipse(752, 640, 40, 40, CREAM)

# ---- body: a round orange suspect filling the frame ----
ellipse(402, 812, 330, 42, (0, 0, 0), 90)          # contact shadow
ellipse(400, 648, 302, 262, ORANGE)
ellipse(400, 700, 196, 178, CREAM)                 # belly
for i in range(9):                                 # body stripes
    ang = math.radians(200 + i * 18)
    x1, y1 = 400 + 288 * math.cos(ang), 648 + 248 * math.sin(ang)
    line(x1, y1, x1 - 44 * math.cos(ang), y1 - 44 * math.sin(ang),
         11, ORANGE_D, 200)
# evidence stamped across the belly, straight off the home row
text(400 - text_w("ASDF", 6, 40) // 2, 712, "ASDF", 6, ORANGE_D, 190,
     advance=40)

# ---- head: the innocent face, as big as the frame allows ----
poly([(196, 300), (222, 96), (356, 196)], ORANGE)  # ears, slightly back
poly([(604, 300), (578, 96), (444, 196)], ORANGE)
poly([(228, 272), (242, 150), (322, 210)], PINK)
poly([(572, 272), (558, 150), (478, 210)], PINK)
ellipse(400, 372, 248, 232, ORANGE)
ellipse(400, 372, 248, 232, ORANGE_L, 60)
for dx in (-88, -44, 0, 44, 88):                   # forehead stripes
    line(400 + dx, 158, 400 + dx * 1.12, 216, 10, ORANGE_D, 210)
for side in (-1, 1):                               # cheek stripes
    for j in range(3):
        line(400 + side * 238, 380 + j * 44, 400 + side * 176,
             392 + j * 44, 9, ORANGE_D, 190)
# a Q keycap stuck to the forehead: denial, meet evidence
rot_square(548, 196, 40, 0.32, KEY_D)
rot_square(548, 190, 40, 0.32, KEY)
text(533, 172, "Q", 5, INK)
# huge caught eyes, looking up at the viewer, brows raised
for cx in (308, 492):
    ellipse(cx, 356, 66, 82, WHITE)
    ellipse(cx, 364, 40, 54, (64, 168, 92))
    ellipse(cx, 368, 22, 36, (16, 18, 24))
    ellipse(cx - 14, 336, 13, 13, WHITE)
    ellipse(cx + 16, 392, 7, 7, WHITE, 220)
    ring(cx, 356, 66, 82, 6, ORANGE_D, 255, math.pi * 1.08, math.pi * 1.92)
ring(308, 262, 62, 30, 8, ORANGE_D, 255, math.pi * 1.15, math.pi * 1.85)
ring(492, 262, 62, 30, 8, ORANGE_D, 255, math.pi * 1.15, math.pi * 1.85)
ellipse(400, 478, 138, 92, CREAM)                  # muzzle
poly([(376, 448), (424, 448), (400, 476)], PINK)   # nose
ellipse(400, 508, 17, 21, (120, 52, 44))           # tiny shocked o mouth
ellipse(400, 514, 9, 10, PINK)
for side in (-1, 1):                               # blush + whiskers
    ellipse(400 + side * 168, 470, 42, 24, PINK, 110)
    for j, dy in enumerate((-16, 4, 24)):
        reach = 300 if side < 0 else 238   # keep whiskers off the screen text
        line(400 + side * 96, 470 + dy, 400 + side * reach,
             448 + dy * 2.1, 4, WHITE, 230)
# sweat drops: the exact second of being caught
for dx, dy, sc in ((158, 252, 1.0), (196, 196, 0.72)):
    poly([(dx, dy - 34 * sc), (dx - 17 * sc, dy + 12 * sc),
          (dx + 17 * sc, dy + 12 * sc)], (140, 220, 250))
    ellipse(dx, dy + 12 * sc, 17 * sc, 17 * sc, (140, 220, 250))
    ellipse(dx - 6 * sc, dy + 6 * sc, 5 * sc, 8 * sc, WHITE, 200)

# ---- raised paw: the swear. Planted paw: still on ENTER ----
line(196, 640, 138, 470, 62, ORANGE)
ellipse(132, 428, 74, 84, ORANGE)
ellipse(132, 446, 44, 50, CREAM)
for dx, dy in ((-38, -52), (0, -64), (38, -52)):
    ellipse(132 + dx, 428 + dy, 17, 22, PINK)      # toe beans
ellipse(132, 448, 27, 22, PINK)                    # main pad
line(566, 668, 772, 888, 46, ORANGE)               # arm to the crime scene
ellipse(842, 896, 84, 44, ORANGE)                  # paw ON the ENTER key
for dx in (-52, -18, 18, 52):
    ellipse(842 + dx, 932, 20, 22, ORANGE_L)       # toes gripping the key
    line(842 + dx, 912, 842 + dx, 938, 5, ORANGE_D, 200)
ellipse(120, 856, 96, 58, ORANGE)                  # other hind paw on keys
for dx in (-48, -16, 16, 48):
    ellipse(120 + dx, 900, 19, 22, ORANGE_L)

# ---- flying keycaps, knocked loose mid-denial ----
for cx, cy, ang, ch in ((688, 560, 0.5, "K"), (770, 646, -0.4, "J"),
                        (628, 652, 0.9, ";")):
    rot_square(cx, cy, 30, ang, KEY_D)
    rot_square(cx, cy - 5, 30, ang, KEY)
    text(cx - 11, cy - 16, ch, 3, INK)

# ---- fur texture, dust, vignette ----
for _ in range(420):
    ang = rng.uniform(0, math.tau)
    on_head = rng.random() < 0.55
    cx, cy, rx, ry = (400, 372, 248, 232) if on_head else (400, 648, 302, 262)
    rr = rng.uniform(0.93, 0.995)
    x, y = cx + rx * rr * math.cos(ang), cy + ry * rr * math.sin(ang)
    line(x, y, x - 13 * math.cos(ang), y - 13 * math.sin(ang), 3,
         ORANGE_D if rng.random() < 0.6 else ORANGE_L, 80)
for _ in range(260):
    ellipse(rng.uniform(0, 1024), rng.uniform(0, 760),
            rng.uniform(1.5, 4), rng.uniform(1.5, 4), WHITE, 60)
for r in range(760, 560, -40):
    ring(512, 512, r, r, 26, (6, 8, 20), 15)


def write_png(path):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        for x in range(1024):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for c in range(3):
                raw.append((buf[i0 + c] + buf[i0 + 3 + c] +
                            buf[i1 + c] + buf[i1 + 3 + c]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))
