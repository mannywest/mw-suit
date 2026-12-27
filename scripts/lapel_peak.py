# v2: outline measured from reference_peak_lapel.png (wider at the top, flatter peak top, collar point further out, buttonhole)
# Peak lapel as a plug-in part (new primitive Jacket_Lapel_Peak) built on the clean base. Base cloth is not touched.
# run: python3 scripts/lapel_peak.py base.glb out.glb
import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView,Primitive,Attributes,Material
from scipy.spatial import cKDTree
from scipy.interpolate import PchipInterpolator,CubicSpline
from scipy import sparse
from scipy.sparse.linalg import spsolve
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
g=GLTF2().load(sys.argv[1]);blob=bytearray(g.binary_blob())
CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
mesh=[m for m in g.meshes if m.name=='Jacket'][0]
base=[p for p in mesh.primitives if g.materials[p.material].name=='Jacket_Wool'][0]
acc=lambda i,n:_read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
P=acc(base.attributes.POSITION,3).astype(float);F=acc(base.indices,1).astype(int).reshape(-1,3);U0=acc(base.attributes.TEXCOORD_0,2)
# ---- sample the base surface
T=P[F];fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);ar=np.linalg.norm(fn,axis=1);fn/=ar[:,None]+1e-12
def sample(ymin,seed,count):
    rng=np.random.default_rng(seed);sel=(T[:,:,1].max(1)>ymin)&(np.abs(T[:,:,0]).min(1)<.19)
    k=rng.choice(np.where(sel)[0],count,p=ar[sel]/ar[sel].sum());r=rng.random((len(k),2));m=r.sum(1)>1;r[m]=1-r[m]
    return T[k,0]+r[:,:1]*(T[k,1]-T[k,0])+r[:,1:]*(T[k,2]-T[k,0]),fn[k]
# neck work samples only above the front closure, so closing the front cannot change the collar
S,SN=sample(1.20,3,600000);tree=cKDTree(S);SF,_=sample(1.08,4,600000)
# front height field (outermost z), smoothed so the lapel is glassy even over old creases
H=.002;xs=np.arange(-.18,.1801,H);ys=np.arange(1.09,1.4701,H);nx,ny=len(xs),len(ys)
Z=np.full((ny,nx),-9.0);fr=(SF[:,2]>-.02)
i=((SF[fr,0]-xs[0])/H).round().astype(int);j=((SF[fr,1]-ys[0])/H).round().astype(int);ok=(i>=0)&(i<nx)&(j>=0)&(j<ny)
np.maximum.at(Z,(j[ok],i[ok]),SF[fr,2][ok])
have=Z>-8;idx=np.arange(nx*ny).reshape(ny,nx)
def D2(q):
    n=len(q);return sparse.csr_matrix((np.tile([1.,-2,1],n),(np.repeat(np.arange(n),3),q.ravel())),(n,nx*ny))
L=sparse.vstack([D2(np.stack([idx[:-2].ravel(),idx[1:-1].ravel(),idx[2:].ravel()],1)),D2(np.stack([idx[:,:-2].ravel(),idx[:,1:-1].ravel(),idx[:,2:].ravel()],1))])
w=have.ravel()*1.0;z=np.where(have,Z,0).ravel()
for it in range(6):
    fit=spsolve((sparse.diags(w+1e-7)+(L.T@L)*40).tocsc(),w*z)
    res=z-fit;w=have.ravel()/(1+(res/.002)**2)*np.where(res>0,1,.25)
fit=fit.reshape(ny,nx)
def surf(x,y):
    i=np.clip((x-xs[0])/H,0,nx-1.001);j=np.clip((y-ys[0])/H,0,ny-1.001);a=i.astype(int);b=j.astype(int);u=i-a;v=j-b
    return (fit[b,a]*(1-u)+fit[b,a+1]*u)*(1-v)+(fit[b+1,a]*(1-u)+fit[b+1,a+1]*u)*v
