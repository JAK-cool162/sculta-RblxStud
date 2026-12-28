// The puppet strings: joints, poses, easing and the crowd of small moving things. y is up, a figure looks along +x, its right is +z.
(function(root){
const R=Math.PI/180,V=root.V3,mul=V.mul;
const T=(x,y,z)=>new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1]),S=(x,y=x,z=x)=>new Float32Array([x,0,0,0,0,y,0,0,0,0,z,0,0,0,0,1]);
const RX=a=>{const c=Math.cos(a*R),s=Math.sin(a*R);return new Float32Array([1,0,0,0,0,c,s,0,0,-s,c,0,0,0,0,1])},RY=a=>{const c=Math.cos(a*R),s=Math.sin(a*R);return new Float32Array([c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1])},RZ=a=>{const c=Math.cos(a*R),s=Math.sin(a*R);return new Float32Array([c,s,0,0,-s,c,0,0,0,0,1,0,0,0,0,1])};
const M=(...m)=>m.reduce((a,b)=>mul(a,b)),pt=(m,p)=>[0,1,2].map(i=>m[i]*p[0]+m[4+i]*p[1]+m[8+i]*p[2]+m[12+i]);
// frame whose x axis runs along d
const along=(p,d,up=[0,1,0],s=1)=>{const x=V.unit(d);let z=V.cross(x,up);if(Math.hypot(...z)<1e-3)z=V.cross(x,[0,0,1]);z=V.unit(z);const y=V.cross(z,x);return new Float32Array([...x.map(v=>v*s),0,...y.map(v=>v*s),0,...z.map(v=>v*s),0,...p,1])};
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),lerp=(a,b,k)=>a+(b-a)*k,mix3=(a,b,k)=>a.map((x,i)=>lerp(x,b[i],k)),ramp=(t,a,b)=>clamp((t-a)/(b-a));
const E={lin:k=>k,in:k=>k*k*k,out:k=>1-(1-k)**3,io:k=>k<.5?4*k*k*k:1-(2-2*k)**3/2,exp:k=>k>=1?1:1-2**(-9*k),ein:k=>k<=0?0:2**(9*k-9),back:k=>{const c=2.2;return 1+(c+1)*(k-1)**3+c*(k-1)**2},spring:k=>k>=1?1:1-Math.exp(-6*k)*Math.cos(k*13),hold:k=>k<1?0:1,sm:k=>k*k*(3-2*k)};
const rnd=(i,s=0)=>{let n=Math.imul(i+1,374761393)^Math.imul(s+11,668265263);n=Math.imul(n^n>>>13,1274126177);return((n^n>>>16)>>>0)/4294967296},rs=(i,s)=>rnd(i,s)*2-1;
const wave=(t,s)=>Math.sin(t*1.7+s*1.3)*.5+Math.sin(t*3.1+s*2.7)*.3+Math.sin(t*5.3+s*4.1)*.2;
// numbers between keys: [[time, value or {pose}, easing used to get there], ...]
const mixv=(a,b,k)=>typeof a=="number"?lerp(a,b,k):Array.isArray(a)?a.map((x,i)=>lerp(x,b[i]??x,k)):k<1?a:b;
function key(t,keys){let i=0;while(i<keys.length-1&&t>=keys[i+1][0])i++;if(i==keys.length-1||t<=keys[0][0])return keys[i][1];const[a,va]=keys[i],[b,vb,e]=keys[i+1];return mixv(va,vb,E[e||"sm"]((t-a)/(b-a)))}
const REST={p:[0,3,0],r:[0,0,0],h:[0,0,0],al:[0,4,0],ar:[0,4,0],ll:[0,2,0],lr:[0,2,0],st:1,face:"smile",hat:[0,0,0]};
function pose(t,keys){const full=keys._f||(keys._f=(()=>{let last=REST;return keys.map(([k,p,e])=>[k,last={...last,...p},e])})());let i=0;while(i<full.length-1&&t>=full[i+1][0])i++;if(i==full.length-1||t<=full[0][0])return{...full[i][1]};const[a,A]=full[i],[b,B,e]=full[i+1],k=(t-a)/(b-a),o={};
 for(const j in B){let x=e||"sm";if(j=="h"||j=="hat")x=x=="lin"?x:"sm";if(typeof x=="object")x=x[j]||x.d;o[j]=mixv(A[j]??B[j],B[j],E[x](k))}return o}
