// The island's rules, without any drawing: ground, rocks in the way, food, hunger, and what each of the five can sense and do. y is up, z is towards you.
(function(root){
const clamp=(x,a,b)=>x<a?a:x>b?b:x,smooth=t=>t<=0?0:t>=1?1:t*t*(3-2*t);
const RX=18.5,RZ=11.5,ROCK=[[-7.6,-3.4,1.5],[-5.4,-3.4,2.2],[-3,-3.4,2.7],[-.6,-3.4,3.3],[1.6,-3.4,2.2],[8.6,-3.4,1.6],[2.8,-3.4,1.0]],PALM=[[-8.2,-.2],[-5.2,.4],[-3.2,.7],[10.8,-1.8],[12.6,-3.6]],PILE=[[11.6,2.6,2.0],[13.9,1.6,1.9],[14.6,3.9,1.5]],BACK=[-4.6,-2.4,-.2,2,4.2,6.4,8.6,10.6].map((x,i)=>[x,i>6?-7.4:-9,1.75]),BLOCK=[...ROCK,...PILE,...BACK,...PALM.map(([x,z])=>[x,z,.28])];
// how far inside the island (1 middle, 0 water line)
const inside=(x,z)=>1-Math.hypot(x/RX,z/RZ)+.035*Math.sin(x*.55+1)+.03*Math.sin(z*.9-x*.2);
const height=(x,z)=>{const i=inside(x,z);return i<0?Math.max(-2.2,i*7):.95*smooth(i/.42)+.05*Math.sin(x*.9)*Math.sin(z*1.1)*smooth(i/.3)+.25*smooth((i-.45)/.4)};
const free=(x,z,r=.3)=>inside(x,z)>.035&&!BLOCK.some(b=>(x-b[0])**2+(z-b[1])**2<(b[2]+r)**2);
const KIND=["banana","coconut","berries","stone"],GIVES=[.42,.5,-.3,-.05],COUNT=[4,3,5,5],HEAVY=2,FEEL=4.5,TWO=1.7,NAMES=["Kip","Lumi","Tavo","Mox","Bea"],DAY=70;   // without food they last 70 seconds
const KEEPS=6,SOUND=["ka","lo","mi","ren"],SIGHT=8,EARS=16,SEES=4*3+3+1+1+3+1+1+3+4+3+KEEPS,ACTS=3+4+KEEPS,HID=16,SIZE=(SEES+1)*HID+(HID+1)*ACTS;
class World{
 constructor(r=Math.random){this.r=r;this.lives=0;this.reset()}
 spot(rr=.4){for(let k=0;k<200;k++){const x=(this.r()*2-1)*RX,z=(this.r()*2-1)*RZ;if(free(x,z,rr)&&inside(x,z)>.09)return[x,z]}return[0,5]}
 reset(){this.t=0;this.lives++;this.who=null;this.people=NAMES.map((name,i)=>{const[x,z]=this.spot(.6);return{name,i,x,z,dir:this.r()*6.283,v:0,energy:.75+this.r()*.25,ate:[0,0,0,0],want:0,turn:0,bite:0,poorly:0,said:-1,saidT:-9}});this.items=[];this.lifts=0;this.heavy=Array.from({length:HEAVY},()=>{const[x,z]=this.spot(.9);return{x,z,wait:0,t:0}});COUNT.forEach((n,k)=>{for(let j=0;j<n;j++){const[x,z]=this.spot();this.items.push({k,x,z,wait:0})}})}
 // sight: the nearest thing of every kind (which way, how near), feelers for rocks and water, hunger, own speed, the nearest other person. No kind is labelled "food"
 sense(p,I){let n=0;const c=Math.cos(p.dir),s=Math.sin(p.dir),put=(x,z)=>{const dx=x-p.x,dz=z-p.z,d=Math.hypot(dx,dz)+1e-6;I[n++]=(dx*-s+dz*c)/d;I[n++]=(dx*c+dz*s)/d;I[n++]=Math.exp(-d/3)*2;return d};
  for(let k=0;k<4;k++){let b=null,m=SIGHT*SIGHT;for(const o of this.items)if(o.k==k&&!o.wait){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;b=o}}if(b)put(b.x,b.z);else{I[n++]=0;I[n++]=0;I[n++]=0}}
  for(const a of[-.7,0,.7]){let d=.5;while(d<3&&free(p.x+Math.cos(p.dir+a)*d,p.z+Math.sin(p.dir+a)*d,.25))d+=.5;I[n++]=(3-d)/2.5}
  I[n++]=1-p.energy;I[n++]=p.v;let b=null,m=SIGHT*SIGHT;for(const q of this.people)if(q!=p){const d=(q.x-p.x)**2+(q.z-p.z)**2;if(d<m){m=d;b=q}}if(b)put(b.x,b.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0;I[n++]=p.poorly>0?1:0;I[n++]=p.hit?1:0;
  // hearing: the last thing said nearby, by whom it was said does not matter: from where, how near, and which of the four sounds
  let h=null;m=EARS*EARS;if(this.mute!==true)for(const q of this.people)if(q!=p&&q.said>=0&&this.t-q.saidT<1.5){const d=(q.x-p.x)**2+(q.z-p.z)**2;if(d<m){m=d;h=q}}let v=h?h.said:-1;if(h&&this.mute=="words")v=Math.floor(h.saidT*7919+h.i*3)%4;if(h&&this.mute=="where"){const a=h.saidT*77.7+h.i;put(p.x+Math.cos(a)*Math.sqrt(m),p.z+Math.sin(a)*Math.sqrt(m))}else if(h)put(h.x,h.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0;for(let i=0;i<4;i++)I[n++]=v==i?1:0;
  // a heavy rock with food under it: noticed only from close by, and one alone cannot lift it
  h=null;m=FEEL*FEEL;for(const o of this.heavy)if(!o.wait){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;h=o}}if(h)put(h.x,h.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0}
 // dt seconds with the current wishes. walk(p,dt) moves the body: simple legs here, the real ones in the live page. Returns who died
 step(dt,walk=simple){this.t+=dt;let dead=null;for(const p of this.people){walk(p,dt);let hit=0;for(const b of BLOCK){const dx=p.x-b[0],dz=p.z-b[1],d=Math.hypot(dx,dz),r=b[2]+.25;if(d<r){p.x=b[0]+dx/d*r;p.z=b[1]+dz/d*r;hit=1}}let k=0;while(inside(p.x,p.z)<.02&&k++<20){p.x*=.99;p.z*=.99;hit=1}p.hit=hit;
   p.energy-=dt/DAY*(1+.35*Math.abs(p.v));p.poorly=Math.max(0,p.poorly-dt);p.cool=Math.max(0,(p.cool||0)-dt);
   if(p.bite&&!p.cool){let b=null,m=.75*.75;for(const o of this.items)if(!o.wait){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;b=o}}if(b){p.cool=1.2;p.ate[b.k]++;p.last=b.k;p.lastT=this.t;p.energy=Math.min(1,p.energy+GIVES[b.k]);if(b.k==2)p.poorly=5;if(b.k!=3)b.wait=14}}
   if(p.energy<=0&&!dead)dead=p}
  for(const o of this.heavy){if(o.wait){o.wait-=dt;if(o.wait<=0){o.wait=0;o.t=0;[o.x,o.z]=this.spot(.9)}continue}const q=this.people.filter(p=>!(p.down>0)&&(p.x-o.x)**2+(p.z-o.z)**2<TWO*TWO);o.t=q.length>1?o.t+dt:0;if(o.t>.5){o.wait=8;this.lifts++;for(const p of q){p.energy=Math.min(1,p.energy+.45);p.lifted=(p.lifted||0)+1;p.liftT=this.t}this.onlift&&this.onlift(o,q)}}
  for(const o of this.items)if(o.wait){o.wait-=dt;if(o.wait<=0){o.wait=0;[o.x,o.z]=this.spot()}}return dead}
}
const simple=(p,dt)=>{p.v+=(p.want-p.v)*Math.min(1,dt*2.5);p.dir+=p.turn*dt;p.x+=Math.cos(p.dir)*p.v*dt;p.z+=Math.sin(p.dir)*p.v*dt};
// the mind: senses and six memory cells it may use as it likes -> how fast, which way to turn, whether to put what is near in the mouth
class Mind{constructor(W,off=0){this.W=W;this.off=off;this.I=new Float64Array(SEES);this.h=new Float64Array(HID);this.keep=new Float64Array(KEEPS)}
 think(w,p){const{I,h,W}=this;w.sense(p,I);for(let i=0;i<KEEPS;i++)I[SEES-KEEPS+i]=this.keep[i];let k=this.off;for(let i=0;i<HID;i++){let s=W[k++];for(let j=0;j<SEES;j++)s+=W[k++]*I[j];h[i]=Math.tanh(s)}const o=[];for(let a=0;a<ACTS;a++){let s=W[k++];for(let i=0;i<HID;i++)s+=W[k++]*h[i];o[a]=s}p.want=.05+2.2/(1+Math.exp(-o[0]));p.turn=2.2*Math.tanh(o[1]);p.bite=o[2]>0?1:0;let v=-1;for(let i=0;i<4;i++)if(o[3+i]>.5&&(v<0||o[3+i]>o[3+v]))v=i;if(v<0)p.said=w.t-p.saidT<1.5?p.said:-1;else if(v!=p.said||w.t-p.saidT>=1.5){p.said=v;p.saidT=w.t;w.talk&&w.talk(p,v)}for(let i=0;i<KEEPS;i++)this.keep[i]+=.3*(Math.tanh(o[7+i])-this.keep[i])}}
const api={World,Mind,SIZE,NAMES,KIND,SOUND,SIGHT,FEEL,TWO,HID,SEES,KEEPS,ACTS,GIVES,height,inside,free,ROCK,PALM,PILE,BACK,RX,RZ,simple,DAY};if(typeof module!="undefined"&&module.exports)module.exports=api;else root.WORLD=api})(typeof window=="undefined"?globalThis:window);