fpts=SF[SF[:,2]>.05];ftree=cKDTree(fpts[:,:2])
def cloth_under(x,y,rad=.004):   # true outermost cloth at each point (the fitted surface cuts under the front closure)
    out=np.full(x.size,-9.0)
    for k,n in enumerate(ftree.query_ball_point(np.c_[x.ravel(),y.ravel()],rad)):
        if n: out[k]=fpts[n,2].max()
    return out.reshape(x.shape)
def front_edge(s):          # where the base front opening is, as |x| signed, per height
    yy=np.arange(1.19,1.4301,.006);ex=[]
    for y in yy:
        q=SF[(np.abs(SF[:,1]-y)<.003)&(SF[:,2]>0)&(SF[:,0]*s>0)&(SF[:,0]*s<.14)];ex.append((q[:,0]*s).min())
    yy=np.r_[1.12,1.15,yy,1.446];ex=np.r_[.000,.011,ex,.064]
    c=np.polyfit(yy,ex,4);return lambda y:np.polyval(c,y)
# ---- design (front view, metres): button point, outer edge, peak, gorge
B=np.array((-.009,1.090)); BW=.016;TIP=np.array((.159,1.409));V=np.array((.113,1.396));G=np.array((.064,1.446));CP=np.array((.141,1.4115));CPL=CP-(0,.0008)   # satin runs up to the collar end: hairline slit only
outer=PchipInterpolator([1.090,1.12,1.147,1.179,1.22,1.262,1.306,1.341,1.371,1.408],[B[0]+BW,.022,.036,.056,.079,.102,.124,.138,.149,.158])
NU,NV=90,26
OVER=.003   # roll edge overlaps the jacket edge near the neck (no see-through there)
meshes=[]   # (points, tris, uv)
def grid_tris(n,m,off=0):
    idx=np.arange(n*m).reshape(n,m)+off;t=[]
    for a in range(n-1):
        for b in range(m-1):
            p,q,r_,s_=idx[a,b],idx[a,b+1],idx[a+1,b+1],idx[a+1,b];t+=[[p,q,r_],[p,r_,s_]]
    return t
def add_part(pts,tris,uv,out):
    tris=np.array(tris);n=np.cross(pts[tris[:,1]]-pts[tris[:,0]],pts[tris[:,2]]-pts[tris[:,0]])
    keep=np.linalg.norm(n,axis=1)>1e-10;tris,n=tris[keep],n[keep]
    if (n*out(pts[tris].mean(1))).sum(1).sum()<0: tris=tris[:,[0,2,1]]
    meshes.append((pts,tris,uv))
def wall(line,depth,uv,out):
    if np.ndim(depth)==0:      # reach down to the chest underneath
        dz=np.clip(line[:,2]-surf(line[:,0],line[:,1])+.0008,.001,.012);depth=np.c_[np.zeros((len(line),2)),dz]
    pts=np.vstack([line,line-depth]);n=len(line);t=[]
    for a in range(n-1): t+=[[a,a+1,a+n+1],[a,a+n+1,a+n]]
    add_part(pts,t,np.vstack([uv,uv+[0,.05]]),out)