const OUT={
 A:{torso:["torsoA","heart","bar","cubeT","cubeL","cubeR"],skin:[.93,.72,.58],hand:[.93,.72,.58],sleeve:[.05,.05,.06],leg:[.055,.055,.07],hair:[1,1,1],band:[.03,.03,.05],glow:0},
 B:{torso:["torsoB","moons"],skin:[.74,.73,.82],hand:[.74,.73,.83],sleeve:[.74,.73,.83],leg:[.05,.05,.065],hair:[1.05,.95,1],band:[.75,.88,1],glow:3.2},
 C:{torso:["torsoC","bandC","bandC2","hood","cords"],skin:[.95,.76,.62],hand:[.97,.98,1],sleeve:[.62,.80,.95],leg:[.10,.11,.16],hair:[1.12,1.25,1.1],band:[.16,.2,.3],glow:0,cuff:1},
 E:{torso:["torsoE","cloudE","hemE"],skin:[.80,.58,.44],hand:[.80,.58,.44],sleeve:[.95,.72,.20],leg:[.30,.34,.44],hair:[1,1,1],shoe:[.75,.95,.75],mate:1},
 D:{torso:["torsoD","crossD"],skin:[1,1,1],hand:[.55,.05,.09],sleeve:[.10,.09,.13],leg:[.09,.08,.12],foe:1}};
