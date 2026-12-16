"""Create a self-contained read-only reference for the Go2. No camera, floor textures or login data."""
import sys, shutil, hashlib, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'mapping'))
from fusion import INDEX,OUT,read,sha,measured_surface,xyz_features,np
dest=Path(sys.argv[1])
dest.mkdir(exist_ok=True,parents=True)
meta=read(INDEX/'geometry.json')
lab=read(OUT.parent/'lab-v2/alignment.json')
assert lab['local_preview'] and lab['reference']=='r003'
assert sha(OUT/'campus.glb')==meta['glb_sha256'] and sha(INDEX/'floor.npz')==meta['index_sha256']
assert lab['reference_sha256']==sha(OUT.parent/'measured/r003/lab.glb')
with np.load(INDEX/'floor.npz') as f:
    np.savez_compressed(dest/'targets.npz',floor=xyz_features(f['xyz'],.075),room=xyz_features(measured_surface('r003'),.075))
calib=dict(model=meta['glb_sha256'],blend=meta['source'],T=meta['model_enu_from_v2'],B=lab['v2_from_lab'],
           targets=sha(dest/'targets.npz'),r003=lab['reference_sha256'])
(dest/'model.json').write_text(json.dumps(calib))
for filename in ['observations.py','register.py']:
    shutil.copy2(HERE.parent/'mapping'/filename,dest/filename)
for filename in ['onboard.py','guard.py','supervisor.py','read_result.py']:
    if (HERE/filename).exists():shutil.copy2(HERE/filename,dest/filename)