gorge_line={}
for s in (1,-1):
    edge=front_edge(s);u=np.linspace(0,1,NU)
    yI=B[1]+u*(G[1]-B[1]);I=np.c_[edge(np.maximum(yI,1.23))-OVER*np.clip(1-np.abs(yI-1.41)/.05,0,1),yI]
    low=yI<1.23;I[low,0]=PchipInterpolator([B[1],1.12,1.147,1.19,1.23],[B[0],-.0078,.0015,float(edge(1.19))-.001,float(edge(1.23))])(yI[low]);I[0]=B;I[-1]=G
    I[:,0]-=.003*np.clip((yI-1.14)/.04,0,1)*np.clip((1.34-yI)/.05,0,1)   # a touch over the jacket edge, so none of it peeks past from an angle
    yO=B[1]+u*(TIP[1]-B[1]);O=np.c_[outer(yO),yO]
    vv=np.linalg.norm(V-G)/(np.linalg.norm(V-G)+np.linalg.norm(TIP-V))
    v=np.linspace(0,1,NV);v[np.argmin(np.abs(v-vv))]=vv
    vc=vv+(1-vv)*np.linalg.norm(CPL-V)/(np.linalg.norm(CPL-V)+np.linalg.norm(TIP-CPL));v[np.argmin(np.abs(v-vc))]=vc
    top=np.where((v<=vv)[:,None],G+(v/vv)[:,None]*(V-G),np.where((v<=vc)[:,None],V+((v-vv)/(vc-vv))[:,None]*(CPL-V),CPL+((v-vc)/(1-vc))[:,None]*(TIP-CPL)))
    xy=(1-v)[None,:,None]*I[:,None]+v[None,:,None]*O[:,None]+(u**3)[:,None,None]*(top-((1-v)[:,None]*G+v[:,None]*TIP))[None]
    x,y=xy[...,0]*s,xy[...,1]
    # lift off the chest: rounded fold at the roll line, flat body, thin outer edge
    lift=.0022+.0030*np.sin(np.clip(v/.35,0,1)*np.pi/2)-.0022*v**2
    lift=lift[None,:]*np.clip(.35+u*3,0,1)[:,None]
    z=surf(x,y)+lift
    # one smooth sheet over the whole lapel half (no ridges from the chest or from the grid)
    X,Y=(x*s-.07)/.08,(y-1.28)/.16
    A=np.stack([X**i*Y**k for i in range(6) for k in range(6-i)],-1).reshape(-1,21)
    tgt=z.ravel().copy();floor=(surf(x,y)+.0018).ravel();ceil=floor+.0045
    for it in range(12):
        z=(A@np.linalg.lstsq(A,tgt,rcond=None)[0]);tgt=tgt+np.maximum(0,floor-z)*.9-np.maximum(0,z-ceil)*.6
    z=np.maximum(np.minimum(z,ceil+.0008),floor-.0006).reshape(x.shape)
    jv=np.argmin(np.abs(v-vv));z[-1,1:jv]-=.0018;z[-2,1:jv]-=.0005      # the gorge seam: a shallow groove the collar meets
    low=np.clip((1.16-y)/.03,0,1);need=np.maximum(0,cloth_under(x,y)+.0016-z)*low
    for it in range(60):    # ease the lift into its neighbours so it does not leave a step
        a=need.copy();a[1:-1]=(need[:-2]+need[2:]+2*need[1:-1])/4;a[:,1:-1]=(a[:,:-2]+a[:,2:]+2*a[:,1:-1])/4;need=np.maximum(need,a)
    z=z+need
    z=z+s*.0012*np.clip((1.16-y)/.05,0,1)      # wearer's left crosses over the right, as on a real front
    pts=np.stack([x,y,z],-1);uv=np.stack([33.8*x,-33.5*y+1.2],-1)
    front=lambda c:np.tile((0,0,1.),(len(c),1))
    add_part(pts.reshape(-1,3),grid_tris(NU,NV),uv.reshape(-1,2),front)
    d=0.
    wall(pts[0,:],np.array((0,0,.006)),uv[0,:],lambda c:np.tile((0,-1.,0),(len(c),1)))   # bottom end
    wall(pts[:,-1],d,uv[:,-1],lambda c,s=s:np.c_[np.full(len(c),s),np.zeros(len(c)),np.zeros(len(c))])   # outer edge
    wall(pts[:,0],np.c_[np.zeros((NU,2)),np.where(cloth_under(pts[:,0,0],pts[:,0,1])>-8,np.clip(pts[:,0,2]-cloth_under(pts[:,0,0],pts[:,0,1])+.001,.0025,.007),.0025)],uv[:,0],lambda c,s=s:np.c_[np.full(len(c),-s),np.zeros(len(c)),np.zeros(len(c))])
    j=np.argmin(np.abs(v-vv));wall(pts[-1,j:],d,uv[-1,j:],lambda c:np.tile((0,1.,0),(len(c),1)))        # peak top edge
    gorge_line[s]=(pts[-1,:j+1],v[:j+1]/vv)
    if s==1 and not os.environ.get('NOHOLE'):     # the buttonhole on the wearer's left lapel (the web copy leaves it out: the app draws its own)
        a=np.array((.111,1.355));b=np.array((.132,1.366));tt=np.linspace(0,1,24);cl=a+tt[:,None]*(b-a)
        nr=np.array((-(b-a)[1],(b-a)[0]));nr/=np.linalg.norm(nr);across=np.linspace(-1,1,7);half=.0022*np.sqrt(np.clip(1-(2*tt-1)**6,0.05,1))
        q=cl[:,None]+nr*(half[:,None]*across[None])[...,None]
        sheet=pts.reshape(-1,3);st_=cKDTree(sheet[:,:2])
        def onz(xy):
            d_,k_=st_.query(xy,k=6);w_=1/(d_+1e-4);return (sheet[k_,2]*w_).sum(-1)/w_.sum(-1)
        bz=onz(q.reshape(-1,2)).reshape(24,7)+.0004+np.array((0,.0009,.0004,-.0001,.0004,.0009,0))[None,:]
        hp=np.dstack([q,bz]);add_part(hp.reshape(-1,3),grid_tris(24,7),np.stack([33.8*q[...,0],-33.5*q[...,1]+1.2],-1).reshape(-1,2),front)
