import bpy,sys,json,math,random,types
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix,Euler
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath='/home/claude/m44/MuseVideoStudio/assets/humans/h01.blend')
SRC='/home/claude/m44/MuseVideoStudio/src/'
HUMDIR=Path('/home/claude/m44/MuseVideoStudio/assets/humans')
g={'bpy':bpy,'json':json,'math':math,'random':random,'Path':Path,'Vector':Vector,'Quaternion':Quaternion,'Matrix':Matrix,'Euler':Euler,'ASSETS':HUMDIR.parent,'HUM':HUMDIR,'HAVE_HUM':True,'__name__':'lh'}
import os
try:
    exec(compile(open(SRC+'life-human.py',encoding='utf-8').read(),'life-human.py','exec'),g)
    print('EXEC_OK')
except Exception as e:
    import traceback;traceback.print_exc()

rig=bpy.data.objects['Human.rig']
for o in bpy.data.objects:
    if o.type=='MESH' and ('helmet' in o.name or 'casco' in o.name):
        o.hide_viewport=False; o.hide_render=False
        for m in o.modifiers:
            if m.type=='SUBSURF': m.show_viewport=False
for im in bpy.data.images:
    try:
        if im.size[0]>1024 or im.size[1]>1024:
            k=1024/max(im.size[0],im.size[1]); im.scale(max(1,int(im.size[0]*k)),max(1,int(im.size[1]*k)))
    except Exception as e: print('IMG',im.name,e)
body=bpy.data.objects['Human']
for m in body.modifiers:
    if m.name=='Delete.mrgreaterthan_m1_helmet': m.show_viewport=False; m.show_render=False
for o in bpy.data.objects:
    if o.type=='MESH' and o.name!='Human':
        for m in o.modifiers:
            if m.type=='SUBSURF' and not ('helmet' in o.name or 'casco' in o.name): m.levels=1; m.render_levels=1

for o in list(bpy.data.objects):
    if o.name=='Human.high-poly': bpy.data.objects.remove(o,do_unlink=True)
HR=g['HRig'](rig)
d=g['hclips']()[0]
rig.rotation_mode='QUATERNION'
bpy.context.view_layer.objects.active=rig
for pb in rig.pose.bones: pb.rotation_mode='QUATERNION'
rig.animation_data_create()
S=bpy.context.scene; S.render.fps=30
HOLD_KEYS=[('run_','rifle'),('crouch_run','rifle'),('crawl','rifle'),('prone','rifle'),('creep','rifle'),('roll','rifle'),('kneel_fire','rifle'),('grenade','rifle'),('hit_dirt','rifle'),('duck','rifle'),('get_up','rifle'),('reload','rifle'),('plant_charge','rifle'),('phone','phone'),('sip','cup'),('cup','cup'),('photo','photo'),('menu','menu'),('bag','bag'),('cane','cane'),('hold_up','photo'),('rifle','rifle'),('spear','spear'),('flag','flag'),('letter','letter')]
hold_of=lambda pose: next((w for k,w in HOLD_KEYS if k in pose),'')
PJ=json.load(open('/home/claude/live3d/poses.json'))
MOVES=set(g['MOTION'])|{'walk','walk_cane','walk_bag','walk_rifle','walk_spear'}
ONCES=set(g['ONCE'])
def bake_action(name,frames,fn):
    act=bpy.data.actions.new(name); rig.animation_data.action=act
    for f in range(frames):
        spec=fn(f)
        basis,hips=HR.solve(spec)[:2]; HR.apply(basis,hips)
        for pb in rig.pose.bones: pb.keyframe_insert('rotation_quaternion',frame=f+1)
        rig.pose.bones['mixamorig:Hips'].keyframe_insert('location',frame=f+1)
    act.use_fake_user=True
fps=d['fps']
for cname,c in d['clips'].items():
    bake_action('clip_'+cname,c['n'],lambda f,cname=cname:{'clip':cname,'fr':float(f)})
    print('BAKED clip',cname,c['n'],c.get('loop'),flush=True)
for pose in PJ['poses']:
    hold=hold_of(pose)
    # tĩnh / đứng tại chỗ (2 giây, JS chạy đi-về); speaks=True cho các tư thế đứng nói
    bake_action('pose_'+pose,60,lambda f,pose=pose,hold=hold: g['hu_spec'](pose,hold,False,f/30.,float(f%31),False,False,None,f/30.,1.))
    if pose in ('stand','hold_rifle','sit','sit_cup','sit_sip','stand_cup','stand_sip','stand_rail','stand_phone'):
        bake_action('talk_'+pose,60,lambda f,pose=pose,hold=hold: g['hu_spec'](pose,hold,False,f/30.,float(f%31),True,True,None,f/30.,1.))
    if pose in MOVES:
        n=31 if pose.startswith('walk') else 30
        bake_action('move_'+pose,n,lambda f,pose=pose,hold=hold: g['hu_spec'](pose,hold,True,f/30.,float(f%31),False,False,None,f/30.,1.))
    if pose in ONCES:
        bake_action('once_'+pose,70,lambda f,pose=pose,hold=hold: g['hu_spec'](pose,hold,False,f/30.,float(f%31),False,False,None,f/30.,1.))
    print('BAKED pose',pose,flush=True)
rig.animation_data.action=None
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/h01.glb',export_format='GLB',export_image_format='JPEG',export_apply=True,export_animations=True,export_animation_mode='ACTIONS',export_skins=True,export_force_sampling=True,export_cameras=False,export_lights=False)
print('EXPORTED')
