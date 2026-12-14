import bpy,sys,json,math,random,types,bmesh,traceback
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix,Euler
bpy.ops.wm.read_factory_settings(use_empty=True)
SRC='/home/claude/m44/MuseVideoStudio/src/'
g={'bpy':bpy,'json':json,'math':math,'random':random,'Path':Path,'Vector':Vector,'Quaternion':Quaternion,'Matrix':Matrix,'Euler':Euler,'bmesh':bmesh,'__name__':'lw','ASSETS':Path('/home/claude/m44/MuseVideoStudio/assets'),'HERE':Path(SRC)}
g['S']=types.SimpleNamespace(collection=bpy.context.scene.collection,scene=bpy.context.scene)
sys.argv=['x','--','/tmp/bw/tl.json','/tmp/bw/out.mp4']
g['__file__']=SRC+'life-blender.py'
pre=''.join(open(SRC+'life-blender.py',encoding='utf-8').readlines()[:529])
try: exec(compile(pre,'life-blender-pre.py','exec'),g); print('PRE_OK',flush=True)
except Exception: traceback.print_exc()
g['FIN']=True
for f in ('life-env.py','life-world.py','life-vehicles.py','life-vehicles-hd.py'):
    try:
        exec(compile(open(SRC+f,encoding='utf-8').read(),f,'exec'),g); print('LOADED',f,flush=True)
    except Exception as e:
        print('LOAD_FAIL',f); traceback.print_exc()
roots={}
def grab(name,fn):
    before=set(bpy.data.objects)
    try:
        r=fn()
    except Exception as e:
        print('FAIL',name,type(e).__name__,str(e)[:160]); 
        for o in set(bpy.data.objects)-before: bpy.data.objects.remove(o,do_unlink=True)
        return
    new=[o for o in set(bpy.data.objects)-before]
    rs=[o for o in new if o.parent is None]
    if not rs: print('EMPTY',name); return
    if len(rs)>1:
        e=bpy.data.objects.new('W_'+name,None); bpy.context.scene.collection.objects.link(e)
        for o in rs: o.parent=e
        rs=[e]
    rs[0].name='W_'+name; roots[name]=rs[0]; print('OK',name,len(new),flush=True)
R=lambda s:random.Random(s)
V=g['vehicle']
grab('hedgehog',lambda: g['hedgehog'](0,0,0.3,None))
grab('sailboat',lambda: V('sailboat',0,0,0,0,R(3)))
grab('bunker',lambda: g['bunker'](0,0,R(11),None,None,None))
grab('wire',lambda: g['barbed_wire'](-3,3,0,R(12),None,None))
print('ROOTS',sorted(roots))
for o in bpy.data.objects:
    if o.type=='MESH':
        for m in o.modifiers:
            if m.type=='SUBSURF': m.levels=min(m.levels,1); m.render_levels=min(m.render_levels,1)
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/world2.glb',export_format='GLB',export_image_format='JPEG',export_apply=True,export_animations=False,export_cameras=False,export_lights=False)
print('WORLD_EXPORTED',len(roots))