# ---- collar: back of neck to the gorge, one piece per side
n_lapel=len(meshes)
def on_body(p,off):
    _,k=tree.query(p,k=40);q=S[k].mean(0);n=SN[k].mean(0);n/=np.linalg.norm(n)
    out=p-np.array((0,1.33,-.02))
    if n@out<0: n=-n
    return S[tree.query(p)[1]]+n*off
def spline(ctrl,t):
    c=np.array(ctrl,float);d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))];d/=d[-1]
    return PchipInterpolator(d,c)(t)
NT,NW=80,14
sp=[m for m in g.meshes if m.name=='Shirt'][0].primitives[0];SH=acc(sp.attributes.POSITION,3).astype(float)
def polar(q): d=q-np.array((0,0,-.015));return np.arctan2(d[...,0],-d[...,2]),np.hypot(d[...,0],d[...,2])
sa,sr=polar(SH)
def clear_shirt(pts,gap):     # never let the stand come inside the shirt collar
    a,r=polar(pts);out=pts.copy()
    for ix in np.ndindex(a.shape):
        m=(np.abs(sa-a[ix])<.09)&(np.abs(SH[:,1]-pts[ix][1])<.006)&(sr<.11)
        if m.any() and abs(a[ix])<2.3:
            need=sr[m].max()+gap
            if r[ix]<need: out[ix][[0,2]]=np.array((0,-.015))+(pts[ix][[0,2]]-np.array((0,-.015)))*need/r[ix]
    return out
def rad_in(q):
    r=q-np.array((0,0,-.015));r[...,1]=0;return r/(np.linalg.norm(r,axis=-1)[...,None]+1e-12)
