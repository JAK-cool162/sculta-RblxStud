#!/usr/bin/env python3
"""Report z-fighting in a .glb: faces from different parts that lie in the same plane and overlap.

Usage: python3 check_zfight.py car.glb [more.glb ...]
A "visible z-fight" is two coplanar overlapping faces that can both be seen (same facing, or a double-sided
material). A "back-to-back contact" faces opposite ways and is buried inside the solids.
Needs numpy. Exits 1 if any coincident face of either kind is found.
"""
import json, struct, sys, numpy as np
def load(path):
    b=open(path,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n])
    off=20+n; bl=struct.unpack('<I',b[off:off+4])[0]; bin_=b[off+8:off+8+bl]
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]
        dt={5126:np.float32,5125:np.uint32,5123:np.uint16}[a['componentType']]
        k={'VEC3':3,'SCALAR':1}[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(bin_,dt,a['count']*k,o).reshape(-1,k) if k>1 else np.frombuffer(bin_,dt,a['count'],o)
    parts=[]
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        t=np.array(nd.get('translation',[0,0,0]))
        assert 'rotation' not in nd and 'scale' not in nd
        for pr in j['meshes'][nd['mesh']]['primitives']:
            P=acc(pr['attributes']['POSITION']).astype(float)+t; I=acc(pr['indices']).reshape(-1,3)
            ds=j['materials'][pr['material']].get('doubleSided',False)
            parts.append((nd['name'],P[I],ds))
    return parts
def inside(p,a,b,c,eps=1e-6):
    cr=lambda u,v: u[0]*v[1]-u[1]*v[0]
    d1=cr(b-a,p-a); d2=cr(c-b,p-b); d3=cr(a-c,p-c)
    return (d1>eps and d2>eps and d3>eps) or (d1<-eps and d2<-eps and d3<-eps)
def check(path):
    parts=load(path); groups={}
    for name,T,ds in parts:
        N=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); L=np.linalg.norm(N,axis=1); ok=L>1e-12
        groups.setdefault(name,[]).append((T[ok],N[ok]/L[ok,None],ds))
    names=list(groups); same=[]; back=[]
    W=[(1/3,1/3,1/3),(0.6,0.2,0.2),(0.2,0.6,0.2),(0.2,0.2,0.6)]
    for i in range(len(names)):
        for k in range(i+1,len(names)):
            for Ta,Na,dsa in groups[names[i]]:
                for Tb,Nb,dsb in groups[names[k]]:
                    lo=np.maximum(Ta.min(1)[:,None],Tb.min(1)[None]); hi=np.minimum(Ta.max(1)[:,None],Tb.max(1)[None])
                    cand=np.argwhere(np.all(lo<=hi+1e-5,axis=2))
                    for a,c in cand:
                        d=Na[a]@Nb[c]
                        if abs(d)<0.9999: continue
                        if np.abs((Tb[c]-Ta[a,0])@Na[a]).max()>1e-4 or np.abs((Ta[a]-Tb[c,0])@Nb[c]).max()>1e-4: continue
                        n=Na[a]; ax=np.argmax(abs(n)); keep=[q for q in range(3) if q!=ax]
                        A=Ta[a][:,keep]; B=Tb[c][:,keep]
                        hit=any(inside(np.array(w)@A,*B) for w in W) or any(inside(np.array(w)@B,*A) for w in W)
                        if hit:
                            rec=(names[i],names[k],tuple(np.round(Ta[a].mean(0),3)))
                            (same if d>0 or dsa or dsb else back).append(rec)
    return same,back
bad=0
for p in sys.argv[1:]:
    s,b=check(p); bad+=len(s)+len(b)
    print(f'{p}: visible z-fight overlaps={len(s)}  hidden back-to-back contacts={len(b)}')
    pairs={}
    for r in s: pairs[(r[0],r[1])]=pairs.get((r[0],r[1]),0)+1
    for k,v in pairs.items(): print('   FIGHT',k,v)
sys.exit(1 if bad else 0)
