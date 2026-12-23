#!/usr/bin/env python3
"""Bodhlu Bytes music: python3 bodhlu_music.py in.mp4 out.mp4 YYYY-MM-DD
Replaces the video's sound with that day's tune: slow, soothing flute over river waves.
7 tunes in turn, new key each week. No drums; the water is soft and low so it never hisses."""
import sys, subprocess, wave, datetime, os
import numpy as np
SR = 44100
# name, scale, tonic Hz, melody "degree:beats" (16 beats, . = rest)
TUNES = [
 ("River Dawn", [0,2,4,7,9], 261.63, "2:2 3:1 4:2 3:1 2:1.5 .:.5 1:1 2:1 3:2 1:1 0:2.5 .:.5"),
 ("Quiet Bank", [0,2,4,6,7,9,11], 246.94, "4:2.5 2:1 1:.5 2:2 .:.5 4:1 5:1 4:2 2:1.5 1:1 0:2.5 .:.5"),
 ("Drifting Leaf", [0,2,4,5,7,9,10], 261.63, "4:2 5:1 4:1 2:2.5 .:.5 3:1 4:1 2:1.5 1:1.5 -1:1 0:2.5 .:.5"),
 ("Moon on Water", [0,2,3,7,9], 261.63, "3:2 4:1 3:1 2:2.5 .:.5 1:1 2:1 3:2 2:1 1:1 0:2.5 .:.5"),
 ("Gentle Current", [0,2,4,7,11], 246.94, "2:1.5 3:1.5 5:2 3:1.5 .:.5 4:1 3:1 2:2 1:2 0:2.5 .:.5"),
 ("Valley Stream", [0,2,4,5,7,9,11], 277.18, "4:1.5 5:.5 7:2.5 5:1 4:1.5 .:.5 2:1.5 4:1 2:1.5 1:1.5 0:2.5 .:.5"),
 ("Temple Ghat", [0,2,4,5,7,8,10], 246.94, "4:2.5 5:1 4:2 3:.5 2:1.5 .:.5 3:1 2:1 1:2 -1:1 0:2.5 .:.5"),
]

def smooth(x, sec):
    m = int(sec * SR); c = np.cumsum(np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])); y = (c[m:] - c[:-m]) / m
    return y[m//2:m//2 + len(x)]

def pluck(f, dur):
    t = np.arange(int(dur * SR)) / SR
    o = sum(np.sin(2*np.pi*f*h*t) * h**-1.5 * np.exp(-t*(.8+.8*h)) for h in range(1, 7))
    return o * np.minimum(1, t/.02) * np.minimum(1, (dur-t)/.2)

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
    k = day.toordinal(); name, sc, ton, mel = TUNES[k % 7]; rng = np.random.default_rng(k)
    ton *= 2 ** ([0, 2, -2, 1, -1][k // 7 % 5] / 12)
    hz = lambda d: ton * 2 ** ((sc[d % len(sc)] + 12 * (d // len(sc))) / 12)
    n = int(dur * SR); t = np.arange(n) / SR; dry = np.zeros(n); beat = (dur - 3.5) / 16
    # soft tanpura, one string per beat
    for i, st in enumerate(np.arange(0, dur - 1, beat)):
        x = pluck([ton*.75, ton, ton, ton*.5][i % 4], min(6, dur - st)) * .07
        s = int(st * SR); x = x[:n-s]; dry[s:s+len(x)] += x
    # flute: one continuous voice that glides between notes
    f = np.full(n, hz(0)); a = np.zeros(n); pos = 1.2
    for tok in mel.split():
        d, l = tok.split(":"); l = float(l) * beat; s, e = int(pos * SR), min(n, int((pos + l) * SR)); tt = np.arange(e - s) / SR
        if d != ".":
            f[s:] = hz(int(d)); a[s:e] = np.minimum(1, .6 + tt/.5) * np.minimum(1, .5 + (l - tt)/.5) * (1 - .2 * tt / l)
            f[s:e] *= 1 + .004 * np.clip((tt - .6) / .8, 0, 1) * np.sin(2*np.pi*4.5*tt)
        pos += l
    f = np.exp(smooth(np.log(f), .12)); a = smooth(smooth(a, .2), .12); ph = 2*np.pi*np.cumsum(f) / SR
    dry += .26 * a * (np.sin(ph) + .22*np.sin(2*ph) + .07*np.sin(3*ph))
    # hall echo in stereo, then the river, wide
    m = 3 * SR; N = 1 << (n + m).bit_length(); W = np.fft.rfft(dry, N); ch = []
    for _ in range(2):
        ir = np.convolve(rng.standard_normal(m), np.ones(16)/16, "same") * np.exp(-np.arange(m) / SR * 2.4); ir /= np.sqrt(np.sum(ir**2))
        ch.append(dry + .4 * np.fft.irfft(W * np.fft.rfft(ir, N), N)[:n])
    mus = np.stack(ch, 1); mus /= mus.std(0); mid = river(n, rng)
    riv = np.stack([.6*mid + .5*river(n, rng), .6*mid + .5*river(n, rng)], 1); riv /= riv.std(0)
    o = (mus + RIVER * riv) * (np.minimum(1, t/1.0) * np.minimum(1, (dur - t)/2.5))[:, None]
    o *= .16 / o.std(); o = np.tanh(o * 1.1); o *= min(1, .8 / np.max(np.abs(o)))
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((o * 32767).astype("<i2").tobytes())
    return name

RIVER = .5  # river loudness compared with the flute (0 = none)

if __name__ == "__main__":
    src, out, day = sys.argv[1], sys.argv[2], datetime.date.fromisoformat(sys.argv[3])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", src]).decode().strip().strip(","))
    name = make(out + ".wav", dur, day)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", out + ".wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    os.remove(out + ".wav"); print("Tune:", name)
