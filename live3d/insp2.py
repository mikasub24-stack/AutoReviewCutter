import bpy
bpy.ops.wm.open_mainfile(filepath='/home/claude/m44/MuseVideoStudio/assets/humans/h01.blend')
for o in bpy.data.objects:
    if o.type=='MESH' and ('helmet' in o.name or 'casco' in o.name):
        vg=[g.name for g in o.vertex_groups][:6]
        print(o.name,'parent',o.parent.name if o.parent else None,o.parent_type,o.parent_bone,'loc',tuple(round(x,3) for x in o.location),'scale',tuple(round(x,3) for x in o.scale),'mods',[m.type for m in o.modifiers],'vg',len(o.vertex_groups),vg,'bbox z',round(min(v.co.z for v in o.data.vertices),3),round(max(v.co.z for v in o.data.vertices),3))
b=bpy.data.objects['Human']
print('head bone',[ (bn.name,tuple(round(x,3) for x in bn.head_local),tuple(round(x,3) for x in bn.tail_local)) for bn in bpy.data.objects['Human.rig'].data.bones if bn.name in('mixamorig:Head','mixamorig:HeadTop_End')])
