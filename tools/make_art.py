#!/usr/bin/env python3
"""Ember Bell original art, drawn in code with PIL. No AI images.

Gray-blue lagoon dusk with one warm spot (the ember), per the
visual seed. Outputs PNGs into ../art/ plus art/atlas.atlas.
Supersampled x3 for anti-aliasing.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "art")
os.makedirs(ART, exist_ok=True)
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
rng = random.Random(20261220)


def canvas(w, h, s=3):
    return Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0)), s


def finish(img, w, h, name):
    out = img.resize((w, h), Image.LANCZOS)
    out.save(os.path.join(ART, name), optimize=True)
    print(name, out.size)
    return out


def sc(box, s):
    return [v * s for v in box]


def ell(d, box, s, **kw):
    d.ellipse(sc(box, s), **kw)


def rrect(d, box, s, radius, **kw):
    d.rounded_rectangle(sc(box, s), radius=radius * s, **kw)


def line(d, pts, s, **kw):
    d.line([(x * s, y * s) for x, y in pts], **kw)


def poly(d, pts, s, **kw):
    d.polygon([(x * s, y * s) for x, y in pts], **kw)


def glow(base, cx, cy, r, s, color=(255, 176, 84), alpha=130):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s],
              fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(r * s * 0.55))
    base.alpha_composite(layer)


def vgrad(w, h, top, bottom):
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=c + (255,))
    return img


def background():
    w, h, s = 1136, 640, 2
    img = vgrad(w * s, h * s, (52, 66, 84), (24, 42, 58))
    d = ImageDraw.Draw(img, "RGBA")
    # Moon + stars (gray sky).
    ell(d, [968, 52, 1036, 120], s, fill=(226, 230, 228, 255))
    ell(d, [946, 44, 1014, 112], s, fill=(52, 66, 84, 255))
    for _ in range(90):
        x, y = rng.uniform(0, w), rng.uniform(0, 300)
        r = rng.uniform(0.8, 2.2)
        ell(d, [x - r, y - r, x + r, y + r], s,
            fill=(230, 235, 240, rng.randint(60, 190)))
    # Distant town silhouette across the lagoon (whole town).
    base_y = 392
    x = -10
    while x < w + 20:
        bw = rng.uniform(46, 92)
        bh = rng.uniform(34, 86)
        d.rectangle(sc([x, base_y - bh, x + bw, base_y], s),
                    fill=(30, 40, 52, 255))
        poly(d, [(x - 4, base_y - bh), (x + bw / 2, base_y - bh - 20),
                 (x + bw + 4, base_y - bh)], s, fill=(24, 33, 45, 255))
        for _ in range(rng.randint(1, 4)):
            wx = x + rng.uniform(6, bw - 12)
            wy = base_y - bh + rng.uniform(8, bh - 14)
            d.rectangle(sc([wx, wy, wx + 6, wy + 8], s),
                        fill=(255, 196, 110, rng.randint(120, 230)))
        x += bw + rng.uniform(2, 14)
    # Water bands with moon glints.
    for i in range(26):
        y = 400 + i * 9.4
        for _ in range(7):
            x = rng.uniform(0, w - 90)
            ln = rng.uniform(18, 64)
            d.line(sc([x, y, x + ln, y], s),
                   fill=(140, 170, 190, rng.randint(16, 52)), width=2 * s)
    # Boat silhouettes waiting on the water.
    for bx, by, bs in [(120, 452, 1.0), (880, 486, 1.25), (560, 440, 0.8)]:
        poly(d, [(bx - 52 * bs, by), (bx + 52 * bs, by),
                 (bx + 34 * bs, by + 18 * bs), (bx - 34 * bs, by + 18 * bs)],
             s, fill=(18, 28, 40, 255))
        line(d, [(bx, by), (bx, by - 62 * bs)], s,
             fill=(18, 28, 40, 255), width=int(3 * s))
        poly(d, [(bx + 3 * bs, by - 60 * bs), (bx + 3 * bs, by - 6 * bs),
                 (bx + 38 * bs, by - 6 * bs)], s, fill=(66, 82, 100, 255))
        ell(d, [bx - 4, by - 70 * bs, bx + 4, by - 62 * bs], s,
            fill=(255, 196, 110, 220))
    # One warm spot: ember glow low centre-left.
    glow(img, 300, 520, 150, s, alpha=90)
    finish(img, w, h, "background.png")


def title():
    w, h, s = 700, 185, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    glow(img, 350, 92, 190, s, alpha=70)
    d = ImageDraw.Draw(img, "RGBA")
    font = ImageFont.truetype(FONT_SERIF, 76 * s)
    d.text((w * s / 2, 78 * s), "EMBER BELL", font=font, anchor="mm",
           fill=(250, 238, 214, 255), stroke_width=3 * s,
           stroke_fill=(120, 52, 16, 255))
    font2 = ImageFont.truetype(FONT_BOLD, 26 * s)
    d.text((w * s / 2, 150 * s), "ONE EMBER  ·  ONE BELL  ·  ONE TOWN",
           font=font2, anchor="mm", fill=(255, 196, 110, 255))
    finish(img, w, h, "title.png")


def keeper():
    w, h, s = 120, 160, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    glow(img, 88, 96, 24, s, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    # Legs / sarong (teal wrap, Sri Lankan lagoon keeper).
    poly(d, [(42, 92), (72, 92), (78, 150), (62, 150), (56, 116),
             (48, 150), (36, 150)], s, fill=(18, 110, 110, 255))
    line(d, [(40, 104), (74, 104)], s, fill=(255, 196, 110, 255), width=3 * s)
    line(d, [(41, 122), (75, 122)], s, fill=(13, 84, 88, 255), width=3 * s)
    # Torso shirt.
    rrect(d, [38, 48, 76, 98], s, 10, fill=(238, 226, 200, 255))
    rrect(d, [38, 48, 76, 62], s, 8, fill=(214, 120, 54, 255))
    # Arm holding lantern out.
    line(d, [(72, 60), (94, 82)], s, fill=(146, 96, 62, 255), width=9 * s)
    line(d, [(42, 60), (30, 88)], s, fill=(146, 96, 62, 255), width=9 * s)
    # Head + hat.
    ell(d, [44, 18, 72, 50], s, fill=(158, 104, 66, 255))
    ell(d, [30, 12, 86, 30], s, fill=(196, 158, 92, 255))
    rrect(d, [44, 2, 72, 20], s, 6, fill=(172, 134, 74, 255))
    ell(d, [52, 32, 57, 37], s, fill=(30, 22, 18, 255))
    ell(d, [62, 32, 67, 37], s, fill=(30, 22, 18, 255))
    d.arc(sc([52, 36, 66, 46], s), 15, 165, fill=(90, 52, 34, 255), width=2 * s)
    # Lantern with the ember.
    line(d, [(94, 82), (94, 90)], s, fill=(60, 44, 30, 255), width=3 * s)
    rrect(d, [82, 90, 106, 118], s, 5, fill=(70, 50, 34, 255))
    rrect(d, [86, 94, 102, 114], s, 4, fill=(255, 176, 84, 255))
    ell(d, [90, 98, 98, 112], s, fill=(255, 226, 150, 255))
    finish(img, w, h, "keeper.png")


def bell():
    w, h, s = 160, 200, 3
    img, s = canvas(w, h, s)
    glow(img, 80, 128, 40, s, alpha=70)
    d = ImageDraw.Draw(img, "RGBA")
    # Stone islet base.
    poly(d, [(14, 196), (146, 196), (128, 168), (32, 168)], s,
         fill=(92, 98, 104, 255))
    poly(d, [(32, 168), (128, 168), (118, 156), (42, 156)], s,
         fill=(116, 122, 126, 255))
    # Timber frame.
    line(d, [(42, 168), (52, 34)], s, fill=(96, 64, 40, 255), width=10 * s)
    line(d, [(118, 168), (108, 34)], s, fill=(96, 64, 40, 255), width=10 * s)
    line(d, [(34, 38), (126, 38)], s, fill=(110, 74, 46, 255), width=11 * s)
    line(d, [(46, 96), (114, 96)], s, fill=(96, 64, 40, 255), width=6 * s)
    # Roof.
    poly(d, [(24, 40), (80, 6), (136, 40)], s, fill=(150, 66, 40, 255))
    poly(d, [(24, 40), (80, 6), (136, 40), (124, 40), (80, 16), (36, 40)],
         s, fill=(176, 84, 48, 255))
    # The bell.
    line(d, [(80, 38), (80, 56)], s, fill=(60, 44, 30, 255), width=4 * s)
    d.pieslice(sc([52, 52, 108, 116], s), 180, 360, fill=(212, 158, 62, 255))
    rrect(d, [52, 82, 108, 104], s, 6, fill=(212, 158, 62, 255))
    rrect(d, [46, 100, 114, 112], s, 5, fill=(186, 132, 46, 255))
    ell(d, [72, 110, 88, 124], s, fill=(140, 98, 36, 255))
    line(d, [(62, 62), (58, 96)], s, fill=(246, 206, 120, 220), width=5 * s)
    # Signal fire bowl under the bell.
    poly(d, [(58, 150), (102, 150), (92, 164), (68, 164)], s,
         fill=(70, 50, 34, 255))
    poly(d, [(80, 116), (92, 140), (86, 152), (74, 152), (68, 140)], s,
         fill=(255, 150, 52, 255))
    poly(d, [(80, 128), (87, 142), (83, 152), (77, 152), (73, 142)], s,
         fill=(255, 214, 120, 255))
    finish(img, w, h, "bell.png")


def boat():
    w, h, s = 300, 164, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    # Hull (outrigger fishing boat).
    poly(d, [(24, 118), (276, 118), (238, 152), (66, 152)], s,
         fill=(128, 74, 44, 255))
    poly(d, [(24, 118), (276, 118), (264, 132), (38, 132)], s,
         fill=(160, 96, 56, 255))
    line(d, [(52, 142), (248, 142)], s, fill=(96, 54, 32, 255), width=4 * s)
    # Outrigger float + spars.
    rrect(d, [60, 150, 220, 162], s, 6, fill=(110, 70, 42, 255))
    line(d, [(96, 122), (96, 152)], s, fill=(96, 64, 40, 255), width=5 * s)
    line(d, [(204, 122), (204, 152)], s, fill=(96, 64, 40, 255), width=5 * s)
    # Mast + lateen sail.
    line(d, [(150, 120), (150, 14)], s, fill=(96, 64, 40, 255), width=6 * s)
    poly(d, [(156, 20), (156, 112), (248, 112)], s, fill=(238, 228, 204, 255))
    poly(d, [(156, 20), (156, 112), (248, 112)], s, outline=(190, 172, 140, 255))
    line(d, [(156, 52), (216, 112)], s, fill=(214, 198, 166, 255), width=3 * s)
    poly(d, [(144, 30), (144, 112), (76, 112)], s, fill=(214, 120, 54, 255))
    # Lantern at stern + crates.
    glow(img, 44, 96, 26, s, alpha=110)
    d = ImageDraw.Draw(img, "RGBA")
    line(d, [(44, 118), (44, 102)], s, fill=(60, 44, 30, 255), width=4 * s)
    rrect(d, [34, 84, 54, 104], s, 4, fill=(70, 50, 34, 255))
    rrect(d, [38, 88, 50, 100], s, 3, fill=(255, 190, 96, 255))
    rrect(d, [196, 96, 232, 118], s, 3, fill=(150, 108, 66, 255))
    line(d, [(196, 107), (232, 107)], s, fill=(116, 80, 48, 255), width=3 * s)
    finish(img, w, h, "boat.png")


def flame():
    w, h, s = 70, 93, 3
    img, s = canvas(w, h, s)
    glow(img, 35, 52, 30, s, alpha=120)
    d = ImageDraw.Draw(img, "RGBA")
    poly(d, [(35, 4), (56, 44), (50, 78), (20, 78), (14, 44)], s,
         fill=(255, 140, 44, 255))
    poly(d, [(35, 26), (48, 52), (44, 78), (26, 78), (22, 52)], s,
         fill=(255, 190, 80, 255))
    poly(d, [(35, 48), (42, 64), (39, 78), (31, 78), (28, 64)], s,
         fill=(255, 238, 180, 255))
    finish(img, w, h, "flame.png")


def brazier():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    glow(img, 50, 42, 36, s, alpha=120)
    d = ImageDraw.Draw(img, "RGBA")
    poly(d, [(50, 10), (66, 38), (60, 58), (40, 58), (34, 38)], s,
         fill=(255, 150, 52, 255))
    poly(d, [(50, 26), (60, 44), (56, 58), (44, 58), (40, 44)], s,
         fill=(255, 214, 120, 255))
    poly(d, [(18, 58), (82, 58), (70, 78), (30, 78)], s,
         fill=(84, 60, 40, 255))
    rrect(d, [14, 52, 86, 62], s, 4, fill=(110, 78, 50, 255))
    line(d, [(36, 78), (30, 94)], s, fill=(70, 50, 34, 255), width=6 * s)
    line(d, [(64, 78), (70, 94)], s, fill=(70, 50, 34, 255), width=6 * s)
    line(d, [(50, 78), (50, 94)], s, fill=(70, 50, 34, 255), width=6 * s)
    finish(img, w, h, "brazier.png")


def resin():
    w, h, s = 80, 80, 3
    img, s = canvas(w, h, s)
    glow(img, 40, 44, 28, s, alpha=90)
    d = ImageDraw.Draw(img, "RGBA")
    # Clay pot with amber resin.
    poly(d, [(26, 30), (54, 30), (64, 52), (56, 72), (24, 72), (16, 52)],
         s, fill=(150, 78, 50, 255))
    rrect(d, [22, 22, 58, 34], s, 5, fill=(124, 62, 40, 255))
    ell(d, [26, 24, 54, 34], s, fill=(255, 176, 72, 255))
    ell(d, [32, 26, 44, 32], s, fill=(255, 216, 140, 255))
    line(d, [(24, 48), (58, 48)], s, fill=(116, 58, 38, 255), width=3 * s)
    line(d, [(28, 60), (54, 60)], s, fill=(116, 58, 38, 255), width=3 * s)
    finish(img, w, h, "resin.png")


def tile_base(d, s, fill):
    d.rectangle([0, 0, 100 * s, 100 * s], fill=fill)
    d.rectangle([0, 0, 100 * s, 100 * s], outline=(0, 0, 0, 70), width=2 * s)


def sand():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (216, 196, 158, 255))
    for _ in range(46):
        x, y = rng.uniform(4, 96), rng.uniform(4, 96)
        ell(d, [x, y, x + 3, y + 2], s, fill=(192, 168, 128, 160))
    for _ in range(5):
        x, y = rng.uniform(8, 88), rng.uniform(8, 88)
        d.arc(sc([x, y, x + 14, y + 8], s), 0, 180,
              fill=(238, 222, 186, 200), width=2 * s)
    finish(img, w, h, "sand.png")


def low():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (196, 186, 156, 255))
    for i in range(4):
        y = 18 + i * 22
        pts = [(x, y + 4 * math.sin(x / 14.0 + i)) for x in range(2, 99, 6)]
        line(d, pts, s, fill=(120, 160, 180, 170), width=3 * s)
    finish(img, w, h, "low.png")


def water():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (34, 78, 108, 255))
    for i in range(4):
        y = 16 + i * 24
        pts = [(x, y + 4 * math.sin(x / 12.0 + i * 1.7))
               for x in range(2, 99, 6)]
        line(d, pts, s, fill=(110, 166, 196, 190), width=3 * s)
    finish(img, w, h, "water.png")


def gap():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (28, 66, 96, 255))
    for i in range(3):
        y = 24 + i * 26
        pts = [(x, y + 4 * math.sin(x / 12.0 + i)) for x in range(2, 99, 6)]
        line(d, pts, s, fill=(110, 166, 196, 170), width=3 * s)
    # Bamboo posts marking where a plank bridge can be built.
    for px in (16, 84):
        rrect(d, [px - 5, 18, px + 5, 84], s, 4, fill=(150, 122, 72, 255))
        line(d, [(px - 5, 38), (px + 5, 38)], s, fill=(116, 92, 52, 255), width=3 * s)
        line(d, [(px - 5, 62), (px + 5, 62)], s, fill=(116, 92, 52, 255), width=3 * s)
    # Dashed build guide.
    for x in range(24, 78, 12):
        line(d, [(x, 50), (x + 7, 50)], s, fill=(255, 214, 140, 230),
             width=4 * s)
    finish(img, w, h, "gap.png")


def plank():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (28, 66, 96, 255))
    for i in range(2):
        y = 14 + i * 72
        pts = [(x, y + 3 * math.sin(x / 12.0 + i)) for x in range(2, 99, 6)]
        line(d, pts, s, fill=(110, 166, 196, 150), width=3 * s)
    # Bamboo plank bridge deck.
    for i, y in enumerate((26, 44, 62)):
        rrect(d, [2, y, 98, y + 15], s, 7,
              fill=(186, 154, 92, 255) if i % 2 == 0 else (170, 138, 80, 255))
        for x in (24, 50, 76):
            line(d, [(x, y + 1), (x, y + 14)], s,
                 fill=(140, 110, 62, 255), width=3 * s)
    line(d, [(14, 24), (14, 80)], s, fill=(110, 84, 48, 255), width=5 * s)
    line(d, [(86, 24), (86, 80)], s, fill=(110, 84, 48, 255), width=5 * s)
    finish(img, w, h, "plank.png")


def reef():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (40, 84, 112, 255))
    rocks = [(8, 62, 46, 30), (38, 38, 54, 44), (58, 66, 38, 28),
             (16, 30, 34, 34)]
    for x, y, rw, rh in rocks:
        poly(d, [(x, y + rh), (x + rw * 0.25, y), (x + rw * 0.7, y + rh * 0.2),
                 (x + rw, y + rh)], s, fill=(96, 102, 108, 255))
        poly(d, [(x + rw * 0.25, y), (x + rw * 0.7, y + rh * 0.2),
                 (x + rw * 0.45, y + rh)], s, fill=(128, 134, 140, 255))
    for _ in range(8):
        x, y = rng.uniform(4, 92), rng.uniform(70, 94)
        d.arc(sc([x, y, x + 16, y + 8], s), 0, 180,
              fill=(200, 226, 238, 200), width=2 * s)
    finish(img, w, h, "reef.png")


def jetty():
    w, h, s = 100, 100, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    tile_base(d, s, (34, 78, 108, 255))
    for i in range(5):
        x = 4 + i * 19
        rrect(d, [x, 6, x + 16, 94], s, 3,
              fill=(156, 112, 68, 255) if i % 2 == 0 else (140, 98, 58, 255))
        line(d, [(x + 8, 10), (x + 8, 90)], s,
             fill=(116, 80, 48, 160), width=2 * s)
    line(d, [(2, 26), (98, 26)], s, fill=(104, 72, 44, 255), width=5 * s)
    line(d, [(2, 74), (98, 74)], s, fill=(104, 72, 44, 255), width=5 * s)
    finish(img, w, h, "jetty.png")


def star():
    w, h, s = 80, 80, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    pts = []
    for i in range(10):
        r = 36 if i % 2 == 0 else 15
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((40 + r * math.cos(a), 40 + r * math.sin(a)))
    poly(d, pts, s, fill=(255, 196, 64, 255))
    poly(d, pts, s, outline=(190, 128, 30, 255))
    finish(img, w, h, "star.png")


def lock():
    w, h, s = 60, 80, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    d.arc(sc([14, 6, 46, 44], s), 180, 360, fill=(90, 96, 104, 255), width=7 * s)
    rrect(d, [8, 32, 52, 74], s, 7, fill=(120, 128, 138, 255))
    ell(d, [24, 46, 36, 58], s, fill=(52, 58, 66, 255))
    rrect(d, [27, 54, 33, 66], s, 2, fill=(52, 58, 66, 255))
    finish(img, w, h, "lock.png")


def check():
    w, h, s = 60, 60, 3
    img, s = canvas(w, h, s)
    d = ImageDraw.Draw(img, "RGBA")
    line(d, [(10, 32), (24, 46), (50, 14)], s, fill=(70, 160, 80, 255),
         width=9 * s)
    finish(img, w, h, "check.png")


def particle():
    w, h, s = 32, 32, 3
    img, s = canvas(w, h, s)
    glow(img, 16, 16, 13, s, color=(255, 255, 255), alpha=200)
    d = ImageDraw.Draw(img, "RGBA")
    ell(d, [11, 11, 21, 21], s, fill=(255, 255, 255, 255))
    finish(img, w, h, "particle.png")


SPRITES = ["background", "title", "keeper", "bell", "boat", "flame",
           "brazier", "resin", "sand", "low", "water", "gap", "plank",
           "reef", "jetty", "star", "lock", "check", "particle"]


def main():
    background(); title(); keeper(); bell(); boat(); flame()
    brazier(); resin(); sand(); low(); water(); gap(); plank()
    reef(); jetty(); star(); lock(); check(); particle()
    with open(os.path.join(ART, "atlas.atlas"), "w") as f:
        for name in SPRITES:
            f.write('images {\n  image: "/art/%s.png"\n}\n' % name)
    print("atlas.atlas: %d images" % len(SPRITES))


if __name__ == "__main__":
    main()
