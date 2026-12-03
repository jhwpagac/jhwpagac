#!/usr/bin/env python3
"""Autofólie ZUZI – „Pýtajte sa, čo záruka naozaj kryje“: najprv len text (2 s), potom 4 sivé boxy s ikonkami
každú sekundu. Písmo Montserrat. 1080x1920, zelené pozadie (+ .mov bez pozadia), so zvukom."""
import os, sys, math, shutil, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "auto-vojto"))
from generuj_auto_vojto import (clamp, prog, ease_out_cubic, ease_in_cubic, ease_in_out, ease_out_back,
                                write_wav, mix, add, finish, whoosh, pop, SR, FPS)
from generuj_realitky import coin

def mf(weight, size):
    f = ImageFont.truetype(os.path.join(HERE, "fonty", "Montserrat.ttf"), int(size))
    f.set_variation_by_name(weight); return f

NAME = "zaruka_autofolie_zuzi"
W, H, S = 1080, 1920, 2
CARD, CARD2, EDGE = (52, 55, 61), (40, 43, 48), (96, 100, 108)
WHITE, ICONBG = (246, 247, 249), (72, 76, 84)
NADPIS = ["Pýtajte sa,", "čo záruka", "naozaj kryje."]
BOXY = [("zltnutie", "Žltnutie"), ("praskanie", "Praskanie"), ("odlupovanie", "Odlupovanie"),
        ("kto", "Kto za ňou reálne stojí")]
CASY = [2.0, 3.0, 4.0, 5.0]                 # najprv 2 s len text, potom box každú sekundu
T_OUT, DUR = 8.0, 8.7
BW, BH, GAP = 900, 150, 26
BOX_TOP = 900

# ---------------- ikonky
def icon(kind, size):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = size / 2; lw = max(2, int(size * 0.075)); col = WHITE + (255,)
    if kind == "zltnutie":
        # kúsok fólie: polovica číra, polovica zažltnutá + kvapka
        x0, y0, x1, y1 = size * 0.16, size * 0.22, size * 0.84, size * 0.78
        d.rounded_rectangle([x0, y0, x1, y1], radius=size * 0.08, outline=col, width=lw)
        d.rounded_rectangle([c, y0 + lw, x1 - lw, y1 - lw], radius=size * 0.05, fill=(232, 196, 70, 255))
        for k in range(3):
            yy = y0 + (y1 - y0) * (0.3 + 0.2 * k); d.line([(x0 + lw * 2, yy), (c - lw, yy)], fill=col, width=max(2, lw // 2))
    elif kind == "praskanie":
        x0, y0, x1, y1 = size * 0.16, size * 0.18, size * 0.84, size * 0.82
        d.rounded_rectangle([x0, y0, x1, y1], radius=size * 0.08, outline=col, width=lw)
        pts = [(size * 0.42, y0), (size * 0.5, size * 0.36), (size * 0.4, size * 0.5), (size * 0.56, size * 0.64), (size * 0.48, y1)]
        d.line(pts, fill=col, width=lw, joint="curve")
        d.line([(size * 0.4, size * 0.5), (size * 0.26, size * 0.58)], fill=col, width=max(2, lw - 1))
        d.line([(size * 0.56, size * 0.64), (size * 0.72, size * 0.6)], fill=col, width=max(2, lw - 1))
    elif kind == "odlupovanie":
        # list fólie s odlepeným rohom
        x0, y0, x1, y1 = size * 0.16, size * 0.18, size * 0.84, size * 0.82
        k = size * 0.28
        d.line([(x0, y0), (x1, y0), (x1, y1 - k), (x1 - k, y1), (x0, y1), (x0, y0)], fill=col, width=lw, joint="curve")
        d.polygon([(x1, y1 - k), (x1 - k, y1), (x1 - k * 1.05, y1 - k * 1.05)], fill=col)
        d.line([(x1 - k, y1), (x1 - k * 1.05, y1 - k * 1.05), (x1, y1 - k)], fill=col, width=lw, joint="curve")
    elif kind == "kto":
        # štít s osobou – kto za zárukou stojí
        sh = [(c, size * 0.1), (size * 0.84, size * 0.24), (size * 0.8, size * 0.58), (c, size * 0.9), (size * 0.2, size * 0.58), (size * 0.16, size * 0.24)]
        d.line(sh + [sh[0]], fill=col, width=lw, joint="curve")
        r = size * 0.09; d.ellipse([c - r, size * 0.3 - r, c + r, size * 0.3 + r], fill=col)
        d.chord([c - size * 0.17, size * 0.44, c + size * 0.17, size * 0.74], 180, 360, fill=col)
    return im

def box(kind, text):
    w, h = BW * S, BH * S
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = Image.new("RGBA", (w, h)); gd = ImageDraw.Draw(g)
    for y in range(h):
        k = y / h; gd.line([(0, y), (w, y)], fill=tuple(int(CARD[i] * (1 - k) + CARD2[i] * k) for i in range(3)) + (255,))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=30 * S, fill=255)
    img.paste(g, (0, 0), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=30 * S, outline=EDGE + (255,), width=int(2 * S))
    cx, cy, r = 92 * S, h / 2, 58 * S
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ICONBG + (255,))
    ic = icon(kind, int(100 * S)); img.alpha_composite(ic, (int(cx - ic.width / 2), int(cy - ic.height / 2)))
    f = mf(b"Bold", 50 * S)
    if f.getlength(text) > w - 200 * S: f = mf(b"Bold", 44 * S)
    d.text((176 * S, cy + 2 * S), text, font=f, fill=WHITE + (255,), anchor="lm")
    return img

