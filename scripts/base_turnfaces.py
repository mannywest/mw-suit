import sys,os,numpy as np
from scipy import ndimage
from pygltflib import GLTF2,Accessor,BufferView
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
SRC,OUT=sys.argv[1],sys.argv[2]
g=GLTF2().load(SRC);blob=bytearray(g.binary_blob());CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
acc=lambda i,n:_read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
m_={x.name:x for x in g.meshes}['Jacket'];prim=[p for p in m_.primitives if g.materials[p.material].name=='Jacket_Wool'][0];A=prim.attributes
P=acc(A.POSITION,3).astype(float);N=acc(A.NORMAL,3).astype(float);U0=acc(A.TEXCOORD_0,2).astype(float);U1=acc(A.TEXCOORD_1,2).astype(float);F=acc(prim.indices,1).astype(int).reshape(-1,3)
W,H,span,C=800,1400,.62,np.array((0,1.18,0))
def hits(dv,fn):
    up=np.array([0,1,0.]);up-=dv*(up@dv);up/=np.linalg.norm(up);r=np.cross(up,dv)
    Q=P-C;s=W/span;X=Q@r*s+W/2;Y=H/2-Q@up*s;Z=Q@dv;zb=np.full((H,W),-np.inf);tid=-np.ones((H,W),int)
    for i,f in enumerate(F):
        x=X[f];y=Y[f];z=Z[f];a0=int(max(0,x.min()));a1=int(min(W-1,x.max()+1));b0=int(max(0,y.min()));b1=int(min(H-1,y.max()+1))
        if a0>a1 or b0>b1: continue
        den=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2])
        if abs(den)<1e-12: continue
        gx,gy=np.meshgrid(np.arange(a0,a1+1)+.5,np.arange(b0,b1+1)+.5)
        l1=((y[1]-y[2])*(gx-x[2])+(x[2]-x[1])*(gy-y[2]))/den;l2=((y[2]-y[0])*(gx-x[2])+(x[0]-x[2])*(gy-y[2]))/den;l3=1-l1-l2
        m=(l1>=-1e-6)&(l2>=-1e-6)&(l3>=-1e-6);zz=l1*z[0]+l2*z[1]+l3*z[2]
        sub=zb[b0:b1+1,a0:a1+1];u=m&(zz>sub);sub[u]=zz[u];tid[b0:b1+1,a0:a1+1][u]=i
    return tid,zb
flipped=np.zeros(len(F),bool)
for rnd in range(3):
    T=P[F];fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);fn/=np.linalg.norm(fn,axis=1)[:,None]+1e-12;c=T.mean(1)
    zone=(c[:,1]>.712)&(c[:,1]<1.34)&(np.abs(c[:,0])>np.where(c[:,1]<.95,.06,.13))&(np.abs(c[:,0])<.215)
    pick=np.zeros(len(F),bool)
    for ang in (0,30,60,90,120,150,180):
        for sx in (1,-1):
            dv=np.array((sx*np.sin(np.radians(ang)),0,np.cos(np.radians(ang))));tid,zb=hits(dv,fn)
            red=(tid>=0)&((fn[np.clip(tid,0,None)]@dv)<-.05);lab,n=ndimage.label(red)
            for k,sl in enumerate(ndimage.find_objects(lab),1):
                sl=tuple(slice(max(0,q.start-5),q.stop+5) for q in sl);m=lab[sl]==k
                if m.sum()<12: continue
                ring=ndimage.binary_dilation(m,iterations=4)&~m&(tid[sl]>=0)&~red[sl]
                if ring.sum()<8 or np.median(zb[sl][ring])-np.median(zb[sl][m])>.02: continue
                ids=np.unique(tid[sl][m]);o=c[ids].copy();o[:,1]=0
                pick[ids[zone[ids]&((o@dv)>0.02)&~flipped[ids]]]=True
    print('round',rnd,'turned',pick.sum())
    if not pick.any(): break
    ids=np.nonzero(pick)[0];fnew=-fn[ids]
    used,inv=np.unique(F[ids],return_inverse=True);inv=inv.reshape(-1,3);off=len(P)
    avg=np.zeros((len(used),3))
    for k in range(3): np.add.at(avg,inv[:,k],fnew)
    nn=N[used];nn=np.where(((nn*avg).sum(1)<0)[:,None],-nn,nn)
    P=np.vstack([P,P[used]]);N=np.vstack([N,nn]);U0=np.vstack([U0,U0[used]]);U1=np.vstack([U1,U1[used]])
    F[ids]=(inv+off)[:,[0,2,1]];flipped[ids]=True
use=np.unique(F);mp=-np.ones(len(P),int);mp[use]=np.arange(len(use));F=mp[F];P,N,U0,U1=P[use],N[use],U0[use],U1[use]
def add(a,ct,typ,tg,mm=False):
    while len(blob)%4: blob.append(0)
    bv=len(g.bufferViews);g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=a.nbytes,target=tg));blob.extend(a.tobytes())
    x=Accessor(bufferView=bv,componentType=ct,count=len(a),type=typ)
    if mm: x.min=a.min(0).tolist();x.max=a.max(0).tolist()
    g.accessors.append(x);return len(g.accessors)-1
A.POSITION=add(P.astype('<f4'),5126,'VEC3',34962,True);A.NORMAL=add(N.astype('<f4'),5126,'VEC3',34962)
A.TEXCOORD_0=add(U0.astype('<f4'),5126,'VEC2',34962);A.TEXCOORD_1=add(U1.astype('<f4'),5126,'VEC2',34962)
prim.indices=add(F.astype('<u4').ravel(),5125,'SCALAR',34963)
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(OUT)
