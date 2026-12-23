#!/usr/bin/env python3
"""Bodhlu Bytes music: python3 bodhlu_music.py in.mp4 out.mp4 YYYY-MM-DD
Replaces the video's sound with that day's tune: happy flute, light plucks and hand drum, soft river waves behind.
7 tunes in turn, new key each week. The water is soft and low so it never hisses."""
import sys, subprocess, wave, datetime, os
import numpy as np
SR = 44100
RIVER = .3  # river loudness compared with the music (0 = none)
P, M = [0,2,4,7,9], [0,2,4,5,7,9,11]
# name, scale, tonic Hz, beats per bar, chord roots A, melody A, chord roots B, melody B ("degree:beats", . = rest). Played A B A.
TUNES = [
 ("Sunny Bamboo", P, 293.66, 4, [0,0,3,0], "0:1 1:1 2:1 3:1 4:1 3:1 2:2 3:1 2:1 1:1 2:1 0:3 .:1", [0,4,0,3], "5:1.5 4:.5 3:1 4:1 5:1 6:1 5:2 4:1 3:1 2:1 3:1 1:3 .:1"),
 ("Village Fair", M, 293.66, 4, [0,0,1,0], "4:1 4:.5 5:.5 4:1 2:1 0:1 2:1 4:2 5:1 4:1 3:1 1:1 0:3 .:1", [3,0,3,4], "7:1 7:.5 6:.5 5:1 7:1 4:1 5:1 4:2 3:1 3:.5 4:.5 5:1 3:1 4:3 .:1"),
 ("Boatman's Smile", [0,2,4,5,7,9,10], 293.66, 4, [0,0,1,0], "2:1 3:.5 4:.5 4:1 5:1 4:1 3:1 2:2 1:1 2:.5 3:.5 2:1 1:1 0:3 .:1", [0,3,3,0], "4:1 5:1 6:.5 5:.5 4:1 7:2 5:1 4:1 5:1 4:.5 3:.5 2:1 3:1 4:3 .:1"),
 ("Dancing Ripples", [0,2,4,7,11], 293.66, 4, [0,0,3,0], "3:.5 2:.5 3:1 5:1 3:1 2:1 1:1 2:2 3:1 2:1 1:1 4:1 5:3 .:1", [3,0,3,3], "6:1 5:1 4:1 3:1 5:1 4:.5 3:.5 2:2 1:1 2:1 3:1 4:1 3:3 .:1"),
 ("Hillside Swing", M, 329.63, 3, [0,0,4,0], "4:2 5:1 4:1 2:1 0:1 1:2 2:1 0:2 .:1", [3,0,3,0], "7:2 5:1 7:1 8:1 7:1 5:2 4:1 4:2 .:1"),
 ("Panda Parade", P, 311.13, 4, [0,0,3,0], "2:.5 3:.5 2:.5 1:.5 0:1 2:1 3:1.5 4:.5 3:2 4:.5 3:.5 2:1 1:1 2:1 0:3 .:1", [0,0,3,3], "5:1 5:.5 4:.5 3:1 2:1 4:1 4:.5 3:.5 2:2 3:1 2:1 1:1 2:1 3:3 .:1"),
 ("Bright River Morning", M, 277.18, 4, [0,0,3,0], "0:1 2:1 4:1 2:1 5:1.5 4:.5 4:2 3:1 5:1 4:1 1:1 0:3 .:1", [0,3,4,4], "4:1 7:1 6:1 7:1 5:1 7:1 4:2 3:1 4:.5 3:.5 2:1 1:1 4:3 .:1"),
]

def smooth(x, sec):
    m = int(sec * SR); c = np.cumsum(np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])); y = (c[m:] - c[:-m]) / m
    return y[m//2:m//2 + len(x)]

def pluck(f, dur):
    t = np.arange(int(dur * SR)) / SR
    o = sum(np.sin(2*np.pi*f*h*t) * h**-1.4 * np.exp(-t*(2+1.2*h)) for h in range(1, 7))
    return o * np.minimum(1, t/.006) * np.minimum(1, (dur-t)/.1)

def drum(f):
    t = np.arange(int(.4 * SR)) / SR
    return np.sin(2*np.pi*(f*t + f*.02*(1-np.exp(-t*30)))) * np.exp(-t*11) * np.minimum(1, t/.005)

def river(n, rng):
    """Low rolling water with slow waves, plus small ripples. Falls away steeply above 500 Hz."""
    t = np.arange(n) / SR; fr = np.fft.rfftfreq(n, 1/SR); sh = (fr/150)**2 / (1 + (fr/150)**2) / (1 + (fr/500)**2) / (1 + (fr/2500)**4)
    w = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * sh, n); w /= w.std()
    p = rng.uniform(0, 6.28, 2); w *= .55 + .32*np.sin(2*np.pi*t/6.5 + p[0]) + .13*np.sin(2*np.pi*t/2.9 + p[1])
    for st in np.cumsum(rng.exponential(.16, int(n / SR * 9))):
        d = rng.uniform(.04, .11); s = int(st * SR); m = int(d * SR)
        if s + m < n:
            u = np.arange(m) / SR; f = rng.uniform(320, 850)
            w[s:s+m] += rng.uniform(.1, .5) * np.sin(2*np.pi*(f*u + f*2.2*u*u)) * np.sin(np.pi*u/d)**2
    return w

