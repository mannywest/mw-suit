import sys,os,numpy as np
from pygltflib import GLTF2,Accessor,BufferView
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import median_filter,gaussian_filter1d
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_all import _read
SRC,OUT=sys.argv[1],sys.argv[2]
g=GLTF2().load(SRC);blob=bytearray(g.binary_blob());CT={5121:np.uint8,5123:np.uint16,5125:np.uint32}
acc=lambda i,n:_read(g,bytes(blob),i,n,CT.get(g.accessors[i].componentType,'<f4'))
m={x.name:x for x in g.meshes}['Jacket'];prim=[p for p in m.primitives if g.materials[p.material].name=='Jacket_Wool'][0];A=prim.attributes
P=acc(A.POSITION,3).astype(float);N=acc(A.NORMAL,3).astype(float);U0=acc(A.TEXCOORD_0,2).astype(float);U1=acc(A.TEXCOORD_1,2).astype(float);F=acc(prim.indices,1).astype(int).reshape(-1,3)
Y0,Y1,W=1.03,1.214,0.026
ky=[1.02,1.04,1.07,1.10,1.13,1.16,1.19,1.214,1.25]
E={-1:PchipInterpolator(ky,[0,0,.0015,.0085,.0155,.0212,.0255,.0287,.0345]),1:PchipInterpolator(ky,[.012,.012,.0135,.018,.0222,.025,.0268,.0287,.0345])}
ramp=lambda v,a,b:np.clip((v-a)/(b-a),0,1)
width=lambda y:W*(0.25+0.75*ramp(y,Y0,1.075))*(1-0.75*ramp(y,1.19,Y1))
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

T0=P[F];near=F[(T0[:,:,1].max(1)>1.0)&(T0[:,:,1].min(1)<1.25)&(T0[:,:,2].max(1)>.09)&(np.abs(T0[:,:,0]).min(1)<.13)]
Pold=P.copy()
def clip(F,f):
    global P,N,U0,U1
    newP=[];newN=[];newA=[];newB=[];extra={};keep=[];cut=[];n=len(P)
    for tri in F:
        inn=f[tri]<0
        if inn.all(): continue
        if not inn.any(): keep.append(tri);continue
        poly=[]
        for k in range(3):
            i,j=tri[k],tri[(k+1)%3]
            if f[i]>=0: poly.append(i)
            if (f[i]<0)!=(f[j]<0):
                e=(min(i,j),max(i,j))
                if e not in extra:
                    a,b=e;t=f[a]/(f[a]-f[b])
                    newP.append(P[a]+t*(P[b]-P[a]));newN.append(N[a]+t*(N[b]-N[a]));newA.append(U0[a]+t*(U0[b]-U0[a]));newB.append(U1[a]+t*(U1[b]-U1[a]));extra[e]=n;n+=1
                poly.append(extra[e]);cut.append(extra[e])
        for k in range(1,len(poly)-1): keep.append([poly[0],poly[k],poly[k+1]])
    if newP: P=np.vstack([P,newP]);N=np.vstack([N,newN]);U0=np.vstack([U0,newA]);U1=np.vstack([U1,newB])
    return np.array(keep),np.unique(cut).astype(int)