def zf(p,off=.004): return np.array((p[0],p[1],surf(np.array(p[0]),np.array(p[1]))+off))
for s in (1,-1):
    M=np.array((s,1,1.))
    gl,gv=gorge_line[s];Gp,Vp=gl[0],gl[-1]
    t=np.linspace(0,1,NT)
    roll=spline([(0,1.4740,-.0900),(.040*s,1.4745,-.079),(.066*s,1.473,-.050),(.073*s,1.467,-.016),(.066*s,1.453,.022),Gp],t)
    out_c=[on_body(M*np.array(p),o) for p,o in zip([(0,1.425,-.11),(.050,1.428,-.10),(.092,1.445,-.062),(.108,1.448,-.028),(.128,1.430,.008)],(.0042,.0042,.0038,.0030,.0028))]
    cp=zf((CP[0]*s,CP[1]),.0038);tc=.90
    out=np.where((t<=tc)[:,None],spline(out_c+[cp],np.clip(t/tc,0,1)),cp+np.clip((t-tc)/(1-tc),0,1)[:,None]*(Vp-cp))
    w=np.linspace(0,1,NW)
    pts=(1-w)[None,:,None]*roll[:,None]+w[None,:,None]*out[:,None]
    rad=pts-np.array((0,1.40,-.015));rad/=np.linalg.norm(rad,axis=2)[...,None]
    pts=pts+rad*(.003*np.sin(np.pi*w))[None,:,None]*np.clip((1-t)*2.2-.6,0,1)[:,None,None]
    for k in range(NT-1):      # never sink into the body
        for l in range(1,NW):
            p=pts[k,l];d,q=tree.query(p);n=SN[q]
            if n@(p-np.array((0,1.33,-.02)))<0: n=-n
            h=(p-S[q])@n
            if h<.003 and d<.02: pts[k,l]=p+n*(.003-h)
    for it in range(8): pts[1:-1,1:-1]=(pts[1:-1,1:-1]*2+pts[:-2,1:-1]+pts[2:,1:-1]+pts[1:-1,:-2]+pts[1:-1,2:])/6
    pts[-1]=np.array([[np.interp(a,gv,gl[:,c]) for c in range(3)] for a in w])
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff((roll+out)/2,axis=0),axis=1))]
    # weave: true cloth distance round the back of the neck; at the front, square to the jacket, measured in the
    # collar's own plane so the checks are neither stretched nor skewed
    across=np.c_[np.zeros(NT),np.cumsum(np.linalg.norm(np.diff(pts,axis=1),axis=2),axis=1)]
    back=np.stack([np.tile((33.8*arc*s)[:,None],(1,NW)),-33.5*(1.475-across)+1.2],-1)
    f_=pts[int(NT*.7):];nn=np.cross(np.gradient(f_,axis=0),np.gradient(f_,axis=1)).reshape(-1,3).sum(0);nn/=np.linalg.norm(nn)
    if nn[2]<0: nn=-nn
    ey=np.array((0,1.,0))-nn*nn[1];ey/=np.linalg.norm(ey);ex=np.cross(ey,nn)
    face=np.stack([33.8*(pts@ex),-33.5*(pts@ey)+1.2],-1)
    mix=np.clip((t-.45)/.3,0,1);mix=(mix*mix*(3-2*mix))[:,None,None]
    face+=(back-face)[int(NT*.6)].mean(0)      # slide the front piece to meet the back one
    uv=back*(1-mix)+face*mix
    outn=lambda c:(c-np.array((0,1.38,-.015)))*np.array((1,.7,1))
    add_part(pts.reshape(-1,3),grid_tris(NT,NW),uv.reshape(-1,2),outn)
    # collar stand: from the neckline of the base up to the fold
    neck=spline([(0,1.4450,-.0850),(.042*s,1.450,-.072),(.0755*s,1.4545,-.040),(.077*s,1.4545,-.0125),(.069*s,1.444,.022),Gp-np.array((0,0,.004))],t)
    # tuck the foot of the stand just under the base neckline so nothing can be seen between them
    tuck=neck+rad_in(neck)*.0015-np.array((0,.007,0))
    neck=neck+(tuck-neck)*np.clip((1-t)*8,0,1)[:,None]
    ws=np.linspace(0,1,5);st=(1-ws)[None,:,None]*neck[:,None]+ws[None,:,None]*roll[:,None]
    st=clear_shirt(st,.0022)
    add_part(st.reshape(-1,3),grid_tris(NT,5),np.stack([np.tile((33.8*arc*s)[:,None],(1,5)),-33.5*(1.45+.025*np.tile(ws,(NT,1)))+1.2],-1).reshape(-1,2),outn)
    # inner face of the stand, so looking down the neck shows cloth, not the back of it
    add_part((st-rad_in(st)*.0008).reshape(-1,3),grid_tris(NT,5),np.stack([np.tile((33.8*arc*s)[:,None],(1,5)),-33.5*(1.45+.025*np.tile(ws,(NT,1)))+1.2],-1).reshape(-1,2),lambda c:-outn(c))
    rim=st[:,-1];rimi=(st-rad_in(st)*.0008)[:,-1]
    wall(rim,rim-rimi,np.stack([33.8*arc*s,np.full(NT,-33.5*1.475+1.2)],-1),lambda c:np.tile((0,1.,0),(len(c),1)))
    depth=pts[:,-1]-np.array([on_body(p,0) for p in pts[:,-1]]);ln=np.linalg.norm(depth,axis=1)[:,None]
    wall(pts[:,-1],depth*np.minimum(1,.0022/(ln+1e-9)),uv[:,-1],outn)
