#!/usr/bin/env python3
"""Bodhlu Bytes music: python3 bodhlu_music.py in.mp4 out.mp4 YYYY-MM-DD
Replaces the video's sound with that day's tune (7 tunes in turn, new key each week). Flute lead, no noise/hiss."""
import sys, subprocess, wave, datetime, os
import numpy as np
SR = 44100
# name, scale, tonic Hz, beats per bar, drum, chord roots per bar, melody "degree:beats" (. = rest)
TUNES = [
 ("Morning Bhupali", [0,2,4,7,9], 293.66, 4, 0, [0,3,0,4,3,0,4,0], "2:2 3:1 4:1 5:3 .:1 4:1 3:1 2:2 1:3 .:1 2:2 3:2 4:2 5:1 4:1 3:2 2:1 1:1 0:3 .:1"),
 ("Evening Yaman", [0,2,4,6,7,9,11], 277.18, 4, 0, [0,1,4,0,5,1,4,0], "-1:1 1:1 2:2 3:1 4:2 .:1 6:1 5:1 4:2 2:3 .:1 4:1 5:1 6:2 7:3 .:1 6:1 4:1 3:1 2:1 1:1 0:2 .:1"),
 ("Khamaj Walk", [0,2,4,5,7,9,10], 311.13, 4, 1, [0,3,0,4,3,0,4,0], "4:1 5:.5 4:.5 2:2 3:1 5:1 4:2 7:1 6:.5 5:.5 4:2 3:1 1:1 2:2 5:1 6:1 7:2 9:1 8:1 7:2 6:1 5:1 4:1 1:1 0:3 .:1"),
 ("Moonlit Shivaranjani", [0,2,3,7,9], 261.63, 4, 0, [0,3,4,0,3,4,3,0], "5:2 4:1 3:1 2:3 .:1 1:1 2:1 3:2 4:3 .:1 5:1 6:1 7:2 6:1 5:1 4:2 3:1 2:1 1:2 0:3 .:1"),
 ("Joyful Hamsadhwani", [0,2,4,7,11], 329.63, 4, 1, [0,3,0,3,1,3,3,0], "0:.5 1:.5 2:1 3:2 4:1 5:1 3:2 2:.5 3:.5 2:1 1:2 4:1 3:1 1:2 2:1 3:1 5:2 6:1 5:1 4:2 3:1 2:1 1:2 0:3 .:1"),
 ("Hill Song Pahadi", [0,2,4,5,7,9,11], 349.23, 3, 1, [0,3,4,0,5,3,4,0], "4:2 5:1 7:2 5:1 4:2 2:1 0:3 5:2 7:1 8:2 7:1 4:1 2:1 1:1 0:2 .:1"),
 ("Temple Charukeshi", [0,2,4,5,7,8,10], 293.66, 4, 0, [0,3,4,0,3,6,4,0], "4:3 5:1 4:2 3:1 2:1 3:1 4:1 6:2 7:3 .:1 8:1 7:1 6:1 5:1 4:3 .:1 3:1 2:1 1:2 0:3 .:1"),
]

def pluck(f, dur, bright):
    t = np.arange(int(dur * SR)) / SR; o = np.zeros(len(t))
    for h in range(1, 9):
        if f * h < 6000: o += np.sin(2*np.pi*f*h*(1+.0003*h*h)*t) * h**-bright * np.exp(-t*(1.3+.9*h))
    return o * np.minimum(1, t/.004) * np.minimum(1, (dur-t)/.05)

def drum(f, dur):
    t = np.arange(int(dur * SR)) / SR
    return np.sin(2*np.pi*(f*t + f*.02*(1-np.exp(-t*30)))) * np.exp(-t*9) * np.minimum(1, t/.004)

