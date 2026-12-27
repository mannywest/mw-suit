import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
SRC,OUT=sys.argv[1],sys.argv[2]
g=GLTF2().load(SRC);blob=bytearray(g.binary_blob());CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
acc=lambda i,n:_read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
m_={x.name:x for x in g.meshes}['Jacket'];prim=[p for p in m_.primitives if g.materials[p.material].name=='Jacket_Wool'][0];A=prim.attributes
P=acc(A.POSITION,3).astype(float);N=acc(A.NORMAL,3).astype(float);U0=acc(A.TEXCOORD_0,2).astype(float);U1=acc(A.TEXCOORD_1,2).astype(float);F=acc(prim.indices,1).astype(int).reshape(-1,3)
def geo():
    T=P[F];fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);area=np.linalg.norm(fn,axis=1)/2;return T,T.mean(1),fn/(2*area[:,None]+1e-15),area
def ray(o,d,T):
    a,e1,e2=T[:,0],T[:,1]-T[:,0],T[:,2]-T[:,0];pv=np.cross(d,e2);det=(e1*pv).sum(1);ok=np.abs(det)>1e-12;iv=np.where(ok,1/np.where(ok,det,1),0)
    tv=o-a;u=(tv*pv).sum(1)*iv;qv=np.cross(tv,e1);v=(qv@d)*iv;t=(e2*qv).sum(1)*iv
    h=np.nonzero(ok&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)&(t>0))[0]
    if not len(h): return None,None
    k=h[np.argmin(t[h])];return k,t[k]
# 1) delete the two loose threads (small separate pieces standing off the chest)
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
_,w=np.unique(np.round(P,4),axis=0,return_inverse=True);w=w.ravel();G=w[F];n=w.max()+1
M=coo_matrix((np.ones(len(F)*3),(G[:,[0,1,2]].ravel(),G[:,[1,2,0]].ravel())),(n,n));_,lab=connected_components(M,directed=False);tl=lab[G[:,0]]
T,c,fn,area=geo();dead=np.zeros(len(F),bool)
for l in np.unique(tl):
    m=tl==l
    if m.sum()<40 and area[m].sum()<2e-4 and (c[m,1]>1.14).all() and (c[m,1]<1.31).all() and (c[m,2]>.13).all() and (np.abs(c[m,0])>.045).all() and (np.abs(c[m,0])<.11).all(): dead|=m;print('thread removed, triangles',m.sum())
F=F[~dead]
# 2) turn the inside-out pieces seen from the front beside each sleeve
T,c,fn,area=geo();turn=[]
def cast_first(x,y):
    k,t=ray(np.array((x,y,.6)),np.array((0,0,-1.)),T);return k
for s in (-1,1):
    for y in np.arange(.80,.975,.004):
        for x in np.arange(.168,.202,.0025):
            k=cast_first(s*x,y)
            if k is not None and fn[k,2]<-.05 and c[k,2]>.0: turn.append(k)
ids=np.unique(turn).astype(int);print('turned',len(ids))
def flip(ids):
    global P,N,U0,U1
    used,inv=np.unique(F[ids],return_inverse=True);inv=inv.reshape(-1,3);off=len(P)
    P=np.vstack([P,P[used]]);N=np.vstack([N,-N[used]]);U0=np.vstack([U0,U0[used]]);U1=np.vstack([U1,U1[used]]);F[ids]=(inv+off)[:,[0,2,1]]
flip(ids)
# 3) turn outward the inside-out side-wall triangles seen as red wedges behind the sleeves (found by view-ray test)
import numpy as np
ids=np.array([17681, 17682, 17689, 17690, 17695, 17696, 17697, 17698, 17699, 17700, 17704, 17709, 17717, 17719, 17720, 17721, 17722, 17726, 17727, 17728, 17729, 17732, 17733, 17739, 17743, 17751, 17753, 17754, 17755, 17756, 17757, 17758, 17760, 17761, 17769, 17770, 17771, 17772, 17773, 17774, 17775, 17776, 17777, 17796, 17797, 17802, 17807, 17808, 17809, 17814, 17815, 17816, 18119, 18121, 18139, 18144, 18145, 18157, 18158, 18162, 18167, 18168, 18231, 18232, 18233, 18235, 18236, 18237, 18241, 18243, 18601, 18602, 18605, 18606, 18607, 18608, 18609, 18610, 18611, 18612, 18613, 18614, 18625, 18626, 18627, 18628, 18633, 18634, 18635, 18636, 18639, 18640, 18642, 18649, 18656, 18657, 18658, 18659, 18660, 18661, 18662, 18663, 18673, 18674, 18675, 18676, 18681, 18700, 18701, 18702, 18703, 18704, 18705, 18706, 18707, 18708, 18709, 18710, 18711, 18713, 20247, 20789, 20854, 20855, 20929, 20930, 20935, 20936, 22008, 22011, 22012, 22014, 22015, 22018, 22021, 22024, 22025, 22028, 22029, 22032, 22035, 22037, 22038, 22044, 22049, 22052, 22056, 22057, 22901, 22905, 22906, 22911, 22919, 22920, 22924, 23243, 23271, 23272, 23274, 23275, 26549, 26552, 26572, 26573, 28613, 28780, 29024, 29082, 29083, 29171]);flip(ids);print('wedge turned',len(ids))
# 4) patch one missing side-wall triangle
pts=np.array([(-.173,.906,-.005),(-.169,.889,-.024),(-.169,.906,-.018)])
v=np.array([F.ravel()[np.argmin(np.linalg.norm(P[F.ravel()]-q,axis=1))] for q in pts])
assert np.linalg.norm(P[v]-pts,axis=1).max()<.001
gn=np.cross(P[v[1]]-P[v[0]],P[v[2]]-P[v[0]]);c=P[v].mean(0)
if gn@np.array((c[0],0,c[2]+.005))<0: v=v[[0,2,1]];gn=-gn
gn/=np.linalg.norm(gn);off=len(P);nn=N[v].copy();nn[(nn@gn)<0]*=-1
P=np.vstack([P,P[v]]);N=np.vstack([N,nn]);U0=np.vstack([U0,U0[v]]);U1=np.vstack([U1,U1[v]]);F=np.vstack([F,[off,off+1,off+2]])
use=np.unique(F);mp=-np.ones(len(P),int);mp[use]=np.arange(len(use));F=mp[F];P,N,U0,U1=P[use],N[use],U0[use],U1[use]
N/=np.linalg.norm(N,axis=1)[:,None]+1e-12
def add(a,ct,typ,tg,mm=False):
    while len(blob)%4: blob.append(0)
    bv=len(g.bufferViews);g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=a.nbytes,target=tg));blob.extend(a.tobytes())
    x=Accessor(bufferView=bv,componentType=ct,count=len(a),type=typ)
    if mm: x.min=a.min(0).tolist();x.max=a.max(0).tolist()
    g.accessors.append(x);return len(g.accessors)-1
A.POSITION=add(P.astype('<f4'),5126,'VEC3',34962,True);A.NORMAL=add(N.astype('<f4'),5126,'VEC3',34962)
A.TEXCOORD_0=add(U0.astype('<f4'),5126,'VEC2',34962);A.TEXCOORD_1=add(U1.astype('<f4'),5126,'VEC2',34962)
prim.indices=add(F.astype('<u4').ravel(),5125,'SCALAR',34963)
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(OUT);print('body tris',len(F))
