#!/usr/bin/env python3
"""Autofólie ZUZI – „Čo ovplyvňuje životnosť PPF fólie“: nadpis + 4 sivé boxy s ikonkami po 1,5 s.
1080x1920, zelené pozadie (+ .mov bez pozadia), so zvukom."""
import os, sys, math, shutil, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "auto-vojto"))
from generuj_auto_vojto import (clamp, prog, ease_out_cubic, ease_in_cubic, ease_out_back,
                                write_wav, mix, add, finish, whoosh, pop, sparkle, SR, FPS)
from generuj_realitky import coin
def pf(w, s): return ImageFont.truetype(os.path.join(ROOT, "auto-vojto", "fonty", f"Poppins-{w}.ttf"), s)

NAME = "ppf_zivotnost_autofolie_zuzi"
W, H, S = 1080, 1920, 2
CARD, CARD2, EDGE = (52, 55, 61), (40, 43, 48), (96, 100, 108)
WHITE, GREY, ICONBG = (246, 247, 249), (190, 194, 200), (72, 76, 84)
BOXY = [("slnko", "Slnko"), ("teplo", "Teplo a mráz"), ("sol", "Soľ na cestách"), ("pece", "Ako sa k autu správate")]
CASY = [2.0, 3.5, 5.0, 6.5]                     # každý box o 1,5 s neskôr
T_OUT, DUR = 9.6, 10.3
BW, BH, GAP = 900, 150, 26
BOX_TOP = 820

# ---------------- ikonky (biele, kreslené čiarou)
def icon(kind, size):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = size / 2; lw = max(2, int(size * 0.075)); col = WHITE + (255,)
    if kind == "slnko":
        r = size * 0.2
        d.ellipse([c - r, c - r, c + r, c + r], outline=col, width=lw)
        for k in range(8):
            a = k * math.pi / 4; r1, r2 = size * 0.31, size * 0.43
            d.line([(c + math.cos(a) * r1, c + math.sin(a) * r1), (c + math.cos(a) * r2, c + math.sin(a) * r2)], fill=col, width=lw)
    elif kind == "teplo":
        # teplomer vľavo
        x = size * 0.3; t0, t1 = size * 0.14, size * 0.62; w = size * 0.11
        d.rounded_rectangle([x - w, t0, x + w, t1], radius=w, outline=col, width=lw)
        rb = size * 0.17; d.ellipse([x - rb, t1 - rb * 0.4, x + rb, t1 + rb * 1.6], outline=col, width=lw)
        d.line([(x, size * 0.32), (x, t1 + rb * 0.5)], fill=col, width=lw)
        # vločka vpravo
        cx, cy, r = size * 0.72, size * 0.5, size * 0.22
        for k in range(3):
            a = k * math.pi / 3
            p1 = (cx + math.cos(a) * r, cy + math.sin(a) * r); p2 = (cx - math.cos(a) * r, cy - math.sin(a) * r)
            d.line([p1, p2], fill=col, width=lw)
            for sgn in (1, -1):
                bx, by = cx + sgn * math.cos(a) * r * 0.6, cy + sgn * math.sin(a) * r * 0.6
                for b in (math.pi / 4, -math.pi / 4):
                    aa = a + (0 if sgn > 0 else math.pi) + b
                    d.line([(bx, by), (bx + math.cos(aa) * r * 0.35, by + math.sin(aa) * r * 0.35)], fill=col, width=max(2, lw - 1))
    elif kind == "sol":
        # cesta (perspektíva) + kryštáliky soli
        d.polygon([(size * 0.34, size * 0.2), (size * 0.66, size * 0.2), (size * 0.92, size * 0.88), (size * 0.08, size * 0.88)], outline=col, width=lw)
        for yy in (0.32, 0.5, 0.7):
            h = size * 0.08; d.line([(c, size * yy), (c, size * yy + h)], fill=col, width=lw)
        for (px, py) in [(0.22, 0.12), (0.8, 0.1), (0.14, 0.34), (0.88, 0.32), (0.3, 0.05), (0.7, 0.02)]:
            s2 = size * 0.035; x, y = size * px, size * py
            d.polygon([(x, y - s2), (x + s2, y), (x, y + s2), (x - s2, y)], fill=col)
    elif kind == "pece":
        # auto + srdce nad ním
        y0 = size * 0.58
        d.rounded_rectangle([size * 0.1, y0, size * 0.9, size * 0.78], radius=size * 0.06, outline=col, width=lw)
        d.line([(size * 0.25, y0), (size * 0.36, size * 0.44), (size * 0.66, size * 0.44), (size * 0.77, y0)], fill=col, width=lw, joint="curve")
        for wx in (0.28, 0.72):
            r = size * 0.08; d.ellipse([size * wx - r, size * 0.78 - r, size * wx + r, size * 0.78 + r], fill=CARD + (255,), outline=col, width=lw)
        hx, hy, hr = c, size * 0.24, size * 0.075
        d.ellipse([hx - 2 * hr, hy - hr, hx, hy + hr], fill=col); d.ellipse([hx, hy - hr, hx + 2 * hr, hy + hr], fill=col)
        d.polygon([(hx - 2 * hr + 1, hy + hr * 0.2), (hx + 2 * hr - 1, hy + hr * 0.2), (hx, hy + hr * 2.4)], fill=col)
    return im

