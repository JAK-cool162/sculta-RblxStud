// Puts the cast on the floor for one frame of the film. DATA (poses.json) says where the camera and the three blocks are
(function(root){
const I=[1,0,0, 0,1,0, 0,0,1],mm=(a,b)=>{const o=[];for(let r=0;r<3;r++)for(let c=0;c<3;c++)o.push(a[r*3]*b[c]+a[r*3+1]*b[3+c]+a[r*3+2]*b[6+c]);return o},mv=(a,v)=>[0,1,2].map(r=>a[r*3]*v[0]+a[r*3+1]*v[1]+a[r*3+2]*v[2]);
const rx=a=>[1,0,0, 0,Math.cos(a),-Math.sin(a), 0,Math.sin(a),Math.cos(a)],ry=a=>[Math.cos(a),0,Math.sin(a), 0,1,0, -Math.sin(a),0,Math.cos(a)],rz=a=>[Math.cos(a),-Math.sin(a),0, Math.sin(a),Math.cos(a),0, 0,0,1];
const M=(R,p,s=[1,1,1])=>new Float32Array([R[0]*s[0],R[3]*s[0],R[6]*s[0],0,R[1]*s[1],R[4]*s[1],R[7]*s[1],0,R[2]*s[2],R[5]*s[2],R[8]*s[2],0,...p,1]);
const FLOOR=1.75,MOTH={p:[-3.63,FLOOR,-2.45],yaw:-1.986,s:.985},NORTH=-1.986;
const HEAD=[.735,.735,.745];
function block(L,C,R,o={}){const[c,a,b]=C;L.push({part:"torso",M:M(R[0],c),mode:1,tex:"big",half:[1,1,.5]});for(const k of[1,2])L.push({part:"limb",M:M(R[k],C[k]),mode:1,tex:"small",half:[.5,1,.5]});const h=o.h||ry(.62),H=mm(R[0],h),n=mv(R[0],[0,1,0]),u=mv(H,[0,1,0]);L.push({part:"head",M:M(H,c.map((v,i)=>v+n[i]*.88+u[i]*.60),[1.02,1.02,1.02]),mode:3,tex:"angry",tint:HEAD})}
function moth(L){const B=ry(MOTH.yaw),s=MOTH.s,at=(R,p,q=[1,1,1])=>M(mm(B,R),mv(B,p.map(v=>v*s)).map((v,i)=>v+MOTH.p[i]),q.map(v=>v*s)),b=(part,tex,x,y,half)=>L.push({part,M:at(I,[x,y,0]),mode:1,tex,half});
 b("torso","shirt",0,3,[1,1,.5]);b("limb","arm",-1.5,3,[.5,1,.5]);b("limb","arm",1.5,3,[.5,1,.5]);b("limb","jeans",-.5,1,[.5,1,.5]);b("limb","jeans",.5,1,[.5,1,.5]);
 L.push({part:"head",M:at(I,[0,4.58,0],[1,1,1]),mode:3,tex:"calm",tint:[.93,.91,.735]});L.push({part:"hair",M:at(I,[0,4.74,.04],[1.04,1.06,1.06])});
 for(const q of[-1,1]){L.push({part:"feather",M:at(mm(rz(-q*.20),ry(q*.25)),[q*.44,5.30,-.05],[1.15*q,1.0,1]),mode:5,tex:"feather"});L.push({part:"wing",M:at(mm(ry(-q*.10),mm(rx(-.17),rz(q*-.02))),[q*-.035,3.92,.56],[1.14*q,1.20,1]),mode:2,tex:"wing",half:[0,-2.7,1.7]})}}
// far figures near the sky line: [turn from the moth's facing, distance, shirt, legs, skin]
const FAR=[[-.277,72,[.80,.68,.25],[.25,.25,.28],[.75,.62,.3]],[-.113,68,[.12,.12,.13],[.12,.12,.13],[.12,.12,.13]],[-.055,68,[.11,.11,.12],[.11,.11,.12],[.13,.12,.12]],[.049,70,[.55,.45,.78],[.35,.22,.35],[.75,.6,.6]],[.094,70,[.62,.62,.65],[.68,.68,.70],[.66,.66,.68]]];
function far(L){for(const[a,d,t,l,k]of FAR){const q=NORTH-a,p=[-9.1-Math.sin(q)*d,FLOOR,-9.8-Math.cos(q)*d],B=ry(NORTH+Math.PI),b=(part,x,y,s,c)=>L.push({part,M:M(B,mv(B,[x,y,0]).map((v,i)=>v+p[i]),s),tint:c,noShadow:1});b("torso",0,3,[1,1,1],t);for(const s of[-1,1]){b("limb",s*1.5,3,[1,1,1],t.map((v,i)=>v*.6+k[i]*.4));b("limb",s*.5,1,[1,1,1],l)}b("head",0,4.6,[1.1,1.1,1.1],k)}}
let look={sun:[.87,1.05,-.46],sunC:[.88,.90,.76],ambC:[.585,.54,.60]};
function scene(d){const L=["floor"].map(part=>({part,M:M(ry(NORTH),[MOTH.p[0],FLOOR,MOTH.p[2]]),mode:4,noShadow:1}));block(L,d.C,d.R,d);moth(L);far(L);const B=ry(NORTH);for(const[r,c]of[[I,[.86,.02,.04]],[ry(-Math.PI/2),[.02,.02,.86]]])L.push({part:"arrow",M:M(mm(B,r),[MOTH.p[0],FLOOR+.06,MOTH.p[2]],[1.27,1.25,1.25]),tint:c,flat:1,noShadow:1});
 return{cam:{yaw:d.c[0],pitch:d.p,p:d.c.slice(1),F:DATA.F,cx:505,cy:286.5},list:L,at:[-2,FLOOR+1.5,-5],r:9.5,...look}}
let D,cv,W,H;const film={start(w,h){W=w;H=h;D=new Draw(w,h,MODELS);D.paint("big",Paint.letters(true));D.paint("small",Paint.letters(false));for(const k of["shirt","arm","jeans","wing","feather"])D.paint(k,Paint[k]());for(const k of["angry","calm"])D.paint(k,Paint.face(k));cv=document.createElement("canvas");cv.width=w;cv.height=h},
 frame(i,n=6,q=.95,raw=0){const d=DATA.f[i],g=D.frame(scene(d),n),x=cv.getContext("2d");x.setTransform(1,0,0,1,0,0);x.drawImage(g,0,0);if(!raw){x.setTransform(W/1024,0,0,H/576,0,0);x.save();x.beginPath();x.rect(1.2,57.5,1008.4,458.3);x.clip();Pets.draw(x,i+1);x.restore();Screen.draw(x,{yaw:d.c[0]-NORTH,pitch:d.p},i+1)}return cv.toDataURL("image/jpeg",q)},look:o=>Object.assign(look,o)};
root.Film=film;
})(window);
