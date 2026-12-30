# The sound, made from sine waves and noise only. python sound.py poses.json out.wav
# A 128 beats-a-minute loop of my own that drops out for the sky ride and the frozen moment, a whoosh for fast limbs, pops for portals, pings for rings, booms for the crash and the ball
import json,sys,wave
import numpy as np
P=json.load(open(sys.argv[1])); out=sys.argv[2]; SR=44100; FR=P["f"]; n=len(FR); T=n/30; N=int(T*SR)+1; rng=np.random.default_rng(7); L=np.zeros((N,2)); at=lambda f:(f-1)/30
def add(t,s,g=1.,pan=0.):
    i=int(t*SR)
    if i<0: s=s[-i:]; i=0
    if i>=N or not len(s): return
    s=s[:N-i]; L[i:i+len(s),0]+=s*g*np.sqrt(.5-.5*pan)*1.414; L[i:i+len(s),1]+=s*g*np.sqrt(.5+.5*pan)*1.414
t_=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi): f=np.fft.rfftfreq(len(x),1/SR); X=np.fft.rfft(x); return np.fft.irfft(X*np.exp(-(np.maximum(0,np.log2(np.maximum(f,1)/hi))*2)**2-(np.maximum(0,np.log2(lo/np.maximum(f,1)))*2)**2),len(x))
noise=lambda t:rng.standard_normal(len(t)); hz=lambda m:440*2**((m-69)/12); fall=lambda t,a,b,k:2*np.pi*(b*t+(a-b)*(1-np.exp(-t*k))/k)
def kick(): t=t_(.36); return np.tanh(2.4*np.sin(fall(t,190,46,30))*np.exp(-t*8))
def snare(): t=t_(.22); return band(noise(t),700,6500)*np.exp(-t*20)*.8+np.sin(fall(t,300,180,40))*np.exp(-t*26)*.5
def hat(d): t=t_(d*4); return band(noise(t),8000,15000)*np.exp(-t/d)
def pluck(f): t=t_(.4); s=2*((f*t)%1)-1; return band(s,120,2600)*np.exp(-t*9)*np.minimum(1,t*600)
def bass(f,d): t=t_(d); return np.tanh(2.2*np.sin(2*np.pi*f*t+.7*np.sin(4*np.pi*f*t)))*np.minimum(1,t*250)*np.minimum(1,(d-t)*50)
def pad(f,d): t=t_(d); return sum(np.sin(2*np.pi*f*r*t+p) for r,p in((1,0),(1.003,1),(2.002,2),(1.498,3)))/4*np.minimum(1,t/.7)*np.minimum(1,(d-t)/.5)
def boom(d=1.5): t=t_(d); return np.tanh(3*np.sin(fall(t,130,31,9))*np.exp(-t*2.6))+.6*band(noise(t),60,900)*np.exp(-t*5)+.35*band(noise(t),900,6000)*np.exp(-t*13)
def rise(d,a,b): t=t_(d); w=(t/d); return (np.sin(2*np.pi*(a*t+(b-a)*t*t/2/d))*.35+band(noise(t),600,7000)*.5)*w**2
def pop(f): t=t_(.22); return np.sin(fall(t,f*.45,f,25))*np.exp(-t*20)+.25*band(noise(t),1500,8000)*np.exp(-t*45)
def ping(f): t=t_(1.1); return (np.sin(2*np.pi*f*t)+.4*np.sin(2*np.pi*f*2.76*t)*np.exp(-t*9))*np.exp(-t*4.2)*np.minimum(1,t*500)
def whoosh(d,lo,hi): t=t_(d); return band(noise(t),lo,hi)*np.exp(-((t-d*.45)/(d*.2))**2)
# the loop: plays while they are on the floor
B=60/128; S=B/4; k0=kick(); s0=snare(); ON=[(at(14),at(262)),(at(442),at(505)),(at(553),at(625)),(at(765),T)]; on=lambda t:any(a<=t<b for a,b in ON)
RI=[57,None,60,57,None,64,None,62,60,None,57,None,55,57,None,60]; BA=[33,33,29,31]
for s in range(int(T/S)):
    t=s*S
    if not on(t): continue
    b=s%16; bar=s//16
    if b%4==0: add(t,k0,.5)
    if b in(4,12): add(t,s0,.3)
    if b%4==2: add(t,hat(.05),.12,.2)
    if b%2: add(t,hat(.018),.05,-.2)
    if RI[b]: add(t,pluck(hz(RI[b]+(12 if bar%4==3 else 0))),.13,-.25); add(t+3*S,pluck(hz(RI[b])),.04,.45)
    if b%4 in(2,3): add(t,bass(hz(BA[bar%4]),S*.9),.22)
