import bpy
bpy.ops.wm.open_mainfile(filepath='/home/claude/m44/MuseVideoStudio/assets/humans/h01.blend')
for o in bpy.data.objects:
    if o.type=='MESH': print(o.name,[(m.type,m.name,getattr(m,'show_viewport',None),getattr(m,'show_render',None)) for m in o.modifiers],len(o.data.vertices),o.hide_render,o.hide_viewport, len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0)
