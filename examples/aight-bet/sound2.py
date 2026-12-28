# Episode 2's sound: two babble voices, a lazy sitcom groove and cartoon noises, all from sine waves and noise.   python3 sound2.py out.wav
import sys,json,subprocess,os
here=os.path.dirname(os.path.abspath(__file__));src=open(here+"/sound.py").read()
exec(src[:src.index("# --- song")].replace("END=16.8","END=32.0"))
TK=json.loads(subprocess.run(["node","-e","const vm=require('vm'),c={};c.window=c;vm.createContext(c);vm.runInContext(require('fs').readFileSync(process.argv[1],'utf8'),c);console.log(JSON.stringify(c.Talk.lines))",here+"/talk.js"],capture_output=True,text=True,check=True).stdout)
# --- voices: a buzz pushed through three mouth shapes (formants), one little word-noise per syllable
FORM={"A":(760,1350,2600),"B":(430,1950,2700),"O":(440,860,2400)}
def voice(d,f0,f1,v,breath=.05,size=1.0):
    n=int(SR*d);t=np.arange(n)/SR;k=t/d;f=f0*(f1/f0)**k*(1+.018*np.sin(2*np.pi*6*t));p=fm(f);x=sum(np.sin(p*h)/h**1.05 for h in range(1,26))+breath*rng.standard_normal(n)*4
    X=np.fft.rfft(x);fr=np.fft.rfftfreq(n,1/SR);g=.05+sum(a/(1+((fr-c*size)/w)**2) for c,w,a in zip(FORM[v],(90,130,220),(1,.75,.35)));y=np.fft.irfft(X*g,n)
    return y/np.abs(y).max()*np.minimum(1,t/.014)*np.minimum(1,(d-t)/.035)
VOX=[]
for l in TK:
    hi=l["who"]=="R";n=len(l["syl"]);ask=l["words"][-1]["s"].endswith("?")
    for i,s in enumerate(l["syl"]):
        fall=1-.16*i/max(1,n-1);base=(228 if hi else 122)*fall*(1.34 if s["up"] else 1)*(1+(.10 if hi else .03)*rng.standard_normal())
        if hi and 20.5<s["t"]<23:base=190*fall           # the sad line
        up=1.45 if ask and i==n-1 else (.80 if i==n-1 else (1.10 if s["up"] else .96));d=max(.07,s["d"]*.86)
        x=voice(d,base,base*up,s["v"],.05,1.12 if hi else .92);g=(.40 if s["up"] else .29)*(.8 if not hi else 1)
        c=band(noise(.035),1800 if i%3 else 3500,7500)*ex(.035,70);put(c,max(0,s["t"]-.022),.10);put(x,s["t"],g,-.06 if hi else .08,.05);VOX.append((s["t"],d))
