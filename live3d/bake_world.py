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
for kind,nats in [('tank',['us','de','su','jp','vn','gb']),('truck',['us','de','su']),('jeep',['us','de','su']),('halftrack',['us','de']),('howitzer',['us','de','su']),('fighter',['us','de','su','jp']),('bomber',['us','de','su']),('helicopter',['us','sv']),('destroyer',['us','de','jp']),('landing_craft',['us']),('patrol_boat',['sv','us']),('sampan',['vn']),('galley',['a']),('longship',['a']),('cog',['a']),('sailboat',[None]),('catapult',['a']),('trebuchet',['a']),('siege_tower',['a']),('ram',['a']),('chariot',['a']),('cart',['a'])]:
    for n in nats:
        grab('veh_%s_%s'%(kind,n or 'x'),lambda kind=kind,n=n: V(kind,0,0,0,0,R(3),n) if n else V(kind,0,0,0,0,R(3)))
for k in ('broad','pine'):
    for i in range(3):
        grab('tree_%s_%d'%(k,i),lambda k=k,i=i: g['tree'](0,0,8+i*1.5,R(10+i),k))
grab('palm',lambda: g['palm'](0,0,7,R(4)))
grab('bamboo',lambda: g['bamboo_clump'](0,0,R(5)))
grab('bush',lambda: g['bush'](0,0,1.))
grab('fern',lambda: g['bush'](0,0,1.,True))
grab('grass',lambda: g['grass_clump'](0,0,1.,R(6)))
for st in ('eu','vn','med','asia'):
    grab('house_'+st,lambda st=st: g['house'](0,0,6,5,0,R(7),st))
grab('church',lambda: g['church'](0,0,0,R(8)))
for kd in ('tent','a','pyramid','vn'):
    grab('tent_'+kd,lambda kd=kd: g['tent'](0,0,kd,R(9)))
grab('hedgehog',lambda: g['hedgehog'](0,0,0.3,None))
grab('bunker',lambda: g['bunker'](0,0,R(11),None,None,None))
grab('wire',lambda: g['barbed_wire'](-3,3,0,R(12),None,None))
print('ROOTS',sorted(roots))
for o in bpy.data.objects:
    if o.type=='MESH':
        for m in o.modifiers:
            if m.type=='SUBSURF': m.levels=min(m.levels,1); m.render_levels=min(m.render_levels,1)
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/world.glb',export_format='GLB',export_image_format='JPEG',export_apply=True,export_animations=False,export_cameras=False,export_lights=False)
print('WORLD_EXPORTED',len(roots))
