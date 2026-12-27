import sys,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.interpolate import PchipInterpolator
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from check_all import _read
SRC=__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))),'MW_Tailleur_suit_v4_BASE_stepD_shardfree.glb');OUT=sys.argv[1]
g=GLTF2().load(SRC);blob=bytearray(g.binary_blob())
CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
def acc(i,n):
    a=g.accessors[i];return _read(g,bytes(blob),i,n,CT.get(a.componentType,'<f4'))
mesh={m.name:m for m in g.meshes}
prim=[p for p in mesh['Jacket'].primitives if g.materials[p.material].name=='Jacket_Wool'][0]
A=prim.attributes
P=acc(A.POSITION,3).astype(float);N=acc(A.NORMAL,3).astype(float);U0=acc(A.TEXCOORD_0,2).astype(float);U1=acc(A.TEXCOORD_1,2).astype(float)
F=acc(prim.indices,1).astype(int).reshape(-1,3)
C=np.array([0,1.28,-0.02])
def psi0(a): return np.radians(PchipInterpolator([0,55,100,135,150,180],[PB,PM,PS_,PF,46,46])(np.degrees(np.abs(a))))
PB,PM,PS_,PF=[float(v) for v in sys.argv[2:6]];PSIMAX=np.radians(max(PB,PM,PS_,PF,46));RMAX=0.27
def sph(Q):
    d=Q-C;r=np.linalg.norm(d,axis=-1);return r,np.arccos(np.clip(d[...,1]/r,-1,1)),np.arctan2(d[...,0],-d[...,2])
def xyz(r,psi,az): return C+np.stack([r*np.sin(psi)*np.sin(az),r*np.cos(psi),-r*np.sin(psi)*np.cos(az)],-1)
# ---- rays from C (outermost hit)
def cast(P_,F_,psi,az):
    D=xyz(1,psi,az)-C;D=D.reshape(-1,3);best=np.full(len(D),np.nan)
    T=P_[F_];v0=T[:,0]-C;e1=T[:,1]-T[:,0];e2=T[:,2]-T[:,0]
    for s in range(0,len(D),256):
        d=D[s:s+256][:,None,:]
        p=np.cross(d,e2[None]);det=(p*e1[None]).sum(-1);inv=1/np.where(np.abs(det)<1e-12,np.inf,det)
        t_=-v0[None];u=(t_*p).sum(-1)*inv;q=np.cross(t_,e1[None]);v=(q*d).sum(-1)*inv;t=(q*e2[None]).sum(-1)*inv
        ok=(u>=-1e-5)&(v>=-1e-5)&(u+v<=1+1e-5)&(t>0.02)&(t<RMAX)&(np.abs(det)>=1e-12)
        t=np.where(ok,t,-1).max(1);best[s:s+256]=np.where(t>0,t,np.nan)
    return best.reshape(psi.shape)
r_,psi_,az_=sph(P)
XS=float(sys.argv[6]) if len(sys.argv)>6 else 0.182
fz=np.maximum(psi_-psi0(az_),8*(np.abs(P[:,0])-XS))
zone=(r_<RMAX)&(fz<0)
f=np.where(r_<RMAX,fz,1.0)
# ---- clip old body against the cone
NP=[P],[N],[U0],[U1];extra={};n=len(P);cut=[]
newP=[];newN=[];newA=[];newB=[];newT=[]
def cutv(i,j):
    global n
    k=(min(i,j),max(i,j))
    if k not in extra:
        a,b=k;t=f[a]/(f[a]-f[b])
        q=P[a]+t*(P[b]-P[a])
        newP.append(q);newN.append(N[a]+t*(N[b]-N[a]));newA.append(U0[a]+t*(U0[b]-U0[a]));newB.append(U1[a]+t*(U1[b]-U1[a]))
        extra[k]=n;n+=1
    return extra[k]
