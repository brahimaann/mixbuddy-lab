import json, os, sys, time, glob
import numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/mixbuddy-lab')
os.environ.setdefault('MIXBUDDY_REPO','/home/user/mixbuddyfl')
from lab.extract import analyze_song
from lab.datasets import Song
from scipy.signal import stft
U='/mnt/user-data/uploads/Music'; OUT='/home/user/music/feat'
rel=json.load(open('/mnt/project-files/mixbuddy-lab/music/uniq.json'))
def bpm(path):
    info=sf.info(path); st=max(0,int((info.duration-60)/2*info.samplerate))
    x,fs=sf.read(path,start=st,frames=int(60*info.samplerate),dtype='float32',always_2d=True); x=x.mean(1)
    f,t,Z=stft(x,fs,nperseg=2048,noverlap=1536); S=np.log1p(np.abs(Z))
    flux=np.maximum(np.diff(S,axis=1),0).sum(0); flux-=flux.mean()
    hop=512/fs; ac=np.correlate(flux,flux,'full')[len(flux)-1:]
    lags=np.arange(len(ac))*hop; ok=(lags>60/180)&(lags<60/70)
    l=lags[ok][np.argmax(ac[ok])]; return round(60/l,1)
def src(i):
    p=f'{U}/_mixbuddy/s/{i:04d}.mp3'
    if os.path.exists(p): return p
    p=f'{U}/{rel[i]}'
    return p if os.path.exists(p) else None
while True:
    todo=[i for i in range(len(rel)) if not os.path.exists(f'{OUT}/{i:04d}.json')]
    if not todo: break
    did=0
    for i in todo:
        p=src(i)
        if not p: continue
        try:
            if time.time()-os.path.getmtime(p)<5: continue
            r=analyze_song(Song(f'{i:04d}','music','unknown',p,{}),90)
            r['bpm']=bpm(p); r['rel']=rel[i]
        except Exception as e:
            r={'rel':rel[i],'error':str(e)[:200]}
        json.dump(r,open(f'{OUT}/{i:04d}.json','w')); did+=1
    if not did:
        if os.path.exists('/home/user/music/STOP'): break
        time.sleep(15)
