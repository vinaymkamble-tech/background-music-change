#!/usr/bin/env python3
"""Bodhlu Bytes daily video maker (working copy of claude/video-kit/bodhlu_video.py, trimmed to the lotus theme + logo panda for this run).
Usage: python3 bodhlu_video.py config.json logo.png out.mp4 [stills]
"""
import math, random, subprocess, sys, os, json, wave, tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, TOTAL = 1080, 1920, 30, 30.0
K = TOTAL / 18.0
SCENES = [(0, 7.5), (7.5, 15.0), (15.0, 22.5), (22.5, TOTAL)]
GF = "/usr/share/fonts/truetype/google-fonts/"
DJ = "/usr/share/fonts/truetype/dejavu/"


def font(name, fallback, size):
    for p in (GF + name, DJ + fallback):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_LABEL = font("Poppins-Medium.ttf", "DejaVuSans.ttf", 40)
F_DATE = font("Poppins-Light.ttf", "DejaVuSans.ttf", 36)
F_QUOTE = font("Lora-Italic-Variable.ttf", "DejaVuSerif-Italic.ttf", 70)
F_BIG = font("Poppins-Bold.ttf", "DejaVuSans-Bold.ttf", 92)
F_SUB = font("Lora-Italic-Variable.ttf", "DejaVuSerif-Italic.ttf", 62)
F_BRAND = font("Poppins-Medium.ttf", "DejaVuSans.ttf", 42)


def lerp(a, b, t): return a + (b - a) * t
def ease(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def fade(t, start, dur=0.8, end=None, out=0.6):
    a = ease((t - start) / dur)
    if end is not None: a *= 1 - ease((t - end) / out)
    return a


def wrap(text, f, maxw, d):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        tr = (cur + " " + w_).strip()
        if d.textlength(tr, font=f) <= maxw: cur = tr
        else: lines.append(cur); cur = w_
    lines.append(cur); return lines


def text_block(layer, text, f, y, color, alpha, lh=1.28, maxw=900, spacing=0):
    tmp = Image.new("RGBA", layer.size, (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    asc, desc = f.getmetrics()
    for ln in wrap(text, f, maxw, d):
        if spacing:
            total = sum(d.textlength(c, font=f) for c in ln) + spacing * (len(ln) - 1); x = (W - total) / 2
            for c in ln:
                d.text((x, y), c, font=f, fill=color + (255,)); x += d.textlength(c, font=f) + spacing
        else:
            d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=color + (255,))
        y += (asc + desc) * lh
    if alpha <= 0: return y
    tmp.putalpha(tmp.getchannel("A").point(lambda v: int(v * alpha)))
    layer.alpha_composite(tmp); return y


def radial(size, color, power, maxa, squash=1.0):
    yy, xx = np.mgrid[0:size, 0:size]
    r = np.hypot(xx - size / 2, (yy - size / 2) * squash) / (size / 2)
    a = np.zeros((size, size, 4), np.uint8); a[..., :3] = color
    a[..., 3] = (np.clip(1 - r, 0, 1) ** power * maxa).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def gradient(stops):
    y = np.linspace(0, 1, H * 2)
    col = np.zeros((H * 2, 3))
    for c in range(3):
        col[:, c] = np.interp(y, [s[0] for s in stops], [s[1][c] for s in stops])
    return Image.fromarray(np.broadcast_to(col[:, None, :], (H * 2, W * 2, 3)).astype(np.uint8))


def hill(d, base, amp, freq, phase, color, S=2):
    pts = [(0, H * S)]
    for x in range(0, W * S + 20, 20):
        pts.append((x, base * S + amp * S * math.sin(x / (W * S) * math.pi * freq + phase) + amp * 0.4 * S * math.sin(x / (W * S) * math.pi * freq * 2.3 + phase * 2)))
    pts.append((W * S, H * S)); d.polygon(pts, fill=color)


def cut_logo_panda(out, src=None):
    import glob
    from scipy import ndimage as nd
    from PIL import ImageFilter
    src = src or (glob.glob("/root/.claude/skills/**/bodhlu-bytes-captions/assets/bodhlu-bytes-logo.png", recursive=True) + ["logo_full.png"])[0]
    crop = np.array(Image.open(src).convert("RGB")).astype(int)[260:745, 320:730]
    lab, _ = nd.label(crop.min(axis=2) > 232)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    fg = ~np.isin(lab, list(edge)); fl, n = nd.label(fg)
    keep = nd.binary_fill_holes(fl == (np.argmax(nd.sum(fg, fl, range(1, n + 1))) + 1))
    a = np.array(Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)))
    Image.fromarray(np.dstack([crop.astype(np.uint8), a]), "RGBA").save(out)


