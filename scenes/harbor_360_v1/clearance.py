"""Geometry-only probe, also run after file reimport. All coordinates are world metres."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import ceil,dist
import bpy
def build(moving):
    vs=[];fs=[];owners=[]
    for o in bpy.context.scene.objects:
        if o.type!='MESH' or o.name.startswith('LiftCar')!=moving:continue
        mesh=o.data;mesh.calc_loop_triangles()
        off=len(vs);M=o.matrix_world
        vs.extend(M@v.co for v in mesh.vertices)
        fs.extend(tuple(off+i for i in tri.vertices) for tri in mesh.loop_triangles)
        owners.extend([o.name]*len(mesh.loop_triangles))
    assert len(fs)>0
    return BVHTree.FromPolygons(vs,fs,all_triangles=True),owners
def probe(points,edges,verbose=True):
    fixed,car=build(False),build(True)
    base=points['car1'][2]
    report=[];fail=[];total=0
    for e in edges:
        a,b=e['source'],e['target']
        A=Vector(points[a]);B=Vector(points[b])
        d=B-A;mode=e['mode']
        lift=mode=='lift';stair=mode=='stair'
        n=ceil(d.length/.020)
        assert n>0
        along=Vector((d.x,d.y,0)).normalized() if not lift else Vector((0,1,0))
        side=Vector((-along.y,along.x,0))
        up=Vector((0,0,1))
        pitch=d.normalized() if stair else along
        # 3 x 2 x 2 circumspheres cover 0.78 x 0.46 x 0.40 m torso.
        centers=[pitch*x+side*y+up*z for x in (-.26,0,.26) for y in (-.115,.115) for z in (.34,.54)]
        r=(.13**2+.115**2+.1**2+2*.13*.1*abs(pitch.z))**.5
        margin=1;dzmax=0;worst=0;prev=None
        for i in range(n+1):
            p=A+d*(i/n)
            dz=(p.z if lift else max(A.z,B.z) if a.startswith('car') or b.startswith('car') else base)-base
            trees=[(*fixed,Vector((0,0,0))),(*car,up*dz)]
            bad=[];support=[]
            for y in [0,-.155,.155]:
                hits=[]
                for tree,owners,offset in trees:
                    v,norm,index,_=tree.ray_cast(p+side*y+up*.255-offset,-up,.51)
                    if v is not None:hits.append((v.z+offset.z,norm.z,owners[index]))
                if not hits:
                    bad.append(('no support',y));continue
                z,nz,name=max(hits)
                support.append(z)
                dzmax=max(dzmax,abs(z-p.z))
                if abs(z-p.z)>(.159 if stair else .085) or nz<.85:bad.append(('support',name,round(z-p.z,3),nz))
            if len(support)==3:
                step=max(support)-min(support)
                if prev is not None:step=max(step,abs(support[0]-prev))
                prev=support[0];worst=max(step,worst)
                if step>.16:bad.append(('step',step))
            for c in centers:
                for tree,owners,offset in trees:
                    hit,_,idx,l=tree.find_nearest(p+c-offset,r+.12)
                    if hit is None:continue
                    if l>=r:margin=min(margin,l-r)
                    if l<r:
                        # Refine an overlapping covering sphere into eight circumspheres.
                        for dx in [-.065,.065]:
                            for dy in [-.0575,.0575]:
                                for dh in [-.05,.05]:
                                    _,_,idx2,l2=tree.find_nearest(p+c+pitch*dx+side*dy+up*dh-offset,r/2+.12)
                                    if idx2 is not None:margin=min(margin,l2-r/2)
                                    if idx2 is not None and l2<r/2:bad.append(('body',owners[idx2],round(l2-r/2,4)))
            if bad:
                fail.append((a,b,i,tuple(round(q,3) for q in p),bad[0]))
            total+=1
        report.append(dict(edge=[a,b],samples=n+1,max_ground_residual_m=round(dzmax,5),max_step_m=round(worst,5),body_margin_capped_m=round(min(margin,.12),5)))
    if fail:
        for k in sorted(set((x[0],x[1]) for x in fail)):print('FAIL',next(x for x in fail if x[:2]==k),flush=True)
    print(f'BVH: {len(edges)} edges, {total} poses, {len(fail)} failures',flush=True)
    assert not fail,(len(fail),fail[:3])
    return dict(edges_tested=len(report),poses=total,downward_rays=3*total,failures=len(fail),max_spacing_m=.020,body_size_m=[.78,.46,.4],belly_m=.24,support_offsets_m=[0,-.155,.155],max_step_m=.16,method='Evaluated world mesh triangles. Three downward rays, twelve enclosing spheres per pose. Torso pitch follows tread centerline. Lift deck follows robot height between stops.',per_edge=report)