# ---- join, smooth normals per piece, write
def joined(part):
    AP=[];AF=[];AU=[];AN=[];o=0
    for pts,tr,uv in part:
        n=np.zeros_like(pts);f=np.cross(pts[tr[:,1]]-pts[tr[:,0]],pts[tr[:,2]]-pts[tr[:,0]])
        for c in range(3): np.add.at(n,tr[:,c],f)
        l=np.linalg.norm(n,axis=1);n[l<1e-12]=(0,0,1);n/=np.linalg.norm(n,axis=1)[:,None]
        AP.append(pts);AF.append(tr+o);AU.append(uv);AN.append(n);o+=len(pts)
    AP,AF,AU,AN=map(np.vstack,(AP,AF,AU,AN))
    mid=np.abs(AP[:,0])<2e-4;AN[mid,0]=0;AN/=np.linalg.norm(AN,axis=1)[:,None]+1e-12
    use=np.unique(AF);mp=-np.ones(len(AP),int);mp[use]=np.arange(len(use));return AP[use],mp[AF],AU[use],AN[use]
def add(arr,typ,ct=5126,tg=34962,mm=False):
    while len(blob)%4: blob.append(0)
    g.bufferViews.append(BufferView(buffer=0,byteOffset=len(blob),byteLength=arr.nbytes,target=tg));blob.extend(arr.tobytes())
    a=Accessor(bufferView=len(g.bufferViews)-1,componentType=ct,count=len(arr),type=typ)
    if mm: a.min=arr.min(0).tolist();a.max=arr.max(0).tolist()
    g.accessors.append(a);return len(g.accessors)-1
import copy
# lapels = satin-able part; collar = body cloth, its own material name so the app can show it with the peak lapel
for name,part in (('Jacket_Lapel_Peak',meshes[:n_lapel]),('Jacket_Lapel_Peak_Collar',meshes[n_lapel:])):
    AP,AF,AU,AN=joined(part)
    names=[m.name for m in g.materials]
    if name not in names:
        mt=copy.deepcopy(g.materials[base.material]);mt.name=name;g.materials.append(mt);names.append(name)
    A0=np.tile(U0.mean(0).clip(0),(len(AP),1))
    mesh.primitives.append(Primitive(attributes=Attributes(POSITION=add(AP.astype('<f4'),'VEC3',mm=True),NORMAL=add(AN.astype('<f4'),'VEC3'),TEXCOORD_0=add(A0.astype('<f4'),'VEC2'),TEXCOORD_1=add(AU.astype('<f4'),'VEC2')),
        indices=add(AF.astype('<u4').ravel(),'SCALAR',5125,34963),material=names.index(name)))
    print(name,'tris',len(AF))
g.buffers[0].byteLength=len(blob);g.set_binary_blob(bytes(blob));g.save_binary(sys.argv[2])

