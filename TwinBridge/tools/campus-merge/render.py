import bpy, sys, math
from pathlib import Path
d=Path(sys.argv[sys.argv.index('--')+1])/'work/campusmerge'
args=sys.argv[sys.argv.index('--')+2:]
s=bpy.context.scene
s.render.resolution_x=int(args[0]);s.render.resolution_y=int(int(args[0])*1050/1600)
s.cycles.samples=int(args[1]);s.cycles.use_denoising=True
s.cycles.device='CPU'
s.render.use_persistent_data=True
s.render.threads_mode='FIXED';s.render.threads=8
for frame in args[2:]:
 s.frame_set(int(frame))
 print(s.frame_current,s.camera.name,s.camera.location,flush=True)
 s.render.filepath=str(d/('view-'+frame+'-'+args[0]+'.png'))
 bpy.ops.render.render(write_still=True)
