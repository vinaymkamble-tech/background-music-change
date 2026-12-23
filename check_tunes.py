"""Write the seven tunes as t0.wav to t6.wav and print measurements. The river has no energy to speak of where hiss lives (above 4 kHz)."""
import bodhlu_music as m, datetime, numpy as np, wave
for i in range(7):
    d = datetime.date(2026, 12, 23) + datetime.timedelta(i); T = m.TUNES[d.toordinal() % 7]
    beats = [(sum(float(x.split(':')[1]) for x in T[j].split()), 4*T[3]) for j in (5, 7)]; assert all(p == q for p, q in beats), T[0]; nm = m.make(f't{i}.wav', 30.0, d)
    x = np.frombuffer(wave.open(f't{i}.wav').readframes(10**9), '<i2').reshape(-1, 2) / 32768
    S = np.abs(np.fft.rfft(x.mean(1)))**2; fr = np.fft.rfftfreq(len(x), 1/44100)
    print(d, nm, 'beats', beats, 'peak %.2f rms %.3f above 4k %.0f dB L/R %.2f' % (abs(x).max(), x.std(), 10*np.log10(S[fr > 4000].sum()/S.sum()), x[:,0].std()/x[:,1].std()), [round(float(v.std()), 2) for v in np.array_split(x, 10)])
r = m.river(44100*30, np.random.default_rng(1)); S = np.abs(np.fft.rfft(r))**2; fr = np.fft.rfftfreq(len(r), 1/44100)
print('river bands %', {b: round(100*float(S[(fr >= b[0]) & (fr < b[1])].sum()/S.sum()), 2) for b in [(0,150),(150,400),(400,1000),(1000,2500),(2500,4000),(4000,22050)]})