sl=np.abs((U1-np.c_[33.8*P[:,0],-33.5*P[:,1]+1.2])[F].mean(1)[:,1])>20
print("sleeve tris touched",int((sl&(f[F]<0).any(1)).sum()),"max|x| removed",round(float(np.abs(P[F][(f[F]<0).all(1)][:,:,0]).max()),3))
keep=[];removed=0
for tri in F:
    s=f[tri]<0
    if s.all(): removed+=1;continue
    if not s.any(): keep.append(tri);continue
    poly=[]
    for k in range(3):
        i,j=tri[k],tri[(k+1)%3]
        if f[i]>=0: poly.append(i)
        if (f[i]<0)!=(f[j]<0): v=cutv(i,j);poly.append(v);cut.append(v)
    for k in range(1,len(poly)-1): keep.append([poly[0],poly[k],poly[k+1]])
P=np.vstack([P,newP]);N=np.vstack([N,newN]);U0=np.vstack([U0,newA]);U1=np.vstack([U1,newB]);keep=np.array(keep)
cut=np.unique(cut);rc,pc,ac_=sph(P[cut])
# ---- outer ring = outermost cut vertex per azimuth; snap the rest onto it
o=np.argsort(ac_);cut,rc,ac_=cut[o],rc[o],ac_[o]
isouter=np.array([rc[i]>=rc[np.abs(ac_-ac_[i])<np.radians(1.2)].max()-0.0025 for i in range(len(cut))])
ring=cut[isouter];ra=ac_[isouter];rr=rc[isouter]
u=np.concatenate([[True],np.diff(ra)>np.radians(.25)]);ring,ra,rr=ring[u],ra[u],rr[u]
gaps=np.degrees(np.diff(ra));print('ring',len(ring),'az',np.degrees(ra[[0,-1]]).round(1),'largest gap deg',np.sort(gaps)[-3:].round(1),'removed tris',removed)
from scipy.ndimage import median_filter
for _ in range(3):
    ok=rr>median_filter(rr,11,mode='nearest')-0.0025
    ring,ra,rr=ring[ok],ra[ok],rr[ok]
AZE=(-ra[0],ra[-1])
def ring_point(a):
    i=np.clip(np.searchsorted(ra,a)-1,0,len(ra)-2);p0,p1=P[ring[i]],P[ring[i+1]]
    t=np.clip((a-ra[i])/(ra[i+1]-ra[i]),0,1);return p0+t*(p1-p0),ring[i],ring[i+1],t
for v,a,r in zip(cut,ac_,rc):
    q,i0,i1,t=ring_point(a)
    if np.linalg.norm(q-P[v])<0.03 or v in ring:
        if v not in ring: P[v]=q;N[v]=N[i0]*(1-t)+N[i1]*t
# ---- neckline in (az,psi), symmetric
def nk(x,y,z):
    r,p,a=sph(np.array([x,y,z]));return a,p
ctrl=[nk(0,1.447,-.085),nk(.055,1.453,-.066),nk(.084,1.462,-.012),nk(.064,1.447,.052)]
ca=[c[0] for c in ctrl];cp=[c[1] for c in ctrl]
full_a=[-a for a in ca[:0:-1]]+ca;full_p=cp[:0:-1]+cp
curve=PchipInterpolator(full_a,full_p);GA=ca[-1];GP=cp[-1]
NC=130;NR=int(sys.argv[7]) if len(sys.argv)>7 else 22
a0,a1=ra[0],ra[-1]
cols=np.linspace(a0,a1,NC)
# ---- radius field from old surface + under-layers
Fz=F[(zone[F].any(1))]
Pold=_read(g,bytes(blob),A.POSITION,3,'<f4').astype(float)
under=[]
for nm in ('Shirt','Waistcoat','Tie'):
    p=mesh[nm].primitives[0];under.append((acc(p.attributes.POSITION,3).astype(float),acc(p.indices,1).astype(int).reshape(-1,3)))