def make(path, dur, day):
    k = day.toordinal(); name, sc, ton, bpb, dr, roots, mel = TUNES[k % 7]
    ton *= 2 ** ([0, 2, -2, 1, -1][k // 7 % 5] / 12)
    hz = lambda d: ton * 2 ** ((sc[d % len(sc)] + 12 * (d // len(sc))) / 12)
    n = int(dur * SR); t = np.arange(n) / SR; L = np.zeros(n); R = np.zeros(n); wet = np.zeros(n)
    bars = 8 if dur >= 24 else 4; beat = (dur - 2.6) / (bars * bpb); t0 = .6
    def put(x, st, amp, pan=.5, w=.5):
        s = int(st * SR); x = x[:max(0, n - s)] * amp; e = s + len(x)
        L[s:e] += x * (1-pan) * 1.4; R[s:e] += x * pan * 1.4; wet[s:e] += x * w
    # tanpura drone
    fifth = 7 if 7 in sc else 5
    for i, st in enumerate(np.arange(0, dur - .5, beat)):
        f = [ton * 2 ** ((fifth-12)/12), ton, ton, ton / 2][i % 4]
        put(pluck(f / 2, min(5, dur - st), .9), st, .07, [.35, .6, .65, .4][i % 4])
    # santoor-style broken chords, varied by tune
    pats = [[0,2,4,2], [0,4,2,5], [0,2,4,5], [0,4,2,4], [0,2,5,4], [0,2,4], [0,4,5,2]]
    for b in range(bars):
        for i in range(bpb * 2):
            d = roots[b] + pats[k % 7][i % len(pats[k % 7])]
            if i % 2 and not dr: continue
            put(pluck(hz(d) * (1 if roots[b] < 3 else .5), 2.2, 1.3), t0 + (b*bpb + i/2) * beat, .10 if i % 2 == 0 else .06, .3 + .4 * (i % 3) / 2, .7)
        if dr:
            for i in range(bpb):
                put(drum(78 if i == 0 else 165, .5), t0 + (b*bpb + i) * beat, .20 if i == 0 else .08, .5, .2)
    # flute: one continuous voice that glides between notes
    f = np.full(n, hz(0)); a = np.zeros(n); pos = t0; lim = t0 + bars * bpb * beat
    for tok in mel.split():
        d, l = tok.split(":"); l = float(l) * beat
        if pos >= lim - .01: break
        s, e = int(pos * SR), min(n, int((pos + l) * SR)); tt = np.arange(e - s) / SR
        if d != ".":
            f[s:] = hz(int(d)); a[s:e] = np.minimum(1, .45 + tt/.12) * np.minimum(1, .35 + (l - tt)/.15) * (1 - .25 * tt / l)
            f[s:e] *= 1 + .005 * np.clip((tt - .35) / .5, 0, 1) * np.sin(2*np.pi*5*tt)
        pos += l
    def smooth(x, sec):
        m = int(sec * SR); c = np.cumsum(np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])); y = (c[m:] - c[:-m]) / m
        return y[m//2:m//2 + n]
    f = np.exp(smooth(np.log(f), .07)); a = smooth(smooth(a, .08), .05); ph = 2*np.pi*np.cumsum(f) / SR
    put(a * (np.sin(ph) + .28*np.sin(2*ph) + .10*np.sin(3*ph) + .03*np.sin(4*ph)), 0, .30, .5, .6)
    # hall echo
    m = int(2.2 * SR); N = 1 << (n + m).bit_length(); W = np.fft.rfft(wet, N); rng = np.random.default_rng(7)
    for ch in (L, R):
        ir = smooth_ir(rng.standard_normal(m)) * np.exp(-np.arange(m) / SR * 3.2); ir /= np.sqrt(np.sum(ir**2))
        ch += .32 * np.fft.irfft(W * np.fft.rfft(ir, N), N)[:n]
    R *= L.std() / R.std()
    o = np.stack([L, R], 1) * (np.minimum(1, t/.4) * np.minimum(1, (dur - t)/2.0))[:, None]
    o = np.tanh(o / np.max(np.abs(o)) * 1.1); o *= .8 / np.max(np.abs(o))
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((o * 32767).astype("<i2").tobytes())
    return name

def smooth_ir(x): return np.convolve(x, np.ones(12) / 12, "same")

if __name__ == "__main__":
    src, out, day = sys.argv[1], sys.argv[2], datetime.date.fromisoformat(sys.argv[3])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", src]).decode().strip().strip(","))
    name = make(out + ".wav", dur, day)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", out + ".wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    os.remove(out + ".wav"); print("Tune:", name)