class LogoPanda:
    def __init__(self, path="panda_cut.png", width=440):
        if not os.path.exists(path): cut_logo_panda(path)
        im = Image.open(path).convert("RGBA"); s = width / im.width
        self.s = s; self.base = im.resize((width, int(im.height * s)), Image.LANCZOS)
        self.blink = self.base.copy(); d = ImageDraw.Draw(self.blink)
        for cx, cy in [(142, 151), (246, 151)]:
            r = 13 * s; d.ellipse([cx * s - r, cy * s - r, cx * s + r, cy * s + r], fill=(22, 24, 26, 255))
        self.width, self.height = self.base.size
        self.bulb = (66 * s, 285 * s); self.glow = radial(260, (255, 222, 90), 1.6, 230)

    def draw(self, img, x, y, t):
        im = self.blink if (t % 4.1) < 0.15 else self.base
        g = 0.6 + 0.4 * math.sin(t * 2 * math.pi / 3)
        gl = self.glow.copy(); gl.putalpha(self.glow.getchannel("A").point(lambda v: int(v * g)))
        im2 = Image.new("RGBA", (im.width + 200, im.height + 100), (0, 0, 0, 0))
        im2.alpha_composite(gl, (int(100 + self.bulb[0] - 130), int(100 + self.bulb[1] - 130)))
        im2.alpha_composite(im, (100, 100))
        im2 = im2.rotate(2.2 * math.sin(t * 1.1), resample=Image.BICUBIC, center=(im2.width / 2, im2.height))
        sc = 1 + 0.012 * math.sin(t * 2 * math.pi / 4)
        p = im2.resize((int(im2.width * sc), int(im2.height * sc)), Image.BICUBIC)
        img.alpha_composite(p, (int(x - 100 + (im2.width - p.width) / 2), int(y - 100 + im2.height - p.height)))


def petal_flower(size, c1, c2):
    S = 3; s = size * S; im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cx, cy = s / 2, s * 0.62
    for ang, L, c in [(-60, 0.42, c2), (60, 0.42, c2), (-30, 0.48, c1), (30, 0.48, c1), (0, 0.52, c1)]:
        a = math.radians(ang - 90); tipx, tipy = cx + math.cos(a) * s * L, cy + math.sin(a) * s * L
        nx, ny = -math.sin(a) * s * 0.11, math.cos(a) * s * 0.11
        d.polygon([(cx, cy), (cx + (tipx - cx) * 0.5 + nx, cy + (tipy - cy) * 0.5 + ny), (tipx, tipy), (cx + (tipx - cx) * 0.5 - nx, cy + (tipy - cy) * 0.5 - ny)], fill=c)
    d.ellipse([cx - s * 0.06, cy - s * 0.1, cx + s * 0.06, cy], fill=(255, 214, 90))
    return im.resize((size, size), Image.LANCZOS)


def pad(d, x, y, r, c, S=2):
    d.pieslice([(x - r) * S, (y - r * 0.42) * S, (x + r) * S, (y + r * 0.42) * S], 20, 340, fill=c)


