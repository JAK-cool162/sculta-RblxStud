# The whole soundtrack, made from sine waves and noise. 150 beats a minute, so one beat = 0.4 s = the film's cuts.   python3 sound.py out.wav
import numpy as np,wave,sys
SR=44100;END=16.8;N=int(SR*END);B=.4;rng=np.random.default_rng(7)
L=np.zeros(N+SR*3);R=np.zeros(N+SR*3);SEND=np.zeros(N+SR*3);DUCK=np.ones(N+SR*3)
t_=lambda d:np.arange(int(SR*d))/SR
def put(x,at,g=1,pan=0,send=0):
    i=int(at*SR);n=min(len(x),len(L)-i)
    if n<=0:return
    L[i:i+n]+=x[:n]*g*np.sqrt((1-pan)/2)*1.414;R[i:i+n]+=x[:n]*g*np.sqrt((1+pan)/2)*1.414;SEND[i:i+n]+=x[:n]*g*send
def band(x,lo,hi,s=.12):   # filter by shaping the spectrum
    X=np.fft.rfft(x);f=np.fft.rfftfreq(len(x),1/SR)+1e-6;g=1/(1+np.exp(-(np.log2(f/lo))/s))/(1+np.exp((np.log2(f/hi))/s));return np.fft.irfft(X*g,len(x))
def sweepf(x,f0,f1,q=1.2):  # a filter that travels: short windows, each with its own centre
    n=2048;h=512;w=np.hanning(n);y=np.zeros(len(x)+n);z=np.concatenate([x,np.zeros(n)]);f=np.fft.rfftfreq(n,1/SR)+1
    for i in range(0,len(x),h):
        k=i/len(x);c=f0*(f1/f0)**k;y[i:i+n]+=np.fft.irfft(np.fft.rfft(z[i:i+n]*w)*np.exp(-(np.log2(f/c)*q)**2),n)*w/1.5
    return y[:len(x)]
noise=lambda d:rng.standard_normal(int(SR*d));ex=lambda d,k:np.exp(-t_(d)*k);sat=lambda x,g:np.tanh(x*g)/np.tanh(g)
fm=lambda f:np.cumsum(f)*2*np.pi/SR
def kick(d=.34,f=47):t=t_(d);return sat(np.sin(fm(f+230*np.exp(-t*42)+40*np.exp(-t*9)))*np.exp(-t*8.5)+.25*band(noise(d),1500,8000)*np.exp(-t*190),2.6)
def snare(d=.26):t=t_(d);n=band(noise(d),1100,9500);return sat(n*np.exp(-t*17)*.55+np.sin(fm(190+90*np.exp(-t*50)))*np.exp(-t*24)*.75,2)
def clap():
    x=np.zeros(int(SR*.3))
    for o in(0,.011,.023):i=int(o*SR);x[i:]+=(band(noise(.3),900,6000)*ex(.3,28))[:len(x)-i]
    return x*.6
def hat(d=.05):return band(noise(d+.02),7000,16000)*ex(d+.02,4/d)
def bass(f,d,g=5,slide=0):t=t_(d);fr=f*(1+slide*np.exp(-t*30));p=fm(fr);e=np.minimum(1,t*300)*np.minimum(1,(d-t)*60);return sat(np.sin(p)+.35*np.sin(2*p+.4)+.12*np.sin(3*p),g)*e*np.exp(-t*1.2)
def saw(f,d,det=(.994,1,1.007)):t=t_(d);return sum(2*((f*k*t+j*.31)%1)-1 for j,k in enumerate(det))/len(det)
def bell(f,d=.30):t=t_(d);a=np.sign(np.sin(2*np.pi*f*t))+np.sign(np.sin(2*np.pi*f*1.482*t));return band(a,500,5200)*(np.exp(-t*16)*.75+np.exp(-t*60)*.5)
def pluck(f,d=.35):t=t_(d);return band(saw(f,d)+.5*saw(f*2,d),180,4200)*np.exp(-t*11)
hz=lambda m:440*2**((m-69)/12)
def whoosh(d,f0,f1,pk=.55):t=t_(d)/d;return sweepf(noise(d),f0,f1)*np.where(t<pk,(t/pk)**2.2,((1-t)/(1-pk))**1.6)
def boom(d=1.6,f=38):t=t_(d);return sat(np.sin(fm(f+95*np.exp(-t*13)))*np.exp(-t*2.9)+.55*band(noise(d),45,700)*np.exp(-t*5.5),2.4)
def glass(d=1.3,n=90):
    x=band(noise(d),3500,15000)*ex(d,11)*.8;t=t_(.16)
    for i in range(n):
        a=rng.random()**2*(d-.17);j=int(a*SR);f=2400+7500*rng.random();x[j:j+len(t)]+=np.sin(2*np.pi*f*t)*np.exp(-t*(30+50*rng.random()))*.30*rng.random()
    return x