FT = mf(b"Black", 104 * S)
LINES = []
for ln in NADPIS:
    bb = FT.getbbox(ln); w = int(bb[2] + 40 * S); h = int(132 * S)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20 * S, h / 2), ln, font=FT, fill=WHITE + (255,), anchor="lm")
    LINES.append(im)
LH = 128 * S
BOXES = [box(k, t) for k, t in BOXY]

def frame(t):
    big = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    pout = ease_in_cubic(prog(t, T_OUT, 0.55))
    # nadpis: najprv v strede, pri prvom boxe sa posunie hore
    up = ease_in_out(prog(t, 1.75, 0.5))
    y_center = (H * 0.46) * (1 - up) + 520 * up
    sc_t = 1.0 - 0.18 * up
    block = len(LINES) * LH * sc_t
    for i, ln in enumerate(LINES):
        p = prog(t, 0.1 + i * 0.12, 0.55)
        if p <= 0: continue
        e = ease_out_back(p, 1.4) if p < 1 else 1
        w, h = int(ln.width * sc_t), int(ln.height * sc_t)
        im = ln.resize((w, h), Image.LANCZOS)
        a = im.split()[3].point(lambda v: int(v * clamp(p * 2.5) * (1 - pout))); im.putalpha(a)
        cy = y_center * S - block / 2 + (i + 0.5) * LH * sc_t + (1 - e) * 70 * S - pout * 40 * S
        big.alpha_composite(im, (int((W * S - w) / 2), int(cy - h / 2)))
    for i, bx in enumerate(BOXES):
        p = prog(t, CASY[i], 0.55)
        if p <= 0: continue
        e = ease_out_back(p, 1.5) if p < 1 else 1
        po = ease_in_cubic(prog(t, T_OUT + 0.06 * i, 0.45))
        sc = (0.86 + 0.14 * e) * (1 - 0.06 * po)
        w, h = int(bx.width * sc), int(bx.height * sc)
        im = bx.resize((w, h), Image.BILINEAR)
        a = im.split()[3].point(lambda v: int(v * clamp(p * 3) * (1 - po))); im.putalpha(a)
        cy = (BOX_TOP + BH / 2 + i * (BH + GAP)) * S + (1 - e) * 90 * S + po * 60 * S
        big.alpha_composite(im, (int((W * S - w) / 2), int(cy - h / 2)))
    return big.resize((W, H), Image.LANCZOS)

def main():
    tmp = os.path.join(HERE, "_frames_zr"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i in range(int(DUR * FPS)):
        frame(i / FPS).save(os.path.join(tmp, f"f_{i:04d}.png"))
    n = int(DUR * SR); buf = mix(n)
    add(buf, whoosh(0.45, 400, 3000, 0.45), 0.05)
    add(buf, pop(650, 170, 0.14, 0.6), 0.45)
    add(buf, whoosh(0.4, 900, 2500, 0.2), 1.75)
    for i, tt in enumerate(CASY):
        add(buf, whoosh(0.4, 450, 3200, 0.4), tt - 0.06, (i % 2 - 0.5) * 0.5)
        add(buf, pop(700 + 110 * i, 220, 0.12, 0.55), tt + 0.3)
        add(buf, coin(0.85 + 0.08 * i, 0.15, 0.35), tt + 0.33)
    add(buf, whoosh(0.5, 3000, 450, 0.35), T_OUT - 0.05)
    wav = os.path.join(HERE, NAME + "_zvuk.wav"); write_wav(wav, finish(buf))
    seq = os.path.join(tmp, "f_%04d.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x00FF00:s={W}x{H}:r={FPS}:d={DUR}",
                    "-framerate", str(FPS), "-i", seq, "-i", wav, "-filter_complex", "[0][1]overlay=format=auto,format=yuv420p[v]",
                    "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-crf", "12", "-preset", "slow", "-c:a", "aac", "-b:a", "256k",
                    "-shortest", "-movflags", "+faststart", os.path.join(HERE, NAME + "_zelene_pozadie.mp4")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", seq, "-i", wav, "-c:v", "qtrle",
                    "-pix_fmt", "argb", "-c:a", "pcm_s16le", "-shortest", os.path.join(HERE, NAME + ".mov")], check=True)
    shutil.rmtree(tmp); print("hotovo", NAME)

if __name__ == "__main__":
    main()
