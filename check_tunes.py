import sys; sys.path.insert(0,'.')
import bodhlu_music as m, datetime, numpy as np, wave
for i in range(7):
    d=datetime.date(2026,12,23)+datetime.timedelta(i); k=d.toordinal()%7; T=m.TUNES[k]
    beats=sum(float(x.split(':')[1]) for x in T[6].split())
    nm=m.make(f't{i}.wav',30.0,d); w=wave.open(f't{i}.wav'); x=np.frombuffer(w.readframes(10**9),'<i2').reshape(-1,2)/32768
    S=np.abs(np.fft.rfft(x.mean(1)))**2; fr=np.fft.rfftfreq(len(x),1/44100)
    print(d,nm,'beats',beats,'need',8*T[3],'peak %.2f rms %.3f >6k energy %.1e L/R %.2f'%(abs(x).max(),x.std(),S[fr>6000].sum()/S.sum(),x[:,0].std()/x[:,1].std()), 'sec-rms',[round(float(x[j*132300:(j+1)*132300].std()),2) for j in range(10)])