def roar(d,f=68,a=1.0):
    t=t_(d);j=np.interp(t,np.linspace(0,d,int(d*34)+2),rng.random(int(d*34)+2));p=fm(f*(1+.55*np.sin(np.pi*np.minimum(1,t/d*1.15))+.35*j));g=sat(np.sin(p)+.7*np.sin(1.51*p)+.8*np.sin(.5*p),5)*(.55+.45*np.sin(fm(27+16*j)))
    return (sat(band(g,90,2400)*1.4+band(noise(d),250,2600)*.45*(.5+.5*j),2)*np.minimum(1,t*14)*np.minimum(1,(d-t)*4))*a
def screech(d):t=t_(d);f=900+1500*np.sin(np.pi*t/d)**.6+120*np.sin(t*95);return band(sat(np.sin(fm(f))+.6*np.sin(fm(f*1.505))+.35*band(noise(d),900,6000),4),500,7000)*np.minimum(1,t*25)*np.minimum(1,(d-t)*6)
def punch():t=t_(.3);return sat(np.sin(fm(75+260*np.exp(-t*45)))*np.exp(-t*14)+band(noise(.3),300,5000)*np.exp(-t*38)*1.3,3)
def riser(d):t=t_(d);return (band(saw(1,d)*0+np.sin(fm(110*2**(3.2*(t/d)**1.4)))+.6*np.sign(np.sin(fm(55*2**(3.2*(t/d)**1.4)))),120,6000)*.35+sweepf(noise(d),400,9000)*.8)*(t/d)**2
def rev(x):return x[::-1]
def duck(at,a=.75,d=.20):
    i=int(at*SR);t=t_(d);DUCK[i:i+len(t)]=np.minimum(DUCK[i:i+len(t)],1-a*np.exp(-t*3.2/d*1.2))
mus=lambda x,at,g,pan=0,send=0:MUS.append((x,at,g,pan,send));MUS=[]
b=lambda n:n*B
# --- song. key: F minor. bars of 4 beats
RT=[29,29,32,27];HOOK=[65,None,68,65,72,None,70,68, 65,63,None,65,68,None,63,60]
for bar in range(3):                                         # beats 0-12: tight, dark
    r=RT[bar]
    for k in(0,1.5,2.5) if bar else(0,1.5,3):put(kick(),b(bar*4+k),.80);duck(b(bar*4+k))
    for k in(1,3):put(snare(),b(bar*4+k),.50,.05,.15)
    for k in np.arange(0,4,.5):put(hat(.03 if k%1 else .07),b(bar*4+k),.16,.3*(-1)**int(k*2))
    for k,l in((0,1.3),(1.5,.9),(2.5,1.4)):mus(bass(hz(r+12),b(l),4,.4),b(bar*4+k),.33)
    for i in range(16):
        n=HOOK[i]
        if n:mus(bell(hz(n)),b(bar*4+i*.25),.15,.25*(-1)**i,.25)
