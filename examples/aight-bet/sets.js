// The places: a dark hall, a neon city at night, and a bright city with one glass tower. All boxes, balls and tanks from sculta.
(function(root){
const{T,S,RX,RY,RZ,M,rnd,rs}=root.Rig;
class Lot{constructor(){this.g=new Map()}add(part,kind,m,c=[1,1,1],a=0,o={}){const k=part+kind+(o.line||0);let l=this.g.get(k);if(!l)this.g.set(k,l={part,kind,arr:[],n:0,still:true,shadow:0,...o});l.arr.push(...m,...c,a);l.n++}box(k,x,y,z,sx,sy,sz,c,a,o){this.add("unit",k,M(T(x,y,z),S(sx,sy,sz)),c,a,o)}done(){return[...this.g.values()].map(l=>({...l,data:new Float32Array(l.arr)}))}}
const cache={},once=(k,f)=>cache[k]||(cache[k]=f());
const TW={x:36,z:36,h:560};
const day=()=>once("day",()=>{const L=new Lot();L.box(3,0,TW.h/2,0,72,TW.h,72,[1,1,1],0,{shadow:1});L.box(6,0,-1,0,9000,2,9000);
 for(let i=-26;i<26;i++)for(let j=-26;j<26;j++){const s=(i+30)*61+j+30;let u=(i+.5)*64,v=(j+.5)*64;const u0=u,v0=v;u-=.18*64*Math.sin(v0*.006);v-=.18*64*Math.sin(u0*.006);if(Math.abs(u)<62&&Math.abs(v)<62)continue;const d=Math.hypot(u,v),hi=Math.exp(-(((u+420)/260)**2+((v+330)/300)**2))+.8*Math.exp(-(((u-250)/300)**2+((v-620)/260)**2))+.5*Math.exp(-(((u-560)/200)**2+((v+420)/260)**2)),big=rnd(s,1)<.10+.5*hi;
  const n=big?1:2;for(let a=0;a<n;a++)for(let b=0;b<n;b++){const q=s*4+a*2+b,w=(big?42:23)*(.72+.28*rnd(q,2)),z=(big?42:23)*(.72+.28*rnd(q,3)),h=big?30+hi*250*rnd(q,4)+40*rnd(q,5):7+18*rnd(q,6)**2+20*hi*rnd(q,7);if(!big&&rnd(q,8)<.10)continue;const g=.62+.26*rnd(q,9),c=rnd(q,10)<.16?[g*.88,g*.70,g*.58]:rnd(q,10)<.34?[g*.62,g*.76,g*.90]:rnd(q,10)<.44?[g*.95,g*.86,g*.66]:[g,g*.985,g*.95],x=u+(n==1?0:(a-.5)*26),y=v+(n==1?0:(b-.5)*26);L.box(4,x,h/2,y,w,h,z,c,rnd(q,11));if(big&&rnd(q,12)<.6)L.box(4,x,h+4,y,w*.5,8,z*.5,c,rnd(q,13))}}
 return L.done()});
const dayEnv=(o={})=>({sky:0,sun:[.62,.62,.48],sunC:[1.0,.94,.82],ambA:[.26,.36,.56],ambB:[.17,.26,.42],skyA:[.02,.16,.62],skyB:[.10,.46,.92],skyC:[.34,.66,.90],rimC:[.55,.85,1.15],rimD:[-.5,.5,-.6],fog:.0009,shR:12,bias:.05,...o});
const NEON=[[1,.12,.45],[.12,.75,1],[1,.42,.08],[.65,.18,1],[1,.08,.12],[.2,1,.75]];
const neon=()=>once("neon",()=>{const L=new Lot();L.box(9,0,-.5,0,1600,1,26,[.10,.10,.17]);
 for(const s of[-1,1]){let x=-420;for(let i=0;x<420;i++){const q=i*2+(s+1)/2,w=16+16*rnd(q,1),h=55+130*rnd(q,2),d=20+8*rnd(q,3),z=s*(17+d/2+4*rnd(q,4));L.box(5,x+w/2,h/2,z,w-1.2,h,d,[.10+.07*rnd(q,5),.09,.17+.08*rnd(q,6)],rnd(q,7));L.box(5,x+w/2,h*.62+20,z+s*22,w*1.1,h*1.5+30,24,[.09,.08,.16],rnd(q,8));
   for(let k=0;k<4;k++){const c=NEON[Math.floor(rnd(q*5+k,9)*6)],y=8+rnd(q*5+k,10)*Math.min(h-14,80),tall=rnd(q*5+k,11)<.6,X=x+2+(w-4)*rnd(q*5+k,12),zf=z-s*(d/2);if(tall){L.box(10,X,y,zf-s*1.7,.5,5+9*rnd(q*5+k,13),2.4,c.map(v=>v*1.3),rnd(q*5+k,14));L.box(2,X,y,zf-s*3.0,.55,5+9*rnd(q*5+k,13),.12,c,2.6)}else L.box(10,X,y,zf-s*.3,5+5*rnd(q*5+k,13),2.2+2*rnd(q*5+k,15),.5,c.map(v=>v*1.3),rnd(q*5+k,14))}
   L.box(2,x+w/2,3+rnd(q,20)*3,z-s*(d/2+.15),w-2,.18,.2,NEON[q%6],2.2);if(rnd(q,21)<.5)L.add("tank",5,M(T(x+w*.4,h,z),S(6)),[.16,.12,.16],.1);x+=w}
  L.box(5,0,.6,s*13.5,840,1.2,1.0,[.16,.14,.22],.2);for(let i=0;i<60;i++)L.box(2,-400+i*14,1.4,s*13.4,1.2,.35,.25,i%2?[.4,1,.35]:[1,.75,.2],2)}
 for(let i=0;i<9;i++){const x=-300+i*72+20*rs(i,30),y=34+36*rnd(i,31);L.box(5,x,y,0,5,3.4,44,[.13,.11,.2],rnd(i,32));L.box(2,x+2.6,y-1.2,0,.1,.25,40,NEON[i%6],2.4)}
 return L.done()});
const neonEnv=(o={})=>({sky:1,sun:[-.3,.7,.35],sunC:[.26,.32,.75],ambA:[.13,.14,.40],ambB:[.12,.05,.18],skyA:[.006,.010,.05],skyB:[.04,.025,.13],skyC:[.16,.035,.17],rimC:[.35,.75,1.5],rimD:[-.8,.4,-.3],fogC:[.075,.028,.13],fog:.0065,shR:12,...o});
const hall=()=>once("hall",()=>{const L=new Lot(),c=[.30,.38,.55],o={shadow:1};L.box(7,0,-.5,0,140,1,60,[.24,.33,.50],0,o);
 for(const s of[-1,1])for(let i=0;i<9;i++){const x=-60+i*14;L.add("unit",7,M(T(x,9,s*(14+rnd(i,1))),RX(s*9),RY(8*rs(i,2)),S(4.4,26,4)),c,0,o);L.add("unit",7,M(T(x+7,10,s*20),RX(s*4),S(14,26,2)),[.2,.26,.42],0,o);L.add("unit",7,M(T(x,20.5,s*8),RX(-s*32),S(2.4,2.4,18)),c,0,o)}
 L.box(7,0,26,0,140,2,50,[.12,.15,.26],0,o);for(const e of[-1,1]){for(const s of[-1,1])L.add('unit',7,M(T(e*46,11,s*17),RX(s*8),S(3,30,12)),c,0,o);L.box(7,e*46,25,0,3,6,26,c,0,o);for(let i=0;i<5;i++)L.box(7,e*(41-i*2),.4+(4-i)*.4,0,2.2,.8+(4-i)*.8,24,[.4,.5,.7],0,o);L.box(2,e*50,12,0,1,26,30,[.30,.72,1],2.3);for(let i=0;i<4;i++)L.box(7,e*49,12,-9+6*i,.8,26,.9,[.1,.15,.3],0,o)}
 for(let i=0;i<70;i++){const s=rs(i,3);L.add("chunk",7,M(T(-55+110*rnd(i,4),.2,Math.sign(s)*(8+5*Math.abs(s))),RY(360*rnd(i,5)),S(.3+.9*rnd(i,6)**2)),c,0,o)}return L.done()});
const hallEnv=(o={})=>({sky:2,sun:[-.85,.5,.12],sunC:[.55,.95,1.7],ambA:[.13,.20,.42],ambB:[.05,.08,.20],skyA:[.004,.008,.03],skyB:[.01,.02,.06],skyC:[.01,.02,.06],rimC:[.5,1.15,2.2],rimD:[-.9,.35,.0],fogC:[.015,.05,.13],fog:.014,shR:18,shAt:[0,4,0],lights:[[-42,11,0,22,.8,2.0,3.4],[42,11,0,20,.6,1.5,2.8]],...o});
root.Sets={Lot,day,dayEnv,neon,neonEnv,hall,hallEnv,NEON,TW};
})(window);