class Scene{
 constructor(){this.g=new Map();this.fixed=[]}
 add(part,kind,m,tint=[1,1,1],a=0,o={}){const k=part+"|"+kind+"|"+(o.line||0)+"|"+(o.shadow??1)+"|"+(o.wob||0)+"|"+(o.bend||0);let l=this.g.get(k);if(!l)this.g.set(k,l={part,kind,arr:[],n:0,...o});l.arr.push(...m,tint[0],tint[1],tint[2],a);l.n++}
 get list(){return this.fixed.concat([...this.g.values()].map(l=>({...l,data:new Float32Array(l.arr)})))}
 hero(P,fit="A",o={}){const F=OUT[fit],s=P.sc||1,w=P.st||1,q=1/Math.sqrt(w),k=o.kind??0,ln={line:o.line??0,shadow:o.shadow??1},b=P.b||[0,0,0],bent=b.some(x=>x),bl=bent?{...ln,bend:b.map(x=>x*R)}:ln;
  const B=M(T(...P.p),RY(P.r[0]),RZ(P.r[1]),RX(P.r[2]),S(s*q,s*w,s*q)),add=(n,m,t)=>this.add(n,k,m,t,0,ln),W=[1,1,1],pr=o.torso||F.torso;
  // where the spine is, k of the way up a bent torso
  const sp=k=>M(B,T(0,-1,0),RY(b[2]*k/2),RZ(b[0]*k/2),RX(b[1]*k/2),T(0,2*k,0),RX(-b[1]*k/2),RZ(-b[0]*k/2),RY(-b[2]*k/2),RY(b[2]*k),RZ(b[0]*k),RX(b[1]*k));
  for(const n of pr)this.add(n,k,B,W,0,bl);const top=bent?sp(1):M(B,T(0,1,0)),H=M(top,RY(P.h[0]),RZ(P.h[1]),RX(P.h[2]),T(0,P.nk||0,0),T(0,.6,0));
  if(F.foe){add("maskD",H,W);this.add("visor",2,H,W,6,{shadow:0});add("collar",B,[.6,.5,.6])}
  else{add("head",H,F.skin);if(typeof P.face=="object")for(const n of root.Rig.face(P.face))add(n,H,W);else{const f=P.face;add(f=="shut"?"eyesShut":f=="wink"?"wink":"eyes",H,W);if(f=="mad"||f=="grin"||f=="wink")add("brows",H,W);if(f=="grin"){add("grin",H,W);add("teeth",H,W)}else add(f=="mad"||f=="wink"?"smirk":"smile",H,W)}
   if(F.mate){add("hairE",H,F.hair);const Z=M(top,T(0,-1,0));add("phones",Z,W);add("phonesIn",Z,W)}else{add("hair",H,F.hair);if(!o.nohat){const K=M(H,T(-.03,.44+(P.hy||0),0),RY(P.hat[0]),RZ(8+P.hat[1]),RX(-7+P.hat[2]));add("hatbrim",K,W);add("hattop",K,W);if(F.glow)this.add("band",2,K,F.band,F.glow*(o.glow??1),{shadow:0});else add("band",K,F.band)}}}
  const J={body:B,head:H},C=bent?M(sp(.75),T(0,0,0)):M(B,T(0,.5,0));for(const[n,z]of [["al",-1],["ar",1]]){const[f,u,tw=0,ex=1,out=0,up=0]=P[n],m=M(C,T(0,up,z*1.5),RZ(f),RX(-z*u),RY(z*tw),T(0,-out,0),S(1,ex,1));J[n]=m;add("sleeve",m,F.sleeve);add("hand",m,F.hand);if(F.cuff)add("cuff",m,W)}
  for(const[n,z]of[["ll",-1],["lr",1]]){const[f,u,tw=0]=P[n],m=M(B,T(0,-1,z*.5),RZ(f),RX(-z*u),RY(z*tw));J[n]=m;add("leg",m,F.leg);if(F.foe)add("shoe",m,[.12,.6,1]);else{add("shoe",m,F.shoe||W);add("sole",m,W);add("trim",m,W)}}
  J.fistL=pt(J.al,[0,-1.5,0]);J.fistR=pt(J.ar,[0,-1.5,0]);J.face=pt(H,[.6,0,0]);return J}
 // body = list of points along the back; head at the first
 worm(pts,o={}){const s=o.s||1,jaw=o.jaw||0,t=o.t||0,X={line:.0022,...o.x},tn=o.tint||[1,1,1],h=pts[0],d=V.sub(pts[0],pts[1]),H=M(along(h,d,o.up),RX(o.roll||0),S(s*1.12)),U=M(H,RZ(jaw*.42)),L=M(H,RZ(-jaw*.62)),a=(p,m,c=tn)=>this.add(p,1,m,c,0,X);
  a("wormTop",U);a("wormTeethTop",U,[1,1,1]);a("wormEyes",U,[1,1,1]);a("wormJaw",L);a("wormTeethLow",L,[1,1,1]);a("wormThroat",M(H,S(.92)),[1,1,1]);a("wormTongue",M(H,RZ(-jaw*.35+6*Math.sin(t*9)),RY(8*Math.sin(t*7))),[1,1,1]);
  let up=o.up||[0,1,0];for(let i=1;i<pts.length;i++){const p=pts[i],e=V.sub(pts[i-1],pts[Math.min(i+1,pts.length-1)]),r=s*1.62*(1-.45*(i/pts.length)**2),A=along(p,e,up),m=M(A,RX(i*47),S(r));up=[A[4],A[5],A[6]];a("wormSeg",m);if(i%2&&i<9){const b=M(A,S(r*1.05));const sw=22*Math.sin(t*16+i);a("wormLeg",M(b,RY(sw),T(0,-.35,0)));a("wormLeg",M(b,RY(-sw),T(0,-.35,0),S(1,1,-1)))}}return H}
 dragon(pts,o={}){const s=o.s||1,jaw=o.jaw||0,t=o.t||0,X={line:.0022,...o.x},tn=o.tint||[.86,.90,.96],W=[1,1,1],H=M(along(pts[0],V.sub(pts[0],pts[1]),o.up),RX(o.roll||0),S(s*1.25)),U=M(H,RZ(jaw*.45)),L=M(H,RZ(-jaw*.6)),a=(p,m,c=tn)=>this.add(p,1,m,c,0,X);
  a("dragTop",U);a("dragTeethTop",U,W);this.add("dragEyes",1,U,W,.55,X);a("dragPupil",U,W);a("dragHorns",U,W);a("dragWhisk",M(U,RX(9*Math.sin(t*6))),W);a("dragMane",H,W);a("dragJaw",L);a("dragTeethLow",L,W);a("dragMouth",M(H,S(.98,1+jaw/70,1)),W);a("dragTongue",M(H,RZ(-jaw*.16+5*Math.sin(t*10)),RY(7*Math.sin(t*8)),S(.68,1.1,.62)),W);
  let up=o.up||[0,1,0];for(let i=1;i<pts.length;i++){const p=pts[i],e=V.sub(pts[i-1],pts[Math.min(i+1,pts.length-1)]),k=i/pts.length,r=s*(1.18-.75*k*k),A=along(p,e,up),b=M(A,S(r));up=[A[4],A[5],A[6]];a("dragSeg",b);a("dragFin",b,W);if(i==5||i==6&&0||i==15){const sw=25*Math.sin(t*9+i);a("dragLeg",M(b,RY(sw),S(1.5)));a("dragLeg",M(b,RY(-sw),S(1.5,1.5,-1.5)))}}return H}
 car(m,c=[1,.68,.05],o={}){const a=(p,k,t=[1,1,1],g=0)=>this.add(p,k,m,t,g,{shadow:o.shadow??1});a("carBody",o.k??0,c);a("carCab",0);a("carRoof",0);a("carPods",0);a("carSide",0);a("carGlow",2,[1,1,1],o.g??4);a("carHead",2,[1,1,1],o.h??5);a("carTail",2,[1,1,1],5)}
}
// points on a smooth curve, evenly spaced: how the beasts swim
function snake(curve,t,n,gap){const o=[];let u=t,p=curve(u);o.push(p);let g=0;while(o.length<n&&g++<4000){const u2=u-.004,q=curve(u2),d=Math.hypot(...V.sub(q,o[o.length-1]));u=u2;if(d>=gap)o.push(q)}return o}
const PARTS={open:["eyes"],wide:["eyesWide","eyesWideW","eyesWideP"],half:["eyesHalf","eyesHalfW"],line:["eyesLine"],happy:["eyesShut"],A:["talkA","talkAin","talkAt","talkAteeth"],B:["talkB","talkBin"],O:["talkO","talkOin"],flat:["mouthFlat"],sad:["mouthSad"],wob:["mouthWob"],smile:["smile"],smirk:["smirk"],up:["browsUp"],down:["browsSad"],mad:["brows"],sweat:["sweat"]};
const face=f=>[f.e,f.m,f.b,f.x].flatMap(n=>n?PARTS[n]:[]);
root.Rig={face,T,S,RX,RY,RZ,M,pt,along,clamp,lerp,mix3,ramp,E,rnd,rs,wave,key,pose,Scene,snake,R,OUT};
})(window);
