# python sound.py poses.json out.wav : a cloth rustle, a whoosh and a thump per punch, made from sine waves and noise only
import json,sys,wave
import numpy as np
P=json.load(open(sys.argv[1])); SR=44100; N=int(P["len"]*SR); L=np.zeros(N); rng=np.random.default_rng(3); t_=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi): f=np.maximum(np.fft.rfftfreq(len(x),1/SR),1); return np.fft.irfft(np.fft.rfft(x)*np.exp(-(np.maximum(0,np.log2(f/hi))*2)**2-(np.maximum(0,np.log2(lo/f))*2)**2),len(x))
def add(t,s,g): i=int(t*SR); s=s[:N-i]; L[i:i+len(s)]+=s*g
for h in P["hits"]:
    t=t_(.45); add(h-.42,band(rng.standard_normal(len(t)),300,1500)*np.sin(np.pi*t/.45)**2,.10)                       # wind-up
    t=t_(.22); add(h-.13,band(rng.standard_normal(len(t)),500,4500)*np.exp(-((t-.10)/.035)**2),.9)                       # whoosh
    t=t_(.6); add(h,np.tanh(3*np.sin(2*np.pi*(48*t+110*(1-np.exp(-t*30))/30*1.3))*np.exp(-t*8))*.9+band(rng.standard_normal(len(t)),200,3500)*np.exp(-t*45)*.9,.9)   # hit
    t=t_(.12); add(h+.94,np.sin(2*np.pi*75*t)*np.exp(-t*40)+band(rng.standard_normal(len(t)),200,1200)*np.exp(-t*50)*.4,.22)  # step back
L=np.tanh(L); L*=.6/abs(L).max(); w=wave.open(sys.argv[2],"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((L*32767).astype("<i2").tobytes()); w.close()
