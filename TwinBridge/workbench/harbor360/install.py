from pathlib import Path
import os,sys,shutil
site=Path('../site')
web=Path('../TwinBridge/web')
back=Path('previous')
back.mkdir(exist_ok=True)
def publish(src,dst):
    tmp=dst.with_suffix(dst.suffix+'.new')
    shutil.copyfile(src,tmp)
    os.replace(tmp,dst)
def stage(root):
    tgt=root/('scenes/harbor_360_v1' if root==site else 'harbor_360_v1');tgt.mkdir(exist_ok=True,parents=True)
    for f in Path('stage').iterdir():
        publish(f,tgt/f.name)
for f in [site/'index.html',site/'interactive.html',web/'interactive.html']:
    old=back/(f.parent.name+'-'+f.name)
    if not old.exists():shutil.copyfile(f,old)
if 'site' in sys.argv:
    stage(site)
    publish("legacy.html",site/"legacy.html")
    publish('unified.html',site/'harbor-check.html')
if 'shadow' in sys.argv:
    stage(web)
    publish('shadow.js',web/'harbor-shadow.js')
    publish('shadow.html',web/'harbor-check.html')
if 'activate' in sys.argv:
    for f in [site/'index.html',site/'interactive.html',web/'interactive.html']:
        assert (f.parent/'harbor-check.html').read_bytes()==Path('unified.html' if f.parent==site else 'shadow.html').read_bytes()
        publish(f.parent/'harbor-check.html',f)
if 'rollback' in sys.argv:
    for f in [site/'index.html',site/'interactive.html',web/'interactive.html']:
        publish(back/(f.parent.name+'-'+f.name),f)
