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
import ast
def pull(fname,names):
    src=open(SRC+fname,encoding='utf-8').read(); t=ast.parse(src)
    for n in t.body:
        if isinstance(n,(ast.FunctionDef,)) and n.name in names:
            exec(compile(ast.Module([n],[]),fname,'exec'),g)
g['SKINS']=['C58D68']
lines=open(SRC+'life-blender.py',encoding='utf-8').read().split('\n')
exec('\n'.join(lines[718:728]),g)

# nạp cả life-battle.py, bỏ qua lỗi cấp cao nhất để giữ các hàm đã định nghĩa
src=open(SRC+'life-battle.py',encoding='utf-8').read(); t=ast.parse(src); ok=0; bad=0
for n in t.body:
    try: exec(compile(ast.Module([n],[]),'life-battle.py','exec'),g); ok+=1
    except Exception as e: bad+=1; print('SKIP',getattr(n,'name',type(n).__name__),type(e).__name__,str(e)[:80])
print('BATTLE_LOADED',ok,bad,[k for k in ('pillbox','aa_gun','aa_fire') if k in g],flush=True)
M=g['material']; 
R=lambda s:random.Random(s)
for nm,fn in (('pillbox',lambda: g['pillbox'](0,0,R(3),'ww2',0.,False,True)),('pillbox_big',lambda: g['pillbox'](0,0,R(4),'ww2',0.,True,True)),('pillbox_round',lambda: g['pillbox'](0,0,R(8),'vietnam',0.,False,True)),('aa_gun',lambda: g['aa_gun'](R(5),0,0,0.,0.,1.12,2,'ww2'))):
    grab(nm,fn)
out=[v for v in roots.values()]
for k,v in roots.items():
    for o in bpy.data.objects: o.select_set(False)
    def sel(o):
        try: o.select_set(True)
        except Exception: return
        for c in o.children: sel(c)
    sel(v)
    bpy.ops.export_scene.gltf(filepath=f'/home/claude/live3d/assets/war_{k}.glb',export_format='GLB',use_selection=True,export_apply=True,export_cameras=False,export_lights=False,export_yup=True)
    print('EXPORTED',k,flush=True)
