"""Build a metric GLB from measured support, with editable layers and no invented furniture."""
from pathlib import Path
import json,struct
import numpy as np
from scipy.ndimage import binary_closing,label
from scipy.spatial import cKDTree
from observations import sparse

def horizontal_cells(p,z,size,epsilon):
    sel=p[np.abs(p[:,2]-z)<epsilon]
    if len(sel)<8:return np.empty((0,2))
    xy=np.floor(sel[:,:2]/size).astype(int)
    base=xy.min(axis=0)-3;xy-=base
    a=np.zeros(xy.max(axis=0)+4,bool);a[tuple(xy.T)]=True
    # Close only tiny cracks within observed surfaces.
    v=binary_closing(a,structure=np.ones((3,3)))
    c,n=label(v)
    ok=(np.bincount(c.ravel())[c]>=8)&v
    return (np.argwhere(ok)+base+.5)*size

def pans(xy,z,step):
    if not len(xy):return np.empty((0,4,3))
    uv=xy[:,None,:]+step*.5*np.array([[[-1,-1],[1,-1],[1,1],[-1,1]]])
    return np.concatenate([uv,np.full((*uv.shape[:2],1),z)],axis=2)
def wall_tiles(p,w):
    axis=w['axis'];other=1-axis
    ok=(np.abs(p[:,axis]-w['at'])<.08)&(p[:,other]>=w['lo'])&(p[:,other]<=w['hi'])&(p[:,2]>.05)&(p[:,2]<2.6)
    v=np.column_stack([p[ok,other],p[ok,2],p[ok,axis]])
    q=pans(horizontal_cells(v,w['at'],.11,.08),w['at'],.11)
    return q[:,:,[2,0,1] if not axis else [0,2,1]]
def surfels(p):
    if len(p)<10:return np.empty((0,4,3))
    tree=cKDTree(p)
    d,ix=tree.query(p,k=10)
    v=p[ix];v-=v.mean(axis=1,keepdims=True)
    val,vec=np.linalg.eigh(v.transpose(0,2,1)@v)
    radius=np.clip(d[:,3]*.59,.021,.064)[:,None]
    a=vec[:,:,1]*radius;b=vec[:,:,2]*radius
    return np.stack([p-a-b,p+a-b,p+a+b,p-a+b],axis=1)[d[:,3]<.19]
def features(p,ws,ds):
    faces=[wall_tiles(p,w) for w in ws]
    tables=[]
    for desk in ds:
        ok=np.all(np.abs(p[:,:2]-desk['center'])<=np.array(desk['size'])/2+.04,axis=1)
        tables.append(pans(horizontal_cells(p[ok],desk['height'],.075,.05),desk['height'],.075))
    return np.vstack(faces) if faces else np.empty((0,4,3)),np.vstack(tables) if tables else np.empty((0,4,3))

def export(path,p,ws,ds,ceiling):
    w,d=features(p,ws,ds)
    floor=horizontal_cells(p,0,.125,.052)
    high=p[(p[:,2]>.07)&(p[:,2]<ceiling-.075)]
    details=high
    if len(w)+len(d):
        details=details[cKDTree(np.vstack([w,d]).mean(axis=1)).query(details)[0]>.065]
    layers=[('Floor',pans(floor,0,.125),'9bb8c2'),('Walls',w,'8facc2'),('Worktops',d,'ecad61'),
            ('Objects',surfels(details[details[:,2]<1.46]),'3d9d9d'),
            ('Upper',surfels(details[details[:,2]>=1.46]),'7791ab'),
            ('Ceiling',pans(horizontal_cells(p,ceiling,.13,.060),ceiling,.13),'cedbdf')]
    write_glb(path,layers)
    return {'floor_m2':round(len(floor)*.125**2,2),'triangles':sum(len(v)*2 for _,v,_ in layers),'layers':{k:len(v)*2 for k,v,_ in layers}}

def write_glb(path,layers):
    doc=dict(asset={'version':'2.0','generator':'TwinBridge measured lab'},scene=0,scenes=[{'nodes':[]}],
             meshes=[],materials=[],nodes=[],accessors=[],bufferViews=[],buffers=[])
    data=bytearray()
    def acc(a,typ,kind,target):
        view=len(doc['bufferViews'])
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=a.nbytes,target=target))
        data.extend(a.tobytes())
        doc['accessors'].append(dict(bufferView=view,componentType=kind,count=len(a),type=typ,min=a.min(axis=0).reshape(-1).tolist(),max=a.max(axis=0).reshape(-1).tolist()))
        return len(doc['accessors'])-1
    for name,v,color in layers:
        if not len(v):continue
        xyz=np.ascontiguousarray(v.reshape(-1,3)[:,[0,2,1]]*[1,1,-1],dtype='<f4')
        idx=(np.arange(len(v))[:,None]*4+[0,1,2,0,2,3]).reshape(-1).astype('<u4')
        a=acc(xyz,'VEC3',5126,34962);b=acc(idx,'SCALAR',5125,34963)
        rgb=[(x/255)**2.2 for x in bytes.fromhex(color)]
        i=len(doc['nodes'])
        doc['materials'].append(dict(name=name,doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[*rgb,1.],roughnessFactor=.93,metallicFactor=0)))
        doc['meshes'].append(dict(name=name,primitives=[dict(attributes={'POSITION':a},indices=b,material=i,mode=4)]))
        doc['nodes'].append(dict(name=name,mesh=i));doc['scenes'][0]['nodes'].append(i)
    doc['buffers'].append(dict(byteLength=len(data)))
    js=json.dumps(doc,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
    Path(path).write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(data),len(js),0x4e4f534a)+js+struct.pack('<II',len(data),0x004e4942)+data)
