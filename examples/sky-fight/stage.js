// One frame of the film. DATA (poses.json) says where the camera, the blocks, the balls, the rings and the portals are
(function(root){
const M=(R,p,s=[1,1,1])=>new Float32Array([R[0]*s[0],R[3]*s[0],R[6]*s[0],0,R[1]*s[1],R[4]*s[1],R[7]*s[1],0,R[2]*s[2],R[5]*s[2],R[8]*s[2],0,...p,1]),I=[1,0,0,0,1,0,0,0,1];
const HB=[[1,1,.5],[.6,.6,.6],[.5,1,.5],[.5,1,.5],[.5,1,.5],[.5,1,.5]],unit=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l)},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const DIM=[.85,.85,.85];
// a turn whose up is n
const up=n=>{n=unit(n);const x=unit(cross(Math.abs(n[1])>.9?[1,0,0]:[0,1,0],n)),z=cross(x,n);return[x[0],n[0],z[0],x[1],n[1],z[1],x[2],n[2],z[2]]};
// order of the blocks: torso, head, right arm, left arm, right leg, left leg. None of them is tied to its joint
function rig(L,b,h=1){const{C,R}=b;L.push({part:"torso",M:M(R[0],C[0]),mode:1,tex:"big",tint:DIM,half:HB[0]},{part:"head",M:M(R[1],C[1]),mode:3,tex:"face",tint:[.60*h,.605*h,.61*h]});for(let k=2;k<6;k++)L.push({part:"limb",M:M(R[k],C[k]),mode:1,tex:"small",tint:DIM,half:HB[k]})}
function scene(d){const t=DATA.tile,L=[],B=[];if(!d.nf)L.push({part:"floor",M:M(I,[-2.5*t,0,3.5*t],[48.5*t,1,48.5*t]),mode:4,back:d.bk||0,tint:[d.bk?0:1,d.fg||1,1]});
 for(const s of d.S||[])L.push({part:"ball",M:M(s[4]?s.slice(4):I,s.slice(0,3),[s[3],s[3],s[3]]),mode:Math.hypot(s[0]-d.e[0],s[1]-d.e[1],s[2]-d.e[2])<s[3]?7:5});
 for(const r of d.G||[])L.push({part:"ring",M:M(up(r.slice(3,6)),r.slice(0,3),[r[6],r[6],r[6]]),mode:6,tint:[.76,.765,.765]});
 for(const r of d.D||[])L.push({part:"disc",M:M(up(r.slice(3,6)),r.slice(0,3),[r[6],r[6],r[6]]),mode:6,tint:r[7]?[r[7],r[7],r[7]]:[.62,.625,.625]});
 for(const b of d.B||[]){rig(L,b,d.hb||1);if(!d.nf)b.C.forEach((c,k)=>B.push(...c,k?1.25:1.7))}
 return{cam:{R:d.R,p:d.e,F:DATA.F,W:902,H:508,cx:451,cy:254},list:L,tile:t,bodies:B}}
let D,cv,W,H;const film={start(w,h){W=w;H=h;D=new Draw(w,h,MODELS);D.paint("big",Paint.letters(true));D.paint("small",Paint.letters(false));D.paint("face",Paint.face());cv=document.createElement("canvas");cv.width=w;cv.height=h},
 frame(i,n=6,q=.95){const g=D.frame(scene(DATA.f[i]),n),x=cv.getContext("2d");x.setTransform(1,0,0,1,0,0);x.drawImage(g,0,0);x.setTransform(W/902,0,0,W/902,0,0);
  // the mouse arrow, forgotten in the picture
  x.fillStyle="#fff";x.strokeStyle="#222";x.lineWidth=.7;x.beginPath();[[0,0],[0,8.2],[2,6.5],[3.3,9.4],[4.6,8.8],[3.4,6],[6,5.8]].forEach((p,k)=>x[k?"lineTo":"moveTo"](767+p[0],305+p[1]));x.closePath();x.fill();x.stroke();return cv.toDataURL("image/jpeg",q)}};
root.Film=film;
})(window);
