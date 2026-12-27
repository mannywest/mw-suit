# stepL: fair the upper back (shoulder dents, crease) by sliding cloth onto one smooth surface. No triangles added or removed.
# run: python3 scripts/base_backsmooth.py in.glb out.glb
import sys,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy import sparse
from scipy.sparse.linalg import spsolve
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
g=GLTF2().load(sys.argv[1]);blob=bytearray(g.binary_blob())
CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
prim=[p for m in g.meshes if m.name=='Jacket' for p in m.primitives if g.materials[p.material].name=='Jacket_Wool'][0]
A=prim.attributes
def acc(i,n): return _read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
P=acc(A.POSITION,3).astype(float);N=acc(A.NORMAL,3).astype(float);F=acc(prim.indices,1).astype(int).reshape(-1,3)
U0=acc(A.TEXCOORD_0,2).astype(float);U1=acc(A.TEXCOORD_1,2).astype(float)
# first cut the long thin stitching triangles on the upper back into short ones, so they can follow the curve
for it in range(8):
    T=P[F];c=T.mean(1)
    reg=(T[:,:,2].max(1)<-.06)&(T[:,:,1].max(1)<1.40)&(T[:,:,1].min(1)>1.27)&(np.abs(T[:,:,0]).max(1)<.19)
    _,w=np.unique(np.round(P,5),axis=0,return_inverse=True);w=w.ravel()
    E=np.sort(w[F][:,[[0,1],[1,2],[2,0]]],axis=2);ln=np.linalg.norm(T-T[:,[1,2,0]],axis=2)
    mark={tuple(e) for t in np.where(reg)[0] for k,e in enumerate(E[t].tolist()) if ln[t,k]>.012}
    if not mark: break
    mids={};new=[];out=[];n=len(P)
    def mid(i,j):
        k=(min(i,j),max(i,j))
        if k not in mids: mids[k]=n+len(new);new.append(k)
        return mids[k]
    for t,f in enumerate(F.tolist()):
        m=[k for k in range(3) if tuple(E[t,k].tolist()) in mark]
        if not m: out.append(f);continue
        k=max(m,key=lambda k:ln[t,k]);i,j,o=f[k],f[(k+1)%3],f[(k+2)%3];q=mid(i,j)
        out+=[[i,q,o],[q,j,o]]
    F=np.array(out);ij=np.array(new)
    P,N,U0,U1=[np.vstack([a,(a[ij[:,0]]+a[ij[:,1]])/2]) for a in (P,N,U0,U1)]
    print('split pass',it,'new points',len(new))
N/=np.linalg.norm(N,axis=1)[:,None]+1e-12
XL,Y0,Y1,H=.2,1.23,1.45,.002
T=P[F];near=(T[:,:,1].max(1)>Y0-.02)&(T[:,:,1].min(1)<Y1+.02)&(np.abs(T[:,:,0]).min(1)<XL+.02)&(T[:,:,2].min(1)<0);T=T[near]
def outer(xy):   # outermost back surface (smallest z) under each (x,y)
    a,b,c=T[:,0],T[:,1],T[:,2];e1=b[:,:2]-a[:,:2];e2=c[:,:2]-a[:,:2]
    det=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0];inv=1/np.where(np.abs(det)<1e-12,np.inf,det);out=np.full(len(xy),np.nan)
    for s in range(0,len(xy),512):
        d=xy[s:s+512][:,None,:]-a[None,:,:2]
        u=(d[...,0]*e2[:,1]-d[...,1]*e2[:,0])*inv;v=(e1[:,0]*d[...,1]-e1[:,1]*d[...,0])*inv
        ok=(u>=-1e-4)&(v>=-1e-4)&(u+v<=1+1e-4)&(np.abs(det)>1e-12)
        z=np.where(ok,a[:,2]+u*(b[:,2]-a[:,2])+v*(c[:,2]-a[:,2]),np.inf).min(1)
        out[s:s+512]=np.where(z<0,z,np.nan)
    return out
xs=np.arange(-XL,XL+1e-9,H);ys=np.arange(Y0,Y1+1e-9,H);nx,ny=len(xs),len(ys)
X,Y=np.meshgrid(xs,ys);raw=outer(np.c_[X.ravel(),Y.ravel()])
idx=np.arange(nx*ny).reshape(ny,nx)
def D2(i):
    m=len(i);return sparse.csr_matrix((np.tile([1.,-2,1],m),(np.repeat(np.arange(m),3),i.ravel())),(m,nx*ny))
L=sparse.vstack([D2(np.stack([idx[:-2].ravel(),idx[1:-1].ravel(),idx[2:].ravel()],1)),D2(np.stack([idx[:,:-2].ravel(),idx[:,1:-1].ravel(),idx[:,2:].ravel()],1))])
LL=(L.T@L)*1500
ok=np.isfinite(raw);ob=np.nan_to_num(raw);w=ok*1.0
for it in range(8):
    fit=spsolve((sparse.diags(w+1e-7)+LL).tocsc(),w*ob)
    w=ok/(1+((ob-fit)/0.0015)**2)
