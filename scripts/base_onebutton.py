# One-button front, as in the reference photo: drop the lower jacket button and its buttonhole.
# run: python3 scripts/base_onebutton.py stepM.glb out.glb
import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
g=GLTF2().load(sys.argv[1]);blob=bytearray(g.binary_blob())
CT={5121:np.uint8,5123:np.uint16,5125:np.uint32,5126:'<f4'}
def acc(i,n): return np.array(_read(g,bytes(blob),i,n,CT[g.accessors[i].componentType]))
PICK={'Trim':lambda c,s:s[0]>.015 and c[2]>.16 and c[1]<.95,            # the button
      'Buttons':lambda c,s:c[2]>.165 and c[1]<.96 and .01<c[0]<.07}     # the buttonhole stitches
for m in g.meshes:
    if m.name not in PICK: continue
    for p in m.primitives:
        V=acc(p.attributes.POSITION,3);F=acc(p.indices,1).astype(int).reshape(-1,3)
        key=np.round(V*20000).astype(np.int64);_,iv=np.unique(key,axis=0,return_inverse=True);iv=iv.ravel();n=iv.max()+1
        E=np.vstack([iv[F][:,[0,1]],iv[F][:,[1,2]]]);_,lab=connected_components(csr_matrix((np.ones(len(E)),(E[:,0],E[:,1])),(n,n)),directed=False);L=lab[iv]
        ids=[l for l in np.unique(L[F]) if PICK[m.name]((V[L==l].min(0)+V[L==l].max(0))/2,V[L==l].max(0)-V[L==l].min(0))]
        if not ids: continue
        keep=~np.isin(L[F[:,0]],ids);G=F[keep].astype('<u4').ravel()
        while len(blob)%4: blob.append(0)
        g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=G.nbytes,target=34963));blob.extend(G.tobytes())
        g.accessors.append(Accessor(bufferView=len(g.bufferViews)-1,componentType=5125,count=len(G),type='SCALAR'));p.indices=len(g.accessors)-1
        print(m.name,'removed',int((~keep).sum()),'triangles')
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(sys.argv[2])
