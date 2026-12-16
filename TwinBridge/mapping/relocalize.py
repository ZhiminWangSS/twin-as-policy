"""Independent relocalization against the rendered Blender geometry, without a pose prior."""
import argparse,struct,json,hashlib
from pathlib import Path
import numpy as np
from observations import ROOT,apply,pose_to
from register import register,model_surface
from lab import floor_scan,PUBLIC,dump

def measured_surface(v):
    if not (v.startswith('r') and v[1:].isdigit()):raise ValueError('invalid version')
    buf=(PUBLIC/v/'lab.glb').read_bytes()
    report=json.loads((PUBLIC/v/'report.json').read_text())
    if hashlib.sha256(buf).hexdigest()!=report['glb_sha256']:raise ValueError('incorrect GLB')
    end=20+struct.unpack_from('<I',buf,12)[0]
    doc=json.loads(buf[20:end]);out=[]
    for mesh in doc['meshes']:
        if mesh['name'] in ['Floor','Ceiling']:continue
        idx=mesh['primitives'][0]['attributes']['POSITION']
        att=doc['accessors'][idx];view=doc['bufferViews'][att['bufferView']]
        q=np.frombuffer(buf,'<f4',count=3*att['count'],offset=end+8+view.get('byteOffset',0)).reshape(-1,3)
        q=q[:,[0,2,1]]*[1,-1,1]
        out.extend([q,q.reshape(-1,4,3).mean(axis=1)])
    return np.vstack(out)
def localize(directory,v):
    p,b,F,quality,epoch=floor_scan(directory)
    lab=register(p,measured_surface(v))
    campus=register(p,model_surface())
    result=dict(source=directory.name,epoch=epoch,reference=v,floor=quality,measured=lab,campus=campus,
                measured_pose=None,lab_from_O=None,campus_pose=None,campus_from_O=None,shadow=True,verified=False)
    aligned=None
    if lab['accepted']:
        M=np.array(lab['best']['matrix'])
        result['lab_from_O']=(M@F).tolist()
        result['measured_pose']=pose_to(b,M@F)[0].tolist()
        aligned=apply(p,M)
    if campus['accepted']:
        W=np.array(campus['best']['matrix']);W[2,3]=8.82
        result['campus_from_O']=(W@F).tolist()
        result['campus_pose']=pose_to(b,W@F)[0].tolist()
    return result,aligned
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('directory',type=Path)
    ap.add_argument('--version',default=None)
    ap.add_argument('--save-validation',action='store_true')
    args=ap.parse_args()
    v=args.version or json.loads((PUBLIC/'latest.json').read_text())['version']
    r,aligned=localize(args.directory,v)
    if args.save_validation:
        if args.directory.resolve()!=(ROOT/'archive/1797337798396').resolve() or v!='r002':
            raise ValueError('Use only the held-out run and the pre-fusion R002 model')
        if aligned is None:raise ValueError('alignment rejected')
        xyz=aligned[(aligned[:,2]>.12)&(aligned[:,2]<2.48)]
        (PUBLIC/'validation-points.json').write_text(json.dumps(np.rint(xyz*1000).astype(int).reshape(-1).tolist(),separators=(',',':')))
        dump(PUBLIC/'validation.json',r)
    print(json.dumps(r,ensure_ascii=False,indent=2))
