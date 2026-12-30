// One right straight, keyed by hand. The fists and feet are placed, the blocks follow; feet that are down stay down
const fs=require("fs"),FPS=60,LEN=2.6,LOOPS=3;
// yaw + = right shoulder forward. arms: [direction, how far the block floats off the shoulder]. feet: where the sole is
const stance={p:[0,2.72,0],yaw:-.55,lean:.1,roll:0,hy:0,hp:.05,R:[[-.38,.42,-.82],0],L:[[.12,.30,-.95],0],r:[.95,0,1.15],l:[-.75,0,-1.0]};
const k=(o)=>({...stance,...o});
const down=k({p:[0,2.60,.04]}),
 wind=k({p:[.22,2.42,.62],yaw:-1.22,lean:-.04,roll:-.10,hp:.0,R:[[.42,-.30,.86],.05],L:[[.02,.16,-.98],.1]}),
 wind2=k({p:[.25,2.36,.72],yaw:-1.34,lean:-.06,roll:-.12,hp:.0,R:[[.46,-.24,.86],.10],L:[[.04,.18,-.98],.12]}),
 mid=k({p:[-.02,2.38,-.55],yaw:-.1,lean:.16,roll:0,R:[[.05,.02,-1],.35],L:[[-.40,-.15,-.9],0],l:[-.8,.28,-1.75]}),
 hit=k({p:[-.18,2.30,-1.55],yaw:.98,lean:.24,roll:.06,hp:.1,R:[[-.10,.10,-1],.95],L:[[-.45,-.35,.80],0],l:[-.85,0,-2.55],r:[.85,0,.75]}),
 sit=k({p:[-.18,2.26,-1.62],yaw:1.04,lean:.26,roll:.06,hp:.1,R:[[-.10,.09,-1],.42],L:[[-.48,-.38,.78],0],l:[-.85,0,-2.55],r:[.85,0,.75]}),
 pull=k({p:[-.08,2.55,-.85],yaw:.05,lean:.12,R:[[-.25,.30,-.9],0],L:[[-.1,.1,-1],0],l:[-.8,.22,-1.7],r:[.9,0,.95]});
const io=x=>x*x*(3-2*x),out=x=>1-(1-x)**3,lin=x=>x,inn=x=>x*x;
// [time, pose, how it gets there]. The same pose twice = truly still
const K=[[0,stance],[.22,down,io],[.42,stance,io],[.74,wind,io],[1.00,wind2,lin],[1.04,mid,inn],[1.08,hit,lin],[1.18,sit,out],[1.62,sit],[1.80,pull,io],[2.02,k({p:[0,2.62,.06]}),out],[2.20,stance,io],[LEN,stance]];
const mix=(a,b,t)=>typeof a=="number"?a+(b-a)*t:Array.isArray(a)?a.map((x,i)=>mix(x,b[i],t)):Object.fromEntries(Object.keys(a).map(q=>[q,mix(a[q],b[q],t)]));
const at=t=>{let i=K.length-2;while(i>0&&K[i][0]>t+1e-6)i--;const[A,p]=K[i],[B,q,e]=K[i+1];return p===q?p:mix(p,q,(e||lin)(Math.min(1,(t-A)/(B-A))))};
const mul=(a,b)=>a.map(r=>b[0].map((_,j)=>r.reduce((s,x,i)=>s+x*b[i][j],0))),ap=(m,v)=>m.map(r=>r[0]*v[0]+r[1]*v[1]+r[2]*v[2]),add=(a,b,s=1)=>a.map((x,i)=>x+b[i]*s),unit=v=>{const l=Math.hypot(...v)||1;return v.map(x=>x/l)},cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const RY=a=>[[Math.cos(a),0,Math.sin(a)],[0,1,0],[-Math.sin(a),0,Math.cos(a)]],RX=a=>[[1,0,0],[0,Math.cos(a),-Math.sin(a)],[0,Math.sin(a),Math.cos(a)]],RZ=a=>[[Math.cos(a),-Math.sin(a),0],[Math.sin(a),Math.cos(a),0],[0,0,1]];
const along=(dir,side)=>{const y=unit(dir).map(x=>-x);let x=add(side,y,-(side[0]*y[0]+side[1]*y[1]+side[2]*y[2]));x=unit(x);const z=cr(x,y);return[0,1,2].map(i=>[x[i],y[i],z[i]])};
function blocks(s){const T=mul(RY(s.yaw),mul(RX(-s.lean),RZ(s.roll))),C=[s.p],R=[T],S=[];
 const H=mul(RY(s.hy+s.yaw*.12),RX(-s.hp-s.lean*.4));R.push(H);C.push(add(add(s.p,ap(T,[0,1,0])),ap(H,[0,.62,0])));
 for(const[n,x]of[["R",1.52],["L",-1.52]]){const d=unit(s[n][0]),o=add(s.p,ap(T,[x,.72,0])),M=along(d,ap(T,[1,0,0]));C.push(add(o,d,.72+s[n][1]));R.push(M)}
 for(const[n,x]of[["r",.5],["l",-.5]]){const hip=add(s.p,ap(T,[x,-.95,0])),f=s[n],turn=RY(s.yaw*.45+(n=="r"?-.25:.1)),d=unit(add(f,hip,-1)),M=along(d,ap(turn,[1,0,0]));C.push(add(f,d,-1));C[C.length-1][1]+=.15;R.push(M);S.push([f,turn])}
 for(const[f,m]of S){C.push(f);R.push(m)}  // boots stay flat
 return{C,R:R.map(m=>m.flat())}}
function cam(t){const a=x=>Math.max(0,Math.min(1,x)),z=t<1.04?0:t<1.12?out(a((t-1.04)/.08)):t<1.62?1:1-io(a((t-1.62)/.6)),e=mix([7.6,3.9,-7.4],[7.0,3.3,-8.2],z),g=mix([.1,2.75,-.75],[.0,2.75,-1.75],z),b=unit(add(e,g,-1)),r=unit(cr([0,1,0],b)),u=cr(b,r);return{e,R:[0,1,2].flatMap(i=>[r[i],u[i],b[i]])}}
const f=[],one=Math.round(LEN*FPS);for(let i=0;i<one*LOOPS;i++){const t=(i%one)/FPS,s=at(t),b=blocks(s),c=cam(t),o={...c,B:[b]},h=(t-1.08)/.2;
 if(h>=0&&h<1){const d=unit(s.R[0]),tip=add(b.C[2],d,1.25);o.G=[[...add(tip,d,.5*h),...d,.45+2.1*out(h),.9-.62*h]]}f.push(o)}
fs.writeFileSync(__dirname+"/poses.json",JSON.stringify({F:760,tile:4,fps:FPS,hits:[...Array(LOOPS).keys()].map(i=>i*LEN+1.08),len:f.length/FPS,f}));
// shaking check: in a still hold nothing may move, and feet on the floor may not slide
let still=0,slide=0;for(let i=1;i<one;i++){const t0=(i-1)/FPS,t=i/FPS,A=f[i-1].B[0],B=f[i].B[0],m=Math.max(...A.C.flatMap((c,j)=>c.map((x,q)=>Math.abs(x-B.C[j][q]))));if((t0>=1.185&&t<1.615)||t0>=2.2)still=Math.max(still,m)
 for(const n of["r","l"]){const p=at(t0)[n],q=at(t)[n];if(p[1]<.001&&q[1]<.001&&n=="l")slide=Math.max(slide,Math.hypot(p[0]-q[0],p[2]-q[2]))}}
console.log("frames",f.length,"moves during holds",still,"front foot slide",slide);