# the quiet parts
for a,b,m in((263,441,45),(505,547,33),(625,716,40),(716,765,45)):
    for k,q in enumerate((m,m+7,m+12)): add(at(a),pad(hz(q),(b-a)/30),.12 if m>33 else .16,(-.4,0,.4)[k])
for s in range(int((at(436)-at(280))/(2*S))): add(at(280)+s*2*S,pluck(hz((69,72,76,79,84,79,76,72)[s%8])),.045,np.sin(s*.7)*.7)
for k in range(3): t=t_(.3); add(at(510)+k*.42,np.sin(fall(t,70,42,20))*np.exp(-t*11),.42); add(at(510)+k*.42+.13,np.sin(fall(t,60,38,20))*np.exp(-t*13),.26)
# what happens
for f,q,g in((38,520,.4),(40,430,.25),(45,700,.4),(117,480,.35),(124,330,.45),(129,640,.4)): add(at(f),pop(q),g,.1)
add(at(243),rise(20/30,120,900),.4); add(at(263),boom(1.1),.55); add(at(263),whoosh(.5,300,5000),.7)
big=[max([r[6]*P["F"]/max(1,abs(np.dot(np.array(r[:3])-f["e"],[f["R"][2],f["R"][5],f["R"][8]]))) for r in f.get("G",[])]+[0]) for f in FR]; last=0; m=0
for i in range(264,436):   # a ring flies past when the biggest one suddenly is gone
    if big[i]>70 and big[i+1]<big[i]*.6 and i-last>3: last=i; add(i/30-.12,whoosh(.3,500,4500),.5,.3*(-1)**m); add(i/30,ping(hz((81,84,88,91,93)[m%5])),.10,-.3*(-1)**m); m+=1
add(at(410),rise(31/30,90,1300),.45); add(at(441),boom(1.7),.95); add(at(530),rise(22/30,70,600),.4); add(at(553),boom(1.6),.85)
t=t_(1.6); add(at(554),band(noise(t),40,260)*np.minimum(1,t*3)*np.exp(-t*1.2),.8)
for f,q in((597,300),(605,380),(616,470)): add(at(f),pop(q),.6,(q-380)/300)
add(at(626),whoosh(.7,150,1500),.6); add(at(713),whoosh(.35,300,4500),.9); t=t_(.5); add(at(723),np.sin(fall(t,120,48,20))*np.exp(-t*9),.6); add(at(765),whoosh(.3,600,5000),.5)
# fast hands and feet
hits=0
for who in "AB":
    v=np.zeros(n)
    for i in range(1,n):
        a=[b for b in FR[i-1]["B"] if b.get("r")==who]; c=[b for b in FR[i]["B"] if b.get("r")==who]
        if not a or not c or 263<=i+1<=440 or np.linalg.norm(np.array(FR[i]["e"])-FR[i-1]["e"])>4: continue
        e=[np.array(q[0]["C"])[2:]-np.array(q[0]["R"])[2:,[1,4,7]]-np.array(q[0]["C"])[:1] for q in(a,c)]; v[i]=min(110,np.linalg.norm(e[1]-e[0],axis=1).max()*30)
    v=np.convolve(v,[.25,.5,.25],"same"); last=-9
    for i in range(3,n-4):
        if v[i]>34 and v[i]==v[i-3:i+4].max() and i-last>7:
            last=i; hits+=1; p=min(1,v[i]/90); g=rng.uniform(-.3,.3); add(i/30-.1,whoosh(.26,400,3200),.35+.4*p,g)
            if p>.6: t=t_(.2); add(i/30+.04,np.tanh(2*np.sin(fall(t,170,60,30))*np.exp(-t*19))+.4*band(noise(t),250,2800)*np.exp(-t*40),.36*p,g)
f=int(.25*SR); L[-f:]*=np.linspace(1,0,f)[:,None]; L=np.tanh(L*.9); L*=.5/np.abs(L).max()
w=wave.open(out,"wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((L*32767).astype("<i2").tobytes()); w.close(); print("fast moves",hits,"rings passed",m,"seconds",round(T,2))
