// Episode 2: he tells his flatmate about episode 1. No fights, only torso, arms and faces.
(function(root){
const{T,S,RX,RY,RZ,M,pt,clamp,lerp,mix3,ramp,E,rnd,rs,wave,key,pose,Scene,snake}=root.Rig,V=root.V3,FX=root.FX,Lot=root.Sets.Lot,D=Math.PI/180,TK=root.Talk;
const add=(a,b,k=1)=>a.map((x,i)=>x+b[i]*k),cam=(eye,at,fov,roll=0)=>({eye,at,fov:fov*D,roll:roll*D,near:.2,far:900});
/* ---- the flat */
const cache={},once=(k,f)=>cache[k]||(cache[k]=f());
const flat=o=>once("flat"+(o||""),()=>{const L=new Lot(),A=(n,m,t,c=[1,1,1],k=11)=>L.add(n,k,m,c,t||0,{shadow:1}),w=[.96,.86,.68],lo=[.80,.62,.48],B=(x,y,z,sx,sy,sz,c,a=0,k=11,sh=1)=>L.add("unit",k,M(T(x,y,z),S(sx,sy,sz)),c,a,{shadow:sh,line:0});
 B(0,-.25,0,33,.5,25,[.74,.50,.30],1);
 const wall=(x,z,sx,sz)=>{B(x,8.6,z,sx,11.2,sz,w,2,11,0);B(x,1.5,z,sx+.12,3.0,sz+.12,lo,0,11,0);B(x,3.05,z,sx+.3,.22,sz+.3,[.95,.92,.85],0,11,0);B(x,.25,z,sx+.24,.5,sz+.24,[.95,.92,.85],0,11,0)};
 wall(-16.5,4.8,1,16);wall(-16.5,-10.1,1,6);B(-16.5,11.6,-5.1,1,5.6,4.6,w,2,11,0);wall(0,-12.5,34,1);wall(0,12.5,34,1);wall(16.5,0,1,25);
 const at=(x,z,r,y=0,s=1)=>M(T(x,y,z),RY(r),S(s));
 A("sofa",at(11,0,180));A("cushA",at(11,0,180));A("cushB",at(11,0,180));A("pillow",at(11,0,180));for(const n of["rug","rug2","rug3"])A(n,at(2.5,0,0,.02));
 A("lamp",at(13.6,8.2,0));L.add("shade",2,at(13.6,8.2,0),[1,.80,.48],1.25,{shadow:0});A("plantpot",at(13.4,-8.6,0,0,1.25));A("plant",at(13.4,-8.6,0,0,1.25));
 L.box(2,15.95,8.3,0,.1,5.6,9,[.45,.74,1],1.15);for(let i=0;i<6;i++)L.add("puff",2,M(T(15.95,7.6+1.6*rnd(i,1),-3.4+7*rnd(i,2)),S(.04,.55+.3*rnd(i,3),.9+.5*rnd(i,4))),[1,1,1],1.05,{shadow:0});A("winframe",at(15.8,0,0,8.3));A("curtain",at(15.6,0,180,8.0));
 A("tv",at(0,-11.4,-90));L.add("tvscreen",2,at(0,-11.4,-90),[.8,.9,1],1.0,{shadow:0});
 A("fridge",at(-14.3,9.9,0));A("fridgeh",at(-14.3,9.9,0));A("counter",at(-14.5,4.3,0));A("countertop",at(-14.5,4.3,0));A("mug",at(-13.6,3.0,40,3.92));A("mug",at(-14.2,5.6,-60,3.92),0,[.4,.9,1]);A("shelf",at(-15.5,4.3,0,8.2));for(let i=0;i<9;i++)B(-15.5,9.0-.1*rnd(i,3),1.9+i*.42+.05*rnd(i,4),.75,1.1+.45*rnd(i,1),.28+.1*rnd(i,2),[[.86,.34,.30],[.28,.50,.62],[.95,.74,.35],[.40,.58,.38],[.92,.88,.80]][i%5]);A("mug",at(-15.4,6.4,20,8.3),0,[.9,.9,.6]);
 A("frameA",at(-15.9,-9.7,0,7.4));A("picA",at(-15.95,-9.7,0,7.4));A("heartA",at(-15.95,-9.7,0,7.4));A("frameA",at(8,-11.9,-90,8,1.1));A("picA",at(8,-11.95,-90,8,1.1),0,[.75,.9,1]);A("frameA",at(-8,-11.9,-90,7.6));A("picA",at(-8,-11.95,-90,7.6),0,[1,.8,.7]);
 A("doorframe",at(-16.3,-2.9,0));A("plantpot",at(-14.6,-10.6,0,0,.8));A("plant",at(-14.6,-10.6,0,0,.8));A("table",at(5.2,.4,0));A("mug",at(5.0,2.4,70,2.05),0,[.55,.85,.65]);
 L.box(2,0,14.9,0,3,.3,3,[1,.93,.8],1.6);return L.done()});
const door=(s,a)=>{const m=M(T(-16.1,0,-2.95),RY(a));for(const n of["doorleaf","doorpan","doorknob"])s.add(n,11,m,[1,1,1],0)};
const env=(o={})=>({sky:2,sun:[.45,.85,.42],sunC:[.72,.62,.48],ambA:[.50,.47,.45],ambB:[.36,.29,.26],skyA:[.93,.90,.84],skyB:[.9,.86,.8],skyC:[.8,.75,.7],rimC:[.55,.42,.28],rimD:[-.5,.6,-.4],fog:0,shR:15,bias:.05,lights:[[13.6,7.4,8.2,6,.9,.6,.3]],...o});
/* ---- talking: which mouth, and how hard the word hits */
const syls=w=>once("syl"+w,()=>TK.lines.filter(l=>l.who==w).flatMap(l=>l.syl));
const mouth=(w,t,rest)=>{for(const s of syls(w))if(t>=s.t-.02&&t<s.t+s.d*.74)return w=="B"?"O":s.up&&s.v!="O"?"A":s.v;return rest};
const hit=(w,t)=>{let v=0;for(const s of syls(w)){const a=t-s.t+.03;if(a>0&&a<.7)v+=(s.up?1:.30)*Math.min(1,a/.05)*Math.exp(-a*9)}return Math.min(v,1.3)};
const blink=(t,s)=>{const q=(t+s*1.7)%2.9;return q<.10};
// a pose is reached fast with a little overshoot, then nearly stands still
const snap=(P0,L)=>{const k=[[0,P0]];for(const[t,p,d=.13,e="back"]of L)k.push([t,{},"lin"],[t+d,p,e]);return k};
const alive=(P,t,w,a=1)=>{const h=hit(w,t),o={...P},b=P.b||[0,0,0];o.b=[b[0]-h*9*a+wave(t*.8,3)*1.2,b[1]+wave(t*.7,5)*1.6,b[2]+wave(t*.6,9)*2];o.h=[P.h[0]+wave(t*.9,1)*3,P.h[1]+h*9*a+wave(t*.8,2)*2,P.h[2]+wave(t*.7,4)*2.5];o.p=[P.p[0],P.p[1]-h*.10*a,P.p[2]];for(const[n,i]of[["al",1],["ar",2]]){const q=P[n];o[n]=[q[0]+h*8*a+wave(t*.9,i*7)*2,q[1]+h*4*a+wave(t*.8,i*5)*2,q[2]||0,q[3]??1,q[4]||0,(q[5]||0)+h*.20*a]}o.hat=[0,-h*7*a,0];o.hy=.10*h*a;return o};
const J0=[0,0,0];
/* ---- the performance. arms: [forward, outward, twist, length, reach, shrug] */
const RED0={p:[-14,3,-5],r:[-30,-14,0],b:[-18,0,0],h:[0,12,0],al:[60,10],ar:[-50,10],ll:[-40,2],lr:[40,2],face:"x",hat:J0,nk:0};
const SHRUG={al:[52,38,20,1,0,.38],ar:[52,38,20,1,0,.38]},LOW={al:[6,7],ar:[6,7]};
const red=snap(RED0,[
 [.10,{p:[-9.4,3.1,-2],r:[-20,-14,0],al:[-55,10],ar:[62,10],ll:[42,2],lr:[-42,2]},.30,"lin"],[.41,{p:[-5,2.92,0],r:[0,0,0],b:[-14,0,0],al:[40,30],ar:[30,34],ll:[6,4],lr:[-6,5]},.30,"out"],
 [.96,{p:[-5,3.06,0],b:[10,0,0],h:[0,8,0],al:[164,34,0,1.06],ar:[166,30,0,1.06],ll:[3,5],lr:[-3,6]},.12],[1.24,{p:[-4.4,2.98,0],b:[-10,0,0],h:[0,6,0],...SHRUG},.12],[1.58,{al:[78,50,0,1,0,.15],ar:[78,50,0,1,0,.15],b:[-16,0,0],p:[-4.0,2.94,0],h:[0,10,0]},.11],[1.88,{al:[36,30,0,1,0,.1],ar:[36,30,0,1,0,.1],b:[-5,0,6],h:[0,2,-6]},.13],
 // jumped by ten
 [4.84,{p:[-5,3,0],r:[0,0,0],b:[-5,0,-14],h:[10,2,4],al:[14,10],ar:[84,2,0,1,.1]},.12],[5.42,{b:[-8,0,16],h:[-10,3,-4],al:[88,2,0,1,.15],ar:[20,14]},.11],[5.72,{b:[-4,0,-10],h:[6,0,3],al:[30,20],ar:[96,-6,0,1,.1]},.11],[6.02,{b:[4,0,0],h:[0,4,0],al:[70,14,0,1,0,.1],ar:[70,14,0,1,0,.1]},.11],[6.20,{p:[-3.9,2.9,0],b:[-17,0,0],h:[0,14,0],al:[92,64,0,1.12,0,.28],ar:[92,64,0,1.12,0,.28],ll:[5,8],lr:[-5,8]},.12],
 // the taxi
 [7.56,{p:[-5,3.0,0],b:[8,0,0],h:[0,-4,0],al:[150,12],ar:[150,12],ll:[3,4],lr:[-3,5]},.13],[7.95,{p:[-5,4.5,0],b:[6,0,0],al:[172,20],ar:[172,20],ll:[-24,8],lr:[30,8]},.22,"out"],[8.18,{p:[-5,2.45,0],r:[-32,0,0],b:[-20,-4,0],h:[26,12,0],al:[10,88],ar:[30,74],ll:[38,26],lr:[-24,26]},.13,"in"],[8.58,{p:[-5,2.7,0],r:[-32,0,-5],b:[-12,8,0],h:[30,8,-6],al:[4,100],ar:[34,66]},.14],
 // the worm: two arms are the jaws
 [9.68,{p:[-5,3,0],r:[0,0,0],b:[4,0,8],h:[-6,2,0],ar:[40,26],al:[60,30],ll:[3,4],lr:[-3,5]},.13],[10.24,{p:[-4.8,2.9,0],r:[52,0,0],b:[-10,0,10],h:[-48,4,0],ar:[58,-6,0,1.1,.4],al:[142,-6,0,1.1,.4,.2]},.14],[10.66,{ar:[84,-9,0,1.1,.5],al:[106,-9,0,1.1,.5]},.09,"in"],[10.80,{ar:[52,-6,0,1.1,.5],al:[146,-6,0,1.1,.5,.25],b:[-14,0,12]},.12],[11.14,{p:[-4.3,2.9,-.5],b:[-22,0,12],h:[-50,12,0],ar:[46,-6,0,1.18,.6],al:[150,-6,0,1.18,.6,.3]},.15],[11.52,{ar:[88,-9,0,1.2,.8],al:[104,-9,0,1.2,.8]},.07,"in"],[11.66,{ar:[48,-6,0,1.18,.6],al:[148,-6,0,1.18,.6,.3]},.10],[11.88,{ar:[88,-9,0,1.2,.8],al:[104,-9,0,1.2,.8]},.07,"in"],[12.02,{ar:[56,-6,0,1.15,.6],al:[140,-6,0,1.15,.6,.2]},.12],
 // the punch
 [14.24,{p:[-5,3,0],r:[-14,0,0],b:[-4,0,-10],h:[18,2,0],al:[72,16],ar:[30,20],ll:[12,6],lr:[-16,8]},.13],[14.62,{p:[-5.3,2.8,0],r:[-30,0,0],b:[4,0,-44],h:[52,4,0],al:[84,6,0,1,.1],ar:[-52,46],ll:[24,8],lr:[-26,10]},.18],[15.12,{p:[-4.3,2.8,.2],r:[14,0,0],b:[-16,0,36],h:[-40,8,0],al:[-46,44],ar:[97,-10,0,1.5,.5],ll:[30,6],lr:[-34,8]},.07,"exp"],[15.62,{p:[-5,3.02,0],r:[0,0,0],b:[8,0,0],h:[0,-6,8],al:[-24,30],ar:[172,10,0,1.05,0,.2],ll:[3,8],lr:[-3,8]},.15],
 // wait
 [18.95,{b:[2,0,0],h:[0,0,0],ar:[150,20]},.6,"sm"],[19.45,{b:[-6,0,18],h:[34,22,0],al:[64,10],ar:[40,14]},.16],[20.05,{b:[-6,0,-18],h:[-34,22,0],al:[44,14],ar:[66,10]},.16],[20.60,{b:[0,0,0],h:[0,-2,0],al:[14,8],ar:[14,8]},.14],[21.00,{p:[-5,2.86,0],b:[-30,0,0],h:[0,20,0],al:[30,0],ar:[30,0],ll:[4,3],lr:[-4,4],nk:-.1},1.1,"io"],
 // knock knock
 [23.36,{p:[-5,3,0],b:[-10,0,-30],h:[-62,6,0],al:[8,10],ar:[8,10],nk:0},.14],[23.78,{r:[-150,0,0],b:[0,0,-10],h:[-14,4,0],p:[-5,3,-.4]},.28,"io"],
 // the door
 [24.44,{p:[-10.5,3,-4.2],r:[180,0,0],b:[0,0,0],h:[0,0,0],al:[10,8],ar:[70,10]},.02,"lin"],[24.86,{b:[8,0,0],h:[0,2,0],al:[24,34,0,1,0,.2],ar:[24,34,0,1,0,.2],p:[-10.2,3,-4.2]},.14],[26.10,{b:[0,0,0],h:[0,0,8],al:[6,8],ar:[6,8]},.4,"sm"],[26.50,{b:[-6,0,14],h:[0,2,-6],ar:[86,2,0,1.1,.5],al:[8,8],p:[-12.2,3,-4.2]},.2],[26.95,{ar:[104,2,0,1.1,.5]},.12],[27.12,{ar:[84,2,0,1.1,.5]},.12],[27.30,{ar:[104,2,0,1.1,.5]},.12],[27.47,{ar:[86,2,0,1.1,.5]},.12]]);
const RF=[[0,"open","A","up"],[2.35,"open","smile","up"],[4.7,"open","smile"],[6.15,"wide","A","up"],[7.4,"happy","smile","up"],[8.1,"wide","O","up"],[9.5,"open","B"],[10.2,"wide","A","up"],[14,"mad","smirk","mad"],[15.60,"happy","A","up"],[18.62,"happy","A","up"],[18.95,"open","smile"],[19.4,"open","flat"],[20.05,"wide","flat"],[20.6,"wide","wob","down","sweat"],[21.6,"open","sad","down","sweat"],[23.3,"wide","flat","up"],[24.8,"wide","O","up"],[26.1,"open","smile","up"],[27.4,"happy","smile","up"]];
const BLU0={p:[9.7,3.42,0],r:[180,6,0],b:[-14,0,0],h:[0,-24,0],al:[52,-6],ar:[58,-10],ll:[88,3],lr:[84,5],face:"x",hat:J0,nk:0};
const blu=snap(BLU0,[[3.30,{b:[-8,0,0],h:[4,-2,0]},.42,"io"],[3.70,{h:[4,2,12],b:[-6,3,0]},.16],[12.4,{b:[0,0,0],h:[0,0,0],al:[24,2],ar:[24,2]},.02,"lin"],[13.45,{h:[0,-3,9],b:[-2,2,0]},.35,"io"],
 [16.2,{p:[2.2,3,0],r:[180,0,0],ll:[2,4],lr:[-2,5],b:[0,0,0],h:[0,-4,0],al:[-24,24,24,1,-.1],ar:[-24,24,24,1,-.1]},.02,"lin"],[16.62,{b:[-6,4,0],h:[0,0,12]},.16],[17.10,{b:[-8,-3,-10],h:[8,2,-8],ar:[78,4,0,1,.1]},.13],[17.72,{b:[-14,0,0],h:[0,6,0],al:[54,30,0,1,0,.34],ar:[54,30,0,1,0,.34],p:[1.8,2.95,0]},.12],
 [22.9,{p:[3.2,3,5.3],r:[180,0,0],b:[0,0,0],h:[0,0,0],al:[-24,24,24,1,-.1],ar:[-24,24,24,1,-.1]},.02,"lin"],[23.42,{h:[-26,4,0],b:[0,0,-8]},.16],
 [28.2,{p:[2.0,3,0],r:[180,0,0],b:[0,0,0],h:[0,0,0],al:[4,8],ar:[4,8]},.02,"lin"],[29.70,{b:[-7,0,0],h:[0,4,10]},.18]]);
const BF=[[0,"half","flat"],[3.45,"half","flat","up"],[12.4,"half","flat"],[16.2,"half","flat","mad"],[17.7,"half","flat","up"],[22.9,"half","flat"],[23.42,"open","flat","up"],[28.2,"wide","flat"],[28.9,"wide","wob","up"],[29.70,"wide","wob","up","sweat"]];
const faceAt=(L,t,w,s)=>{let f=L[0];for(const x of L)if(t>=x[0])f=x;const e=blink(t,s)&&f[1]!="wide"&&f[1]!="happy"?"line":f[1]=="mad"?"open":f[1];return{e,m:mouth(w,t,f[2]=="A"&&w=="R"&&!(t<.9||t>15.5&&t<18.9)?"smile":f[2]),b:f[3],x:f[4]}};
const RED=(s,t,o)=>{const P=alive(pose(t,red),t,"R");P.face=faceAt(RF,t,"R",0);return s.hero(P,"A",o)};
const BLU=(s,t,o)=>{const P=alive(pose(t,blu),t,"B",.7);P.face=faceAt(BF,t,"B",1);const J=s.hero(P,"E",o);if(t<4.7){const h=M(J.ar,T(-.05,-1.75,-.8),RZ(-70),S(1.15));s.add("phone",0,h);s.add("phonescr",2,h,[1,1,1],1.3)}return J};
const slow=(t,a)=>[wave(t*.9,1)*a,wave(t*.8,2)*a,wave(t*.7,3)*a];
const subs=(x,W,H,t)=>{for(const l of TK.lines)if(t>=l.t0-.02&&t<l.t1+(l.who=="B"?.34:.55)){const B=l.who=="B";FX.words(x,l.words,W/2,H*.91,H*.043,t,B?{col:[.80,.90,1],hot:[.45,.80,1]}:{col:[1,1,.97],hot:[1,.80,.22]})}};
const P0={brush:0,thr:1.25,glow:.18,sat:1.12,con:.16,vig:.30,ab:.0006,grain:.014,expo:.92,shutter:.8};
const shot=(s,c,e,post={},o={})=>({list:s.list,cam:c,env:env(e),post:{...P0,...post},over:(x,p,W,H)=>subs(x,W,H,o.t),draw:o.draw});
const redShot=(t,c,o={})=>{const s=new Scene();s.fixed=flat();door(s,o.door??(t<.9?-78+70*E.out(ramp(t,.25,.6)):0));RED(s,t);return shot(s,c,{shAt:[-6,3,0],lights:[[13.6,7.4,8.2,6,.9,.6,.3],[1,7,3,7,.35,.30,.24]],...o.env},o.post,{t,draw:o.draw})};
const bluShot=(t,c,o={})=>{const s=new Scene();s.fixed=flat();BLU(s,t);return shot(s,c,{shAt:[7,3,0],sun:[-.35,.85,.45],rimD:[.7,.5,.3],rimC:[.75,.80,.90],lights:[[13.6,7.4,8.2,7,1.1,.75,.4],[2,7,-3,7,.30,.28,.26]],...o.env},o.post,{t})};
const mid=(t,z=0,k=0)=>cam(add([1.9-k,4.35,.7+z],slow(t,.03)),[-5,3.95,-.15+z*.5],50,.5*wave(t*.5,8));
const F=[
 [0,t=>redShot(t,mid(t))],
 [2.9,t=>bluShot(t,cam(add([2.7-.25*(2.9-t)*-1,4.9,-1.0],slow(t,.02)),[10,4.1,.1],44))],
 [4.7,t=>redShot(t,mid(t,.15,.5*E.out(ramp(t,6.2,6.4))))],
 [7.4,t=>redShot(t,cam(add([3.4,3.5+.5*Math.sin(t*28)*Math.exp(-Math.max(0,t-8.3)*9)*(t>8.3?1:0),1.6],slow(t,.03)),[-5,3.5,0],52,-2))],
 [9.5,t=>redShot(t,mid(t,-.2,.4*E.io(ramp(t,10.4,11.3))))],
 [12.4,t=>bluShot(t,cam([lerp(3.6,4.6,ramp(t,12.4,14)),4.9,-.2],[10,4.7,0],lerp(36,31,ramp(t,12.4,14))))],
 [14,t=>{const k=t>15.16?Math.exp(-(t-15.16)*7):0;return redShot(t,cam(add([2.2,4.2,.9],[wave(t*40,1)*.35*k,wave(t*40,5)*.3*k,0]),[-5,3.8,0],50+7*k,3*k),{post:{zoom:.09*k},draw:(x,p,W,H)=>{if(k>.05)FX.speed(x,W,H,{c:[W*.52,H*.5],n:60,r:.52,a:.75*k,seed:Math.floor(t*30)})}})}],
 [16.2,t=>bluShot(t,cam(add([-4.6,4.5,-.8],slow(t,.03)),[2.4,4.0,.1],46))],
 [18.6,t=>redShot(t,cam([lerp(1.9,.4,E.io(ramp(t,18.9,22.6))),lerp(4.35,4.2,ramp(t,19,22)),.5],[-5,lerp(3.95,3.85,ramp(t,20,22)),-.1],lerp(50,43,E.io(ramp(t,18.9,22.6)))),{post:{sat:lerp(1.12,.78,ramp(t,20.4,22))}})],
 [22.9,t=>{const s=new Scene();s.fixed=flat();const k=[23.30,23.52,23.72].reduce((a,b)=>a+(t>b?Math.exp(-(t-b)*22):0),0);door(s,1.6*k);RED(s,t);BLU(s,t);return shot(s,cam(add([8.6,5.6,5.6],slow(t,.03)),[-12,3.5,-3.1],47),{shAt:[-4,3,0],shR:18},{},{t})}],
 [24.5,t=>{const s=new Scene();s.fixed=flat();const o=E.out(ramp(t,24.62,25.0));door(s,-104*o);s.add("unit",11,M(T(0,14.4,0),S(34,.5,26)),[.93,.90,.84],0,0,{shadow:0,line:0});s.add("unit",11,M(T(-70,-.6,0),S(106,1,160)),[.42,.68,.30],0);for(let i=0;i<9;i++)s.add("puff",11,M(T(-34-6*rnd(i,1),1.0,-34+7*i),S(3.2+2*rnd(i,2))),[.30,.56,.26],0);
   const near=-19.5+.4*Math.sin(t*2.2)-3*(1-E.back(ramp(t,24.9,25.3)))+.5*E.out(ramp(t,26.6,26.9))-3.4*E.io(ramp(t,27.32,27.7)),y=3.7+.12*Math.sin(t*4.4),pts=snake(u=>[near-13*(1-u),y+4.5*(1-u)*(1-u)*Math.sin((1-u)*2),-5.1+5*Math.sin((1-u)*1.6)],1,10,1.7);const jaw=key(t,[[0,22],[25.2,22],[25.6,40,"back"],[27.32,40],[27.6,14,"sm"]]),H=s.worm(pts,{s:1.55,jaw,t:t*.25,roll:5*Math.sin(t*2)});
   const taken=ramp(t,27.0,27.35),mk=M(H,RZ(-jaw*.35+3),T(2.55,.45,0),RY(24),S(.62));if(t<27.3)for(const n of["milk","milkB","milkcap"])s.add(n,11,mk);const J=RED(s,t);if(t>=27.3)for(const n of["milk","milkB","milkcap"])s.add(n,11,M(J.ar,T(0,-1.9,-.2),RZ(-90),T(0,-.6,0),S(1.0)));
   const c=t<26.2?cam(add([-5.6,4.9,-8.6],slow(t,.03)),[-17,4.0,-4.7],50):cam(add([-10.4,4.3,-10.9],slow(t,.03)),[-14.9,3.9,-4.6],62);return shot(s,c,{sky:0,shAt:[-13,3,-4],shR:16,skyA:[.05,.30,.75],skyB:[.20,.58,.95],skyC:[.62,.85,.97],rimC:[.8,.95,1.1],rimD:[-.8,.5,0]},{},{t})}],
 [28.2,t=>bluShot(t,cam(add([lerp(-4.2,-1.3,E.io(ramp(t,28.4,30.6))),4.85,-.2],slow(t,.015)),[2.2,4.72,0],lerp(38,34,ramp(t,28.4,30.6))))],
 [30.75,t=>({list:[],cam:cam([0,0,0],[1,0,0],60),env:env({shadow:0}),post:{...P0,expo:0,vig:0},over:(x,p,W,H)=>{const k=E.spring(ramp(t,30.85,31.2));if(t>30.85){FX.write(x,"aight bet",W/2,H*.52,H*.11*k+.01,t,{col:[1,1,.97],edge:[.2,.12,.02],glow:[1,.7,.2]});if(t>31.1)FX.write(x,"ep 2",W/2,H*.66,H*.05,t,{col:[1,.8,.25]})}}})]];
root.Film={cuts:F.map(f=>[f[0],f[1]]),END:TK.END+.4,make(t,base){base=Math.max(0,base);let i=0;while(i<F.length-1&&base>=F[i+1][0]-1e-6)i++;return F[i][1](Math.max(t,F[i][0]))},isSplit:()=>false};
})(window);