# sampling grid (regular in az, t)
def neck_psi(a):
    out=np.empty_like(a)
    for k,x in enumerate(a):
        if abs(x)<=GA: out[k]=curve(x)
        else:
            end=a1 if x>0 else a0
            g3=xyz(0.2,GP,np.sign(x)*GA);e3=ring_point(end)[0]
            rg=cast(Pold,Fz,np.array([GP]),np.array([np.sign(x)*GA]))[0]
            g3=xyz(rg if np.isfinite(rg) else .2,GP,np.sign(x)*GA)
            lo,hi=0.,1.
            for _ in range(30):
                m=(lo+hi)/2;_,pp,aa=sph(g3+m*(e3-g3))
                if abs(aa)<abs(x): lo=m
                else: hi=m
            out[k]=sph(g3+m*(e3-g3))[1]
    return out
_,ringpsi,_=sph(P[ring]);pb=np.interp(cols,ra,ringpsi)
pn=neck_psi(cols)
pn=np.minimum(pn,pb-np.radians(.15))
t=np.linspace(0,1,NR)
AZ=np.repeat(cols[None],NR,0);PS=pn[None]+t[:,None]*(pb[None]-pn[None])
obs=cast(Pold,Fz,PS,AZ)
floor=np.zeros_like(obs)
for Q,T in under:
    T=T[(Q[T][:,:,1].max(1)>1.33)]
    h=cast(Q,T,PS,AZ);floor=np.fmax(floor,np.nan_to_num(h,nan=0))
ramp=np.clip((NR-1-np.arange(NR))/8.0,0,1)[:,None]
floor=np.where((floor>0)&(ramp>0),floor-0.0012+0.0026*ramp,0)
ringR=np.array([sph(ring_point(a)[0])[0] for a in cols]);obs[-1]=ringR
# smooth fit (second differences), robust reweighting, keep above shirt
idx=np.arange(NR*NC).reshape(NR,NC);rows=[];
def D2(ix):
    m=len(ix);r=np.repeat(np.arange(m),3);return sparse.csr_matrix((np.tile([1,-2,1],m),(r,ix.ravel())),(m,NR*NC))
L=sparse.vstack([D2(np.stack([idx[:-2].ravel(),idx[1:-1].ravel(),idx[2:].ravel()],1)),
                 D2(np.stack([idx[:,:-2].ravel(),idx[:,1:-1].ravel(),idx[:,2:].ravel()],1))*1.0])
ob=np.nan_to_num(obs,nan=0).ravel();w=np.isfinite(obs).ravel()*0.04;w[idx[-1]]=1e4
target=ob.copy();R=None
for it in range(10):
    M=sparse.diags(w)+L.T@L
    # one-sided floor: points below the under-layers get pulled out
    low=np.zeros(NR*NC,bool) if R is None else (R<floor.ravel())
    low[idx[-1]]=False
    R=spsolve((M+sparse.diags(low*5.0)).tocsc(),w*target+low*5.0*(floor.ravel()+.0008))
    res=np.abs(R-target);w=np.isfinite(obs).ravel()*0.04/(1+(res/0.003)**2);w[idx[-1]]=1e4
R=R.reshape(NR,NC);R=np.maximum(R,floor*(np.arange(NR)<NR-1)[:,None])
G=xyz(R,PS,AZ)
# light 3D smoothing of the neckline itself
for _ in range(12): G[0,1:-1]=.5*G[0,1:-1]+.25*(G[0,:-2]+G[0,2:])
G[1,1:-1]=.5*G[1,1:-1]+.25*(G[0,1:-1]+G[2,1:-1])
# smooth front neckline: half-width grows steadily from the V up to the shoulder
xs=PchipInterpolator([0,8,16,26],[0.060,0.0628,0.0675,0.078])(np.arange(27))
for sgn,ix in ((np.sign(G[0,0,0]),np.arange(27)),(-np.sign(G[0,0,0]),NC-1-np.arange(27))):
    dx=sgn*xs-G[0,ix,0]; dx[-6:]*=np.linspace(1,0,6)
    for i,wt in enumerate((1,.75,.5,.3,.15)): G[i,ix,0]+=dx*wt