def box(kind, text):
    w, h = BW * S, BH * S
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = Image.new("RGBA", (w, h))
    gd = ImageDraw.Draw(g)
    for y in range(h):
        k = y / h; gd.line([(0, y), (w, y)], fill=tuple(int(CARD[i] * (1 - k) + CARD2[i] * k) for i in range(3)) + (255,))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=30 * S, fill=255)
    img.paste(g, (0, 0), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=30 * S, outline=EDGE + (255,), width=int(2 * S))
    cx, cy, r = 92 * S, h / 2, 58 * S
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ICONBG + (255,))
    ic = icon(kind, int(100 * S)); img.alpha_composite(ic, (int(cx - ic.width / 2), int(cy - ic.height / 2)))
    f = pf("SemiBold", int(50 * S))
    if f.getlength(text) > w - 200 * S: f = pf("SemiBold", int(44 * S))
    d.text((176 * S, cy + 2 * S), text, font=f, fill=WHITE + (255,), anchor="lm")
    return img

def title_layer():
    img = Image.new("RGBA", (W * S, 620 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    f1, f2, f3 = pf("ExtraBold", 88 * S), pf("Bold", 70 * S), pf("Medium", 42 * S)
    d.text((W * S / 2, 90 * S), "Fólia a koho život?", font=f1, fill=WHITE + (255,), anchor="mm")
    d.text((W * S / 2, 200 * S), "Auta alebo Váš?", font=f2, fill=GREY + (255,), anchor="mm")
    d.rounded_rectangle([W * S / 2 - 130 * S, 275 * S, W * S / 2 + 130 * S, 281 * S], radius=3 * S, fill=WHITE + (255,))
    d.text((W * S / 2, 345 * S), "Každá fólia má svoju životnosť.", font=f3, fill=WHITE + (255,), anchor="mm")
    d.text((W * S / 2, 440 * S), "ČO JU OVPLYVŇUJE?", font=pf("SemiBold", 34 * S), fill=GREY + (255,), anchor="mm")
    return img
TITLE = title_layer()
ROWS = [(0, 250), (250, 300), (300, 390), (390, 480)]     # riadky nadpisu (v 1x), vybiehajú postupne

def frame(t):
    big = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    pout = ease_in_cubic(prog(t, T_OUT, 0.55))
    ty = 250 * S
    for i, (y0, y1) in enumerate(ROWS):
        p = prog(t, 0.1 + i * 0.35, 0.55)
        if p <= 0: continue
        e = ease_out_cubic(p)
        part = TITLE.crop((0, y0 * S, W * S, y1 * S))
        win = Image.new("RGBA", part.size, (0, 0, 0, 0))
        win.alpha_composite(part, (0, int((1 - e) * part.height * 0.8 + pout * part.height)) if (1 - e) * 0.8 + pout < 1 else (0, part.height - 1))
        if pout > 0:
            a = win.split()[3].point(lambda v: int(v * (1 - pout))); win.putalpha(a)
        big.alpha_composite(win, (0, ty + y0 * S))
    for i, (kind, txt) in enumerate(BOXY):
        p = prog(t, CASY[i], 0.6)
        if p <= 0: continue
        e = ease_out_back(p, 1.5) if p < 1 else 1
        bx = box_cache[i]
        po = ease_in_cubic(prog(t, T_OUT + 0.06 * i, 0.45))
        sc = (0.86 + 0.14 * e) * (1 - 0.06 * po)
        w, h = int(bx.width * sc), int(bx.height * sc)
        im = bx.resize((w, h), Image.BILINEAR)
        a = im.split()[3].point(lambda v: int(v * clamp(p * 3) * (1 - po))); im.putalpha(a)
        cy = (BOX_TOP + BH / 2 + i * (BH + GAP)) * S + (1 - e) * 90 * S + po * 60 * S
        big.alpha_composite(im, (int((W * S - w) / 2), int(cy - h / 2)))
    return big.resize((W, H), Image.LANCZOS)

box_cache = [box(k, t) for k, t in BOXY]

def main():
    tmp = os.path.join(HERE, "_frames_ppf"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i in range(int(DUR * FPS)):
        frame(i / FPS).save(os.path.join(tmp, f"f_{i:04d}.png"))
    n = int(DUR * SR); buf = mix(n)
    for i in range(4): add(buf, whoosh(0.35, 500, 2600, 0.22), 0.05 + i * 0.35, -0.2 + 0.13 * i)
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
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"gradients=s={W}x{H}:c0=0x5a6070:c1=0x1a1d22:x0=0:y0=0:x1={W}:y1={H}:d={DUR}:r={FPS}",
                    "-framerate", str(FPS), "-i", seq, "-i", wav, "-filter_complex", "[0][1]overlay=format=auto,format=yuv420p[v]",
                    "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", os.path.join(HERE, NAME + "_nahlad.mp4")], check=True)
    shutil.rmtree(tmp); print("hotovo", NAME)

if __name__ == "__main__":
    main()