NR,NC=50,7;ys=np.linspace(Y0,Y1,NR);t=np.linspace(0,1,NC)
strips=[]
for s in (-1,1):
    e=E[s](ys);w=width(ys)
    # surface height at the join and its slope further out
    z1=rays(Pold,near,s*(e+w),ys);z2=rays(Pold,near,s*(e+w+.018),ys)
    fill=lambda z:np.interp(ys,ys[np.isfinite(z)],z[np.isfinite(z)])
    z1=gaussian_filter1d(median_filter(fill(z1),9,mode='nearest'),3,mode='nearest');z2=gaussian_filter1d(median_filter(fill(z2),9,mode='nearest'),3,mode='nearest')
    slope=np.clip((z1-z2)/.018,0,.85);slope=gaussian_filter1d(slope,4,mode='nearest')
    zj=PchipInterpolator(ys,z1,extrapolate=False)
    # 1) trim every layer back to the new edge line
    zone=lambda:(P[:,2]>.09)&(s*P[:,0]>-.010)&(s*P[:,0]<.12)
    f=np.where(zone(),s*P[:,0]-E[s](np.clip(P[:,1],1.02,1.25)),1.0);f=np.maximum(f,np.maximum(Y0-P[:,1],P[:,1]-Y1))
    F,_=clip(F,f)
    # 2) remove the torn top layer between the edge and the join
    z_at=np.interp(P[:,1],ys,z1)
    f=np.where(zone()&(P[:,2]>z_at-.012),s*P[:,0]-(E[s](np.clip(P[:,1],1.02,1.25))+width(P[:,1])),1.0);f=np.maximum(f,np.maximum(Y0-P[:,1],P[:,1]-Y1))
    top=np.zeros(len(F),bool);top=(P[F][:,:,2].max(1)>np.interp(P[F][:,:,1].mean(1),ys,z1)-.012)
    Ft,cut=clip(F[top],f);F=np.vstack([F[~top],Ft])
    d=s*P[cut,0]-(E[s](P[cut,1])+width(P[cut,1]));c=cut[(np.abs(d)<.002)&(P[cut,2]>np.interp(P[cut,1],ys,z1)-.014)]
    zc=np.full(NR,np.nan)
    for i,y in enumerate(ys):
        m_=np.abs(P[c,1]-y)<.004
        if m_.any(): zc[i]=P[c[m_],2].max()
    zr=gaussian_filter1d(z1,2,mode='nearest')
    ring=c
    X=s*(e[:,None]+t[None]*w[:,None]);Y=np.repeat(ys[:,None],NC,1);Z=zr[:,None]+slope[:,None]*(1-t[None])*w[:,None]
    Z[-1]=np.where(np.isfinite(rays(Pold,near,X[-1],Y[-1])),rays(Pold,near,X[-1],Y[-1]),Z[-1]);Z[-2]=(Z[-3]+Z[-1])/2
    # 3) edge wall down to the under layer
    Fn=F[(P[F][:,:,1].max(1)>1.0)&(P[F][:,:,1].min(1)<1.25)&(np.abs(P[F][:,:,0]).min(1)<.12)&(P[F][:,:,2].mean(1)<np.interp(P[F][:,:,1].mean(1),ys,z1)-.008)&(P[F][:,:,2].max(1)>.09)]
    zu=rays(P,Fn,s*(e+.0015),ys);ok=np.isfinite(zu)
    zu=np.interp(ys,ys[ok],zu[ok]) if ok.sum()>2 else Z[:,0]-.004
    zu=gaussian_filter1d(median_filter(zu,7,mode='nearest'),2,mode='nearest');zu=np.clip(zu,Z[:,0]-.028,Z[:,0]-.002)
    V=np.stack([X,Y,Z],-1).reshape(-1,3);gid=np.arange(NR*NC).reshape(NR,NC);Ts=[]
    for i in range(NR-1):
        for j in range(NC-2): a,b,c,dd=gid[i,j],gid[i,j+1],gid[i+1,j+1],gid[i+1,j];Ts+=[[a,b,dd],[b,c,dd]]
    for i in range(NR-1):
        a_,b_,c_,dd=gid[i,NC-2],gid[i,NC-1],gid[i+1,NC-1],gid[i+1,NC-2];Ts+=[[a_,b_,dd],[b_,c_,dd]]
    # hidden under-lap beyond the join
    xo=s*(e+w+.006);zo=rays(P,F,xo,ys);zo=np.where(np.isfinite(zo)&(np.abs(zo-zr)<.012),zo,zr-slope*.006)-.0015
    u0_=len(V);V=np.vstack([V,np.stack([xo,ys,zo],1)])
    for i in range(NR-1): Ts+=[[gid[i,NC-1],u0_+i,gid[i+1,NC-1]],[u0_+i,u0_+i+1,gid[i+1,NC-1]]]
    nF=len(Ts)
    # wall: own vertices so the fold shades crisply
    b0=len(V);V=np.vstack([V,V[gid[:,0]],np.stack([X[:,0],ys,zu],1)]);Tw=[]
    for i in range(NR-1): a,b,c,dd=b0+i,b0+NR+i,b0+NR+i+1,b0+i+1;Tw+=[[a,b,dd],[b,c,dd]]
    def orient(T,want):
        T=np.array(T);fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
        bad=(fn@want)<0;T[bad]=T[bad][:,[0,2,1]];return T
    Ts=orient(Ts,np.array([0,0,1.]));Tw=orient(Tw,np.array([-s,0,0.]));T=np.vstack([Ts,Tw])
    VN=np.zeros_like(V);fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
    for k in range(3): np.add.at(VN,T[:,k],fn)
    VN/=np.linalg.norm(VN,axis=1)[:,None]+1e-12
    base=np.c_[33.8*V[:,0],-33.5*V[:,1]+1.2];dv= U1[ring]-np.c_[33.8*P[ring,0],-33.5*P[ring,1]+1.2];dv=np.where(np.abs(dv)>6,0,dv)
    o_=np.argsort(P[ring,1]);res=np.c_[np.interp(V[:,1],P[ring,1][o_],median_filter(dv[o_,0],9)),np.interp(V[:,1],P[ring,1][o_],median_filter(dv[o_,1],9))]
    strips.append((V,VN,base+res,np.tile(U0[ring].mean(0),(len(V),1)),T))
    print('side',s,'join points',len(ring),'new tris',len(T))
for V,VN,uv,u0,T in strips:
    off=len(P);P=np.vstack([P,V]);N=np.vstack([N,VN]);U1=np.vstack([U1,uv]);U0=np.vstack([U0,u0]);F=np.vstack([F,T+off])
use=np.unique(F);mp=-np.ones(len(P),int);mp[use]=np.arange(len(use));F=mp[F];P,N,U0,U1=P[use],N[use],np.clip(U0[use],0,None),U1[use]
ln=np.linalg.norm(N,axis=1);N[ln<1e-6]=[0,0,1];N/=np.linalg.norm(N,axis=1)[:,None]
F=F[np.linalg.norm(np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]),axis=1)>1e-12]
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
