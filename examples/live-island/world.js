// The island's rules, without any drawing: ground, rocks in the way, food, hunger, and what each of the five can sense and do. y is up, z is towards you.
(function(root){
const clamp=(x,a,b)=>x<a?a:x>b?b:x,smooth=t=>t<=0?0:t>=1?1:t*t*(3-2*t);
const RX=18.5,RZ=11.5,ROCK=[[-7.6,-3.4,1.5],[-5.4,-3.4,2.2],[-3,-3.4,2.7],[-.6,-3.4,3.3],[1.6,-3.4,2.2],[8.6,-3.4,1.6],[2.8,-3.4,1.0]],PALM=[[-8.2,-.2],[-5.2,.4],[-3.2,.7],[10.8,-1.8],[12.6,-3.6]],PILE=[[11.6,2.6,2.0],[13.9,1.6,1.9],[14.6,3.9,1.5]],BACK=[-4.6,-2.4,-.2,2,4.2,6.4,8.6,10.6].map((x,i)=>[x,i>6?-7.4:-9,1.75]),BLOCK=[...ROCK,...PILE,...BACK,...PALM.map(([x,z])=>[x,z,.28])];
// how far inside the island (1 middle, 0 water line)
const inside=(x,z)=>1-Math.hypot(x/RX,z/RZ)+.035*Math.sin(x*.55+1)+.03*Math.sin(z*.9-x*.2);
const height=(x,z)=>{const i=inside(x,z);return i<0?Math.max(-2.2,i*7):.95*smooth(i/.42)+.05*Math.sin(x*.9)*Math.sin(z*1.1)*smooth(i/.3)+.25*smooth((i-.45)/.4)};
const free=(x,z,r=.3)=>inside(x,z)>.035&&!BLOCK.some(b=>(x-b[0])**2+(z-b[1])**2<(b[2]+r)**2);
const KIND=["banana","coconut","berries","stone","stick"],GIVES=[.42,.5,-.3,0,0],FISH=.5,FISHES=5,MAKE=1.2,USES=5,BITE=.3,THROW=4.5,COUNT=[4,3,5,5,5],HEAVY=2,FEEL=4.5,TWO=1.7,NAMES=["Kip","Lumi","Tavo","Mox","Bea"],DAY=70;   // without food they last 70 seconds
const KEEPS=6,SOUND=["ka","lo","mi","ren"],SIGHT=8,EARS=16,SEES=4*3+3+1+1+3+1+1+3+4+3+4+8+KEEPS,ACTS=3+4+KEEPS,HID=24,SIZE=(SEES+1)*HID+(HID+1)*ACTS;
class World{
 constructor(r=Math.random){this.r=r;this.lives=0;this.reset()}
 spot(rr=.4){for(let k=0;k<200;k++){const x=(this.r()*2-1)*RX,z=(this.r()*2-1)*RZ;if(free(x,z,rr)&&inside(x,z)>.09)return[x,z]}return[0,5]}
 // a place in the shallow water that can be reached from the beach
 shore(){for(let k=0;k<200;k++){const a=this.r()*6.283,c=Math.cos(a),s=Math.sin(a);let q=1.15;while(inside(c*RX*q,s*RZ*q)<-.02)q-=.01;if(free(c*RX*(q-.07),s*RZ*(q-.07),.4))return{x:c*RX*q,z:s*RZ*q}}return{x:0,z:RZ}}
 reset(){this.t=0;this.lives++;this.who=null;this.people=NAMES.map((name,i)=>{const[x,z]=this.spot(.6);return{name,i,x,z,dir:this.r()*6.283,v:0,energy:.75+this.r()*.25,ate:[0,0,0,0,0],want:0,turn:0,bite:0,poorly:0,said:-1,saidT:-9,stone:0,bitten:0,stick:0,spear:0,still:0,made:0,fished:0}});this.items=[];this.made=0;this.caught=0;this.fish=Array.from({length:FISHES},()=>({...this.shore(),wait:0}));this.lifts=0;this.bites=0;this.throws=0;{let q=[0,8];for(let k=0;k<40;k++){q=this.spot(.5);if(this.people.every(p=>Math.hypot(p.x-q[0],p.z-q[1])>7))break}this.dog={x:q[0],z:q[1],dir:this.r()*6.283,v:0,want:.6,turn:0,mood:'prowl',t:0,rest:6,goal:null}}this.heavy=Array.from({length:HEAVY},()=>{const[x,z]=this.spot(.9);return{x,z,wait:0,t:0}});COUNT.forEach((n,k)=>{for(let j=0;j<n;j++){const[x,z]=this.spot();this.items.push({k,x,z,wait:0})}})}
 // sight: the nearest thing of every kind (which way, how near), feelers for rocks and water, hunger, own speed, the nearest other person. No kind is labelled "food"
 sense(p,I){let n=0;const c=Math.cos(p.dir),s=Math.sin(p.dir),put=(x,z)=>{const dx=x-p.x,dz=z-p.z,d=Math.hypot(dx,dz)+1e-6;I[n++]=(dx*-s+dz*c)/d;I[n++]=(dx*c+dz*s)/d;I[n++]=Math.exp(-d/3)*2;return d};
  for(let k=0;k<4;k++){let b=null,m=SIGHT*SIGHT;for(const o of this.items)if(o.k==k&&!o.wait){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;b=o}}if(b)put(b.x,b.z);else{I[n++]=0;I[n++]=0;I[n++]=0}}
  for(const a of[-.7,0,.7]){let d=.5;while(d<3&&free(p.x+Math.cos(p.dir+a)*d,p.z+Math.sin(p.dir+a)*d,.25))d+=.5;I[n++]=(3-d)/2.5}
  I[n++]=1-p.energy;I[n++]=p.v;let b=null,m=SIGHT*SIGHT;for(const q of this.people)if(q!=p){const d=(q.x-p.x)**2+(q.z-p.z)**2;if(d<m){m=d;b=q}}if(b)put(b.x,b.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0;I[n++]=p.poorly>0?1:0;I[n++]=p.hit?1:0;
  // hearing: the last thing said nearby, by whom it was said does not matter: from where, how near, and which of the four sounds
  let h=null;m=EARS*EARS;if(this.mute!==true)for(const q of this.people)if(q!=p&&q.said>=0&&this.t-q.saidT<1.5){const d=(q.x-p.x)**2+(q.z-p.z)**2;if(d<m){m=d;h=q}}let v=h?h.said:-1;if(h&&this.mute=="words")v=Math.floor(h.saidT*7919+h.i*3)%4;if(h&&this.mute=="where"){const a=h.saidT*77.7+h.i;put(p.x+Math.cos(a)*Math.sqrt(m),p.z+Math.sin(a)*Math.sqrt(m))}else if(h)put(h.x,h.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0;for(let i=0;i<4;i++)I[n++]=v==i?1:0;
  // a heavy rock with food under it: noticed only from close by, and one alone cannot lift it
  h=null;m=FEEL*FEEL;for(const o of this.heavy)if(!o.wait){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;h=o}}if(h)put(h.x,h.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0;
  const g=this.dog;if(g&&(g.x-p.x)**2+(g.z-p.z)**2<SIGHT*SIGHT)put(g.x,g.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0;I[n++]=p.stone;
  // sticks, fish in the shallow water, and what is in the hands
  for(const L of[this.items,this.fish]){let b=null,m=SIGHT*SIGHT;for(const o of L)if(!o.wait&&(L==this.fish||o.k==4)){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;b=o}}if(b)put(b.x,b.z);else n+=3,I[n-1]=I[n-2]=I[n-3]=0}I[n++]=p.stick;I[n++]=p.spear?1:0}
 // dt seconds with the current wishes. walk(p,dt) moves the body: simple legs here, the real ones in the live page. Returns who died
 // the dog's rules are written by hand: go for somebody who is alone, bite, keep away from two together, run from a stone
 dogs(dt,walk){const g=this.dog;if(!g)return;g.rest=Math.max(0,g.rest-dt);g.t-=dt;let b=null,m=49;for(const p of this.people){const d=(p.x-g.x)**2+(p.z-g.z)**2,pals=this.people.some(q=>q!=p&&(q.x-p.x)**2+(q.z-p.z)**2<4);if(!pals&&!p.spear&&d<m){m=d;b=p}}
  const close=this.people.filter(p=>(p.x-g.x)**2+(p.z-g.z)**2<9);if(g.mood!='flee'||g.t<=0){if(close.length>1||close.some(p=>p.spear)){g.mood='flee';g.t=2.5}else g.mood=b&&!g.rest?'chase':'prowl'}
  let to;if(g.mood=='chase')to=[b.x,b.z],g.want=2.6;else if(g.mood=='flee'){let x=0,z=0;for(const p of this.people){const d=(p.x-g.x)**2+(p.z-g.z)**2+.5;x+=(g.x-p.x)/d;z+=(g.z-p.z)/d}to=[g.x+x*50,g.z+z*50];g.want=2.9}else{if(!g.goal||Math.hypot(g.goal[0]-g.x,g.goal[1]-g.z)<1.5||this.r()<dt*.05)g.goal=this.spot(.5);to=g.goal;g.want=.8}
  const w=Math.atan2(to[1]-g.z,to[0]-g.x);let best=0,bs=-9;for(const a of[0,.4,-.4,.9,-.9,1.5,-1.5,2.3,-2.3]){let q=1;while(q<3&&free(g.x+Math.cos(w+a)*q*.7,g.z+Math.sin(w+a)*q*.7,.3))q++;const s=q-Math.abs(a)*.9;if(s>bs){bs=s;best=a}}let e=w+best-g.dir;e=Math.atan2(Math.sin(e),Math.cos(e));g.turn=Math.max(-3,Math.min(3,e*5));if(Math.abs(e)>1.2)g.want=Math.min(g.want,1);walk(g,dt);solid(g);
  if(g.mood=='chase'&&m<.8){b.energy-=BITE;b.bitten++;b.bitT=this.t;this.bites++;g.rest=7;this.onbite&&this.onbite(b)}}
 step(dt,walk=simple,walkdog=walk){this.t+=dt;let dead=null;for(const p of this.people){walk(p,dt);solid(p);
   p.energy-=dt/DAY*(1+.35*Math.abs(p.v));p.poorly=Math.max(0,p.poorly-dt);p.cool=Math.max(0,(p.cool||0)-dt);
   p.still=p.stick&&p.stone&&!p.spear&&!(p.down>0)&&Math.abs(p.v)<.5?p.still+dt:0;if(p.still>MAKE){p.still=p.stick=p.stone=0;p.spear=USES;p.made++;p.madeT=this.t;this.made++;this.onmake&&this.onmake(p)}
   if(p.spear&&p.bite&&!p.cool)for(const o of this.fish)if(!o.wait&&(o.x-p.x)**2+(o.z-p.z)**2<1.6*1.6){p.cool=1.2;p.spear--;p.energy=Math.min(1,p.energy+FISH);p.fished++;p.fishT=this.t;this.caught++;o.wait=10;this.onfish&&this.onfish(p);break}
   const g=this.dog;if(p.bite&&p.stone&&g&&g.mood!='flee'&&(g.x-p.x)**2+(g.z-p.z)**2<THROW*THROW){p.stone=0;p.cool=.8;p.threwT=this.t;this.throws++;if(this.r()<.8){g.mood='flee';g.t=9}this.onthrow&&this.onthrow(p)}else if(p.bite&&!p.cool){let b=null,m=.75*.75;for(const o of this.items)if(!o.wait&&!(o.k==3&&p.stone)&&!(o.k==4&&(p.stick||p.spear))){const d=(o.x-p.x)**2+(o.z-p.z)**2;if(d<m){m=d;b=o}}if(b){p.cool=1.2;p.ate[b.k]++;p.last=b.k;p.lastT=this.t;p.energy=Math.min(1,p.energy+GIVES[b.k]);if(b.k==2)p.poorly=5;if(b.k==3)p.stone=1;if(b.k==4)p.stick=1;b.wait=14}}
   if(p.energy<=0&&!dead)dead=p}
  this.dogs(dt,walkdog);for(const p of this.people)if(p.energy<=0&&!dead)dead=p;
  for(const o of this.heavy){if(o.wait){o.wait-=dt;if(o.wait<=0){o.wait=0;o.t=0;[o.x,o.z]=this.spot(.9)}continue}const q=this.people.filter(p=>!(p.down>0)&&(p.x-o.x)**2+(p.z-o.z)**2<TWO*TWO);o.t=q.length>1?o.t+dt:0;if(o.t>.5){o.wait=8;this.lifts++;for(const p of q){p.energy=Math.min(1,p.energy+.45);p.lifted=(p.lifted||0)+1;p.liftT=this.t}this.onlift&&this.onlift(o,q)}}
  for(const o of this.fish)if(o.wait){o.wait-=dt;if(o.wait<=0){o.wait=0;Object.assign(o,this.shore())}}
  for(const o of this.items)if(o.wait){o.wait-=dt;if(o.wait<=0){o.wait=0;[o.x,o.z]=this.spot()}}return dead}
}
const solid=p=>{let hit=0;for(const b of BLOCK){const dx=p.x-b[0],dz=p.z-b[1],d=Math.hypot(dx,dz),r=b[2]+.25;if(d<r){p.x=b[0]+dx/d*r;p.z=b[1]+dz/d*r;hit=1}}let k=0;while(inside(p.x,p.z)<.02&&k++<20){p.x*=.99;p.z*=.99;hit=1}p.hit=hit};
const simple=(p,dt)=>{p.v+=(p.want-p.v)*Math.min(1,dt*2.5);p.dir+=p.turn*dt;p.x+=Math.cos(p.dir)*p.v*dt;p.z+=Math.sin(p.dir)*p.v*dt};
// the mind: senses and six memory cells it may use as it likes -> how fast, which way to turn, whether to put what is near in the mouth
class Mind{constructor(W,off=0){this.W=W;this.off=off;this.I=new Float64Array(SEES);this.h=new Float64Array(HID);this.keep=new Float64Array(KEEPS)}
 think(w,p){const{I,h,W}=this;w.sense(p,I);for(let i=0;i<KEEPS;i++)I[SEES-KEEPS+i]=this.keep[i];let k=this.off;for(let i=0;i<HID;i++){let s=W[k++];for(let j=0;j<SEES;j++)s+=W[k++]*I[j];h[i]=Math.tanh(s)}const o=[];for(let a=0;a<ACTS;a++){let s=W[k++];for(let i=0;i<HID;i++)s+=W[k++]*h[i];o[a]=s}p.want=.05+2.2/(1+Math.exp(-o[0]));p.turn=2.2*Math.tanh(o[1]);p.bite=o[2]>0?1:0;let v=-1;for(let i=0;i<4;i++)if(o[3+i]>.5&&(v<0||o[3+i]>o[3+v]))v=i;if(v<0)p.said=w.t-p.saidT<1.5?p.said:-1;else if(v!=p.said||w.t-p.saidT>=1.5){p.said=v;p.saidT=w.t;w.talk&&w.talk(p,v)}for(let i=0;i<KEEPS;i++)this.keep[i]+=.3*(Math.tanh(o[7+i])-this.keep[i])}}
const api={World,Mind,SIZE,NAMES,KIND,SOUND,SIGHT,FEEL,TWO,HID,SEES,KEEPS,ACTS,BITE,THROW,GIVES,height,inside,free,ROCK,PALM,PILE,BACK,RX,RZ,simple,DAY};if(typeof module!="undefined"&&module.exports)module.exports=api;else root.WORLD=api})(typeof window=="undefined"?globalThis:window);