# --- song: walking bass, finger snaps, soft organ. 112 beats a minute; it stops when he realises
B=60/112;t0=.46;swing=lambda k:(int(k)+(.64 if k%1 else 0))*B
G=np.ones(N+SR*3);
for a,d in VOX:i=int((a-.05)*SR);j=int((a+d+.12)*SR);G[i:j]=np.minimum(G[i:j],.45)
w=int(.09*SR);G=np.convolve(G,np.ones(w)/w,"same")
def organ(f,d):t=t_(d);return (np.sin(2*np.pi*f*t)+.5*np.sin(4*np.pi*f*t)+.25*np.sin(6*np.pi*f*t))*np.minimum(1,t*60)*np.minimum(1,(d-t)*25)*np.exp(-t*3)*.5
def snap():return band(noise(.12),1500,5200)*ex(.12,45)
mL,mR,mS=L.copy(),R.copy(),SEND.copy();L[:]=0;R[:]=0;SEND[:]=0
CH=[(41,(60,63,68)),(46,(61,65,68)),(39,(58,61,67)),(44,(60,63,67))];WALK=(0,7,10,12)
def groove(a,b,full=1):
    k=0
    while a+swing(k)<b:
        at=a+swing(k);bar=int(k//4)%4;r,ch=CH[bar];q=k%4
        if k%1==0:put(bass(hz(r+WALK[int(q)]-12*(r>44)),B*.85,2.2,.1),at,.30);
        if k%1==0 and int(q)%2:put(snap(),at,.40,.2,.25)
        if q in(.5,2.5):
            for n in ch:put(organ(hz(n),.22),at,.085,-.25,.2)
        put(hat(.025),at,.07 if k%1 else .10,.3)
        if full and q==0:put(kick(.25,50),at,.35)
        k+=.5
groove(.46,14.6);groove(16.2,18.35,0)
# the worm's own tune, while the door is open: low, then sweet
for i,n in enumerate((29,30,29,30)):put(bass(hz(n+12),.22,5,.1),24.75+i*.22,.36,0,.2)
for i,n in enumerate((72,76,79,84)):put(bell(hz(n),.6),26.02+i*.09,.16,.2,.5)
for i,(n,d) in enumerate(((65,.22),(64,.22),(63,.22),(62,.9))):   # sad trombone when he remembers
    t=t_(d);x=band(saw(hz(n-12)*(1+.012*np.sin(2*np.pi*5.5*t)*(d>.5)),d),120,1500)*np.minimum(1,t*30)*np.minimum(1,(d-t)*12);put(x,22.02+i*.225-.0,.26,0,.3)
b0=30.86;[put(bell(hz(n),.8),b0,.17,p,.5) for n,p in((65,-.4),(68,0),(72,.4))];put(boom(1.1,43),b0,.6);put(kick(),b0,.7)
L[:]*=G;R[:]*=G;SEND[:]*=G;L+=mL;R+=mR;SEND+=mS
# --- noises
thud=lambda f=70,d=.22:sat(np.sin(fm(f+90*np.exp(-t_(d)*40)))*np.exp(-t_(d)*20)+.5*band(noise(d),120,900)*ex(d,40),2)
def boing(d=.5):t=t_(d);return np.sin(fm(190+120*np.sin(2*np.pi*11*t)*np.exp(-t*5)+80*t))*np.exp(-t*7)
def pop(f=420):t=t_(.09);return np.sin(fm(f*(1+1.6*t/.09)))*np.exp(-t*30)
def creak(d):t=t_(d);f=38+30*np.sin(np.pi*t/d);return band(np.maximum(0,np.sin(fm(f)))**14*(1+.4*rng.standard_normal(len(t))),500,3200)*np.sin(np.pi*t/d)
put(thud(85,.3),.06,.8,-.2,.3);put(glass(.3,8)*.3,.08,.2);put(whoosh(.35,500,2500),.02,.25)
for a in(.18,.30,.42):put(thud(110,.12),a,.35)
SW=[.96,1.24,1.58,1.88,4.84,5.42,5.72,6.02,6.2,7.56,9.68,10.24,11.14,14.24,14.62,17.10,17.72,19.45,20.05,24.86,26.5,29.7]
for a in SW:put(whoosh(.2,500+300*rng.random(),2200),a-.04,.17,.2*(-1)**int(a*7),.05)
put(pop(500),6.2,.4,0,.2);put(whoosh(.35,300,3000),7.88,.4);put(thud(55,.4),8.30,1.0,0,.2);put(boing(),8.34,.28,0,.1);put(glass(.4,10),8.33,.10)
for a in(10.73,11.57,11.93):put(clap(),a,.55);put(thud(140,.1),a,.4)
put(roar(.42,82),10.95,.18)
put(whoosh(.24,300,5000,.8),15.0,.6);put(punch(),15.16,.9,0,.35);put(boom(.7,48),15.16,.55);put(rev(whoosh(.5,300,2600)),15.6,.15)
for a in(12.55,13.95):put(pop(260),a,.12)                          # a very slow blink
t=t_(1.55);cr=band(noise(1.55),3000,6500)*np.maximum(0,np.sin(2*np.pi*19*t))**3*(np.sin(2*np.pi*1.6*t)>-.1);put(cr,12.45,.10,.4,.3);put(cr,18.75,.10,-.4,.3)
put(pop(700),19.45,.22);put(pop(560),20.05,.22);put(pop(900),20.62,.3)
for a in(23.30,23.52,23.72):put(thud(92,.16),a,1.0,-.35,.25)
for a in(23.95,24.1,24.25,24.4):put(thud(120,.1),a,.25,-.2)
put(creak(.42),24.6,.35,-.1,.3);put(roar(.85,60),25.05,.42,.1,.3);put(whoosh(.4,200,900),24.9,.4)
t=t_(.7);put(sat(np.sin(fm(150+60*np.sin(np.pi*t/.7)))+.5*np.sin(fm(75+30*np.sin(np.pi*t/.7))),3)*np.sin(np.pi*t/.7)*(.6+.4*np.sin(2*np.pi*24*t)),27.95-.2,.0)
put(pop(380),27.32,.4,.1,.1);put(roar(.4,120)*.6,27.55,.16,.2,.2)
t=t_(1.0);put(band(noise(1.0),200,900)*np.sin(np.pi*t)*.3,28.6,.05)
put(boom(.5,55),29.70,.35)
# --- room, limiter, file
n=len(SEND);ir=np.stack([noise(.5)*ex(.5,11),noise(.5)*ex(.5,11)]);X=np.fft.rfft(band(SEND,250,6500),n+SR)
wet=[np.fft.irfft(X*np.fft.rfft(i,n+SR),n+SR)[:n]*.045 for i in ir]
out=np.stack([L+wet[0],R+wet[1]])[:,:N];e=np.abs(out).max(0);h=int(.004*SR);pk=np.lib.stride_tricks.sliding_window_view(np.pad(e,(h,h),"edge"),2*h+1).max(1) if len(e)<2e6 else e
g=np.minimum(1,.80/np.maximum(pk*1.25,1e-6));g=np.convolve(np.pad(g,(h,h),"edge"),np.hanning(2*h+1)/np.hanning(2*h+1).sum(),"valid");out=np.clip(out*1.25*g,-.88,.88);out[:,-int(.3*SR):]*=np.linspace(1,0,int(.3*SR))
with wave.open(sys.argv[1],"wb") as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((out.T*32767).astype("<i2").tobytes())
