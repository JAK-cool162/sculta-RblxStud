// Bodies with weight, joints and muscles, seen from the side (forward and up; keeping balance sideways is held for them). No library.
// Solved the usual way for games: speeds change with gravity, then joints, muscles and ground push back until they agree, 240 times a second.
(function(root){
const DT=1/240,G=9.81,ITER=8;
// kind: links [mass, half-turn weight (inertia), standing x, y of its middle], joints [parent, child, x, y, min, max, strongest torque, stiffness, damping, reach], touch [link, x, y]
// people: weights and lengths from body measurement tables (Winter) for 1.75 m and 70 kg
const human=()=>{const an=.07,sh=.43,th=.43,hip=an+sh+th,L=[[47.4,3.2,0,hip+.315]],J=[],C=[[0,.05,hip+.8],[0,-.1,hip],[0,.0,hip+.35]],S=[];
 for(let s=0;s<2;s++){const k=L.length;L.push([7,.13,0,hip-.433*th],[3.3,.062,0,an+sh*.567],[1.05,.0065,.05,.035]);J.push([0,k,0,hip,-.6,1.9,160,320,22,.85],[k,k+1,0,an+sh,-2.4,0,160,260,16,1.0],[k+1,k+2,0,an,-.7,.45,120,220,10,.45]);C.push([k+2,-.07,0],[k+2,.19,0],[k,0,an+sh])}
 return{name:"human",L,J,C,feet:[[3,4],[6,7]],hip,high:hip}};
// a lean dog of 24 kg, 58 cm at the shoulder (sizes as in models/dog.sculta); legs in the order near front, near back, far front, far back
const dog=()=>{const S=.44,Y=S+.12,L=[[18,.62,.03,Y-.06]],J=[],C=[[0,.42,Y+.1],[0,-.33,Y-.12],[0,.05,Y-.17]];for(let s=0;s<2;s++)for(const f of[1,-1]){const k=L.length,x=.27*f;L.push([.95,.0045,x,S-.09],[.5,.0025,x,S-.29]);J.push([0,k,x,S,-1.1,1.1,55,90,5,.8],f>0?[k,k+1,x,S-.2,0,1.9,45,80,4,.9]:[k,k+1,x,S-.2,-1.9,.0,45,80,4,.9]);C.push([k+1,x+.02,.0],[k,x,S-.2])}
 return{name:"dog",L,J,C,feet:[[3],[5],[7],[9]],hip:Y,high:Y,speeds:[0,.8,1.6,2.6],low:.68,beat:v=>1.3+.45*v,
  // the trot is given as a start, as animals have it in the spine: diagonal legs swing together, the knee bends on the way forward; the brain adds to it
  own:(j,ph,v)=>{const leg=j>>1,f=leg%2==0,far=leg>1,p=ph+((leg==0||leg==3)?0:Math.PI),A=Math.min(.42,.16+.12*v);if(v<.05)return j%2?(f?.12:-.12):(f?-.06:.06);const up=Math.max(0,Math.cos(p));return j%2?(f?1:-1)*(.12+.75*up*Math.min(1,.5+v*.3)):A*Math.sin(p)+(f?-.05:.05)-(f?.25:-.25)*up*.5}}};
class Body{
 constructor(def){this.def=def;const n=this.n=def.L.length,m=this.m=def.J.length,c=this.c=def.C.length;this.im=def.L.map(l=>1/l[0]);this.ii=def.L.map(l=>1/l[1]);for(const k of["x","y","a","vx","vy","w"])this[k]=new Float64Array(n);
  this.A=def.J.map(([p,q,x,y])=>[x-def.L[p][2],y-def.L[p][3],x-def.L[q][2],y-def.L[q][3]]);this.P=def.C.map(([l,x,y])=>[x-def.L[l][2],y-def.L[l][3]]);this.jx=new Float64Array(m);this.jy=new Float64Array(m);this.mt=new Float64Array(m);this.lt=new Float64Array(m);this.cn=new Float64Array(c);this.cf=new Float64Array(c);this.target=new Float64Array(m);this.on=new Uint8Array(c);this.work=0;this.R=new Float64Array(m*12);this.Q=new Float64Array(c*8);this.stand(0,0)}
 stand(x,y){for(let i=0;i<this.n;i++){this.x[i]=x+this.def.L[i][2];this.y[i]=y+this.def.L[i][3];this.a[i]=this.vx[i]=this.vy[i]=this.w[i]=0}for(const k of["jx","jy","mt","lt","cn","cf","target","on"])this[k].fill(0)}
 angle(j){const[p,q]=this.def.J[j];return this.a[q]-this.a[p]}
 spin(j){const[p,q]=this.def.J[j];return this.w[q]-this.w[p]}
 // ground(x) -> height; mu: grip
 step(ground,mu=.9){const{n,m,c,im,ii,x,y,a,vx,vy,w,R,Q}=this,J=this.def.J,C=this.def.C;for(let i=0;i<n;i++)vy[i]-=G*DT;
  for(let j=0;j<m;j++){const[p,q,,,lo,hi,T,kp,kd]=J[j],A=this.A[j],cp=Math.cos(a[p]),sp=Math.sin(a[p]),cq=Math.cos(a[q]),sq=Math.sin(a[q]),r=j*12,ax=cp*A[0]-sp*A[1],ay=sp*A[0]+cp*A[1],bx=cq*A[2]-sq*A[3],by=sq*A[2]+cq*A[3],k11=im[p]+im[q]+ii[p]*ay*ay+ii[q]*by*by,k12=-ii[p]*ax*ay-ii[q]*bx*by,k22=im[p]+im[q]+ii[p]*ax*ax+ii[q]*bx*bx,d=1/(k11*k22-k12*k12);
   R[r]=ax;R[r+1]=ay;R[r+2]=bx;R[r+3]=by;R[r+4]=k22*d;R[r+5]=-k12*d;R[r+6]=k11*d;R[r+7]=(x[q]+bx-x[p]-ax)*.25/DT;R[r+8]=(y[q]+by-y[p]-ay)*.25/DT;
   const an=a[q]-a[p],g=1/(DT*(kd+DT*kp));R[r+9]=(an-this.target[j])*DT*kp*g;R[r+10]=g;R[r+11]=an<lo?1:an>hi?2:0;
   const ix=this.jx[j],iy=this.jy[j],t=this.mt[j];vx[p]-=im[p]*ix;vy[p]-=im[p]*iy;w[p]-=ii[p]*(ax*iy-ay*ix+t);vx[q]+=im[q]*ix;vy[q]+=im[q]*iy;w[q]+=ii[q]*(bx*iy-by*ix+t);this.lt[j]=0}
  for(let k=0;k<c;k++){const l=C[k][0],P=this.P[k],cs=Math.cos(a[l]),sn=Math.sin(a[l]),rx=cs*P[0]-sn*P[1],ry=sn*P[0]+cs*P[1],gx=x[l]+rx,h=ground(gx),dep=y[l]+ry-h,q=k*8;this.on[k]=dep<.004?1:0;if(dep>.02){Q[q]=0;this.cn[k]=this.cf[k]=0;continue}
   const s=(ground(gx+.02)-h)/.02,e=1/Math.sqrt(1+s*s),nx=-s*e,ny=e,rn=rx*ny-ry*nx,rt=rx*nx+ry*ny;Q[q]=1;Q[q+1]=nx;Q[q+2]=ny;Q[q+3]=rn;Q[q+4]=rt;Q[q+5]=1/(im[l]+ii[l]*rn*rn);Q[q+6]=1/(im[l]+ii[l]*rt*rt);Q[q+7]=dep>0?dep/DT:Math.max(-1.5,(dep+.003<0?dep+.003:0)*.2/DT);
   const N=this.cn[k],F=this.cf[k];vx[l]+=im[l]*(nx*N+ny*F);vy[l]+=im[l]*(ny*N-nx*F);w[l]+=ii[l]*(rn*N-rt*F)}
  for(let it=0;it<ITER;it++){
   for(let j=0;j<m;j++){const p=J[j][0],q=J[j][1],r=j*12,mx=J[j][6]*DT,s=ii[p]+ii[q];let e=-(w[q]-w[p]+R[r+9]+R[r+10]*this.mt[j])/(s+R[r+10]),o=this.mt[j];this.mt[j]=Math.max(-mx,Math.min(mx,o+e));e=this.mt[j]-o;w[p]-=ii[p]*e;w[q]+=ii[q]*e;
    if(R[r+11]){const an=a[q]-a[p],lo=R[r+11]==1,C0=lo?an-J[j][4]:an-J[j][5];e=-(w[q]-w[p]+C0*.2/DT)/s;o=this.lt[j];this.lt[j]=lo?Math.max(0,o+e):Math.min(0,o+e);e=this.lt[j]-o;w[p]-=ii[p]*e;w[q]+=ii[q]*e}
    const ax=R[r],ay=R[r+1],bx=R[r+2],by=R[r+3],ux=vx[q]-w[q]*by-vx[p]+w[p]*ay+R[r+7],uy=vy[q]+w[q]*bx-vy[p]-w[p]*ax+R[r+8],ix=-(R[r+4]*ux+R[r+5]*uy),iy=-(R[r+5]*ux+R[r+6]*uy);this.jx[j]+=ix;this.jy[j]+=iy;vx[p]-=im[p]*ix;vy[p]-=im[p]*iy;w[p]-=ii[p]*(ax*iy-ay*ix);vx[q]+=im[q]*ix;vy[q]+=im[q]*iy;w[q]+=ii[q]*(bx*iy-by*ix)}
   for(let k=0;k<c;k++){const q=k*8;if(!Q[q])continue;const l=C[k][0],nx=Q[q+1],ny=Q[q+2],rn=Q[q+3],rt=Q[q+4];let e=-(vx[l]*ny-vy[l]*nx-w[l]*rt)*Q[q+6],o=this.cf[k],F=mu*this.cn[k];this.cf[k]=Math.max(-F,Math.min(F,o+e));e=this.cf[k]-o;vx[l]+=im[l]*ny*e;vy[l]-=im[l]*nx*e;w[l]-=ii[l]*rt*e;
    e=-(vx[l]*nx+vy[l]*ny+w[l]*rn+Q[q+7])*Q[q+5];o=this.cn[k];this.cn[k]=Math.max(0,o+e);e=this.cn[k]-o;vx[l]+=im[l]*nx*e;vy[l]+=im[l]*ny*e;w[l]+=ii[l]*rn*e}}
  let W=0;for(let j=0;j<m;j++){const u=this.mt[j]/DT/J[j][6];W+=u*u}this.work+=W*DT;for(let i=0;i<n;i++){x[i]+=vx[i]*DT;y[i]+=vy[i]*DT;a[i]+=w[i]*DT}}
}
// the walking brain: what the body feels -> where every joint should go, 40 times a second. A slow inner beat is given, as animals have
const FEEL=d=>9+2*d.J.length+2*d.feet.length,HID=32;
class Legs{constructor(def,W,off=0){this.def=def;this.ni=FEEL(def);this.no=def.J.length;this.W=W;this.off=off;this.in=new Float64Array(this.ni);this.h=new Float64Array(HID);this.phase=0}
 static size(def){return(FEEL(def)+1)*HID+(HID+1)*def.J.length}
 // speed: how fast it is asked to go (m/s); slope: how steep the ground ahead is
 think(b,speed,ground){const I=this.in,d=this.def,hx=b.x[0],hy=b.y[0];let k=0;const g=ground(hx);I[k++]=b.a[0]*2;I[k++]=b.w[0]*.3;I[k++]=b.vx[0]*.7;I[k++]=b.vy[0]*.7;I[k++]=(hy-g-d.L[0][3])*4;I[k++]=speed;I[k++]=(ground(hx+.5)-g)*2;const go=speed>.05?1:0;I[k++]=Math.sin(this.phase)*go;I[k++]=Math.cos(this.phase)*go;for(let j=0;j<d.J.length;j++){I[k++]=b.angle(j);I[k++]=b.spin(j)*.1}for(const f of d.feet){let o=0;for(const c of f)o+=b.cn[c];I[k++]=o>0?1:-1;I[k++]=(b.x[d.C[f[0]][0]]-hx)*2}
  const{W,ni,no,h}=this;let p=this.off;for(let i=0;i<HID;i++){let s=W[p++];for(let j=0;j<ni;j++)s+=W[p++]*I[j];h[i]=Math.tanh(s)}for(let o=0;o<no;o++){let s=W[p++];for(let i=0;i<HID;i++)s+=W[p++]*h[i];const J=d.J[o];b.target[o]=Math.max(J[4],Math.min(J[5],s*J[9]+(d.own?d.own(o,this.phase,speed):J[5]==0?-.12:0)))}this.phase+=2*Math.PI/40*(d.beat?d.beat(speed):.75+.35*Math.abs(speed))}}
const api={Body,Legs,human,dog,DT,FEEL,HID};if(typeof module!="undefined"&&module.exports)module.exports=api;else root.BODY=api})(typeof window=="undefined"?globalThis:window);