# gentle, even neckline height: no points at the shoulders
ay=np.abs(cols);ty=PchipInterpolator([0,ca[1],ca[2],ca[3],3.2],[1.4475,1.4515,1.4550,1.4450,1.4445])(ay)
dy=np.where(ay<=ca[3],ty-G[0,:,1],0.0)
wb=np.clip((ca[3]-ay)/0.35,0,1);dy*=wb
for _ in range(20): dy[1:-1]=.5*dy[1:-1]+.25*(dy[:-2]+dy[2:])
for i,wt in enumerate((1,.8,.6,.4,.25,.12,.05)): G[i,:,1]+=dy*wt
side=np.clip(1-np.abs(np.degrees(np.abs(cols))-100)/55,0,1)[None,:,None]
for _ in range(60):
    mid=.5*(G[:-2]+G[2:]);out=(np.linalg.norm(mid-C,axis=-1)>np.linalg.norm(G[1:-1]-C,axis=-1))[...,None]
    G[1:-1]+=np.where(out,0.5*(mid-G[1:-1]),0)*side
# run: python3 scripts/base_newneck.py out.glb 75 73 61 57 0.2
# ---- patch mesh: rows 0..NR-2 as grid, then zipper to the exact outer ring
V=G[:-1].reshape(-1,3);gid=np.arange((NR-1)*NC).reshape(NR-1,NC);T=[]
for i in range(NR-2):
    for j in range(NC-1):
        a,b,c,d=gid[i,j],gid[i,j+1],gid[i+1,j+1],gid[i+1,j]
        T+=[[a,d,b],[b,d,c]]
nV=len(V);V=np.vstack([V,P[ring]]);rid=np.arange(len(ring))+nV
top=gid[NR-2];i=j=0
while i<NC-1 or j<len(ring)-1:
    if j==len(ring)-1 or (i<NC-1 and cols[i+1]<=ra[j+1]): T.append([top[i],rid[j],top[i+1]]);i+=1
    else: T.append([top[i],rid[j],rid[j+1]]);j+=1
lapA=ra;lp=P[ring]-C;lr=np.linalg.norm(lp,axis=1)
_,rps,raz=sph(P[ring]);lps=rps+np.radians(1.3);under_r=cast(P,keep,lps,raz)
under_=xyz(np.fmin(lr-0.0012,np.nan_to_num(under_r-0.0012,nan=9)),lps,raz)
nL=len(V);V=np.vstack([V,under_]);lid=np.arange(len(ring))+nL
for j in range(len(ring)-1): T+=[[rid[j],lid[j],rid[j+1]],[rid[j+1],lid[j],lid[j+1]]]
T=np.array(T)
# orient outward
fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]);flip=(fn*(V[T].mean(1)-C)).sum(1)<0
if flip.mean()>.5: T=T[:,[0,2,1]];fn=-fn
# normals: smooth, ring keeps the old body normals
def cn(V,T):
    fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]);nn=np.zeros_like(V)
    for k in range(3): np.add.at(nn,T[:,k],fn)
    return nn/(np.linalg.norm(nn,axis=1)[:,None]+1e-12)
VN=cn(V,T)
on=N[ring]/np.linalg.norm(N[ring],axis=1)[:,None]
on=np.where(((on*VN[rid]).sum(1)>0.5)[:,None],on,VN[rid]);VN[rid]=on
VN[lid]=on
# ---- weave: planar body mapping, unrolled over the shoulder, matched at the ring
zs=-0.008
def weave(V,side):
    x,y,z=V.T
    h=y+0.85*(np.maximum(0,z+0.07) if side<0 else np.maximum(0,0.05-z))
    return np.c_[33.8*x,-33.5*h+1.2]
