# The sound, made from sine waves and noise only: a 107 beats-a-minute loop of my own, and a whoosh for every kick (from how fast the feet move)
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
B=60/107.1; S=B/4; hz=lambda m:440*2**((m-69)/12); K=[0,6,10,16,22,26,30]; Q=[(0,69),(3,69),(6,72),(8,69),(11,67),(14,64),(16,69),(19,69),(22,74),(24,72),(27,67),(30,65)]; BS=[(0,33,3),(6,33,3),(10,33,4),(16,29,3),(22,29,3),(26,31,3),(30,31,2)]
k0=kick();c0=clap()
for bar in range(int(T/(32*S))+3):
    o=(bar-1)*32*S+.36
    for s in K: add(o+s*S,k0,.62)
    for s in(8,24): add(o+s*S,c0,.42)
    for s in range(0,32,2): add(o+s*S,hat(.03 if s%4 else .05),.13,.25)
    add(o+31*S,hat(.03),.12,.25)
    for s,m in Q: add(o+s*S,band(bell(hz(m)),300,5200),.105,-.2); add(o+(s+3)*S,band(bell(hz(m)),300,2600),.03,.4)
    for s,m,d in BS: add(o+s*S,band(bass(hz(m),d*S),35,900),.30)
# the kicks: speed of the end of each leg between two frames
C=np.array([f["C"] for f in P["f"]]); R=np.array([f["R"] for f in P["f"]]).reshape(n,3,3,3); foot=C[:,1:]-R[:,1:,:,1]; body=C[:,0]
v=np.linalg.norm(np.diff(foot-body[:,None],axis=0),axis=2).max(1)*30; v=np.convolve(v,[.25,.5,.25],"same"); hits=[]
for i in range(2,n-2):
    if v[i]>24 and v[i]==v[i-2:i+3].max() and (not hits or i-hits[-1]>5): hits.append(i)
for i in hits:
    p=min(1,v[i]/60); t=t_(.26); x=rng.standard_normal(len(t)); w=band(x,350,2600)*np.exp(-((t-.10)/.045)**2)+.6*band(x,1500,7000)*np.exp(-((t-.12)/.03)**2); add(i/30-.10,w,.55+.70*p,rng.uniform(-.35,.35))
S0=[15,110,196,291,377,479]
low=(C[...,1]-np.abs(R[...,1,1])).min(1); land=[i for i in range(2,n-1) if low[i]<low[i-1]-.12 and low[i+1]>=low[i]-.03 and low[i]<2.0]; last=-9
for i in land:
    if i-last<7: continue
    last=i; t=t_(.22); add(i/30,np.sin(2*np.pi*(62*t+9*(1-np.exp(-t*30))/3))*np.exp(-t*18)+.35*band(rng.standard_normal(len(t)),120,1400)*np.exp(-t*30),.55)
f=int(.35*SR); L[-f:]*=np.linspace(1,0,f)[:,None]; L=np.tanh(L*.9); L*=.45/np.abs(L).max()
w=wave.open(out,"wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((L*32767).astype("<i2").tobytes()); w.close(); print("kicks",len(hits),"landings",len(land),"seconds",round(T,2))
