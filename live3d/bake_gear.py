import bpy,sys,json,math,random,types,bmesh
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix,Euler
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath='/home/claude/m44/MuseVideoStudio/assets/humans/h01.blend')
SRC='/home/claude/m44/MuseVideoStudio/src/'
HUMDIR=Path('/home/claude/m44/MuseVideoStudio/assets/humans')
g={'bpy':bpy,'json':json,'math':math,'random':random,'Path':Path,'Vector':Vector,'Quaternion':Quaternion,'Matrix':Matrix,'Euler':Euler,'ASSETS':HUMDIR.parent,'HUM':HUMDIR,'HAVE_HUM':True,'__name__':'lh'}
g['S']=types.SimpleNamespace(collection=bpy.context.scene.collection)
for f in ('life-human.py','life-gear.py'):
    exec(compile(open(SRC+f,encoding='utf-8').read(),f,'exec'),g)
print('EXEC_OK')
rig=bpy.data.objects['Human.rig']; body=bpy.data.objects['Human']
fit=g['head_fit'](body) if 'head_fit' in g else (0.,0.)
for o in list(bpy.data.objects):
    if o is not rig and o.type=='MESH': bpy.data.objects.remove(o,do_unlink=True)
print('FIT',fit)
k=rig.data.bones['mixamorig:Hips'].head_local.z/.941
R=lambda s:random.Random(s)
bmesh_=g['bmesh']; fin=g['_finish']; gm=g['gmat']; ba=g['_bone_attach']
made=[]
def sub(o,l=1):
    md=o.modifiers.new('sub','SUBSURF'); md.levels=l; md.render_levels=l
for style in ['brodie','sidecap','adrian','ssh40','stahl','type98','slouch','boonie','pith','nonla','peaked','ushanka']:
    try:
        bm=g['hat_mesh'](style,R(1),'7A7A5A','3A2E22')
        bmesh.ops.translate(bm,vec=(0.,fit[1],fit[0]),verts=list(bm.verts))
        o=fin(bm,'G_hat_'+style,[gm('hat','7A7A5A',.72,0.,(70,.06)),gm('hatband','3A2E22',.7)]); sub(o); ba(o,rig,'mixamorig:Head'); made.append(o)
    except Exception as e: print('HAT_FAIL',style,e)
web='8A8460'; pc='6B6747'
mw=gm('web',web,.8,0.,(90,.06)); mp=gm('pouch',pc,.85,0.,(90,.06)); mm=gm('fitting','5A5648',.45,.8); mc=gm('canteen',pc,.85,0.,(80,.05))
for role in ('soldier','officer'):
    bm=g['belt_kit'](R(2),web,web,'5A5648',role,'us','')
    g['_zscale'](bm,k); o=fin(bm,'G_belt_'+role,[mw,mp,mm,mc]); ba(o,rig,'mixamorig:Hips'); made.append(o)
bm=g['officer_chest'](R(3)); g['_zscale'](bm,k); o=fin(bm,'G_chest_officer',[mw,gm('binocular','1E1F20',.5,.1,(80,.03)),mm]); ba(o,rig,'mixamorig:Spine2'); made.append(o)
for st in ('h','cross','y'):
    bm=g['straps'](R(4),st); g['_zscale'](bm,k); o=fin(bm,'G_straps_'+st,[mw,mp]); ba(o,rig,'mixamorig:Spine2'); made.append(o)
for pk in ('field','roll','rucksack','radio','sack','bread','medic'):
    try:
        bm=g['pack_mesh'](pk,R(5),k); g['_zscale'](bm,k)
        o=fin(bm,'G_pack_'+pk,[gm('pack',pc,.85,0.,(90,.07)),mw,gm('packroll',pc,.9,0.,(70,.06)),mm]); ba(o,rig,'mixamorig:Spine2' if pk!='bread' else 'mixamorig:Hips'); made.append(o)
    except Exception as e: print('PACK_FAIL',pk,e)
for kind in ('gaiter','puttee'):
    for side in ('Right','Left'):
        b=rig.data.bones.get('mixamorig:%sLeg'%side); bm=bmesh.new(); h,t=b.head_local.copy(),b.tail_local.copy(); d=t-h
        if kind=='gaiter': g['_cyl'](bm,h+d*.50,t+d*.02,.062,14,0,r2=.056)
        else:
            for i in range(7):
                u=.36+i*.095; g['_cyl'](bm,h+d*u,h+d*(u+.075),.060-.0016*i,12,0)
        o=fin(bm,'G_legs_%s_%s'%(kind,side),[gm('legs',pc,.9,0.,(90,.08))]); ba(o,rig,'mixamorig:%sLeg'%side); made.append(o)
# ---- hai tệp: trang bị gắn xương (cùng bộ xương, Y lên) và súng (toạ độ gốc của Blender)
for o in bpy.data.objects:
    if o.type=='MESH' and not o.name.startswith('G_'): bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/gear.glb',export_format='GLB',export_image_format='JPEG',export_apply=True,export_animations=False,export_skins=False,export_cameras=False,export_lights=False)
print('GEAR_EXPORTED',len(made))
for o in made:
    bpy.data.objects.remove(o,do_unlink=True)
guns=[]
for kind in g['GUN_KINDS']:
    try:
        o=g['build_gun'](kind,R(7)); o.name='GUN_'+kind; guns.append(o)
        for c in o.children: c.name='GUN_'+kind+'_'+c.name
        print('GUN',kind,o.get('muzzle'))
    except Exception as e: print('GUN_FAIL',kind,e)
bpy.data.objects.remove(rig,do_unlink=True) if False else None
for o in list(bpy.data.objects):
    if o.type=='ARMATURE' : o.hide_viewport=True
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/guns.glb',export_format='GLB',export_apply=True,export_yup=False,export_animations=False,export_skins=False,use_visible=True,export_cameras=False,export_lights=False)
print('GUNS_EXPORTED',len(guns))