def fish_sprite(c):
    S = 3; im = Image.new("RGBA", (90 * S, 44 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([18 * S, 6 * S, 86 * S, 38 * S], fill=c)
    d.polygon([(22 * S, 22 * S), (2 * S, 6 * S), (6 * S, 22 * S), (2 * S, 38 * S)], fill=c)
    d.ellipse([68 * S, 15 * S, 76 * S, 23 * S], fill=(30, 30, 40)); d.ellipse([70 * S, 16 * S, 73 * S, 19 * S], fill=(255, 255, 255))
    d.arc([40 * S, 12 * S, 60 * S, 32 * S], 300, 60, fill=(255, 240, 220), width=2 * S)
    return im.resize((90, 44), Image.LANCZOS)


class Lotus:
    """Daytime lotus pond. 23 Dec variant: little orange fish circling in the water, question-mark bubbles, ripples glowing at the close."""
    INK = (36, 72, 84); ACCENT = (210, 86, 122); FADE = (16, 24, 30)

    def __init__(self, panda):
        S = 2
        img = gradient([(0, (222, 243, 240)), (0.42, (250, 238, 214)), (0.6, (252, 226, 204)), (1, (252, 226, 204))])
        d = ImageDraw.Draw(img)
        hill(d, 1140, 40, 3.0, 1.0, (160, 198, 176)); hill(d, 1185, 30, 5.0, 2.0, (122, 172, 150))
        for i in range(60):
            y0 = 1220 + i * (H - 1220) / 60
            c = (int(lerp(178, 96, i / 60)), int(lerp(216, 160, i / 60)), int(lerp(214, 176, i / 60)))
            d.rectangle([0, y0 * S, W * S, (y0 + (H - 1220) / 60 + 2) * S], fill=c)
        rnd = random.Random(23)
        for _ in range(14):
            x, y = rnd.uniform(0, W), rnd.uniform(1290, 1900); r = lerp(30, 70, (y - 1290) / 610)
            pad(d, x, y, r, (86, 150, 96)); pad(d, x - 3, y - 3, r * 0.92, (110, 172, 110))
        d.ellipse([20 * S, 1740 * S, 600 * S, 1890 * S], fill=(118, 116, 128)); d.ellipse([60 * S, 1735 * S, 560 * S, 1820 * S], fill=(150, 148, 160))
        self.bg = img.resize((W, H), Image.LANCZOS).convert("RGBA")
        self.panda = panda; self.px, self.py = 95, 1785 - panda.height
        self.flower = [petal_flower(110, (246, 160, 186), (236, 126, 160)), petal_flower(90, (255, 196, 210), (246, 160, 186))]
        self.flowers = [(640, 1380, 0), (980, 1500, 1), (1000, 1800, 0), (560, 1560, 1)]
        self.rip = [(rnd.uniform(500, 1050), rnd.uniform(1300, 1880), rnd.uniform(0, 1)) for _ in range(6)]
        self.fish = fish_sprite((246, 140, 60)); self.fishL = self.fish.transpose(Image.FLIP_LEFT_RIGHT)
        self.glow = radial(900, (255, 240, 200), 1.5, 170, 2.4)
        self.qf = font("Poppins-Bold.ttf", "DejaVuSans-Bold.ttf", 34)

    def scene(self, t):
        img = self.bg.copy(); d = ImageDraw.Draw(img, "RGBA")
        cl = ease((t - 18.5) / 3.0)  # closing: the whole pond glows - the water was there all along
        if cl > 0:
            g = self.glow.copy(); g.putalpha(self.glow.getchannel("A").point(lambda v: int(v * cl)))
            img.alpha_composite(g, (780 - 450, 1620 - 450)); d = ImageDraw.Draw(img, "RGBA")
        for (x, y, ph) in self.rip:
            p = (t / 3 + ph) % 1; r = 20 + p * 90
            d.ellipse([x - r, y - r * 0.32, x + r, y + r * 0.32], outline=(255, 255, 255, int(170 * (1 - p))), width=3)
        # fish swimming a lazy loop in the water
        ang = t * 0.55; fx = 790 + 190 * math.cos(ang); fy = 1640 + 70 * math.sin(ang)
        f = self.fish if -math.sin(ang) * 190 >= 0 else self.fishL
        f = f.rotate(8 * math.sin(t * 3), resample=Image.BICUBIC, expand=True)
        img.alpha_composite(f, (int(fx - f.width / 2), int(fy - f.height / 2)))
        d = ImageDraw.Draw(img, "RGBA")
        hx = fx + (40 if f is self.fish else -40)
        for i in range(3):  # rising bubbles; a few carry a little '?' while the fish searches
            ph = (t / 2.2 + i / 3) % 1; bx = hx + 10 * math.sin(t * 2 + i); by = fy - 20 - ph * 140
            a = int(200 * math.sin(ph * math.pi)); r = 7 + 5 * ph
            d.ellipse([bx - r, by - r, bx + r, by + r], outline=(255, 255, 255, a), width=3)
            if i == 0 and t < 17.5:
                d.text((bx - 9, by - 62), "?", font=self.qf, fill=(255, 255, 255, a))
        for i, (x, y, k) in enumerate(self.flowers):
            fl = self.flower[k]; bob = 5 * math.sin(t * 1.4 + i)
            d.ellipse([x - 48, y + 22 + bob, x + 48, y + 44 + bob], fill=(100, 160, 104, 255))
            img.alpha_composite(fl, (int(x - fl.width / 2), int(y - fl.height * 0.62 + bob)))
        self.panda.draw(img, self.px, self.py, t)
        dx = 600 + 300 * math.sin(t * 0.45); dy = 1290 + 50 * math.sin(t * 1.1)
        flap = abs(math.sin(t * 30)); d = ImageDraw.Draw(img, "RGBA")
        for sx in (-1, 1):
            xa, xb = sorted((dx + sx * 4, dx + sx * 44)); d.ellipse([xa, dy - 6 - 10 * flap, xb, dy + 4], fill=(220, 240, 255, 140))
        d.line([(dx - 30, dy), (dx + 26, dy)], fill=(40, 120, 150), width=6); d.ellipse([dx + 20, dy - 6, dx + 34, dy + 6], fill=(40, 100, 130))
        return img


THEMES = {"lotus": Lotus}
STATE = {}


def init(cfg, logo_path):
    STATE["cfg"] = cfg
    STATE["theme"] = THEMES[cfg.get("theme", "lotus")](LogoPanda())
    lg = Image.open(logo_path).convert("RGBA")
    if lg.width != 190: lg = lg.resize((190, 190), Image.LANCZOS)
    STATE["logo"] = lg


def frame(t):
    cfg, th, logo = STATE["cfg"], STATE["theme"], STATE["logo"]
    INK, ACC = th.INK, th.ACCENT
    img = th.scene(t)
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ha = fade(t, 0.4, 1.0)
    T = lambda v: v * K
    text_block(L, "TODAY'S THOUGHT", F_LABEL, 250, ACC, ha, spacing=8)
    text_block(L, cfg["date_label"], F_DATE, 310, INK, ha * 0.85)
    if ha > 0: ImageDraw.Draw(L).line([(W / 2 - 60 * ha, 385), (W / 2 + 60 * ha, 385)], fill=ACC + (int(255 * ha),), width=3)
    q1 = fade(t, T(2.2), 1.2, end=T(10.6), out=0.9); q2 = fade(t, T(5.0), 1.2, end=T(10.6), out=0.9)
    o1 = (1 - ease((t - T(2.2)) / 1.2)) * 30; o2 = (1 - ease((t - T(5.0)) / 1.2)) * 30
    y = text_block(L, "“" + cfg["quote1"], F_QUOTE, 470 + o1, INK, q1) - o1
    text_block(L, cfg["quote2"] + "”", F_QUOTE, y + 40 + o2, ACC, q2)
    y = text_block(L, cfg["big1"], F_BIG, 470 + (1 - ease((t - T(11.2)) / 0.8)) * 30, INK, fade(t, T(11.2), 0.8), maxw=960) - (1 - ease((t - T(11.2)) / 0.8)) * 30
    y = text_block(L, cfg["big2"], F_BIG, y - 2 + (1 - ease((t - T(12.0)) / 0.8)) * 30, ACC, fade(t, T(12.0), 0.8), maxw=960) - (1 - ease((t - T(12.0)) / 0.8)) * 30
    y = text_block(L, cfg.get("sub", ""), F_SUB, y + 40 + (1 - ease(t - T(13.4))) * 30, INK, fade(t, T(13.4), 1.0), maxw=860) - (1 - ease(t - T(13.4))) * 30
    text_block(L, "— Bodhlu Bytes —", F_BRAND, max(1000, y + 40), INK, fade(t, T(15.4), 0.8) * 0.85, spacing=2)
    img.alpha_composite(L)
    la = ease((t - 0.3) / 0.8)
    if la > 0:
        lg = logo.copy(); lg.putalpha(logo.getchannel("A").point(lambda v: int(v * la * 0.95)))
        img.alpha_composite(lg, (W - logo.width - 44, 52))
    g = ease(t / 0.7) * (1 - ease((t - (TOTAL - 0.8)) / 0.8))
    if g < 1: img = Image.blend(Image.new("RGBA", (W, H), th.FADE + (255,)), img, g)
    return img.convert("RGB")


def render_scene(args):
    cfg, logo_path, idx, out = args
    init(cfg, logo_path); a, b = SCENES[idx]
    tmp = out + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for n in range(round(a * FPS), round(b * FPS)): p.stdin.write(frame(n / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0: raise SystemExit(f"scene {idx} failed")
    os.rename(tmp, out); return out


def make_audio(path, theme, seed):
    sr = 44100; n = int(sr * TOTAL); t = np.arange(n) / sr; out = np.zeros(n); rng = np.random.default_rng(seed)
    def note(f, st, dur, amp):
        s = int(st * sr); e = min(n, int((st + dur) * sr)); tt = np.arange(e - s) / sr
        env = np.minimum(1, tt / 1.5) * np.minimum(1, (dur - tt) / 1.5)
        out[s:e] += amp * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt) + 0.15 * np.sin(2 * np.pi * f * 1.003 * tt))
    C = [130.81, 196.0, 261.63, 329.63]; Am = [110.0, 164.81, 220.0, 261.63]; F = [87.31, 174.61, 220.0, 261.63]; G = [98.0, 146.83, 196.0, 246.94]
    progs = [[C, Am, F, G, C], [Am, F, C, G, Am], [F, G, Am, F, C], [C, G, Am, F, C]]
    prog = progs[seed % len(progs)]; starts = [v * K for v in [0, 4.5, 8, 11, 14]]
    for i, ch in enumerate(prog):
        end = starts[i + 1] + 1.5 if i + 1 < len(starts) else TOTAL
        for f in ch: note(f, starts[i], end - starts[i], 0.05)
    bells = [783.99, 659.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    for st, f in zip([0.4] + [v * K for v in [2.2, 5.0, 11.2, 12.0, 13.4, 15.4]], bells):
        s = int(st * sr); e = min(n, s + 3 * sr); tt = np.arange(e - s) / sr
        out[s:e] += 0.18 * np.exp(-tt * 2.2) * (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 4))
    for st, f, dur in [(v[0] * K, v[1], v[2] * K) for v in [(1.2, 523.25, 2.6), (4.2, 587.33, 1.8), (6.2, 659.25, 2.8), (9.4, 587.33, 1.6), (11.4, 523.25, 2.2), (13.8, 440.0, 1.8), (15.6, 523.25, 2.2)]]:
        s = int(st * sr); e = min(n, int((st + dur) * sr)); tt = np.arange(e - s) / sr
        env = np.minimum(1, tt / 0.35) * np.minimum(1, (dur - tt) / 0.6)
        ph = 2 * np.pi * f * tt + (f * 0.006 / 5.2) * np.sin(2 * np.pi * 5.2 * tt) * 2 * np.pi
        out[s:e] += 0.09 * env * (np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph))
    for st in np.arange(0.5, TOTAL - 1, 0.9):
        for j in range(3):
            s0 = int((st + rng.uniform(0, 0.3) + j * 0.06) * sr); L = int(0.035 * sr); tt = np.arange(L) / sr
            if s0 + L < n: out[s0:s0 + L] += 0.015 * np.sin(2 * np.pi * 4200 * tt) * np.sin(np.pi * tt / 0.035)
    out *= np.minimum(1, t / 1.0) * np.minimum(1, (TOTAL - t) / 1.5); out = out / np.max(np.abs(out)) * 0.8
    with wave.open(path, "wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(sr); f.writeframes((np.stack([out, out], 1) * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1])); logo = sys.argv[2]; out = sys.argv[3]
    if len(sys.argv) > 4 and sys.argv[4] == "stills":
        init(cfg, logo)
        ims = [frame(tt).resize((540, 960)) for tt in [2.5, 12.0, 20.4, 27.5]]
        c = Image.new("RGB", (2160, 960)); [c.paste(im, (i * 540, 0)) for i, im in enumerate(ims)]
        c.save(out.replace(".mp4", "_contact.png")); print(out.replace(".mp4", "_contact.png")); sys.exit()
    init(cfg, logo)  # cut the panda once here, so the parallel workers do not all write it
    work = tempfile.mkdtemp(prefix="bodhlu_")
    parts = [os.path.join(work, f"s{i}.mp4") for i in range(len(SCENES))]
    with ProcessPoolExecutor(len(SCENES)) as ex:
        list(ex.map(render_scene, [(cfg, logo, i, parts[i]) for i in range(len(SCENES))]))
    with open(os.path.join(work, "list.txt"), "w") as f: f.writelines(f"file '{p}'\n" for p in parts)
    v = os.path.join(work, "v.mp4"); a = os.path.join(work, "a.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(work, "list.txt"), "-c", "copy", v], check=True)
    make_audio(a, cfg.get("theme", "lotus"), sum(map(ord, cfg["date_label"])))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", out + ".tmp.mp4"], check=True)
    os.rename(out + ".tmp.mp4", out); print(out)
