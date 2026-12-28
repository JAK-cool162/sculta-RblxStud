// Runs sculta on the model files and packs every part (position, sharp normal, smooth normal, colour) into models.json
const{execFileSync}=require("child_process"),fs=require("fs"),os=require("os"),path=require("path");
const S=process.env.SCULTA||path.join(__dirname,"../../target/release/sculta"),tmp=fs.mkdtempSync(path.join(os.tmpdir(),"bet")),out={};
function read(file){
  const b=fs.readFileSync(file),jl=b.readUInt32LE(12),g=JSON.parse(b.subarray(20,20+jl)),bin=b.subarray(28+jl),R={};
  const acc=i=>{const a=g.accessors[i],v=g.bufferViews[a.bufferView],o=(v.byteOffset||0)+(a.byteOffset||0),n={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type],T={5126:["readFloatLE",4],5125:["readUInt32LE",4],5123:["readUInt16LE",2],5121:["readUInt8",1]}[a.componentType],st=v.byteStride||n*T[1],r=[];for(let k=0;k<a.count;k++)for(let c=0;c<n;c++)r.push(bin[T[0]](o+k*st+c*T[1]));return r};
  for(const n of g.nodes||[]){if(n.mesh==null)continue;const t=n.translation||[0,0,0],P=[],I=[],C=[];
    for(const p of g.meshes[n.mesh].primitives){const v=acc(p.attributes.POSITION),ix=p.indices!=null?acc(p.indices):Array.from({length:v.length/3},(_,i)=>i),b0=P.length/3,c=(g.materials?.[p.material]?.pbrMetallicRoughness?.baseColorFactor||[.5,.5,.5]).slice(0,3).map(x=>Math.pow(x,1/2.2));
      for(let i=0;i<v.length;i+=3){P.push(v[i]+t[0],v[i+1]+t[1],v[i+2]+t[2]);C.push(...c)}for(const i of ix)I.push(b0+i)}
    R[n.name]={P,I,C}}
  return R}
// a torso has to bend, so it needs corners along the way: halve every long edge until none is left
function dice(m,lim){for(let go=1;go;){go=0;const P=m.P,C=m.C,I=[],E=new Map(),mid=(a,b)=>{const k=[0,1,2].map(c=>Math.round((P[a*3+c]+P[b*3+c])*5e3)).join();if(!E.has(k)){E.set(k,P.length/3);for(let c=0;c<3;c++)P.push((P[a*3+c]+P[b*3+c])/2);for(let c=0;c<3;c++)C.push(C[a*3+c])}return E.get(k)},long=(a,b)=>Math.abs(P[a*3+1]-P[b*3+1])>lim;for(let i=0;i<m.I.length;i+=3){let t=m.I.slice(i,i+3);const e=[0,1,2].filter(k=>long(t[k],t[(k+1)%3]));if(!e.length){I.push(...t);continue}go=1;if(e.length==3){const[a,b,c]=t,x=mid(a,b),y=mid(b,c),z=mid(c,a);I.push(a,x,z,x,b,y,z,y,c,x,y,z)}else if(e.length==1){const k=e[0],a=t[k],b=t[(k+1)%3],c=t[(k+2)%3],x=mid(a,b);I.push(a,x,c,x,b,c)}else{const k=[0,1,2].find(q=>!e.includes(q)),a=t[k],b=t[(k+1)%3],c=t[(k+2)%3],x=mid(b,c),y=mid(c,a);I.push(a,b,x,a,x,y,y,x,c)}}m.I=I}return m}
const BEND=/^(torso[AE]|heart|bar|cube[TLR]|cloudE|hemE)$/;
function finish(name,m,sharp){if(BEND.test(name))m=dice(m,.26);
  const M=new Map(),P=[],C=[],map=[];
  for(let i=0;i<m.P.length/3;i++){const k=[0,1,2].map(c=>Math.round(m.P[i*3+c]*1e4)).join();if(!M.has(k)){M.set(k,P.length/3);P.push(...m.P.slice(i*3,i*3+3));C.push(...m.C.slice(i*3,i*3+3))}map.push(M.get(k))}
  const T=[];for(let i=0;i<m.I.length;i+=3){const t=[0,1,2].map(k=>map[m.I[i+k]]);if(t[0]!=t[1]&&t[1]!=t[2]&&t[0]!=t[2])T.push(t)}
  const at=Array.from({length:P.length/3},()=>[]),F=T.map((t,j)=>{const[a,b,c]=t.map(v=>P.slice(v*3,v*3+3)),u=b.map((x,k)=>x-a[k]),v=c.map((x,k)=>x-a[k]),n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],l=Math.hypot(...n)||1e-9;t.forEach(q=>at[q].push(j));return[n.map(x=>x/l),l]});
  const cs=Math.cos(sharp*Math.PI/180),oP=[],oN=[],oM=[],oC=[],oI=[],K=new Map(),un=n=>{const l=Math.hypot(...n)||1;return n.map(x=>x/l)};
  // the outline normal: every distinct face direction at a corner counts once, so box corners stay whole
  const sm=at.map(L=>{const s=[0,0,0],seen=[];for(const u of L){const n=F[u][0];if(seen.some(q=>q[0]*n[0]+q[1]*n[1]+q[2]*n[2]>.95))continue;seen.push(n);n.forEach((x,k)=>s[k]+=x)}return un(s)});
  T.forEach((t,j)=>t.forEach(v=>{const n=[0,0,0];for(const u of at[v]){const d=F[u][0].reduce((s,x,k)=>s+x*F[j][0][k],0);if(d>=cs)F[u][0].forEach((x,k)=>n[k]+=x*F[u][1])}const q=un(n),key=v+"|"+q.map(x=>Math.round(x*40));let id=K.get(key);if(id==null){id=oP.length/3;K.set(key,id);oP.push(...P.slice(v*3,v*3+3));oN.push(...q);oM.push(...sm[v]);oC.push(...C.slice(v*3,v*3+3))}oI.push(id)}));
  const b=a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength).toString("base64");
  out[name]={p:b(Float32Array.from(oP)),n:b(Int8Array.from(oN,x=>Math.round(x*127))),m:b(Int8Array.from(oM,x=>Math.round(x*127))),c:b(Uint8Array.from(oC,x=>Math.max(0,Math.min(255,Math.round(x*255))))),i:b(Uint32Array.from(oI))};
  return T.length}
let n=0;for(const f of["hero","beasts","props","faces","room"]){const o=path.join(tmp,f+".glb");execFileSync(S,["eval","--scene","--out",o,path.join(__dirname,"models",f+".sculta")]);const R=read(o);for(const k in R)n+=finish(k,R[k],/^(puff|ball|sail|worm|drag)/.test(k)?80:k=="hair"?25:40)}
fs.writeFileSync(__dirname+"/models.json",JSON.stringify(out));fs.rmSync(tmp,{recursive:true});console.log(Object.keys(out).length,"parts",n,"faces",(fs.statSync(__dirname+"/models.json").size/1e6).toFixed(1),"MB");
