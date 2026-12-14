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

LINES=open(SRC+'life-blender.py',encoding='utf-8').read().split('\n')
import ast
_t=ast.parse('\n'.join(LINES))
for n in _t.body:
    if isinstance(n,ast.FunctionDef) and n.name in ('set_scene','war_set','war_indoor'):
        exec(compile(ast.Module([n],[]),'life-blender-set.py','exec'),g)
print('SET_OK','set_scene' in g,flush=True)
g['ENV_OK']=False
g['SKINS']=['C58D68']
try: exec('\n'.join(LINES[718:728]),g)
except Exception as _e: print('LD_FAIL',_e)
roots={}
CIV=[k for k in g['SETS'] if k not in g['WAR_OUT'] and k!='warroom']
print('PLACES',CIV,flush=True)
for k in CIV:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
    before=set(bpy.data.objects)
    try:
        g['set_scene'](k,'day',5)
    except Exception as e:
        print('FAIL',k,type(e).__name__,str(e)[:200]); traceback.print_exc(); continue
    new=[o for o in bpy.data.objects if o.type in ('MESH','EMPTY','CURVE')]
    e=bpy.data.objects.new('P_'+k,None); bpy.context.scene.collection.objects.link(e)
    for o in new:
        if o.parent is None and o is not e: o.parent=e
    print('OK',k,len(new),flush=True)
    sel=[e]+new
    for o in bpy.data.objects: o.select_set(False)
    for o in sel: 
        try: o.select_set(True)
        except Exception: pass
    bpy.ops.export_scene.gltf(filepath=f'/home/claude/live3d/assets/place_{k}.glb',export_format='GLB',export_image_format='JPEG',use_selection=True,export_apply=True,export_cameras=False,export_lights=False,export_yup=True)

# ghế và bàn đúng như Muse (mỗi nơi một màu ghế)
for k in CIV:
    for nb in (False,True):
        if nb and k!='train': continue
        for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
        try: g['seat'](0,0,g['SETS'][k][2],back=not nb)
        except Exception as e: print('SEATFAIL',k,e); continue
        new=[o for o in bpy.data.objects if o.type=='MESH']
        e=bpy.data.objects.new('SEAT_'+k+('_nb' if nb else ''),None); bpy.context.scene.collection.objects.link(e)
        for o in new:
            if o.parent is None: o.parent=e
        for o in bpy.data.objects: o.select_set(False)
        for o in [e]+new: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=f'/home/claude/live3d/assets/seat_{k}{"_nb" if nb else ""}.glb',export_format='GLB',use_selection=True,export_apply=True,export_cameras=False,export_lights=False,export_yup=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
g['table'](0,0,'A07B57')
new=[o for o in bpy.data.objects if o.type=='MESH']; e=bpy.data.objects.new('TABLE',None); bpy.context.scene.collection.objects.link(e)
for o in new:
    if o.parent is None: o.parent=e
for o in bpy.data.objects: o.select_set(False)
for o in [e]+new: o.select_set(True)
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/table.glb',export_format='GLB',use_selection=True,export_apply=True,export_cameras=False,export_lights=False,export_yup=True)
print('DONE')
