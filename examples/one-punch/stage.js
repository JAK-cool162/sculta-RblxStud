// One frame: floor, boxer, ring
(function(root){
const M=(R,p,s=[1,1,1])=>new Float32Array([R[0]*s[0],R[3]*s[0],R[6]*s[0],0,R[1]*s[1],R[4]*s[1],R[7]*s[1],0,R[2]*s[2],R[5]*s[2],R[8]*s[2],0,...p,1]),I=[1,0,0,0,1,0,0,0,1],unit=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l)},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const up=n=>{n=unit(n);const x=unit(cross([0,1,0],n)),z=cross(x,n);return[x[0],n[0],z[0],x[1],n[1],z[1],x[2],n[2],z[2]]};
const SKIN=[.93,.70,.50],RED=[.88,.20,.20],INK=[.13,.14,.18],TEAL=[.13,.58,.62],WHITE=[.92,.91,.88],ARM=[["arm",SKIN],["glove",RED],["cuff",WHITE]],LEG=[["leg",SKIN],["hem",TEAL]],BOOT=[["boot",INK]];
const RIG=[[["torso",SKIN],["shorts",TEAL]],[["head",SKIN],["band",RED],["eye_r",INK],["eye_l",INK]],ARM,ARM,LEG,LEG,BOOT,BOOT];
function scene(d){const t=DATA.tile,L=[{part:"floor",M:M(I,[0,0,0],[40*t,1,40*t]),mode:4,tint:[0,1,1]}],B=[];
 for(const b of d.B)RIG.forEach((ps,k)=>{for(const[p,c]of ps)L.push({part:p,M:M(b.R[k],b.C[k]),mode:0,tint:c});if(k<6)B.push(...b.C[k],k?1.2:1.7)});
 for(const r of d.G||[])L.push({part:"ring",M:M(up(r.slice(3,6)),r.slice(0,3),[r[6],r[6],r[6]]),mode:6,tint:[r[7],r[7],r[7]]});
 return{cam:{R:d.R,p:d.e,F:DATA.F,W:1024,H:576,cx:512,cy:288},list:L,tile:t,bodies:B}}
let D;root.Film={start(w,h){D=new Draw(w,h,MODELS)},frame(i,n=6,q=.95){return D.frame(scene(DATA.f[i]),n).toDataURL("image/jpeg",q)}};
})(window);
