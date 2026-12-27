import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import median_filter,gaussian_filter1d
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
SRC,OUT=sys.argv[1],sys.argv[2];W=float(sys.argv[3]) if len(sys.argv)>3 else 0.024
g=GLTF2().load(SRC);blob=bytearray(g.binary_blob());CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
def acc(i,n): return _read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
mesh={m.name:m for m in g.meshes}
prim=[p for p in mesh['Jacket'].primitives if g.materials[p.material].name=='Jacket_Wool'][0];A=prim.attributes
P=acc(A.POSITION,3).astype(float);N=acc(A.NORMAL,3).astype(float);U0=acc(A.TEXCOORD_0,2).astype(float);U1=acc(A.TEXCOORD_1,2).astype(float)
F=acc(prim.indices,1).astype(int).reshape(-1,3)
Y0,Y1=1.195,1.41
edge=PchipInterpolator([1.15,1.20,1.26,1.32,1.38,1.41,1.45],[.020,.0265,.036,.047,.0575,.0605,.064])
def width(y): t=np.clip((y-Y0)/(Y1-Y0),0,1);return W*np.clip(np.minimum(t,1-t)/0.18,0,1)**0.7
def rays(P_,F_,x,y):
    """front-most z of triangles along -z at (x,y)"""
    T=P_[F_];x=x.ravel();y=y.ravel();out=np.full(len(x),np.nan)
    a,b,c=T[:,0],T[:,1],T[:,2]
    den=(b[:,1]-c[:,1])*(a[:,0]-c[:,0])+(c[:,0]-b[:,0])*(a[:,1]-c[:,1]);ok=np.abs(den)>1e-12
    for i in range(len(x)):
        l1=((b[:,1]-c[:,1])*(x[i]-c[:,0])+(c[:,0]-b[:,0])*(y[i]-c[:,1]))/np.where(ok,den,1)
        l2=((c[:,1]-a[:,1])*(x[i]-c[:,0])+(a[:,0]-c[:,0])*(y[i]-c[:,1]))/np.where(ok,den,1)
        l3=1-l1-l2;m=ok&(l1>=-1e-6)&(l2>=-1e-6)&(l3>=-1e-6)
        if m.any(): out[i]=(l1*a[:,2]+l2*b[:,2]+l3*c[:,2])[m].max()
    return out
near=lambda Q,T: T[(Q[T][:,:,1].max(1)>1.17)&(Q[T][:,:,1].min(1)<1.44)&(Q[T][:,:,2].max(1)>0.02)&(np.abs(Q[T][:,:,0]).min(1)<.12)]
under=[]
for nm in ('Shirt','Waistcoat','Tie'):
    p=mesh[nm].primitives[0];Q=acc(p.attributes.POSITION,3).astype(float);under.append((Q,near(Q,acc(p.indices,1).astype(int).reshape(-1,3))))