Tc=V[T].mean(1);back=Tc[:,2]<zs
lapl=sparse.lil_matrix((len(V),len(V)))
E=np.vstack([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]])
UV=np.zeros((len(V),2,2))
ringres=U1[ring]
lapres=U1[ring]
for s,side in enumerate((-1,1)):
    base=weave(V,side)
    m=(back if side<0 else ~back);Es=E[np.tile(m,3)]
    W=sparse.coo_matrix((np.ones(len(Es)),(Es[:,0],Es[:,1])),(len(V),len(V))).tocsr();W=((W+W.T)>0).astype(float)
    used=np.unique(Es);bnd=np.intersect1d(used,np.r_[rid,lid]);free=np.setdiff1d(used,bnd)
    res=np.zeros((len(V),2))
    d=np.where((bnd>=nL)[:,None],ringres[np.clip(bnd-nL,0,len(ring)-1)],ringres[np.clip(bnd-nV,0,len(ring)-1)])-base[bnd]
    print("weave seam side",side,"ring pts off by >0.5 unit:",int((np.abs(d).max(1)>0.5).sum()),"of",len(d),"median",np.median(np.abs(d),0).round(2))
    d=np.where(np.abs(d)>6,0,d);res[bnd]=d
    Lp=sparse.diags(np.asarray(W.sum(1)).ravel())-W
    res[free]=spsolve(Lp[free][:,free].tocsc(),-(Lp[free][:,bnd]@res[bnd]))
    UV[:,s]=base+res
# split vertices along the shoulder seam
base_n=len(V);VV=list(V);NN=list(VN);UVs=[UV[i,0] for i in range(len(V))]
frontuse=np.unique(T[~back]);backuse=np.unique(T[back]);dup={}
for v in frontuse:
    if v in backuse: dup[v]=len(VV);VV.append(V[v]);NN.append(VN[v]);UVs.append(UV[v,1])
    else: UVs[v]=UV[v,1]
T2=T.copy()
for k in np.where(~back)[0]: T2[k]=[dup.get(v,v) for v in T[k]]
VV=np.array(VV);NN=np.array(NN);UVs=np.array(UVs)
# ---- assemble and write
off=len(P)
AP=np.vstack([P,VV]);AN=np.vstack([N,NN]);A1=np.vstack([U1,UVs])
u0v=np.clip(np.r_[U0,np.tile(U0[ring].mean(0),(len(VV),1))],0,None);A0=u0v
AF=np.vstack([keep,T2+off])
use=np.unique(AF);mp=-np.ones(len(AP),int);mp[use]=np.arange(len(use));AF=mp[AF]
AP,AN,A0,A1=AP[use],AN[use],A0[use],A1[use]
AN=AN/(np.linalg.norm(AN,axis=1)[:,None]+1e-12);bad=np.abs(np.linalg.norm(AN,axis=1)-1)>1e-3;AN[bad]=[0,1,0]
# drop zero-area
ar=np.linalg.norm(np.cross(AP[AF[:,1]]-AP[AF[:,0]],AP[AF[:,2]]-AP[AF[:,0]]),axis=1);AF=AF[ar>1e-12]
def add(arr,ct,typ,target,mm=False):
    while len(blob)%4: blob.append(0)
    bv=len(g.bufferViews);g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=arr.nbytes,target=target));blob.extend(arr.tobytes())
    a=Accessor(bufferView=bv,componentType=ct,count=len(arr),type=typ)
    if mm: a.min=arr.min(0).tolist();a.max=arr.max(0).tolist()
    g.accessors.append(a);return len(g.accessors)-1
prim.attributes.POSITION=add(AP.astype('<f4'),5126,'VEC3',34962,True)
prim.attributes.NORMAL=add(AN.astype('<f4'),5126,'VEC3',34962)
prim.attributes.TEXCOORD_0=add(A0.astype('<f4'),5126,'VEC2',34962)
prim.attributes.TEXCOORD_1=add(A1.astype('<f4'),5126,'VEC2',34962)
prim.indices=add(AF.astype('<u4').ravel(),5125,'SCALAR',34963)
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(OUT)
np.savez(OUT+'.neck.npz',line=G[0],cols=cols,ga=GA)
print('body tris',len(AF),'patch',len(T2),'min clearance ok')