def make(path, dur, day):
    k = day.toordinal(); name, sc, ton, bpb, ca, ma, cb, mb = TUNES[k % 7]; rng = np.random.default_rng(k)
    ton *= 2 ** ([0, 2, -2, 1, -1][k // 7 % 5] / 12)
    hz = lambda d: ton * 2 ** ((sc[d % len(sc)] + 12 * (d // len(sc))) / 12)
    roots, mel = (ca + cb + ca, f"{ma} {mb} {ma}") if dur >= 24 else (cb + ca, f"{mb} {ma}")
    n = int(dur * SR); t = np.arange(n) / SR; dry = np.zeros(n); beat = (dur - 3) / (len(roots) * bpb); t0 = .5
    def put(x, st, amp):
        s = int(st * SR); x = x[:max(0, n - s)]; dry[s:s+len(x)] += amp * x
    pat = [[0,2,4,2,5,4,2,4], [0,4,2,4,5,4,2,4], [0,2,4,5,4,2,4,2]][k % 3]
    for b, r in enumerate(roots):
        for i in range(bpb * 2):  # santoor-style plucks and a soft hand drum
            st = t0 + (b*bpb + i/2) * beat
            put(pluck(hz(r + pat[i]) * (1 if r < 3 else .5), 1.6), st, .09 if i % 2 == 0 else .06)
            if i % 2 == 0: put(drum(82 if i == 0 else 170), st, .17 if i == 0 else .06)
            elif i == bpb * 2 - 1: put(drum(170), st, .04)
        put(pluck(hz(r) / (2 if r < 3 else 4), 2.5), t0 + b*bpb*beat, .13)
    put(pluck(ton / 2, 2.4), t0 + len(roots)*bpb*beat, .15); put(pluck(ton * 2, 2.4), t0 + len(roots)*bpb*beat, .07)
    # flute: one continuous voice, lightly tongued
    f = np.full(n, hz(0)); a = np.zeros(n); pos = t0
    for tok in mel.split():
        d, l = tok.split(":"); l = float(l) * beat; s, e = int(pos * SR), min(n, int((pos + l) * SR)); tt = np.arange(e - s) / SR
        if d != ".":
            f[s:] = hz(int(d)); a[s:e] = np.minimum(1, .4 + tt/.08) * np.minimum(1, .3 + (l - tt)/.12) * (1 - .25 * tt / l)
            f[s:e] *= 1 + .004 * np.clip((tt - .3) / .4, 0, 1) * np.sin(2*np.pi*5.2*tt)
        pos += l
    f = np.exp(smooth(np.log(f), .045)); a = smooth(smooth(a, .05), .04); ph = 2*np.pi*np.cumsum(f) / SR
    dry += .27 * a * (np.sin(ph) + .25*np.sin(2*ph) + .08*np.sin(3*ph))
    # hall echo in stereo, then the river, wide
    m = 2 * SR; N = 1 << (n + m).bit_length(); W = np.fft.rfft(dry, N); ch = []
    for _ in range(2):
        ir = np.convolve(rng.standard_normal(m), np.ones(16)/16, "same") * np.exp(-np.arange(m) / SR * 4); ir /= np.sqrt(np.sum(ir**2))
        ch.append(dry + .28 * np.fft.irfft(W * np.fft.rfft(ir, N), N)[:n])
    mus = np.stack(ch, 1); mus /= mus.std(0); mid = river(n, rng)
    riv = np.stack([.6*mid + .5*river(n, rng), .6*mid + .5*river(n, rng)], 1); riv /= riv.std(0)
    o = (mus + RIVER * riv) * (np.minimum(1, t/.4) * np.minimum(1, (dur - t)/2.0))[:, None]
    o *= .17 / o.std(); o = np.tanh(o * 1.1); o *= min(1, .8 / np.max(np.abs(o)))
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((o * 32767).astype("<i2").tobytes())
    return name

if __name__ == "__main__":
    src, out, day = sys.argv[1], sys.argv[2], datetime.date.fromisoformat(sys.argv[3])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", src]).decode().strip().strip(","))
    name = make(out + ".wav", dur, day)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", out + ".wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    os.remove(out + ".wav"); print("Tune:", name)