Pold=P.copy();Fold=near(P,F)
strips=[]
for s in (-1,1):
    zone=(P[:,2]>0.02)&(s*P[:,0]>-0.012)&(s*P[:,0]<0.12)
    f=np.where(zone,s*P[:,0]-(edge(P[:,1])+width(P[:,1])),1.0)
    f=np.maximum(f,np.maximum(Y0-P[:,1],P[:,1]-Y1))
    newP=[];newN=[];newA=[];newB=[];extra={};n=len(P);cut=[]
    def cutv(i,j):
        global n
        k=(min(i,j),max(i,j))
        if k not in extra:
            a,b=k;t=f[a]/(f[a]-f[b])
            newP.append(P[a]+t*(P[b]-P[a]));newN.append(N[a]+t*(N[b]-N[a]));newA.append(U0[a]+t*(U0[b]-U0[a]));newB.append(U1[a]+t*(U1[b]-U1[a]));extra[k]=n;n+=1
        return extra[k]
    keep=[];removed=0
    for tri in F:
        inn=f[tri]<0
        if inn.all(): removed+=1;continue
        if not inn.any(): keep.append(tri);continue
        poly=[]
        for k in range(3):
            i,j=tri[k],tri[(k+1)%3]
            if f[i]>=0: poly.append(i)
            if (f[i]<0)!=(f[j]<0): v=cutv(i,j);poly.append(v);cut.append(v)
        for k in range(1,len(poly)-1): keep.append([poly[0],poly[k],poly[k+1]])
    if newP: P=np.vstack([P,newP]);N=np.vstack([N,newN]);U0=np.vstack([U0,newA]);U1=np.vstack([U1,newB])
    F=np.array(keep)
    # outer join line: cut points on the side line, front-most per height
    cut=np.unique(cut).astype(int);cy=P[cut,1]
    onside=np.abs(s*P[cut,0]-(edge(cy)+width(cy)))<0.004
    cut=cut[onside&(cy>Y0+.002)&(cy<Y1-.002)];cut=cut[np.argsort(P[cut,1])]
    zz=P[cut,2];cy=P[cut,1]
    top=np.array([zz[i]>=zz[np.abs(cy-cy[i])<0.003].max()-0.003 for i in range(len(cut))])
    ring=cut[top];u=np.r_[True,np.diff(P[ring,1])>0.0006];ring=ring[u]
    for _ in range(2):
        ok=P[ring,2]>median_filter(P[ring,2],9,mode='nearest')-0.003;ring=ring[ok]
    ry=P[ring,1]
    for v in cut:
        if v not in ring:
            k=np.clip(np.searchsorted(ry,P[v,1])-1,0,len(ry)-2);a,b=ring[k],ring[k+1];t=np.clip((P[v,1]-ry[k])/(ry[k+1]-ry[k]),0,1)
            q=P[a]+t*(P[b]-P[a])
            if np.linalg.norm(q-P[v])<0.015: P[v]=q
    # new strip grid: rows = height, cols = from the edge (0) to the join (NC-1)
    NR,NC=56,7;ys=np.linspace(Y0,Y1,NR);t=np.linspace(0,1,NC)
    Y=np.repeat(ys[:,None],NC,1);X=s*(edge(ys)[:,None]+t[None]*width(ys)[:,None])
    obs=rays(Pold,Fold,X,Y).reshape(NR,NC)
    fl=np.zeros_like(obs)-1
    for Q,T in under:
        if len(T): fl=np.fmax(fl,np.nan_to_num(rays(Q,T,X,Y),nan=-1).reshape(NR,NC))
    ringz=np.interp(ys,ry,P[ring,2]);obs[:,-1]=ringz
    idx=np.arange(NR*NC).reshape(NR,NC)
    zr=gaussian_filter1d(median_filter(ringz,7,mode='nearest'),3,mode='nearest')
    dx=width(ys)/(NC-1)
    sl=(obs[:,3]-obs[:,5])/np.maximum(2*dx,1e-4);sl=np.clip(np.where(np.isfinite(sl)&(dx>.002),sl,0),-.05,.35)
    sl=gaussian_filter1d(median_filter(sl,9,mode='nearest'),4,mode='nearest')
    Z=zr[:,None]+sl[:,None]*((1-t[None])*width(ys)[:,None])
    Z=np.maximum(Z,np.where(fl>0,fl+0.0015,-1));Z[1:-1]=(Z[:-2]+2*Z[1:-1]+Z[2:])/4;Z[:,-1]=ringz
    V=np.stack([X,Y,Z],-1).reshape(-1,3);gid=idx;T=[]
    for i in range(NR-1):
        for j in range(NC-2):
            a,b,c,d=gid[i,j],gid[i,j+1],gid[i+1,j+1],gid[i+1,j];T+=[[a,b,d],[b,c,d]]
    nV=len(V);V=np.vstack([V,P[ring]]);rid=np.arange(len(ring))+nV;col=gid[:,NC-2];i=j=0
    while i<NR-1 or j<len(ring)-1:
        if j==len(ring)-1 or (i<NR-1 and ys[i+1]<=ry[j+1]): T.append([col[i],rid[j],col[i+1]]);i+=1
        else: T.append([col[i],rid[j],rid[j+1]]);j+=1
    T=np.array(T)
    fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
    flip=fn[:,2]<0
    if flip.mean()>.5: T=T[:,[0,2,1]]
    fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]);VN=np.zeros_like(V)
    for k in range(3): np.add.at(VN,T[:,k],fn)
    VN/=np.linalg.norm(VN,axis=1)[:,None]+1e-12
    on=N[ring]/(np.linalg.norm(N[ring],axis=1)[:,None]+1e-12);VN[rid]=np.where(((on*VN[rid]).sum(1)>.5)[:,None],on,VN[rid])
    base=np.c_[33.8*V[:,0],-33.5*V[:,1]+1.2];d=U1[ring]-base[rid];d=np.where(np.abs(d)>6,0,d)
    res=np.c_[np.interp(V[:,1],ry,d[:,0]),np.interp(V[:,1],ry,d[:,1])]
    off=len(P);P=np.vstack([P,V]);N=np.vstack([N,VN]);U1=np.vstack([U1,base+res]);U0=np.vstack([U0,np.tile(U0[ring].mean(0),(len(V),1))]);F=np.vstack([F,T+off])
    print('side',s,'removed',removed,'join points',len(ring),'strip tris',len(T))
use=np.unique(F);mp=-np.ones(len(P),int);mp[use]=np.arange(len(use));F=mp[F];P,N,U0,U1=P[use],N[use],np.clip(U0[use],0,None),U1[use]
N/=np.linalg.norm(N,axis=1)[:,None]+1e-12;N[np.abs(np.linalg.norm(N,axis=1)-1)>1e-3]=[0,0,1]
F=F[np.linalg.norm(np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]),axis=1)>1e-12]
def add(arr,ct,typ,target,mm=False):
    while len(blob)%4: blob.append(0)
    bv=len(g.bufferViews);g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=arr.nbytes,target=target));blob.extend(arr.tobytes())
    a=Accessor(bufferView=bv,componentType=ct,count=len(arr),type=typ)
    if mm: a.min=arr.min(0).tolist();a.max=arr.max(0).tolist()
    g.accessors.append(a);return len(g.accessors)-1
A.POSITION=add(P.astype('<f4'),5126,'VEC3',34962,True);A.NORMAL=add(N.astype('<f4'),5126,'VEC3',34962)
A.TEXCOORD_0=add(U0.astype('<f4'),5126,'VEC2',34962);A.TEXCOORD_1=add(U1.astype('<f4'),5126,'VEC2',34962)
prim.indices=add(F.astype('<u4').ravel(),5125,'SCALAR',34963)
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(OUT);print('body tris',len(F))
