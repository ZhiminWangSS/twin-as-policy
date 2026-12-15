"""Optional Cycles detail views for the round 3 report. Does not save the scene.
Run blender --factory-startup -b tsinghua_info_harbor.blend -P review_surfaces.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
work = root / 'work' / 'round3'
pairs = [
    (30, 'North drive and curb paint', (2.35, 38, 1.35), (4.7, 39.5, .03), 23),
    (40, 'Herringbone paving and asphalt', (5.55, 41, 1.4), (5.34, 41.35, 0), 26),
    (43, 'Lawn and stepping stones', (33.1, 26.7, 1.3), (35.5, 25.2, -.4), 25),
]


def render():
    import bpy
    from mathutils import Vector
    sys.path.insert(0, str(root))
    from reconstruct_tsinghua_harbor import enu
    work.mkdir(exist_ok=True, parents=True)
    scene = bpy.context.scene
    assert scene.get('manifest') == 'campus_manifest.json'
    cam = scene.camera
    cam.data.type = 'PERSP'
    scene.render.resolution_x, scene.render.resolution_y = 800, 450
    scene.cycles.samples = 16
    for i, _, eye, target, lens in pairs:
        cam.location = enu(eye)
        cam.rotation_euler = (Vector(enu(target))-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.lens = lens
        scene.render.filepath = str(work / f'{i}.png')
        bpy.ops.render.render(write_still=True)
    subprocess.run([shutil.which('python3'), str(Path(__file__).resolve()), '--sheet'], check=True)


def sheet():
    from PIL import Image, ImageDraw, ImageFont
    canvas = Image.new('RGB', (1700, 1630), '#F3F4F1')
    draw = ImageDraw.Draw(canvas)
    def label(x,y,s,size,ink='#112C37'):
        font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',size)
        draw.text((x,y),s,font=font,fill=ink,anchor='lt')
    label(36,28,'SHENZHEN    /    FIELD MATERIALS                                     ROUND 03',22,'#067564')
    label(36,73,'Video reference',31)
    label(864,73,'Cycles material study',31)
    for j,(i,title,*_) in enumerate(pairs):
        y = 136+j*496
        ref = next((root/'real_video_frames').glob(f'frame_{i}_*.jpg'))
        label(36,y,f'Frame {i}   /   {ref.stem[-6:]}',20)
        label(864,y,title,20)
        for x,path in [(36,ref),(864,work / f'{i}.png')]:
            with Image.open(path) as im:
                canvas.paste(im.convert('RGB').resize((800,450),Image.Resampling.LANCZOS),(x,y+30))
    canvas.save(root/'review_surfaces.png')


if __name__=='__main__':
    sheet() if '--sheet' in sys.argv else render()