# beats 12-16: the split. Everything drops out, one chord grows
t=t_(1.6);pad=sum(saw(hz(m),1.6) for m in(53,56,60,65))/4;put(sweepf(pad,300,5000,.7)*np.minimum(1,t*6),4.8,.42,0,.5)
put(riser(1.5),4.86,.42,0,.2);[put(snare(.1),4.8+.8+i*.1*(1 if i<4 else 1),.10+.035*i,0,.1) for i in range(8)]
hb=lambda:np.sin(fm(52+60*ex(.3,30)))*ex(.3,12);[put(hb(),x,.8) for x in(4.85,5.05,5.65,5.85)]
# beats 16-38: the drop
for bar in range(6):
    s=16+bar*4;last=bar==5;r=RT[bar%4]
    ks=(0,.75,1.5,2.5,3.25) if bar%2 else(0,.75,1.75,2.5)
    for k in ks:
        if s+k<38:put(kick(.36,44),b(s+k),.95);duck(b(s+k),.85)
    for k in(1,3):
        if s+k<38:put(snare(),b(s+k),.62,0,.2);put(clap(),b(s+k),.36,0,.2)
    for k in np.arange(0,4,.25):
        if s+k<38:put(hat(.09 if k%1==.5 else .025),b(s+k),.20 if k%.5==0 else .11,.35*np.sin(k*4))
    if bar%2:[put(hat(.02),b(s+3.5+i/12),.13) for i in range(6)]
    for k,l,o in((0,.7,0),(.75,.7,0),(1.5,.95,12),(2.5,.7,0),(3.25,.72,3)):
        if s+k<38:mus(bass(hz(r+12+o),b(l),7,.6),b(s+k),.44)
    for i in range(16):
        n=HOOK[i]
        if n and s+i*.25<38:mus(bell(hz(n)),b(s+i*.25),.20,.3*(-1)**i,.22);mus(pluck(hz(n+(12 if bar%2 else 0))),b(s+i*.25),.13,-.3*(-1)**i,.3)
    for m in(41,48,53,56):
        if s<38:mus(band(saw(hz(m+(r-29)),b(min(4,38-s))),200,2600),b(s),.05,.4 if m%2 else -.4,.2)
