# Close the jacket front below the lapels: overlap flap on the buttonhole side, button moved up onto it.
# run: python3 scripts/base_closefront.py stepL.glb out.glb
import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy.interpolate import PchipInterpolator
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
g=GLTF2().load(sys.argv[1]);blob=bytearray(g.binary_blob())
CT={5121:np.uint8,5123:np.uint16,5125:np.uint32,5126:'<f4'};NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def acc(i): a=g.accessors[i];return np.array(_read(g,bytes(blob),i,NC[a.type],CT[a.componentType]))
def add(arr,typ,ct=5126,tg=34962,mm=False):
    while len(blob)%4: blob.append(0)
    g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=arr.nbytes,target=tg));blob.extend(arr.tobytes())
    a=Accessor(bufferView=len(g.bufferViews)-1,componentType=ct,count=len(arr),type=typ)
    if mm: a.min=arr.min(0).tolist();a.max=arr.max(0).tolist()
    g.accessors.append(a);return len(g.accessors)-1
def prim(mesh,mat=None):
    m=[m for m in g.meshes if m.name==mesh][0]
    return [p for p in m.primitives if mat is None or g.materials[p.material].name==mat]
base=prim('Jacket','Jacket_Wool')[0];A=base.attributes
P=acc(A.POSITION).astype(float);F=acc(base.indices).astype(int).reshape(-1,3)
# front surface of the buttonhole side (outermost z), one smooth fit
rng=np.random.default_rng(1);T=P[F];ar=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)
sel=(T[:,:,1].max(1)>.93)&(T[:,:,1].min(1)<1.20)&(T[:,:,0].max(1)>.012)&(T[:,:,0].min(1)<.085)&(T[:,:,2].max(1)>.05)
k=rng.choice(np.where(sel)[0],200000,p=ar[sel]/ar[sel].sum());r=rng.random((len(k),2));m=r.sum(1)>1;r[m]=1-r[m]
S=T[k,0]+r[:,:1]*(T[k,1]-T[k,0])+r[:,1:]*(T[k,2]-T[k,0])
S=S[(S[:,0]>.022)&(S[:,0]<.075)&(S[:,1]>.95)&(S[:,1]<1.19)&(S[:,2]>.09)]
cell=np.round(S[:,:2]/.003).astype(int);o=np.lexsort((-S[:,2],cell[:,1],cell[:,0]));S=S[o]
_,first=np.unique(cell[o],axis=0,return_index=True);S=S[first]
def basis(x,y):
    X=(x-.045)/.03;Y=(y-1.07)/.11
    return np.stack([np.ones_like(X),Y,Y**2,Y**3,Y**4,X,X*Y,X*Y**2,X**2],-1)
w=np.ones(len(S))
for it in range(5):
    c=np.linalg.lstsq(basis(S[:,0],S[:,1])*w[:,None],S[:,2]*w,rcond=None)[0];res=S[:,2]-basis(S[:,0],S[:,1])@c
    w=1/(1+(res/.002)**2)*np.where(res>0,1,.4)
def zfit(x,y): return basis(x,y)@c
ys=[.965,.99,1.015,1.04,1.065,1.09,1.113,1.128,1.142]
left=PchipInterpolator(ys,[.022,.010,-.003,-.014,-.020,-.022,-.018,-.004,.012])
right=PchipInterpolator(ys,[.030,.032,.040,.045,.047,.047,.043,.036,.028])
NY,NX=90,24
y=np.linspace(ys[0],ys[-1],NY);u=np.linspace(0,1,NX)
x=left(y)[:,None]+u[None,:]*(right(y)-left(y))[:,None];yy=np.tile(y[:,None],(1,NX))
# past the old edge the flap carries straight on, falling very gently
x0=.022
z=np.where(x>=x0,zfit(x,yy),zfit(np.full_like(x,x0),yy)-(x0-x)*.10)
lift=.0012*(1-np.clip((x-.030)/.017,0,1))+.0001
z=z+lift
for it in range(6): z[1:-1,1:-1]=(z[1:-1,1:-1]*2+z[:-2,1:-1]+z[2:,1:-1]+z[1:-1,:-2]+z[1:-1,2:])/6
pts=np.stack([x,yy,z],-1)
def grid(n,m):
    idx=np.arange(n*m).reshape(n,m);t=[]
    for a in range(n-1):
        for b in range(m-1):
            p,q,r_,s=idx[a,b],idx[a,b+1],idx[a+1,b+1],idx[a+1,b];t+=[[p,q,r_],[p,r_,s]]
    return np.array(t)
