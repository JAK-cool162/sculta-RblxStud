# The sound, made from sine waves and noise only: a 122 beats-a-minute loop of my own, a whoosh for every fast fist or foot and a thump where it stops
import json,sys,wave
import numpy as np
P=json.load(open(sys.argv[1])); out=sys.argv[2]; SR=44100; n=len(P["f"]); T=n/30; N=int(T*SR)+1; rng=np.random.default_rng(4); L=np.zeros((N,2))
def add(t,s,g=1.,pan=0.):
    i=int(t*SR); 
    if i<0 or i>=N: return
    s=s[:N-i]; L[i:i+len(s),0]+=s*g*np.sqrt(.5-.5*pan)*1.414; L[i:i+len(s),1]+=s*g*np.sqrt(.5+.5*pan)*1.414
t_=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi): f=np.fft.rfftfreq(len(x),1/SR); X=np.fft.rfft(x); return np.fft.irfft(X*np.exp(-(np.maximum(0,np.log2(np.maximum(f,1)/hi))*2)**2-(np.maximum(0,np.log2(lo/np.maximum(f,1)))*2)**2),len(x))
def kick(): t=t_(.42); return np.tanh(2.2*np.sin(2*np.pi*(46*t+34*(1-np.exp(-t*28))/28*4))*np.exp(-t*7))
def clap(): t=t_(.28); x=band(rng.standard_normal(len(t)),900,5200); return x*(np.exp(-t*19)+.7*np.exp(-np.abs(t-.012)*320)+.6*np.exp(-np.abs(t-.024)*320))
def hat(d=.05): t=t_(d*4); return band(rng.standard_normal(len(t)),7500,15000)*np.exp(-t/d)
def bell(f): t=t_(.34); return np.tanh(1.6*(np.sign(np.sin(2*np.pi*f*t))*.45+np.sign(np.sin(2*np.pi*f*1.482*t))*.35))*np.exp(-t*11)*np.minimum(1,t*900)
def bass(f,d): t=t_(d); return np.tanh(2.6*np.sin(2*np.pi*f*t+.9*np.sin(2*np.pi*f*t)*np.exp(-t*5)))*np.minimum(1,t*200)*np.minimum(1,(d-t)*60)
B=60/122; S=B/4; hz=lambda m:440*2**((m-69)/12); K=[0,4,8,12,16,20,24,28]; Q=[(0,62),(3,65),(6,69),(9,67),(12,65),(16,62),(19,60),(22,57),(25,60),(28,62)]; BS=[(2,38,2),(6,38,2),(10,38,2),(14,41,2),(18,34,2),(22,34,2),(26,36,2),(30,36,2)]
k0=kick();c0=clap()
for bar in range(int(T/(32*S))+2):
    o=bar*32*S
    for s in K: add(o+s*S,k0,.50)
    for s in(4,12,20,28): add(o+s*S,c0,.30)
    for s in range(2,32,4): add(o+s*S,hat(.06),.13,.25)
    for s in range(1,32,2): add(o+s*S,hat(.02),.05,-.25)
    if bar%2 or bar>3:
        for s,m in Q: add(o+s*S,band(bell(hz(m)),300,4200),.085,-.2); add(o+(s+3)*S,band(bell(hz(m)),300,2600),.028,.4)
    for s,m,d in BS: add(o+s*S,band(bass(hz(m),d*S),35,800),.27)
C=np.array([f["C"] for f in P["f"]]); R=np.array([f["R"] for f in P["f"]]).reshape(n,6,3,3); hits=0
for name,ks,lim in(("fist",(2,3),17),("foot",(4,5),19)):
    ks=list(ks); end=C[:,ks]-R[:,ks][...,1]-C[:,:1]*.5; v=np.linalg.norm(np.diff(end,axis=0),axis=2).max(1)*30; v=np.convolve(np.minimum(v,90),[.25,.5,.25],"same"); last=-9
    for i in range(2,n-3):
        if v[i]>lim and v[i]==v[i-2:i+3].max() and i-last>5:
            last=i; hits+=1; p=min(1,v[i]/50); t=t_(.24); x=rng.standard_normal(len(t)); lo,hi=(500,3200) if name=="fist" else (300,2200); w=band(x,lo,hi)*np.exp(-((t-.09)/.04)**2)+.5*band(x,1800,7500)*np.exp(-((t-.11)/.028)**2); g=rng.uniform(-.3,.3); add(i/30-.09,w,.5+.6*p,g)
            if p>.62: t=t_(.20); add(i/30+.05,np.tanh(2*np.sin(2*np.pi*(70*t+16*(1-np.exp(-t*34))/3.4))*np.exp(-t*20))+.5*band(rng.standard_normal(len(t)),200,2600)*np.exp(-t*42),.42*p,g)
f=int(.35*SR); L[-f:]*=np.linspace(1,0,f)[:,None]; L=np.tanh(L*.9); L*=.45/np.abs(L).max()
w=wave.open(out,"wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((L*32767).astype("<i2").tobytes()); w.close(); print("fast moves",hits,"seconds",round(T,2))