# --- things you hear happen
W=lambda at,d,f0,f1,g=.5,p=0,pk=.55:put(whoosh(d,f0,f1,pk),at,g,p,.15)
W(.55,.4,500,3500,.8);W(1.0,.28,700,5000,.7,-.4,.8)
put(punch(),1.26,1.0,0,.25);put(boom(.7,48),1.26,.5);W(1.42,.28,900,6000,.8,.4,.85);put(punch(),1.66,1.1,.1,.3);put(boom(.7,44),1.66,.55)
W(1.85,.9,300,5200,.9,0,.75);W(2.7,1.0,2500,500,.6,0,.25);W(3.55,.4,600,4500,.7,-.2,.85)
put(boom(1.1,42),3.9,.75,0,.3);put(band(noise(.5),1800,9000)*ex(.5,9),3.9,.35,0,.3);t=t_(1.1);put(sum(np.sin(2*np.pi*f*t)*np.exp(-t*k) for f,k in((812,5),(1290,7),(2130,9),(3170,12)))*.25,3.9,.45,0,.4)   # metal
W(4.4,.45,500,6000,.9,.1,.85);put(band(noise(1.0),60,900)*ex(1.0,4)*np.sin(t_(1.0)*40)**2,4.82,1.0,0,.4);put(rev(boom(.5)),4.35,.4)
for i in range(9):f=300+900*rng.random();t=t_(.12);put(np.sin(fm(f*(1+1.2*t/.12)))*np.sin(np.pi*t/.12),4.9+.07*i+.03*rng.random(),.13,rng.random()-.5,.3)  # ink drops
t=t_(1.4);put(np.sin(2*np.pi*1760*t)*np.sin(2*np.pi*7*t)**2*.2*(t/1.4),4.95,.35,0,.4)
put(boom(2.0,36),6.4,1.0,0,.3);put(band(noise(1.6),2500,14000)*ex(1.6,3.2),6.4,.32,0,.3);W(6.95,.65,300,4200,.7,.3,.9);W(7.55,.8,4500,400,.8,0,.12)
put(boom(1.8,34),8.62,1.1,0,.35);put(glass(1.5,140),8.62,.75,.1,.3);put(roar(1.15,62),8.70,.62,-.1,.35)
W(9.55,.6,2500,600,.5);t=t_(.9);put((np.sin(2*np.pi*3136*t)+.6*np.sin(2*np.pi*4699*t)+.4*np.sin(2*np.pi*6272*t))*np.exp(-t*6)*np.minimum(1,t*200),10.22,.22,.15,.6)   # the glint
put(screech(.55),10.82,.34,0,.4);put(roar(.55,120),10.80,.5,0,.3);W(10.9,.42,400,6000,.9,0,.9);put(glass(.7,40),11.26,.35,.2,.3)
t=t_(.42);put(band(noise(.42),200,7000)*(t/.42)**1.5*np.sin(t*230)**2,11.58,.75,0,.2);put(np.sin(fm(120*2**(3*t/.42)))*(t/.42)**2,11.58,.25)
put(boom(2.6,30),12.30,1.25,0,.5);put(boom(1.4,60),12.37,.6,0,.4);put(glass(2.0,160),12.36,.55,.25,.5);put(roar(.9,80),12.55,.30,.5,.5)
put(roar(1.2,58),13.3,.42,-.3,.3)
for i in range(6):put(band(noise(.08),250,3000)*ex(.08,55),13.2+i*np.pi/17,.4,.2*(-1)**i)
W(14.1,.35,600,5000,.8,0,.8);put(screech(.5),14.2,.22,.5,.35);t=t_(.75);put(band(saw(196,.75)+saw(294,.75),300,9000)*np.exp(-t*3.5)*np.sin(t*190)**2,14.46,.55,-.2,.35);put(boom(.8,55),14.46,.6)
W(14.75,.45,900,3000,.5);t=t_(.42);put(band(noise(.42),200,7000)*(t/.42)**1.5*np.sin(t*210)**2,15.22,.75,0,.2);W(15.35,.36,400,8000,1.0,0,.92)
# music ducks under each kick, then stops dead on the last punch
for x,at,g,pan,send in MUS:
    i=int(at*SR);x=x*DUCK[i:i+len(x)];put(x,at,g,pan,send)
cut=int(15.67*SR);k=np.ones(len(L));k[cut:]=0;k[cut-60:cut]=np.linspace(1,0,60);L*=k;R*=k;SEND*=k
put(punch(),15.67,1.3,0,.5);put(boom(1.1,34),15.67,1.2,0,.6);put(glass(.9,60),15.67,.4,0,.5)
for i,m in enumerate((77,84)):put(bell(hz(m),.5),15.93+i*.1,.30,0,.5)
# a room: noise that dies away, one for each ear
n=int(SR*1.3);e=np.exp(-np.arange(n)/SR*4.2);F=1<<int(np.ceil(np.log2(len(L)+n)))
for o,s in((L,1),(R,2)):
    ir=band(np.random.default_rng(s).standard_normal(n),250,6500)*e*.055;o+=np.fft.irfft(np.fft.rfft(SEND,F)*np.fft.rfft(ir,F),F)[:len(L)]
X=np.stack([L,R])[:,:N];X=np.stack([band(x,28,17000) for x in X]);X/=np.sqrt((X[:,int(6.4*SR):int(15*SR)]**2).mean());X=np.tanh(X*.26*1.15)*.94;X[:,-int(.35*SR):]*=np.linspace(1,0,int(.35*SR))
w=wave.open(sys.argv[1],'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.clip(X.T,-1,1)*32767).astype('<i2').tobytes())