def normals(p,t):
    n=np.zeros_like(p);f=np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]])
    for c_ in range(3): np.add.at(n,t[:,c_],f)
    return n/(np.linalg.norm(n,axis=1)[:,None]+1e-12)
parts=[(pts.reshape(-1,3),grid(NY,NX),np.array((0,0,1.)))]
edge=np.stack([pts[:,0],pts[:,0]-np.array((0,0,.0035))],1)     # thickness at the free edge
parts.append((edge.reshape(-1,3),grid(NY,2),np.array((-1,0,0.))))
# underlay on the other side, its inner edge hidden under that lapel, so no shirt shows beside it
uy=np.linspace(1.095,1.152,30);v=np.linspace(0,1,10)
ul=PchipInterpolator([1.095,1.113,1.13,1.152],[-.022,-.022,-.020,-.016])(uy);ur=-(.0015+np.clip(uy-1.12,0,None)*.33)
ux=ul[:,None]+v[None,:]*(ur-ul)[:,None];uyy=np.tile(uy[:,None],(1,10))
uz=zfit(np.full_like(ux,x0),uyy)-(x0-ux)*.10-.0032
parts.append((np.stack([ux,uyy,uz],-1).reshape(-1,3),grid(30,10),np.array((0,0,1.))))
NP=[];NF=[];NN=[];NU=[];off=len(P)
for p,t,out in parts:
    if (np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]])@out).sum()<0: t=t[:,[0,2,1]]
    NP.append(p);NF.append(t+off);NN.append(normals(p,t));NU.append(np.stack([33.8*p[:,0],-33.5*p[:,1]+1.2],-1));off+=len(p)
NP=np.vstack(NP);NF=np.vstack(NF);NN=np.vstack(NN);NU=np.vstack(NU)
ALL=np.vstack([P,NP]).astype('<f4')
new={'POSITION':(ALL,'VEC3',True),'NORMAL':(np.vstack([acc(A.NORMAL),NN]).astype('<f4'),'VEC3',False)}
U0=acc(A.TEXCOORD_0);new['TEXCOORD_0']=(np.vstack([U0,np.tile(U0.mean(0).clip(0),(len(NP),1))]).astype('<f4'),'VEC2',False)
new['TEXCOORD_1']=(np.vstack([acc(A.TEXCOORD_1),NU]).astype('<f4'),'VEC2',False)
assert A.TANGENT is None
for n,(arr,typ,mm) in new.items(): setattr(A,n,add(arr,typ,mm=mm))
base.indices=add(np.vstack([F,NF]).astype('<u4').ravel(),'SCALAR',5125,34963)
# ---- button up onto the closed front; buttonhole stitches go underneath it
BX,BY=.004,1.075
top=float(np.interp(BY,y,[np.interp(BX,x[i],z[i]) for i in range(NY)]))
def move(mesh,pick,target):
    for p in prim(mesh):
        V=acc(p.attributes.POSITION);f=acc(p.indices).astype(int).reshape(-1,3)
        key=np.round(V*20000).astype(np.int64);_,iv=np.unique(key,axis=0,return_inverse=True);iv=iv.ravel();n=iv.max()+1
        E=np.vstack([iv[f][:,[0,1]],iv[f][:,[1,2]]]);_,lab=connected_components(csr_matrix((np.ones(len(E)),(E[:,0],E[:,1])),(n,n)),directed=False);L=lab[iv]
        ids=[l for l in np.unique(L) if pick((V[L==l].min(0)+V[L==l].max(0))/2,V[L==l].max(0)-V[L==l].min(0))]
        if not ids: continue
        m_=np.isin(L,ids);mid=(V[m_].min(0)+V[m_].max(0))/2;V=V.copy();V[m_]+=(target(mid)-mid).astype(V.dtype)
        p.attributes.POSITION=add(V.astype('<f4'),'VEC3',mm=True)
        print(mesh,'moved',int(m_.sum()),'verts from',mid.round(3),'to',target(mid).round(3))
move('Trim',lambda c_,s:s[0]>.02 and abs(c_[1]-1.036)<.02 and c_[2]>.16,lambda mid:np.array((BX,BY,top+.0062)))
move('Buttons',lambda c_,s:c_[2]>.17 and abs(c_[1]-1.037)<.012 and .01<c_[0]<.045,lambda mid:np.array((BX+.001,BY,top-.008)))
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(sys.argv[2])
print('flap tris',len(NF),'top z',round(top,4))