fit=fit.reshape(ny,nx)
def samp(x,y):
    i=np.clip((x-xs[0])/H,0,nx-1.001);j=np.clip((y-ys[0])/H,0,ny-1.001);a=i.astype(int);b=j.astype(int);u=i-a;v=j-b
    return (fit[b,a]*(1-u)+fit[b,a+1]*u)*(1-v)+(fit[b+1,a]*(1-u)+fit[b+1,a+1]*u)*v
def ramp(v,a,b): t=np.clip((v-a)/(b-a),0,1);return t*t*(3-2*t)
x,y,z=P.T
wt=ramp(-np.abs(x),-.188,-.166)*ramp(y,1.25,1.29)*ramp(-y,-1.435,-1.405)
cand=np.where((wt>0)&(z<-.02))[0];o=outer(P[cand,:2])
m=np.isfinite(o)&(z[cand]<o+.012);cand,o=cand[m],o[m]
d=np.clip(samp(x[cand],y[cand])-o,-.008,.008)*wt[cand]
Q=P.copy();Q[cand,2]+=d
# close the hairline groove along the old join: lift its sunken edge almost flush
gr=np.where((np.abs(x)<.068)&(y>1.3135)&(y<1.3195)&(Q[:,2]>-.1301)&(Q[:,2]<-.1275))[0]
Q[gr,2]=samp(x[gr],y[gr])+.0002;print('groove points lifted',len(gr))
moved=np.abs(Q-P).max(1)>5e-5
print('moved',moved.sum(),'largest mm',round(np.abs(d).max()*1000,1),'mean mm',round(np.abs(d).mean()*1000,2))
# normals: re-average where cloth moved, keeping each side's facing
_,w_=np.unique(np.round(P,4),axis=0,return_inverse=True);w_=w_.ravel()
tm=moved[F].any(1);aff=np.zeros(w_.max()+1,bool);aff[w_[F[tm].ravel()]]=True
fn=np.cross(Q[F[:,1]]-Q[F[:,0]],Q[F[:,2]]-Q[F[:,0]]);un=fn/(np.linalg.norm(fn,axis=1)[:,None]+1e-12)
inc={}
for t in np.where(aff[w_[F]].any(1))[0]:
    for v in F[t]: inc.setdefault(w_[v],[]).append(t)
NN=N.copy()
for v in np.where(aff[w_])[0]:
    ts=inc[w_[v]];s=fn[ts][(un[ts]@N[v])>.5].sum(0);l=np.linalg.norm(s)
    if l>1e-12: NN[v]=s/l
# shade the faired area from the smooth surface itself, so old joins don't show as lines
gy,gx=np.gradient(fit,H)
def grid(G,x,y):
    i=np.clip((x-xs[0])/H,0,nx-1.001);j=np.clip((y-ys[0])/H,0,ny-1.001);a=i.astype(int);b=j.astype(int);u=i-a;v=j-b
    return (G[b,a]*(1-u)+G[b,a+1]*u)*(1-v)+(G[b+1,a]*(1-u)+G[b+1,a+1]*u)*v
qx,qy,qz=Q.T
on=(wt_all:=ramp(-np.abs(qx),-.188,-.166)*ramp(qy,1.25,1.29)*ramp(-qy,-1.425,-1.39))*(1-ramp(np.abs(qz-samp(qx,qy)),.0018,.0035))
on[qz>-.02]=0
sm=np.c_[grid(gx,qx,qy),grid(gy,qx,qy),-np.ones(len(Q))];sm/=np.linalg.norm(sm,axis=1)[:,None]
al=(sm*NN).sum(1);sm*=np.where(al<0,-1,1)[:,None]
on*=(np.abs(al)>.5)|((qz<-.11)&(np.abs(qx)<.08)&(qy>1.29)&(qy<1.34))
NN=NN*(1-on)[:,None]+sm*on[:,None];NN/=np.linalg.norm(NN,axis=1)[:,None]+1e-12
print('normals smoothed',(on>.5).sum())
def add(arr,mm=False,typ='VEC3',ct=5126,tg=34962):
    while len(blob)%4: blob.append(0)
    g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=arr.nbytes,target=tg));blob.extend(arr.tobytes())
    a=Accessor(bufferView=len(g.bufferViews)-1,componentType=ct,count=len(arr),type=typ)
    if mm: a.min=arr.min(0).tolist();a.max=arr.max(0).tolist()
    g.accessors.append(a);return len(g.accessors)-1
A.POSITION=add(Q.astype('<f4'),True);A.NORMAL=add(NN.astype('<f4'))
A.TEXCOORD_0=add(U0.astype('<f4'),typ='VEC2');A.TEXCOORD_1=add(U1.astype('<f4'),typ='VEC2')
prim.indices=add(F.astype('<u4').ravel(),typ='SCALAR',ct=5125,tg=34963)
print('body tris',len(F))
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(sys.argv[2])
