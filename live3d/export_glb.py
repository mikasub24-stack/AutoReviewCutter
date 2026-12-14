import bpy,sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath='/home/claude/m44/MuseVideoStudio/assets/humans/h01.blend')
print('OBJ',[(o.name,o.type,len(o.data.vertices) if o.type=='MESH' else '') for o in bpy.data.objects])
arm=[o for o in bpy.data.objects if o.type=='ARMATURE']
print('BONES',[b.name for b in arm[0].data.bones][:30] if arm else None)
bpy.ops.export_scene.gltf(filepath='/home/claude/live3d/assets/h01.glb',export_format='GLB',export_image_format='JPEG',export_apply=False,export_animations=False,export_skins=True,export_cameras=False,export_lights=False)
