import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.ndimage import map_coordinates
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scipy.interpolate import PchipInterpolator
from check_all import _read
SRC,OUT=sys.argv[1],sys.argv[2];W=0.024;Y0,Y1=1.195,1.41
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

g=GLTF2().load(SRC);blob=bytearray(g.binary_blob());CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
acc=lambda i,n:_read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
m={x.name:x for x in g.meshes}['Jacket'];prim=[p for p in m.primitives if g.materials[p.material].name=='Jacket_Wool'][0]
P=acc(prim.attributes.POSITION,3).astype(float);N=acc(prim.attributes.NORMAL,3).astype(float);F=acc(prim.indices,1).astype(int).reshape(-1,3)
P0=P.copy();moved=np.zeros(len(P),bool)
NY,ND=60,31;ys=np.linspace(Y0,Y1,NY);ds=np.linspace(-.008,.028,ND);idx=np.arange(NY*ND).reshape(NY,ND)
def D2(ix): n=len(ix);return sparse.csr_matrix((np.tile([1,-2,1],n),(np.repeat(np.arange(n),3),ix.ravel())),(n,NY*ND))
L=sparse.vstack([D2(np.stack([idx[:-2].ravel(),idx[1:-1].ravel(),idx[2:].ravel()],1))*2,D2(np.stack([idx[:,:-2].ravel(),idx[:,1:-1].ravel(),idx[:,2:].ravel()],1))])
for s in (-1,1):
    X=s*(edge(ys)[:,None]+width(ys)[:,None]+ds[None]);Y=np.repeat(ys[:,None],ND,1)
    front=((P[F][:,:,2].max(1)>.02))
    obs=rays(P,F[front&(P[F][:,:,1].max(1)>1.17)&(P[F][:,:,1].min(1)<1.44)&(np.abs(P[F][:,:,0]).min(1)<.12)],X,Y)
    ob=np.nan_to_num(obs);have=np.isfinite(obs);w=have*0.05
    for it in range(12):
        Z=spsolve((sparse.diags(w+1e-9)+L.T@L).tocsc(),w*ob);w=have*0.05/(1+(np.abs(Z-ob)/0.0025)**2)
    Z=Z.reshape(NY,ND)
    d=s*P[:,0]-(edge(P[:,1])+width(P[:,1]))
    sel=np.where((d>-.008)&(d<.022)&(P[:,1]>Y0)&(P[:,1]<Y1)&(P[:,2]>.02))[0]
    zt=map_coordinates(Z,[(P[sel,1]-Y0)/(Y1-Y0)*(NY-1),(d[sel]+.008)/.036*(ND-1)],order=1)
    ramp=lambda v,a,b:np.clip((v-a)/(b-a),0,1)
    wd=ramp(d[sel],-.008,-.003)*(1-ramp(d[sel],.012,.022))
    wy=ramp(P[sel,1],Y0,Y0+.012)*(1-ramp(P[sel,1],Y1-.012,Y1))
    wz=1-ramp(np.abs(P[sel,2]-zt),.009,.015)
    wp=1-ramp(P[sel,0],.060,.066)*ramp(P[sel,1],1.236,1.246)*(1-ramp(P[sel,1],1.296,1.306))
    dz=wp*wd*wy*wz*(zt-P[sel,2]);P[sel,2]+=dz;moved[sel[np.abs(dz)>2e-4]]=True
    print('side',s,'moved',(np.abs(dz)>2e-4).sum(),'max mm',round(np.abs(dz).max()*1000,1))
# normals: shared across coincident points, only where moved
fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])
_,inv=np.unique(np.round(P,5),axis=0,return_inverse=True);inv=inv.ravel()
ref=N[F].sum(1);fn=fn*np.where((fn*ref).sum(1)<0,-1,1)[:,None]
S=np.zeros((inv.max()+1,3))
for k in range(3): np.add.at(S,inv[F[:,k]],fn)
S=S[inv];S/=np.linalg.norm(S,axis=1)[:,None]+1e-12
ok=moved&((S*N).sum(1)>.5);N[ok]=S[ok]
def add(a,mm=False):
    while len(blob)%4: blob.append(0)
    bv=len(g.bufferViews);g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=a.nbytes,target=34962));blob.extend(a.tobytes())
    ac=Accessor(bufferView=bv,componentType=5126,count=len(a),type='VEC3')
    if mm: ac.min=a.min(0).tolist();ac.max=a.max(0).tolist()
    g.accessors.append(ac);return len(g.accessors)-1
prim.attributes.POSITION=add(P.astype('<f4'),True);prim.attributes.NORMAL=add(N.astype('<f4'))
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(OUT)
