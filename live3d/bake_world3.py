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
pull('life-battle.py',{'_span_mesh','_pier_obj','_steel_mat','_conc_mat','_mkobj','_approach','_beam','_cube'})
print('PULLED',[k for k in ('_span_mesh','_pier_obj','_steel_mat','_conc_mat','_mkobj') if k in g])
g['SKINS']=['C58D68']
lines=open(SRC+'life-blender.py',encoding='utf-8').read().split('\n')
exec('\n'.join(lines[718:728]),g)
M=g['material']; PB=g['pbr']
def tryp(n,*a,**k):
    try: return PB(n,*a,**k)
    except Exception as e: print('PBRFAIL',n,e); return M('6a5f50')
bags=[M('A89B78'),M('9A8E6C'),M('8C8366')]
logs=tryp('bark_brown_02',1.0); dark=tryp('bark_brown_02',1.0,tint='2A241E')
earth=tryp('brown_mud_02',1.8)
grab('hedgehog',lambda: g['hedgehog'](0,0,0.3,None))
grab('bunker',lambda: g['bunker'](0,0,R(11),bags,logs,earth,0.))
grab('wire',lambda: g['barbed_wire'](-3,3,0,R(12),dark,M('2A2826')))
def span(kind,L,W,th):
    dm,sm=g['_span_mesh'](kind,L,W,th,R(5)); conc=g['_conc_mat'](); steel=g['_steel_mat']()
    od=g['_mkobj'](dm,'BridgeDeck',[conc]); os_=g['_mkobj'](sm,'BridgeSteel',[steel if kind=='truss' else conc])
    for o in (od,os_):
        for p_ in o.data.polygons: p_.use_smooth=False
    return od
grab('bridge_truss',lambda: span('truss',16.,5.2,.42))
grab('bridge_girder',lambda: span('girder',16.,6.0,.5))
grab('bridge_pier',lambda: g['_pier_obj'](0,0,-3.,2.,'girder',g['_conc_mat']()))
print('ROOTS',sorted(roots))
for o in bpy.data.objects:
    if o.type=='MESH':
        for m in o.modifiers:
            if m.type=='SUBSURF': m.levels=min(m.levels,1); m.render_levels=min(m.render_levels,1)
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/world2.glb',export_format='GLB',export_image_format='JPEG',export_apply=True,export_animations=False,export_cameras=False,export_lights=False)
print('WORLD_EXPORTED',len(roots))
