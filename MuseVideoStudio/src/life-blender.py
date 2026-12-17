"""Procedural sets and articulated stylized cast for the Life timeline."""
import bpy, bmesh, json, math, random, hashlib, sys
from pathlib import Path
from mathutils import Vector

src, dst = map(Path, sys.argv[sys.argv.index('--')+1:])
T = json.loads(src.read_text(encoding='utf-8'))
FPS = T['fps']
HERE = Path(__file__).resolve().parent
ASSETS = Path(T['assets']) if T.get('assets') else HERE.parent / 'assets'   # app đã cài: thư mục tài nguyên nằm ngoài asar, đường dẫn do life-blender.cjs truyền vào
R = math.radians
V = Vector
M = {}
SUB = T.get('sub') or {}   # phụ đề 3D do người dùng chọn: {font, file, size, pos}; trống = như các bản trước
SUB_K = max(.5, min(2., float(SUB.get('size') or 1.)))
SUB_W = max(18, round(52 / SUB_K))   # số ký tự mỗi hàng: chữ to thì ít ký tự hơn

def sub_cy(nrows):
    """Tâm khối phụ đề trong không gian máy quay: dòng cuối ở pos (tỉ lệ chiều cao từ trên xuống), khối mọc lên phía trên. Khớp life-subtitle.js centreY."""
    pos = max(.5, min(.95, float(SUB.get('pos') or .898)))
    return (.5 - pos) * .9346 + (max(1, min(3, nrows)) - 1) * .025 * SUB_K

def sub_font():
    f = SUB.get('file')
    if not f:
        return None
    try:
        return bpy.data.fonts.load(str(f))
    except Exception:
        return None

def stable(*parts):
    return int.from_bytes(hashlib.sha256(repr(parts).encode()).digest()[:8], 'little')

# ---------------------------------------------------------------- hoàn thiện hình: chất liệu, bầu trời, nắng, độ sâu trường ảnh
FIN=False   # chỉ nhóm «Chiến tranh» dùng bước hoàn thiện hình (chất liệu, bầu trời, nắng, độ sâu trường ảnh)
def _rgb(s):
    c=tuple(int(s[i:i+2],16)/255 for i in (0,2,4))
    return tuple((x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4) for x in c)+(1,)

def _bump(nt,b,scale,strength,detail=6.):
    tc=nt.nodes.new('ShaderNodeTexCoord');n=nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
    bm=nt.nodes.new('ShaderNodeBump');bm.inputs['Strength'].default_value=strength;bm.inputs['Distance'].default_value=.015
    nt.links.new(tc.outputs['Object'],n.inputs['Vector']);nt.links.new(n.outputs['Fac'],bm.inputs['Height']);nt.links.new(bm.outputs['Normal'],b.inputs['Normal'])
    return tc,n

def _set(b,name,val):
    try:b.inputs[name].default_value=val
    except Exception:pass

def material(s,kind=''):
    if not FIN:kind=''
    elif not kind and s in SKINS:kind='skin'
    key=(s,kind)
    if key in M:return M[key]
    col=_rgb(s)
    m=bpy.data.materials.new(s); m.diffuse_color=col
    m.use_nodes=True
    nt=m.node_tree;b=nt.nodes.get('Principled BSDF'); b.inputs['Base Color'].default_value=col
    rough=.71
    if kind=='metal':
        _set(b,'Metallic',.88);rough=.34
    elif kind=='skin':
        _set(b,'Subsurface Weight',.10);_set(b,'Subsurface Radius',(1.0,.35,.2));rough=.50
        _set(b,'Specular IOR Level',.35)
    elif kind=='cloth':
        rough=.93;_bump(nt,b,260.,.30,4.)
    elif kind=='leather':
        rough=.52;_bump(nt,b,70.,.16,4.)
    elif kind=='wood':
        rough=.62;_bump(nt,b,34.,.22,5.)
    elif kind in ('ground','floor'):
        rough=.95
        tc,_n=_bump(nt,b,60. if kind=='ground' else 90.,.55 if kind=='ground' else .12,8.)
        n2=nt.nodes.new('ShaderNodeTexNoise');n2.inputs['Scale'].default_value=.55 if kind=='ground' else .9;n2.inputs['Detail'].default_value=7.
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        lo=tuple(x*(.62 if kind=='ground' else .86) for x in col[:3])+(1,);hi=tuple(min(1.,x*(1.22 if kind=='ground' else 1.07)) for x in col[:3])+(1,)
        ramp.color_ramp.elements[0].color=lo;ramp.color_ramp.elements[1].color=hi
        nt.links.new(tc.outputs['Object'],n2.inputs['Vector']);nt.links.new(n2.outputs['Fac'],ramp.inputs['Fac']);nt.links.new(ramp.outputs['Color'],b.inputs['Base Color'])
    b.inputs['Roughness'].default_value=rough
    M[key]=m
    return m

def sky(zenith,horizon,strength=1.):
    w=S.world;nt=w.node_tree
    for n in list(nt.nodes):
        if n.name not in ('World Output','Background'):nt.nodes.remove(n)
    bg=nt.nodes.get('Background');tc=nt.nodes.new('ShaderNodeTexCoord');sep=nt.nodes.new('ShaderNodeSeparateXYZ');ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.46;ramp.color_ramp.elements[0].color=(*horizon,1)
    ramp.color_ramp.elements[1].position=.80;ramp.color_ramp.elements[1].color=(*zenith,1)
    nt.links.new(tc.outputs['Generated'],sep.inputs['Vector']);nt.links.new(sep.outputs['Z'],ramp.inputs['Fac']);nt.links.new(ramp.outputs['Color'],bg.inputs['Color'])
    bg.inputs['Strength'].default_value=strength

def sun(tod,power=3.0):
    col={'morning':(1,.82,.62),'day':(1,.94,.82),'evening':(1,.60,.34),'night':(.50,.60,1)}[tod]
    pw={'morning':power*.8,'day':power,'evening':power*.75,'night':power*.18}[tod]
    d=bpy.data.lights.new('Sun','SUN');d.energy=pw;d.color=col;d.angle=math.radians(2.4)
    o=bpy.data.objects.new('Sun',d);S.collection.objects.link(o)
    o.location=(-6,-5,9 if tod!='evening' else 4.5);aim(o,(0,1,0))
    return o

def shape(kind,p,s,c,name=None,mat=''):
    if kind=='ball':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12,location=p)
    elif kind=='cone':
        bpy.ops.mesh.primitive_cone_add(vertices=16,location=p)
    elif kind=='cylinder':
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,location=p)
    elif kind=='handle':
        bpy.ops.mesh.primitive_torus_add(major_segments=24,minor_segments=10,location=p,rotation=(R(90),0,0))
    else:
        bpy.ops.mesh.primitive_cube_add(size=2,location=p)
    o=bpy.context.object; o.scale=s; o.data.materials.append(material(c,mat))
    if name:o.name=name
    if kind!='box':
        for q in o.data.polygons:q.use_smooth=True
    return o

def box(x,y,z,w,d,h,c,mat=''):
    return shape('box',(x,y,z),(w/2,d/2,h/2),c,None,mat)

def rounded(x,y,z,w,d,h,c,bevel=.045,mat=''):
    o=box(x,y,z,w,d,h,c,mat)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    b=o.modifiers.new('Soft edges','BEVEL');b.width=bevel;b.segments=3
    o.modifiers.new('Face normals','WEIGHTED_NORMAL')
    return o

def ball(p,s,c,mat=''):return shape('ball',p,s,c,None,mat)
def limb(p,q,r,c,mat=''):
    p,q=V(p),V(q); d=q-p
    o=ball((p+q)*.5,(r,r,max(r,d.length*.56)),c,mat)
    o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    return o

SETS={
'home':('DDB392','9C745D','315D61'), 'cafe':('E4B981','765344','658C89'),
'kitchen':('C9D9CD','A18461','467568'), 'bedroom':('CBD4E3','B18A75','676692'),
'office':('C8D6DE','9B8E7F','647F8E'), 'clinic':('E2F0E9','A1AFA7','568D7F'),
'classroom':('E8D7B4','BA936A','416D63'), 'museum':('DFD1BE','946D56','926257'),
'library':('D7B998','99705D','72513C'), 'workshop':('BAA991','84776B','86534D'),
'train':('C8D9D6','7B8D90','407A79'), 'street':('CED9DF','918A80','AA654B'),
'park':('B5D5BF','82A17B','AB7553'), 'porch':('CCD6A8','AD8564','46725F'),
'garden':('B5CF9D','92AA79','955F44'), 'market':('DCD2A9','AC9473','A94D4B'),
'lakeside':('A9CED4','93AB81','6F9AAD'),
}
OUT={'street','park','garden','market','lakeside','porch'}
TABLE={'cafe','office','kitchen','classroom','library'}
BOOK=['C77965','7D9F99','717A9D','CDAB67','8D7660','AFA17F']
DARK='39404B'; IVORY='F4E6CF'

def plant(x,y,z=.0,size=1.):
    box(x,y,z+.14*size,.27*size,.25*size,.29*size,'B77359')
    for i in range(6):
        a=i*2.4
        o=ball((x+math.cos(a)*.13*size,y+math.sin(a)*.12*size,z+.29*size+.041*i*size),(.09*size,.05*size,.20*size),['688C50','8BA461','426D55'][i%3]);o.rotation_euler.y=math.cos(a)*.48

def seat(x,y,col,back=True):
    for off in (-.21,.21):
        box(x+off,y,.22,.1,.50,.44,'604C40')
    rounded(x,y,.46,.58,.56,.13,col)
    if back:rounded(x,y+.24,.71,.58,.10,.48,col)

def table(x,y,col):
    rounded(x,y,.80,1.18,.74,.10,col)
    for u in (-.46,.46):
        box(x+u,y,.36,.11,.56,.74,'5A493E')

def window(x,y,z,p,tod):
    box(x,y,z,2.1,.12,1.42,p)
    box(x,y-.078,z,1.90,.054,1.23, '667797' if tod=='night' else 'A3CDD6')
    for off in (-.52,.52):
        box(x+off,y-.12,z,.04,.05,1.21,IVORY)
    box(x,y-.125,z,1.92,.06,.045,IVORY)

# ---------------------------------------------------------------- «Chiến tranh»: bối cảnh và trang phục (hoạt hình cách điệu, không máu me)
NEW_WAR_PLACES={'sea','sky','airfield','hamlet','mountain','landing','desert','snow','river'}
WAR_OUT={'battlefield','trench','ruins','fortress','warcamp','jungle'}|NEW_WAR_PLACES
WAR_SETS={'battlefield','trench','ruins','fortress','warcamp','jungle','warroom'}|NEW_WAR_PLACES
ROUGH_SEAT={'battlefield','trench','ruins','fortress','warcamp','jungle'}|NEW_WAR_PLACES
SETS.update({
'battlefield':('B6C4CE','8D9863','5B4A3C'), 'trench':('B6C4CE','7B6649','5A4630'),
'ruins':('B6C4CE','8A8479','6B5B50'), 'fortress':('B6C4CE','9A9588','6B6F78'),
'warcamp':('B6C4CE','88784F','7C6B45'), 'jungle':('B6C4CE','4E6B3C','3F5A33'),
'warroom':('CDBF9F','6B5640','7A4B3A'),
'sea':('B6C4CE','5A6670','4A545C'), 'sky':('B6C4CE','6A7078','4A5058'), 'airfield':('B6C4CE','8A8A7C','6A6A5C'), 'hamlet':('B6C4CE','8A7E62','6B5B3A'),
'mountain':('B6C4CE','7A7468','5A5448'), 'landing':('B6C4CE','C8B88A','8A7A5A'), 'desert':('B6C4CE','C8AE78','9A8458'), 'snow':('B6C4CE','D8DCE2','9AA0A8'), 'river':('B6C4CE','5A7A5C','3F5A3A'),
})
OUT|=WAR_OUT
ERA=T.get('era','')
# trang phục theo thời kỳ và phe: (áo, quần, kim loại/mũ). Hai phe chỉ khác màu để người xem phân biệt, không dùng huy hiệu thật.
UNI={
'ancient':{'a':('9A3B35','5E4B3C','8D979E'),'b':('2F5D8A','4D4A45','A68A55')},
'ww2':{'a':('66704C','54583F','6B7350'),'b':('6E7077','4B4E56','696C73')},
'vietnam':{'a':('6B7447','4F5A38','6D7549'),'b':('59693F','3F4A33','55663F')},
'fiction':{'a':('3F6E8C','2F4C5E','B58A4A'),'b':('B0532F','5A3A30','A9B1B8')},
}
SIDES=T.get('sides') or []   # hai nước (Thế chiến 2 / Việt Nam): màu áo + cờ thật, do life-nations.js chọn
def uniform(side):
    if ERA in ('ww2','vietnam') and len(SIDES)==2 and all(len(x.get('uniform') or ())==3 for x in SIDES):
        return {'a':tuple(SIDES[0]['uniform']),'b':tuple(SIDES[1]['uniform'])}, 'b' if side=='b' else 'a'
    return UNI.get(ERA) or UNI['fiction'], 'b' if side=='b' else 'a'
def side_col(side,i=0):
    u,s=uniform(side);return u[s][i]

def glow(p,s,color,strength=6.):
    o=ball(p,s,color)
    m=bpy.data.materials.new('glow '+color);m.use_nodes=True
    c=tuple(int(color[i:i+2],16)/255 for i in (0,2,4))
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*c,1);b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=strength
    o.data.materials.clear();o.data.materials.append(m)
    return o

def point_light(name,p,energy,color=(1,.62,.30),radius=.25):
    d=bpy.data.lights.new(name,'POINT');d.energy=energy;d.color=color;d.shadow_soft_size=radius
    o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=p
    return o

def smoke(x,y,rng,h=7,w=1.):
    cols=['4C4844','5D5955','6F6B67','817D79','96928E']
    for i in range(h):
        r=(.42+.16*i)*w
        ball((x+math.sin(i*1.3+x)*.30*w+i*.10,y+rng.uniform(-.2,.2),.30+i*.62*w),(r,r*.9,r*.85),cols[min(4,i*5//h)])

def hills(rng,cols,y0=13.,n=6,spread=15.,hmax=3.2):
    for i in range(n):
        x=(i-(n-1)/2)*spread/(n-1)*2+rng.uniform(-1.8,1.8)
        ball((x,y0+rng.uniform(0,9),-.4),(rng.uniform(5.5,8.5),rng.uniform(4.5,6.5),rng.uniform(hmax*.55,hmax)),cols[i%len(cols)])

def sandbags(x0,x1,y,rows,rng,col='A99468'):
    n=int((x1-x0)/.52)
    for r in range(rows):
        for i in range(n):
            if r==rows-1 and rng.random()<.22:continue
            rounded(x0+i*.52+(r%2)*.26+rng.uniform(-.015,.015),y+rng.uniform(-.03,.03),.12+r*.205,.5,.30,.19,tone(col,'3A3128',rng.uniform(0,.22)),.07)

def post_wire(x0,x1,y,rng,step=1.6):
    xs=[x0+i*step for i in range(int((x1-x0)/step)+1)]
    for x in xs:limb((x,y,0),(x+rng.uniform(-.05,.05),y,1.05),.028,'5A4636')
    for z in (.45,.78):
        line_detail('Wire',[(x,y,z+.03*math.sin(i)) for i,x in enumerate(xs)],.006,'38353A',None)

def tent(x,y,col,size=1.):
    shape('cone',(x,y,.9*size),(1.45*size,1.25*size,.9*size),col)
    box(x,y-.62*size,.55*size,.5*size,.03,1.0*size,tone(col,'1E1A15',.45))

def crate(x,y,size=.5,col='8A6A45'):
    rounded(x,y,size*.5,size,size*.88,size,col,.025)
    for dz in (-.28,0,.28):box(x,y-size*.45,size*.5+dz*size,size*.96,.01,.07,tone(col,'2A2019',.35))

def barrel(x,y,col='7A5B3E'):
    shape('cylinder',(x,y,.38),(.27,.27,.38),col)
    for z in (.14,.62):shape('cylinder',(x,y,z),(.285,.285,.025),'3D3A3D')

_FLAGMAT={}
def flag_reset():_FLAGMAT.clear()
def flag_mat(side):
    # vật liệu cờ thật của phe a / b (ảnh trong assets/env/flags); None nếu thời kỳ không có nước thật hoặc thiếu ảnh (phe Đức: de_bwr, không có cờ quốc xã)
    if side is None:return None
    if side in _FLAGMAT:return _FLAGMAT[side]
    m=None
    try:
        info=SIDES[1 if side=='b' else 0] if len(SIDES)==2 else None
        p=ASSETS/'env'/'flags'/((info or {}).get('flag','')+'.png') if info and info.get('flag') else None
        if p and p.exists():
            img=bpy.data.images.load(str(p));img.colorspace_settings.name='sRGB'
            m=bpy.data.materials.new('flag '+side);m.use_nodes=True
            nt=m.node_tree;b=nt.nodes.get('Principled BSDF')
            t=nt.nodes.new('ShaderNodeTexImage');t.image=img
            nt.links.new(t.outputs['Color'],b.inputs['Base Color'])
            b.inputs['Roughness'].default_value=.9
            try:
                nt.links.new(t.outputs['Color'],b.inputs['Emission Color']);b.inputs['Emission Strength'].default_value=.22   # giữ màu cờ đọc được lúc chạng vạng
            except Exception:pass
    except Exception as e:print('FLAG_FAIL',e)
    _FLAGMAT[side]=m;return m
def flag_cloth(mat,x,y,ztop,w,h,amp=None,phase=0.):
    # tấm vải cờ có sóng nhẹ, treo từ cột: trải dọc +X từ x, rủ xuống từ ztop, hướng về phía máy quay (-Y)
    amp=w*.06 if amp is None else amp;nx,ny=12,6
    me=bpy.data.meshes.new('flagcloth');bm=bmesh.new();uvl=bm.loops.layers.uv.new('UVMap')
    vs=[[bm.verts.new((x+w*i/nx,y+amp*math.sin(i/nx*5.2+phase)*(i/nx)**.7+.012*j/ny,ztop-h*j/ny)) for i in range(nx+1)] for j in range(ny+1)]
    for j in range(ny):
        for i in range(nx):
            f=bm.faces.new((vs[j][i],vs[j+1][i],vs[j+1][i+1],vs[j][i+1]))
            for l,(u,v) in zip(f.loops,((i,j),(i,j+1),(i+1,j+1),(i+1,j))):l[uvl].uv=(u/nx,1-v/ny)
    bm.to_mesh(me);bm.free()
    for p in me.polygons:p.use_smooth=True
    me.materials.append(mat)
    o=bpy.data.objects.new('Flag.cloth',me);S.collection.objects.link(o);return o
def side_of_col(col):
    if col==side_col('a',0):return 'a'
    if col==side_col('b',0):return 'b'
    return None

def banner(x,y,h,col,w=.62,hh=1.1,trim=None):
    limb((x,y,0),(x,y,h),.045,'6F5238');ball((x,y,h+.06),(.07,.07,.07),'C9A24B')
    fm=flag_mat(side_of_col(col))
    if fm:   # cờ thật của nước đó: ngang 4:3, treo sát đỉnh cột
        fw=min(max(w*1.9,.9),1.35);flag_cloth(fm,x+.03,y-.03,h+.0,fw,fw*.75,phase=(x*1.7+y)%6.28);return
    box(x+w/2+.04,y,h-hh*.5-.12,w,.03,hh,col)
    if trim:box(x+w/2+.04,y-.02,h-hh*.5-.12,w*.72,.012,hh*.12,trim)

def torch(x,y,z,strength=7.):
    limb((x,y,z-.4),(x,y,z+.2),.03,'5A4636');glow((x,y,z+.30),(.085,.085,.14),'FF9A3C',strength)

def tree_dead(x,y,rng,h=3.4):
    limb((x,y,0),(x+.1,y,h),.16,'3A2F29')
    for i in range(3):
        a=rng.uniform(-1,1);z=h*(.55+.12*i)
        limb((x+.05,y,z),(x+a*1.1,y,z+.8+rng.uniform(0,.4)),.06,'3A2F29')

def wall_piece(x,y,w,h,col,rng,rows=0):
    # tường gạch bị gãy: đỉnh lởm chởm bằng các khối cao thấp khác nhau
    box(x,y,h*.30,w,.34,h*.60,tone(col,'2A2420',.08))
    n=max(3,int(w/.9));cw=w/n
    for i in range(n):
        hh=h*(rng.uniform(.62,1.0) if i in (0,n-1) else rng.uniform(.64,.92))
        box(x-w/2+(i+.5)*cw,y,hh/2+h*.30*0,cw+.01,.34,hh,tone(col,'2A2420',rng.uniform(.04,.20)))
        for r in range(int(hh/.3)):
            box(x-w/2+(i+.5)*cw,y-.175,.15+r*.3,cw*.98,.012,.012,tone(col,'1E1A15',.40))
    for r in range(int(h*.6/.3)):
        box(x,y-.175,.15+r*.3,w,.012,.012,tone(col,'1E1A15',.40))

def bamboo(x,y,rng,h=5.5):
    for i in range(5):
        dx=rng.uniform(-.32,.32);dy=rng.uniform(-.2,.2);hh=h*rng.uniform(.7,1.05)
        lean=rng.uniform(-.25,.25)
        limb((x+dx,y+dy,0),(x+dx+lean,y+dy,hh),.052,['8BA35A','7C9650','9DB26A'][i%3])
        for z in (hh*.33,hh*.62):ball((x+dx+lean*z/hh,y+dy,z),(.07,.07,.03),'5F7640')

def war_set(k,tod,rng):
    era=ERA or 'fiction';modern=era in ('ww2','vietnam')
    ca,cb=side_col('a',0),side_col('b',0)
    if k in ('battlefield','trench','ruins') and flag_mat('a') and flag_mat('b'):
        banner(-6.9,9.8,3.7,ca);banner(6.5,10.9,3.7,cb)   # mỗi phe cắm cờ phía sau chiến trường
    if k=='battlefield':
        box(0,6,.003,40,14,.01,tone('8D9863','6B5B3F',.16))
        for i in range(9):
            box(rng.uniform(-9,9),rng.uniform(2.4,9),.006,rng.uniform(2,4.5),rng.uniform(1,2.4),.012,tone('8D9863',['5E6B3E','AFA878','6B5B3F'][i%3],.30))
        hills(rng,['7F9A78','8EA788','74917A','879E7D'],13)
        if modern:
            post_wire(-7.5,7.5,3.0,rng)
            for x in (-5.2,-1.0,3.6):
                for a in (0,60,120):
                    o=box(x,4.4,.36,.1,.1,.95,'4B4743');o.rotation_euler.y=R(a-60) if a else R(35)
            for x,yy in ((-3.4,1.9),(2.4,2.7),(5.6,1.5)):
                shape('cylinder',(x,yy,.012),(rng.uniform(.7,1.0),rng.uniform(.45,.65),.012),'4A3E30')
            smoke(-7.5,11,rng,8,1.15);smoke(6.2,14,rng,9,1.3);smoke(-1.0,17,rng,7,1.2)
            glow((-7.5,10.4,.4),(.9,.5,.35),'FF8A33',5.)
        else:
            tent(-6.4,6.5,tone(ca,'D8C9A8',.35));tent(-4.8,8.2,tone(ca,'D8C9A8',.45),.9)
            tent(6.2,7.0,tone(cb,'D8C9A8',.35));tent(4.7,8.8,tone(cb,'D8C9A8',.45),.9)
            banner(-7.4,4.6,4.0,ca,trim='E6D6A3');banner(7.2,4.6,4.0,cb,trim='E6D6A3');banner(-1.8,7.4,3.4,ca);banner(2.4,7.6,3.4,cb)
            for i in range(10):
                x=-8+i*1.8
                limb((x,3.4,0),(x+rng.uniform(-.05,.05),3.4,1.6+rng.uniform(0,.3)),.022,'795438')
            smoke(.5,15,rng,6,1.0)
    elif k=='trench':
        box(0,3.4,.9,40,1.9,1.8,tone('7B6649','2E241A',.12))
        box(0,2.34,.10,40,.30,.20,tone('7B6649','2E241A',.30))
        for i in range(10):
            x=-9+i*2.0+rng.uniform(-.1,.1)
            box(x,2.30,.95,.16,.18,1.9,'5A4630')
            box(x,2.30,1.86,.9,.22,.12,'5A4630')
        if era in ('ancient','fiction'):
            for i in range(26):
                x=-10+i*.82+rng.uniform(-.03,.03)
                hh=2.2+rng.uniform(-.15,.2)
                shape('cylinder',(x,2.1,hh/2),(.19,.19,hh/2),['7A5B3E','6C503A','856544'][i%3])
                shape('cone',(x,2.1,hh+.13),(.19,.19,.26),'8A6A48')
        else:
            sandbags(-9.5,9.5,2.06,3,rng,'A99468')
            sandbags(-9.5,9.5,2.55,2,rng,'A58F66')
        for i in range(14):box(-4.8+i*.74,.52,.012,.62,1.4,.025,'6E5539')
        for x in (-3.2,2.9):
            limb((x,2.2,1.6),(x,2.2,2.0),.012,'3A3A3A');glow((x,2.2,1.55),(.09,.09,.12),'FFC46B',7.)
            point_light('Lantern '+str(x),(x,1.8,1.5),140)
        crate(-5.5,1.5);crate(5.6,1.7);crate(5.9,1.6,.42)
        if modern:post_wire(-9,9,7.0,rng,1.9);smoke(-6.5,12,rng,8,1.2);smoke(4.5,15,rng,8,1.3);glow((4.5,14.3,.4),(.9,.5,.35),'FF8A33',5.)
        hills(rng,['7F9A78','8EA788','74917A'],12,5)
    elif k=='ruins':
        box(0,6,.003,40,13,.01,'8A8479')
        wall_piece(-4.8,3.1,3.8,3.0,'B79C86',rng);wall_piece(.2,3.4,2.6,2.2,'C5AE96',rng);wall_piece(5.0,3.0,4.2,3.4,'AD927C',rng)
        for x in (-2.3,2.1):
            box(x,3.1,1.05,.18,.2,2.1,'5E4A38')
        box(-.1,3.1,2.15,4.6,.22,.20,'5E4A38')
        o=box(-.2,2.2,.95,.14,.14,2.3,'5A4636');o.rotation_euler.y=R(-34)
        for i in range(34):
            x=rng.uniform(-8.5,8.5);y=rng.uniform(.6,5.5)
            if abs(x)<3.0 and y<1.5:continue
            s=rng.uniform(.12,.42)
            o=box(x,y,s*.45,s*rng.uniform(1,2.2),s*rng.uniform(.8,1.6),s*.9,['B79C86','8B7B6D','C5AE96','6F6358'][i%4]);o.rotation_euler.z=rng.uniform(0,3)
        tree_dead(-7.1,5.2,rng,3.8);tree_dead(7.4,4.6,rng,3.2)
        box(6.3,5.3,1.9,.9,.9,3.8,'A8806A')
        limb((-8.4,2.6,0),(-8.2,2.6,3.4),.05,'4A4A4A');limb((-8.2,2.6,3.4),(-7.4,2.6,3.15),.05,'4A4A4A')
        smoke(-3.5,9,rng,8,1.0);smoke(3.8,10,rng,7,1.1)
        hills(rng,['86837F','908C86'],14,4,2.2)
    elif k=='fortress':
        box(0,3.9,2.4,34,1.1,4.8,'8C8577')
        for i in range(24):box(-16.5+i*1.42,3.9,5.0,.84,1.0,.55,'948D7E')
        for r in range(4):
            for i in range(30):
                if rng.random()<.55:box(-16+i*1.1+(r%2)*.4,3.34,.7+r*1.05,1.0,.02,.5,tone('A39C8C','4D4A45',rng.uniform(.06,.20)))
        box(0,3.3,1.55,3.3,1.5,3.1,'6E675B');box(0,3.28,3.1,3.5,1.6,.5,'5E5C58')
        box(0,2.48,1.2,2.2,.12,2.4,'4E3524')
        for i in range(5):box(-.9+i*.45,2.42,1.2,.04,.05,2.4,'2E2016')
        shape('ball',(0,2.40,2.4),(1.1,.04,.55),'4E3524')
        for x in (-5.8,5.8):
            shape('cylinder',(x,3.2,3.2),(1.35,1.35,3.2),'8F887A');shape('cone',(x,3.2,7.0),(1.65,1.65,1.15),side_col('b' if x>0 else 'a',0))
            box(x,1.84,3.6,.24,.04,.9,'3E3A36')
        banner(-2.9,2.2,4.4,ca,.7,1.6,'E6D6A3');banner(2.55,2.2,4.4,cb,.7,1.6,'E6D6A3')
        for x in (-1.9,1.9):torch(x,2.3,2.0)
        point_light('Gate torches',(0,1.6,2.2),240)
        for i in range(14):box(-6+i*.92,.55,.012,.7,1.5,.025,tone('9A9588','4D4A45',(i%3)*.10))
        hills(rng,['7F9A78','8EA788'],16,4,2.4)
    elif k=='warcamp':
        box(0,6,.003,40,14,.01,tone('88784F','6A5B3A',.2))
        for i,x in enumerate((-7.2,-4.5,4.6,7.3)):tent(x,5.0+(i%2)*1.3,tone(ca if x<0 else cb,'D8C9A8',.4))
        tent(-1.2,8.2,tone('B8A97F','3A3128',.15),1.2);tent(2.2,9.0,tone('B8A97F','3A3128',.2),1.1)
        banner(-8.6,3.2,3.6,ca,trim='E6D6A3');banner(8.5,3.3,3.6,cb,trim='E6D6A3')
        fx,fy=.15,2.0
        for a in range(10):
            ball((fx+math.cos(a*.628)*.42,fy+math.sin(a*.628)*.42,.09),(.11,.11,.09),'7C7A75')
        limb((fx-.32,fy-.1,.16),(fx+.3,fy+.1,.26),.06,'5A4030');limb((fx-.2,fy+.25,.16),(fx+.25,fy-.2,.24),.06,'4C3527')
        shape('cone',(fx,fy,.45),(.30,.30,.45),'FF8A2A');shape('cone',(fx+.04,fy,.40),(.17,.17,.62),'FFD36B')
        point_light('Campfire',(fx,fy-.35,.62),420 if tod=='night' else 300,(1,.58,.26),.18)
        for x,yy in ((-3.3,1.4),(3.5,1.2)):crate(x,yy,.5);barrel(x+.6,yy+.15)
        limb((-2.2,2.9,.0),(-2.2,2.9,1.5),.03,'4C3527');limb((-1.5,2.9,.0),(-1.5,2.9,1.5),.03,'4C3527');limb((-2.2,2.9,1.45),(-1.5,2.9,1.45),.025,'4C3527')
        smoke(8.5,12,rng,6,1.0)
        hills(rng,['7F9A78','8EA788','74917A'],14,5,2.6)
    elif k=='jungle':
        box(0,6,.003,40,14,.01,tone('4E6B3C','2E4328',.18))
        box(0,1.7,-.003,5.5,14,.02,'7B6849')
        for i in range(22):
            x=(i-11)*1.15+rng.uniform(-.4,.4);y=rng.uniform(3.2,9.5)
            hh=rng.uniform(4.0,6.5)
            limb((x,y,0),(x+rng.uniform(-.2,.2),y,hh),.14+rng.uniform(0,.08),'5A4636')
            for j in range(4):
                ball((x+rng.uniform(-.8,.8),y+rng.uniform(-.4,.4),hh*(.78+.08*j)),(rng.uniform(.9,1.5),rng.uniform(.8,1.3),rng.uniform(.5,.9)),['2F5C34','3E7339','2A4C30','4F8240'][(i+j)%4])
        for i in range(30):
            x=rng.uniform(-9,9);y=rng.uniform(1.0,6)
            if abs(x)<2.9 and y<3:continue
            for j in range(4):
                o=ball((x+j*.05,y,.2),(.07,.5,.22),['3E7339','4F8240','2F5C34'][(i+j)%3]);o.rotation_euler.z=j*.8+i;o.rotation_euler.y=.5
        for i in range(6):
            x=rng.uniform(-7,7);limb((x,3.0,5.8),(x+rng.uniform(-.1,.1),3.0,2.4),.02,'3A5A30')
        if era=='vietnam':
            box(0,10.5,.02,30,3.8,.025,'7FB0B8')
            for i in range(60):
                shape('cone',(rng.uniform(-14,14),rng.uniform(8.8,12.2),.12),(.05,.05,.12),'7FAE4C')
            for x in (-7.5,7.0):bamboo(x,3.4,rng)
        hills(rng,['5F7F5A','6B8A63','557351'],17,5,3.6)

def war_indoor(tod):
    rng=random.Random(11)
    box(0,3.7,2.25,26,.21,4.5,'CDBF9F');box(0,3.53,.1,26,.12,.19,'7A4B3A')
    era=ERA or 'fiction';modern=era in ('ww2','vietnam')
    rounded(0,2.6,.80,3.4,1.5,.12,'6E4D35',.025)
    for x in (-1.5,1.5):
        for y in (2.05,3.15):box(x,y,.38,.12,.12,.76,'4A3626')
    box(0,2.6,.875,3.2,1.34,.012,'E8DDBC')
    for i,(c,x,y) in enumerate((('C74B3C',-.9,2.7),('3E6FA3',.7,2.4),('C74B3C',-.2,3.0),('3E6FA3',1.1,2.9),('6B8B45',-.4,2.2))):
        ball((x,y,.93),(.055,.055,.055),c)
    for a,b in (((-1.3,2.2),(-.1,2.9)),((.2,3.0),(1.2,2.5))):
        line_detail('Route',[(a[0],a[1],.884),((a[0]+b[0])/2,(a[1]+b[1])/2+.15,.884),(b[0],b[1],.884)],.008,'8E3B2C',None)
    banner(-5.6,3.2,3.3,side_col('a',0),.9,1.5,'E6D6A3');banner(5.5,3.2,3.3,side_col('b',0),.9,1.5,'E6D6A3')
    for x in (-3.8,3.8):
        for z in (1.2,1.9,2.6):box(x,3.3,z,1.6,.5,.07,'5A4630')
        for j in range(5):shape('cylinder',(x-.55+j*.28,3.2,2.0),(.05,.05,.28),'E8DDBC').rotation_euler.y=R(90)
    if modern:
        box(-3.6,1.6,.42,.7,.5,.5,'4F5A38');box(-3.6,1.35,.52,.5,.02,.25,'2F3A28');glow((-3.6,1.33,.6),(.03,.012,.03),'FFC46B',3.)
        limb((-3.4,1.7,.66),(-3.2,1.7,1.5),.012,'2A2A2A')
    else:
        for i in range(3):limb((3.2+i*.2,1.9,.88),(3.2+i*.2+.16,1.95,.88),.035,'E8DDBC')
    glow((0,2.6,3.0),(.12,.12,.16),'FFC46B',8.);limb((0,2.6,3.1),(0,2.6,4.5),.012,'3A3A3A')
    point_light('Lantern',(0,2.0,2.9),360)
    window(0,3.51,2.46,'5A4630',tod)


WAR_ROLES={'soldier','officer','medic'}
def lowered(pose):
    return .37 if pose=='crouch' else .32 if pose=='kneel' else 0.

def war_headgear(hd,face_w,role,side,seed,rng):
    u,s=uniform(side);metal=u[s][2];w=face_w*1.11*1.10+.012;z0=.072
    def dome(name,col,H=.235,f=1.,top=1.):
        rings=[]
        for a in range(9):
            th=a/8*math.pi/2;rings.append((z0+H*math.sin(th)*top,w*f*max(.03,math.cos(th)),.205*f*max(.03,math.cos(th)),.012))
        return profile(name,rings,col,hd)
    era=ERA or 'fiction'
    if role=='medic':
        dome('Headscarf','EDE6D8',.22);shift(ball((0,.15,.04),(.10,.09,.15),'EDE6D8'),hd)
        return
    if role=='officer' and era in ('ww2','vietnam'):
        dome('Officer cap',tone(u[s][0],'1E1A15',.25),.15,1.03)
        profile('Cap band',[(z0-.005,w*1.04,.215,.012),(z0+.04,w*1.04,.215,.012)],'3A3228',hd)
        visor=shift(box(0,-.215,z0-.01,w*1.5,.11,.014,'2C251F'),hd);visor.rotation_euler.x=R(12)
        shift(ball((0,-.205,z0+.045),(.026,.01,.026),'C9A24B'),hd)
        return
    if era=='vietnam' and seed%2:
        dome('Bush hat crown',metal,.15,1.0)
        profile('Bush hat brim',[(z0-.012,w*1.75,.36,.0),(z0+.012,w*1.70,.35,.0)],metal,hd)
        return
    dome('Helmet',metal,.235,1.0)
    profile('Helmet rim',[(z0-.014,w*(1.16 if era=='ww2' else 1.05),.245 if era=='ww2' else .222,.0),(z0+.01,w*(1.14 if era=='ww2' else 1.04),.24 if era=='ww2' else .22,.0)],tone(metal,'1E1A15',.18),hd)
    if era in ('ancient','fiction'):
        shift(box(0,-.215,z0-.06,.024,.014,.12,tone(metal,'1E1A15',.18)),hd)
        if role=='officer' or era=='fiction':
            crest=u['a' if side!='b' else 'b'][0]
            shift(ball((0,.0,z0+.255),(.024,.17,.07),crest),hd)
    if era=='ww2' and role=='soldier':
        for q in range(6):shift(ball((math.cos(q)*.15,math.sin(q)*.11+.01,z0+.17),(.012,.012,.012),tone(metal,'F0E6C8',.5)),hd)

def war_gear(garment,role,side,era):
    u,s=uniform(side)
    def piece(o):return shift(o,garment)
    belt=tone(u[s][1],'1E1A15',.45)
    piece(rounded(0,.0,.12,.40,.27,.05,belt,.012))
    piece(ball((0,-.131,.12),(.032,.01,.026),'C9A24B'))
    for sg in (-1,1):
        line_detail('Strap',[(sg*.14,-.118,.50),(sg*.04,-.126,.30),(-sg*.07,-.12,.15)],.011,belt,garment)
    if role=='soldier':
        piece(rounded(0,.155,.31,.28,.12,.30,tone(u[s][0],'3A3128',.35),.035))
        piece(rounded(0,.155,.50,.25,.13,.09,tone(u[s][0],'2A2420',.30),.030))
    if role=='officer':
        for sg in (-1,1):piece(rounded(sg*.185,-.01,.52,.10,.06,.025,'C9A24B',.008))
        if era in ('ancient','fiction'):
            cape=u['b' if side=='b' else 'a'][0]
            piece(rounded(0,.14,.30,.36,.025,.48,tone(cape,'1E1A15',.12),.010))
    if role=='medic':
        piece(rounded(.17,-.01,.14,.14,.07,.16,'EDE6D8',.018))
        line_detail('Satchel strap',[(-.12,-.12,.46),(0,-.128,.30),(.15,-.05,.20)],.010,'B9B09A',garment)

HAVE_BATTLE=False;BAT_SC=None
ENV_OK=False
try:   # bối cảnh «Chiến tranh» chân thực (địa hình, trời HDRI, vật liệu ảnh thật); thiếu tài nguyên thì dùng bối cảnh khối cũ bên dưới
    exec(compile((HERE/'life-env.py').read_text(encoding='utf-8'),'life-env.py','exec'),globals())
    ENV_OK=bool(HAVE_ENV)
except Exception as _e:
    print('ENV_OFF',_e,flush=True)
WORLD_OK=False
if ENV_OK:
    try:   # cây thật, lều, công sự, pháo đài, xe, máy bay, tàu thuyền (ghi đè các hàm cùng tên của life-env.py); lỗi thì giữ bản cũ
        exec(compile((HERE/'life-world.py').read_text(encoding='utf-8'),'life-world.py','exec'),globals())
        WORLD_OK=bool(HAVE_WORLD)
        try:
            exec(compile((HERE/'life-vehicles.py').read_text(encoding='utf-8'),'life-vehicles.py','exec'),globals())
        except Exception as _e:
            print('VEHICLES_OFF',_e,flush=True)
            def vehicle(*a,**k):return None
        if 'HAVE_VEH' in globals():
            try:   # bản chi tiết cao của xe tăng, xe tải, máy bay, tàu (ghi đè bản khối); lỗi thì giữ bản khối
                exec(compile((HERE/'life-vehicles-hd.py').read_text(encoding='utf-8'),'life-vehicles-hd.py','exec'),globals())
            except Exception as _e:
                import traceback
                print('VEHICLES_HD_OFF',_e,traceback.format_exc().splitlines()[-3:],flush=True)
            try:   # chuyển động và giao chiến ở nền (sóng, tàu chạy, máy bay, bắn nhau, khói lửa, gió); lỗi thì cảnh vẫn dựng như cũ
                exec(compile((HERE/'life-battle.py').read_text(encoding='utf-8'),'life-battle.py','exec'),globals())
            except Exception as _e:
                import traceback
                print('BATTLE_OFF',_e,traceback.format_exc().splitlines()[-3:],flush=True)
                HAVE_BATTLE=False
    except Exception as _e:
        print('WORLD_OFF',_e,flush=True)
HUM_OK=False
try:
    exec(compile((HERE/'life-human.py').read_text(encoding='utf-8'),'life-human.py','exec'),globals())
    HUM_OK=bool(HAVE_HUM)
except Exception as _e:
    print('HUM_OFF',_e,flush=True)
GEAR_OK=False
if HUM_OK:
    try:   # bộ trang bị lính: mũ, súng, ba lô, thắt lưng, màu da; thiếu hoặc lỗi thì life-human.py tự dùng một kiểu súng, không phụ kiện
        exec(compile((HERE/'life-gear.py').read_text(encoding='utf-8'),'life-gear.py','exec'),globals())
        GEAR_OK=True
    except Exception as _e:
        print('GEAR_OFF',_e,flush=True)

def set_scene(k,tod,seed):
    wall,floor,accent=SETS[k]; rng=random.Random(seed)
    try:TREE_SEASON[0]=None
    except NameError:pass
    if ENV_OK and k in WAR_OUT:
        try:
            if war_env(k,tod,rng):return
        except Exception as _e:
            import traceback;print('ENV_FAIL',k,_e,traceback.format_exc().splitlines()[-4:],flush=True)
    box(0,0,-.105,44,35,.20,floor,'ground' if k in OUT else 'floor')
    if k=='warroom':return war_indoor(tod)
    if k in WAR_OUT:
        try:return war_set(k if k not in NEW_WAR_PLACES else {'sea':'battlefield','sky':'battlefield','airfield':'warcamp','hamlet':'ruins','mountain':'battlefield','landing':'battlefield','desert':'battlefield','snow':'battlefield','river':'jungle'}[k],tod,rng)
        except Exception as _e:
            import traceback;print('WARSET_FAIL',k,_e,traceback.format_exc().splitlines()[-3:],flush=True);return
    if k in OUT:
        if k!='market':
            box(0,1.7,-.005,19,2.0,.022,'CBBA93' if k!='street' else 'B8A89B')
        if k in {'park','garden','porch','lakeside'}:
            for i in range(12):
                x=i*1.7-9
                y=rng.uniform(4,9)
                box(x,y,.84,.16,.17,1.7,'775645')
                for j in range(3):ball((x+(j-1)*.35,y,1.8+j*.22),(.72,.57,.81),['79985A','548160','90A86C'][j])
            if k=='garden':
                for i in range(7):
                    box(-5+i*1.55,2.8,.1,1.25,.75,.20,'936548');plant(-5+i*1.55,2.8,.2,1.12)
            elif k=='porch':
                box(0,.28,.025,8,3.3,.06,'9F765D')
                for i in range(12):box(i*.66-3.65,2.15,.51,.1,.1,1.0,IVORY)
                box(0,2.15,1.,8,.1,.12,IVORY)
            elif k=='lakeside':
                box(0,5,.035,38,5,.07,'679CAA')
                for i in range(17):box(3.4,1+i*.28,.095,1.1,.24,.06,'8D644D')
        elif k=='street':
            for i in range(7):
                x=(i-3)*2.95
                box(x,4,1.9,2.85,1.45,3.8,[accent,'CBB280','BFCBC4'][i%3])
                window(x,3.24,2.55,'544A43',tod)
                box(x,3.06,1.14,2.55,.43,.18,[accent,'658986','AA875D'][i%3])
        else:
            for i in range(5):
                x=(i-2)*2.5
                box(x,3.22,.78,2.19,.78,.23,'765342')
                for a in (-1,1):
                    box(x+a,3.30,1.24,.09,.09,2.45,'766350')
                for j in range(10):
                    box(x-1.0+j*.22,3.30,2.45,.22,1.28,.14,[accent,IVORY][(i+j)%2])
                for j in range(12):
                    ball((x-.83+(j%6)*.31,3.04+(j//6)*.27,.99),(.13,.12,.115),['DC8C3A','C95342','7D9258'][i%3])
    else:
        box(0,3.7,2.25,26,.21,4.5,wall)
        box(0,3.53,.1,26,.12,.19,accent)
        for i in range(23):box(i*.70-7.7,0,.006,.018,9,.012,accent)
        if k in {'library','workshop'}:
            for x in (-4.8,-2.3,.2,2.7,5.2):
                for y in (x-.98,x+.98):box(y,3.05,1.45,.10,.63,2.7,accent)
                for j in range(4):
                    z=.40+j*.69
                    box(x,3.05,z,2.03,.67,.08,accent)
                    for a in range(9):
                        h=rng.uniform(.23,.52)
                        box(x-.80+a*.20,2.99,z+h*.5,.15,.34,h,BOOK[(a+j)%6])
        elif k=='museum':
            for i in range(5):
                x=2.5*(i-2);box(x,3.51,2.1,1.72,.16,1.54,'715748')
                box(x,3.411,2.1,1.55,.02,1.34,IVORY)
                for j in range(3):ball((x-.32+j*.31,3.391,1.95+j*.19),(.30,.023,.31),BOOK[(i+j)%6])
        elif k=='classroom':
            box(0,3.47,2.0,4.8,.26,1.75,'795E48');box(0,3.30,2,4.65,.07,1.61,'3C6559')
            for i in range(6):box(-1.7+i*.55,3.25,2.1+(i%2)*.31,.37,.02,.029,IVORY)
        else:
            for i in (-1,0,1):window(i*3.2,3.51,2.46,accent,tod)
        if k in {'kitchen','clinic','workshop','cafe','office'}:
            for i in range(4):
                x=i*1.11-.55
                box(x,2.82,.55,1.06,.71,1.10,accent)
                box(x,2.35,.73,.32,.09,.049,IVORY)
            box(1.10,2.79,1.12,4.43,.87,.10,IVORY)
            if k=='kitchen':
                for x in (-.15,.07,.29):box(x,2.59,1.31,.12,.13,.29,BOOK[stable(x)%6])
            if k=='clinic':
                box(2.1,2.63,1.45,.56,.10,.38,'71929F')
        if k=='bedroom':
            box(1.7,2,.42,2.4,2.1,.50,'655346');box(1.7,2,.72,2.4,2.1,.17,'C79DB0')
            for a in (-.52,.52):box(1.7+a,2.66,.89,.89,.54,.17,IVORY)
        if k=='home':
            rounded(0,2.17,.47,3.35,.95,.43,accent);rounded(0,2.55,.83,3.35,.23,.77,accent)
            for a in (-1.47,1.47):box(a,2.06,.69,.33,1.05,.33,'507D7C')
            for a in (-.88,.1,.85):rounded(a,2.23,.79,.49,.23,.47,BOOK[stable(a)%6])
        if k=='train':
            box(0,2.68,.47,12,.66,.46,accent)
            for x in (-4,-2,0,2,4):box(x,2.29,.54,.03,.035,.33,'315758')
            for x in (-4.7,4.7):box(x,1.8,1.48,.055,.055,2.9,'BCAA81')
            box(0,1.80,2.74,10,.042,.042,'BCAA81')
        if k!='train':plant(-3.73,2.32,0,1.45);plant(4.12,2.52,0,1.12)

def aim(o,p):
    o.rotation_euler=(V(p)-o.location).to_track_quat('-Z','Y').to_euler()

def light(name,p,energy,size,color=(1,1,1)):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=p;aim(o,(0,0,1))

def shift(o,base):o.parent=base; return o
def at(o,p,q,r):
    p,q=V(p),V(q); d=q-p
    o.location=(p+q)*.5
    o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    o.scale=(r,r,max(r,d.length*.55))

def model_mesh(name, vertices, faces, color, parent):
    m=bpy.data.meshes.new(name)
    m.from_pydata(vertices,[],faces)
    m.update()
    o=bpy.data.objects.new(name,m)
    S.collection.objects.link(o)
    o.parent=parent
    n_=name.lower()
    kind='metal' if 'helmet' in n_ else 'cloth' if any(w in n_ for w in ('knit','sleeve','trouser','scarf','cap','hat')) else ''
    m.materials.append(material(color,kind))
    for f in m.polygons:f.use_smooth=True
    return o

def ring_faces(rows,n):
    return [tuple(range(n-1,-1,-1))]+[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
        for j in range(rows-1) for i in range(n)]+[tuple(range((rows-1)*n,rows*n))]

def profile(name, rings, color, parent, smooth=True):
    # Rings define the contour and center of a continuous sculpt, not stacked primitives.
    n=32
    v=[(rx*math.cos(i*math.tau/n),cy+ry*math.sin(i*math.tau/n),z) for z,rx,ry,cy in rings for i in range(n)]
    o=model_mesh(name,v,ring_faces(len(rings),n),color,parent)
    if smooth:
        sub=o.modifiers.new('Contour','SUBSURF');sub.levels=1;sub.render_levels=2
    return o

def line_detail(name, points, width, color, parent):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=12
    c.bevel_depth=width;c.bevel_resolution=3;c.use_fill_caps=True
    sp=c.splines.new('BEZIER');sp.bezier_points.add(len(points)-1)
    for v,p in zip(sp.bezier_points,points):
        v.co=p;v.handle_left_type=v.handle_right_type='AUTO'
    o=bpy.data.objects.new(name,c);S.collection.objects.link(o);o.parent=parent
    c.materials.append(material(color))
    return o

def soft_tube(name, color, parent):
    n=12;rows=7
    rings=[(z*.03,.05,.05,0) for z in range(rows)]
    v=[(rx*math.cos(i*math.tau/n),cy+ry*math.sin(i*math.tau/n),z)
       for z,rx,ry,cy in rings for i in range(n)]
    o=model_mesh(name,v,ring_faces(rows,n),color,parent)
    sub=o.modifiers.new('Smooth fabric bend','SUBSURF');sub.levels=sub.render_levels=1
    return o

def bend_tube(o,p,q,r,widths):
    p,q,r=map(V,(p,q,r))
    u=q-p; v=r-q
    tail=(r-q).normalized()
    pts=[p-u*.06,p+u*.27,p+u*.77,q*.87+(p+r)*.065,q+v*.28,q+v*.73,r+tail*.012]
    n=12
    for j,(center,radius) in enumerate(zip(pts,widths)):
        axis=(pts[min(j+1,6)]-pts[max(0,j-1)]).normalized()
        h=axis.cross(V((0,1,0)))
        if h.length<.08:h=axis.cross(V((1,0,0)))
        h.normalize()
        w=axis.cross(h).normalized()
        for i in range(n):
            a=i*math.tau/n
            o.data.vertices[j*n+i].co=center+(h*math.cos(a)+w*math.sin(a))*radius
    o.data.update()

def hair_sculpt(parent,face_w,style,color,seed):
    # A continuous sculpted cap, with a swept hairline and style-dependent nape.
    n=48; rows=12
    w=face_w*1.11
    side=1. if seed%2 else -1.
    def coord(a,t,raise_=0.):
        back=math.sin(a)
        sweep=math.cos(a)*(1-max(0.,back))*.125*side
        reach=1.40+.62*(back+1)*.5-.19*max(0.,-back)**2+sweep
        if style=='bob':reach+=.52*max(0.,back+.26)
        elif style=='crop':reach-=.16*max(0.,back)
        k=t*reach
        ripple=1.+.016*math.sin(7*a+3*k)*math.sin(k)+raise_
        return (w*math.sin(k)*math.cos(a)*ripple,.007+.167*math.sin(k)*back*ripple,.020+.217*math.cos(k)*ripple)
    v=[coord(i*math.tau/n,(j+.045)/(rows-1+.045)) for j in range(rows) for i in range(n)]
    cap=model_mesh('Sculpted hair',v,[tuple(reversed(f)) for f in ring_faces(rows,n)[:-1]],color,parent)
    sheen=tone(color,'F7D9BA',.15) if max(int(color[i:i+2],16) for i in (0,2,4))<145 else tone(color,'82756D',.18)
    for j in range(4):
        # Low-contrast comb lines follow the sweep of the continuous cap.
        ts=[.29+i*(.63-j*.033)/8 for i in range(9)]
        path=[coord(-math.pi/2+side*(.42+j*.145-.89*(t-.28)),t,.014) for t in ts]
        line_detail('Hair sweep',path,.0025 if j<3 else .0018,sheen,parent)
    return cap

def tone(hex_color,target,amount):
    return ''.join('%02X'%round(int(hex_color[i:i+2],16)*(1.-amount)+int(target[i:i+2],16)*amount)
                   for i in (0,2,4))

SKINS=['C58D68','D7A47F','EAB796','A66D54','E4BD9C','AB7756']
CLOTH=['527F86','A25757','628569','87729D','BD8658','567CA1','935C70']
HAIR=['594538','332E32','674738','A17152','47382E']

HOLD_KEYS=[('run_','rifle'),('crouch_run','rifle'),('crawl','rifle'),('prone','rifle'),('creep','rifle'),('roll','rifle'),('kneel_fire','rifle'),('grenade','rifle'),('hit_dirt','rifle'),('duck','rifle'),('get_up','rifle'),('reload','rifle'),('plant_charge','rifle'),('phone','phone'),('sip','cup'),('cup','cup'),('photo','photo'),('menu','menu'),('bag','bag'),('cane','cane'),('hold_up','photo'),('rifle','rifle'),('spear','spear'),('flag','flag'),('letter','letter')]
def hold_of(pose):
    return next((which for key,which in HOLD_KEYS if key in pose),'')
def mix(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))
AIMS=('aim_rifle','fire_rifle','kneel_fire','prone_fire')
FIRES=('fire_rifle','kneel_fire','prone_fire','run_fire')   # các tư thế có lửa nòng và tiếng súng (khớp life-war-sound.cjs)
# tư thế di chuyển giữa hai chỗ và tốc độ (m/giây): đi bộ, chạy, chạy khom, đi khom thận trọng, trườn, bò, lăn
MOVE_SPEED={'run_rifle':3.2,'run_fire':2.6,'crouch_run':2.1,'creep':.85,'crawl':.38,'crawl_high':.62,'roll':.95}
def is_move(pose):
    return pose.startswith('walk') or pose in MOVE_SPEED
def move_speed(pose):
    return MOVE_SPEED.get(pose,.8)
def aim_dir(me,side,px,py,other):
    base=1 if side!='b' else -1   # huong ban: phe a sang phai, phe b sang trai; neu co nguoi nam tren duong ban thi doi huong, ca hai ben deu vuong thi xeo ve phia may quay de nong khong xuyen qua nguoi khac
    for d in (base,-base):
        if not any(i!=me and (ox-px)*d>0 and abs(oy-py)<1.5 for i,(ox,oy) in other.items()):return R(72)*d
    return R(36)*base

class Actor:
    def __init__(self,data,seed):
        seed=stable(seed,data['id'],data['role']); rng=random.Random(seed); self.seed=seed
        self.role=data['role']; old=self.role in ('elder_man','elder_woman','friend')
        self.keys=data['keys']; self.id=data['id']
        self.sz=(.66 if self.role=='child' else .95 if old else 1.)*rng.uniform(.95,1.045)
        skin=SKINS[seed%len(SKINS)]; top=CLOTH[(seed>>9)%len(CLOTH)]; hair=['D8D1C7','BBB9B7','E1DCD1'][seed%3] if old else rng.choice(HAIR)
        self.war=self.role in WAR_ROLES; self.side='b' if data.get('side')=='b' else 'a'
        if self.war:top=tone(side_col(self.side,0),'D9D2BE',.38) if self.role=='medic' else side_col(self.side,0)
        if self.war:
            tones={'pale':'E6C3A5','fair':'DAAE8A','olive':'C79A70','tan':'B3804F','brown':'8E5B3B','deep':'5C3826'}
            ero={'vietnam':['C79A70','B3804F','BE8B5E'],'ww2':['E6C3A5','DAAE8A','C79A70'],'ancient':['DAAE8A','C79A70','B3804F','8E5B3B'],'fiction':['E6C3A5','C79A70','B3804F','8E5B3B','5C3826']}.get(ERA,['DAAE8A','C79A70','B3804F'])
            skin=tones.get(data.get('skin'),ero[seed%len(ero)])
        base=bpy.data.objects.new(self.id,None);S.collection.objects.link(base)
        self.o=base; self.skin=skin; self.top=top
        def mesh(p,s,c):return shift(ball(p,s,c),base)
        textile=tone(top,'221E33',.3); trim=tone(top,'F5E7D7',.25)
        garment=profile('Tailored knit',[(.064,.145,.106,.011),(.07,.182,.119,.011),
            (.107,.191,.124,.012),(.23,.178,.119,.014),(.36,.199,.129,.006),
            (.46,.220,.135,.008),(.51,.193,.120,.005),(.55,.100,.085,0),(.55,.070,.065,0)],top,base)
        self.body=garment
        def stitch(p,s,c):return shift(ball(p,s,c),garment)
        # Details are attached to the torso and move with it.
        for sign in (-1,1):
            line_detail('Knit neckline',[(0,-.132,.429),(sign*.063,-.121,.465),(sign*.082,-.089,.514)],
                        .008,trim,garment)
        if self.role in ('clerk','man','woman','friend','young_man','elder_woman'):
            for z,y in ((.37,-.122),(.29,-.113),(.21,-.106)):
                stitch((.008,y,z),(.009,.005,.009),textile)
        else:
            line_detail('Pocket seam',[(-.127,-.103,.365),(-.124,-.120,.302),(-.066,-.125,.297),(-.063,-.126,.365)],.0045,trim,garment)
        if self.war:war_gear(garment,self.role,self.side,ERA or 'fiction')
        self.neck=mesh((0,0,1.47),(.066,.069,.12),skin)
        hd=bpy.data.objects.new(self.id+' face',None);S.collection.objects.link(hd);shift(hd,base);self.hd=hd
        face_w=rng.uniform(.153,.183)
        chin=.76 if self.role in ('man','elder_man','young_man') else .66
        def face(p,s,c):return shift(ball(p,s,c),hd)
        profile('Sculpted face',[
            (-.193,face_w*.22,.045,-.015),(-.177,face_w*.48,.073,-.026),
            (-.146,face_w*chin,.098,-.024),(-.090,face_w*.87,.120,-.018),
            (-.018,face_w*1.02,.136,-.006),(.052,face_w,.139,.004),
            (.117,face_w*.92,.126,.011),(.166,face_w*.70,.098,.017),
            (.197,face_w*.35,.057,.023),(.204,face_w*.10,.028,.023)],skin,hd)
        female=self.role in {'woman','young_woman','clerk','colleague','elder_woman','friend'} or (self.role=='medic' and seed%2==0)
        style=('bob' if seed%3!=1 else 'bun') if female else 'crop'
        hair_sculpt(hd,face_w,style,hair,seed)
        if style=='bun':face((0,.132,.114),(.092,.082,.081),hair)
        if self.war:war_headgear(hd,face_w,self.role,self.side,seed,rng)
        self.eyes=[];self.brow=[]
        ink=tone(hair,'251B20',.5); inner=tone(skin,'98565A',.25)
        for side in (-1,1):
            ear_x=side*(face_w-.004)
            face((ear_x,.006,-.026),(.027,.026,.042),skin)
            face((ear_x+side*.009,-.015,-.027),(.012,.006,.025),inner)
            ex=side*.063
            white_y=-.126 if face_w>.166 else -.122
            a=face((ex,white_y,.017),(.031,.014,.019),'F9F3E9')
            b=face((ex-.002,white_y-.013,.017),(.012,.006,.014),'546361' if seed%2 else '704B37')
            p=face((ex-.002,white_y-.017,.017),(.006,.004,.008),'201B22')
            glint=face((ex-.006,white_y-.020,.021),(.0027,.0018,.0027),'FFF9EF')
            self.eyes.append((a,b,p,glint))
            self.brow.append(line_detail('Soft brow',[(ex-.027,white_y+.008,.052),(ex,white_y-.004,.062),(ex+.027,white_y+.008,.054)],.006,ink,hd))
        nose=face((0,-.135,-.025),(.024,.030,.037),skin);nose.rotation_euler.x=-.16
        for d in (-1,1):face((d*.015,-.148,-.046),(.0065,.008,.0038),inner)
        lip=tone(skin,'653440',.48)
        self.mouth=face((0,-.143,-.103),(.031,.008,.008),lip)
        self.ends=[face((d*.027,-.137,-.102),(.007,.005,.004),lip) for d in (-1,1)]
        self.teeth=face((0,-.151,-.099),(.021,.004,.004),'F5E8D9')
        if self.war:
            fac=data.get('facial') or '';fcol=tone(hair,'1A1412',.35)
            if fac in ('mustache','beard'):face((0,-.1395,-.082),(.037,.010,.012),fcol)
            if fac=='beard':face((0,-.100,-.160),(.074,.062,.050),fcol)
            if fac=='stubble':face((0,-.102,-.156),(.071,.058,.046),tone(skin,'2A211D',.26))
            for _ in range(3):   # bui va vet ban tren mat
                xx=rng.uniform(-.07,.07);face((xx,-.128-.006*(1-abs(xx)/.07),rng.uniform(-.075,.045)),(rng.uniform(.012,.024),.004,rng.uniform(.008,.016)),tone(skin,'2A211D',rng.uniform(.22,.38)))
        self.glasses=[]
        if self.role=='friend' or (old and seed%3==0):
            for d in (-1,1):
                loop=[(d*.063+math.cos(a*math.tau/20)*.041,-.156,.018+math.sin(a*math.tau/20)*.032) for a in range(21)]
                self.glasses.append(line_detail('Eyeglass frame',loop,.0046,'584E46',hd))
            self.glasses.append(line_detail('Eyeglass bridge',[(-.023,-.156,.023),(0,-.162,.030),(.023,-.156,.023)],.0046,'584E46',hd))
        if old:
            for side in (-1,1):
                # Small smile creases signal age without applied cheek spheres.
                line_detail('Smile crease',[(side*.071,-.130,-.053),(side*.078,-.124,-.061),(side*.081,-.120,-.073)],.0014,tone(skin,'98565A',.18),hd)
        self.arms=[];self.legs=[]
        trouser=['3D4D58','49465B','3C4946','54434D'][seed%4]
        shoe_col=['4E4247','33424C','554B48'][seed%3]
        if self.war:trouser=side_col(self.side,1);shoe_col='3A2E26'
        for side in (-1,1):
            arm=soft_tube('Continuous sleeve',top,base)
            hnd=bpy.data.objects.new('Hand',None);S.collection.objects.link(hnd);shift(hnd,base)
            shift(ball((0,0,-.005),(.037,.029,.054),skin),hnd)
            thumb=shift(ball((-side*.029,-.009,.002),(.014,.019,.028),skin),hnd);thumb.rotation_euler.y=-side*.28
            self.arms.append((arm,hnd))
            leg=soft_tube('Continuous trouser leg',trouser,base)
            shoe=bpy.data.objects.new('Shoe',None);S.collection.objects.link(shoe);shift(shoe,base)
            shift(rounded(0,-.026,.006,.137,.230,.076,shoe_col,.030),shoe)
            shift(rounded(0,-.029,-.032,.140,.235,.028,'C8B8A4',.012),shoe)
            self.legs.append((leg,shoe))
        self.props={}
        def prop(name,items):
            group=bpy.data.objects.new(name,None);S.collection.objects.link(group);shift(group,base)
            self.props[name]=(group,items)
            for o in items:shift(o,group)
        prop('cup',[shape('cylinder',(0,0,0),(.066,.066,.073),'E0B070'),shape('cylinder',(0,0,.074),(.057,.057,.0035),'76523B'),shape('handle',(.072,0,0),(.023,.030,.025),'E0B070')])
        prop('phone',[box(0,0,0,.098,.030,.16,'343A45'),box(0,-.017,0,.083,.009,.138,'91B4BE')])
        prop('photo',[box(0,0,0,.19,.025,.23,IVORY),box(0,-.015,0,.158,.02,.18,'87A296'),ball((.028,-.028,-.016),(.048,.008,.053),'D7AD79')])
        prop('menu',[box(0,0,0,.19,.03,.27,'9B5B48'),box(0,-.018,0,.162,.01,.24,IVORY)]+[box(-.005,-.025,.088-i*.041,.11,.006,.012,'A38268') for i in range(4)])
        prop('bag',[box(0,0,-.14,.23,.15,.28,'AF7C53'),limb((-.08,0,-.04),(0,0,.04),.013,'714F38'),limb((0,0,.04),(.08,0,-.04),.013,'714F38')])
        prop('cane',[limb((0,0,-.80),(0,0,.025),.018,'795438'),limb((0,0,.018),(0,-.10,.018),.021,'795438')])
        prop('rifle',[limb((0,0,-.88),(0,0,.30),.014,'3B3A36'),rounded(0,0,-.60,.05,.09,.46,'6B4A2F',.012),limb((0,0,.10),(0,-.12,.10),.009,'2F2E2B')])
        prop('spear',[limb((0,0,-.90),(0,0,1.0),.013,'795438'),shape('cone',(0,0,1.12),(.04,.012,.13),'B7BEC4')])
        flagcol=side_col(self.side,0)
        prop('flag',[limb((0,0,-.90),(0,0,1.12),.014,'6F5238'),ball((0,0,1.16),(.03,.03,.03),'C9A24B'),box(.27,0,.84,.50,.012,.34,flagcol),box(.27,-.008,.84,.34,.006,.07,'E6D6A3')])
        self.flash=None
        if self.war:
            rg=self.props['rifle'][0]
            f1=shift(glow((0,0,.42),(.05,.05,.15),'FFC76B',60.),rg);f2=shift(glow((0,0,.54),(.02,.02,.24),'FFF1C4',90.),rg)
            lamp=shift(point_light('muzzle '+self.id,(0,0,.5),0.,(1,.72,.38),.12),rg)
            puffs=[shift(ball((0,0,.5),(.04,.04,.04),'8C8984'),rg) for _ in range(3)]
            for o in (f1,f2,*puffs):o.hide_render=True
            self.flash=(f1,f2,lamp,puffs)
        prop('letter',[box(0,0,0,.14,.01,.19,'F1E7CF'),box(0,-.007,0,.10,.004,.12,'E4D6B7'),ball((0,-.011,-.045),(.014,.004,.014),'9C3B33')])

    def fire_clock(self,local):
        t=(local+(self.seed%11)*.17)%1.9;kick=0.;flash=False;ages=[]
        for sh in (0.,.2,.4):
            a=t-sh
            if a>=0:
                kick=max(kick,math.exp(-a/.06))
                if a<.075:flash=True
                if a<1.0:ages.append(a)
        return kick,flash,ages
    def update(self,local,p,dur,slots,other,env,scene):
        keys=self.keys
        i=max(j for j,k in enumerate(keys) if j==0 or k['f']<=p)
        k=keys[i]; prior=keys[max(0,i-1)]
        xy=slots[k['at']][:2]; orig=slots[prior['at']][:2]
        pose=k['pose']; duration=min(3.4 if pose.startswith('walk') else 6.,max(.35,math.dist(xy,orig)/move_speed(pose)))
        elapsed=max(0.,(p-k['f'])*dur)
        moving=is_move(pose) and i>0 and xy!=orig and elapsed<duration
        if moving:
            u=elapsed/duration;u=u*u*(3-2*u)
            px,py=[a+(b-a)*u for a,b in zip(orig,xy)]
        else:px,py=xy
        sit=(pose.startswith('sit') or pose in ('offer_seated','hold_menu')) and slots[k['at']][2]
        z=-.39 if sit else -lowered(pose)
        lo=-z if z<0 and not sit else 0.
        gait=math.sin(local*9.0+self.seed%7) if moving else 0
        self.o.location=(px,py,max(-.39,z)+abs(gait)*.026)
        self.o.scale=(self.sz,)*3
        target=other.get(k.get('look'))
        if not target:target=(px+.38*(1 if px<0 else -1),py-1.8)
        dx,dy=target[0]-px,target[1]-py
        yaw=math.atan2(dx,-dy)
        if moving: yaw=math.atan2(xy[0]-orig[0],orig[1]-xy[1])
        yaw=max(-1.16,min(1.16,yaw))
        u0=min(1.,elapsed/.38);bl0=u0*u0*(3-2*u0)
        ay=aim_dir(self.id,self.side,px,py,other);now_aim=pose in AIMS;was_aim=i>0 and prior['pose'] in AIMS
        if now_aim:yaw=ay if was_aim else yaw+(ay-yaw)*bl0
        elif was_aim and bl0<1.:yaw=ay+(yaw-ay)*bl0
        self.o.rotation_euler.z=yaw
        self.body.rotation_euler.x=.16 if 'slump' in pose else .30 if pose in ('crouch','kneel') else .025*math.sin(local*2)
        self.body.rotation_euler.y=0. if moving else .014*math.sin(local*.75+self.seed%9)
        self.body.rotation_euler.z=-.07*gait if moving else .010*math.sin(local*.6+self.seed%7)
        self.body.scale.z=1.+.007*math.sin(local*1.9+self.seed%5)
        bend=math.sin(min(1.,elapsed/1.7)*math.pi) if pose=='pick_up' else 0.
        get_up=min(1.,elapsed/.44)
        get_up=get_up*get_up*(3-2*get_up)
        was_seated=(prior['pose'].startswith('sit') or prior['pose'] in ('offer_seated','hold_menu')) and slots[prior['at']][2]
        if i>0:self.o.location.z=(-.39 if was_seated else -lowered(prior['pose']))*(1-get_up)+z*get_up+abs(gait)*.026
        self.body.location.z=.86-.21*bend
        self.body.location.y=-.13*bend
        self.neck.location.z=1.47-.36*bend
        self.hd.location=(.02*math.sin(local*1.9),-.024-.24*bend,1.69-.43*bend+.018*math.sin(local*2.1))
        self.hd.rotation_euler.x=.27 if ('phone' in pose or pose in ('hold_photo','hold_menu','sit_slump','hold_letter')) else .45*bend+.032*math.sin(local*2.+i)
        self.hd.rotation_euler.y=.10*math.sin(local*1.3+self.seed%12)
        face=k.get('face','neutral');blink=((local+self.seed%13)*.31)%1.<.044
        for idx,(white,iris,pupil,glint) in enumerate(self.eyes):
            mul=.1 if blink or face in ('sleepy','laugh') else 1.32 if face=='surprise' else .78 if face in ('grin','think') else 1.
            white.scale.z=.019*mul;iris.scale.z=.014*mul;pupil.scale.z=.008*mul;glint.hide_render=(mul<.2)
            self.brow[idx].rotation_euler.y=(-1 if idx==0 else 1)*(.10 if face in ('sad','worried') else -.09 if face=='stiff' else .035)
            self.brow[idx].location.z=.008 if face=='surprise' else 0.
        speaks=any(c['t0']<=scene['t0']+local<c['t1'] and (not c.get('says') and self.id=='me' or c.get('says')==self.id) for c in scene.get('captions',[]))
        talk=0.
        if speaks:
            if env:
                idx=int((scene['t0']+local-env['t0'])*env['fps'])
                if 0<=idx<len(env['v']):talk=env['v'][idx]
            else:talk=.23+.17*math.sin(local*24)
        smile=face in ('grin','laugh','smile')
        self.mouth.scale.x=.034 if smile else .020 if face=='surprise' else .030
        opening=(.020 if face in ('laugh','surprise') else .006)+max(0,talk)*.015
        self.mouth.scale.z=opening
        self.teeth.hide_render=not (smile and face!='smile' or talk>.48)
        for o in self.ends:o.location.z=-.094 if smile else -.108 if face in ('worried','sad') else -.103
        hold=k.get('hold') or hold_of(pose)
        if hold not in self.props:hold=''
        grip=None
        pulse=math.sin(min(1.,elapsed/1.8)*math.pi) if 'sip' in pose else 0.
        kick,flash_on,ages=self.fire_clock(local) if pose in FIRES else (0.,False,[])
        def arm_pose(pose,hold,sit,gait,bend,pulse,j,s):
            grip=None
            shoulder=(s*.18,0,1.33)
            hand=(s*.255,-.054+s*gait*.19,.84+abs(gait)*.03)
            elbow=(s*.25,-.034+s*gait*.075,1.065)
            if speaks and pose=='stand' and not hold and not sit:
                amp=1. if j==1 else .45;ph=local*2.1+self.seed%5+j*1.7
                hand=(s*.255+s*.05*amp*math.sin(ph*.7),-.054-.11*amp*(.5+.5*math.sin(ph)),.84+.22*amp*(.5+.5*math.sin(ph+.6)))
                elbow=(s*.27,-.04-.07*amp*(.5+.5*math.sin(ph)),1.07+.04*amp)
            if sit:hand=(s*.17,-.22,1.00);elbow=(s*.245,-.05,1.10)
            if pose in ('offer','offer_seated','point','wave','wave_rail_cup','chest') and j==1:
                hand=(.31,-.40,1.17)
                if 'wave' in pose:hand=(.42+.055*math.sin(local*13),-.15,1.54)
                if pose=='chest':hand=(.05,-.15,1.24)
                elbow=(.33,-.19,1.08 if 'wave' not in pose else 1.22)
            if pose=='shrug':hand=(s*.41,-.23,1.27);elbow=(s*.29,-.12,1.07)
            if pose=='salute' and j==1:hand=(.11,-.17,1.745);elbow=(.31,-.08,1.46)
            if pose=='signal' and j==1:hand=(.30,-.34,2.02);elbow=(.30,-.14,1.62)
            if pose=='crouch':hand=(s*.19,-.37,.80);elbow=(s*.27,-.17,.96)
            if pose=='kneel':hand=(s*.16,-.33,.66);elbow=(s*.26,-.15,.92)
            if pose=='hug_self':hand=(-s*.17,-.20,1.23);elbow=(s*.20,-.21,1.00)
            if pose in ('drop_bag','pick_up','give_bag') and j==1:
                hand=(.27,-.18-.26*bend,.84-.71*bend+(.29 if pose=='give_bag' else 0))
                elbow=(.28,-.13-.20*bend,1.06-.36*bend)
            shoulder=(shoulder[0],shoulder[1]-.16*bend,shoulder[2]-.29*bend)
            if 'rail' in pose and j==0:hand=(-.31,.01,1.96);elbow=(-.36,-.09,1.60)
            if hold and pose not in ('drop_bag','pick_up','give_bag') and (j==1 or hold in ('phone','photo','menu','letter')):
                if hold in ('phone','photo','menu','letter'):
                    hand=(s*.087,-.29,1.18+(.20 if 'hold_up' in pose else 0));elbow=(s*.22,-.15,1.02)
                if hold=='cup':hand=(.16,-.29+pulse*.08,1.16+pulse*.42);elbow=(.22,-.16,1.02+pulse*.20)
                if hold=='cane':hand=(.30,-.22,.86);elbow=(.27,-.10,1.07)
                if hold in ('rifle','spear','flag'):hand=(.30,-.22,.90);elbow=(.27,-.10,1.07)
                if hold=='bag':hand=(.32,-.10,.86+s*gait*.05);elbow=(.24,-.07,1.08)
                if j==1:grip=(0 if hold in ('phone','photo','menu','letter') else hand[0],hand[1]-.030,hand[2]+(.10 if hold in ('phone','photo','menu','letter') else 0))
            if pose in AIMS:
                if j==1:hand=(.12,-.28+kick*.045,1.30+kick*.01);elbow=(.33,-.10,1.12);grip=(.12,-.84+kick*.05,1.31+kick*.012)
                else:hand=(.04,-.52+kick*.045,1.27);elbow=(-.20,-.24,1.14)
            return shoulder,hand,elbow,grip
        def leg_pose(pose,sit,gait,j,s,lo):
            foot=(s*.112,-.08+s*gait*.21,.075+max(0,s*gait)*.101)
            knee=(s*.121,-.036+s*gait*.083,.49)
            if sit:foot=(s*.111,-.38,.46);knee=(s*.121,-.38,.83)
            if pose=='crouch':foot=(s*.112,-.20,.075+lo);knee=(s*.135,-.36,.78)
            if pose=='kneel':
                if j==0:foot=(-.112,.26,.075+lo);knee=(-.121,-.12,.075+lo)
                else:foot=(.112,-.32,.075+lo);knee=(.125,-.30,.075+lo+.42)
            return foot,knee
        blend=1.
        if i>0:
            u=min(1.,elapsed/.38);blend=u*u*(3-2*u)
        pp=None
        if blend<1.:
            ppose=prior['pose'];phold=prior.get('hold') or hold_of(ppose)
            if phold not in self.props:phold=''
            pp=(ppose,phold,bool(was_seated),math.sin(local*9.0+self.seed%7) if ppose.startswith('walk') else 0.,lowered(ppose))
        for j,s in enumerate((-1,1)):
            shoulder,hand,elbow,g=arm_pose(pose,hold,sit,gait,bend,pulse,j,s)
            if g:grip=g
            foot,knee=leg_pose(pose,sit,gait,j,s,lo)
            if pp:
                ps,ph,pe,_=arm_pose(pp[0],pp[1],pp[2],pp[3],0.,0.,j,s)
                pf,pk=leg_pose(pp[0],pp[2],pp[3],j,s,pp[4])
                shoulder=mix(ps,shoulder,blend);hand=mix(ph,hand,blend);elbow=mix(pe,elbow,blend);foot=mix(pf,foot,blend);knee=mix(pk,knee,blend)
            arm,hnd=self.arms[j]
            bend_tube(arm,shoulder,elbow,hand,(.089,.076,.064,.061,.056,.048,.039));hnd.location=hand
            leg,shoe=self.legs[j]
            bend_tube(leg,(s*.100,.022,.98),knee,foot,(.103,.101,.089,.079,.073,.064,.053));shoe.location=foot
        for name,(obj,items) in self.props.items():
            for item in items:item.hide_render=(name!=hold)
            if name==hold and grip:obj.location=grip
            if name=='rifle':obj.rotation_euler=(R(90),R(180),0) if pose in AIMS else (0,0,0)
        if self.flash:
            f1,f2,lamp,puffs=self.flash
            on=pose in FIRES and flash_on
            f1.hide_render=f2.hide_render=not on
            lamp.data.energy=260. if on else 0.
            for n,o in enumerate(puffs):
                a=ages[-1-n] if pose in FIRES and n<len(ages) else None
                if a is None:o.hide_render=True;continue
                r=(.03+.17*a)*(1. if a<.7 else max(0.,(1.-a)/.3))
                o.hide_render=r<.01;o.scale=(r,r,r);o.location=(0,.05*a,.46+.75*a)
        return px,py

def locate(sc):
    p=sc['place']; actors=sc['actors']; names=set(k['at'] for a in actors for k in a['keys'])
    out={}
    for n in sorted(names):
        j=int(''.join(x for x in n if x.isdigit()) or 1)-1
        s=n.startswith(('seat','sofa'))
        if n=='door':
            out[n]=(3.12,1.10,False);continue
        x=([-.62,.7,-1.95,1.91,-3.28,3.18,-4.30,4.26] if s else [-1.05,1.06,-2.42,2.50,0.,3.62,-3.65,4.55])[j%8]
        y=.54 if s else -.30+(j%3)*.09
        out[n]=(x,y,s)
        if s:
            seat(x,y,SETS[p][2],back=p!='train')
            if p in TABLE:table(x,y-.68,'A07B57')
    return out

def add_caption():
    data=bpy.data.curves.new('English subtitles','FONT');data.align_x='CENTER';data.align_y='CENTER'
    data.size=.057*SUB_K
    fnt=sub_font()
    if fnt:
        data.font=data.font_bold=data.font_italic=data.font_bold_italic=fnt
    o=bpy.data.objects.new('English subtitles',data);S.collection.objects.link(o)
    o.parent=S.camera;o.location=(0,-.24,-1.8)
    m=bpy.data.materials.new('subtitle white');m.diffuse_color=(1,1,1,1);m.use_nodes=True
    nt=m.node_tree;n=nt.nodes.new('ShaderNodeEmission');n.inputs[0].default_value=(1,1,1,1);nt.links.new(n.outputs[0],nt.nodes.get('Material Output').inputs[0]);data.materials.append(m)
    panel=box(0,0,0,1.3,.06,.003,'272529');shift(panel,S.camera);panel.location=(0,-.24,-1.805)
    dark=panel.data.materials[0]
    if FIN:   # phụ đề kiểu phim tài liệu: chữ trắng có viền đen, không nền
        panel.hide_render=True;panel.scale=(0,0,0)
        sd=bpy.data.curves.new('subtitle shadow','FONT');sd.align_x='CENTER';sd.align_y='CENTER';sd.size=.057*SUB_K;sd.offset=.0042*SUB_K
        if fnt:sd.font=sd.font_bold=sd.font_italic=sd.font_bold_italic=fnt
        so=bpy.data.objects.new('subtitle shadow',sd);S.collection.objects.link(so);so.parent=S.camera;_ui_flags(so)
        mb=bpy.data.materials.new('subtitle black');mb.use_nodes=True;nb=mb.node_tree;nb.nodes.clear()
        eb=nb.nodes.new('ShaderNodeEmission');eb.inputs[0].default_value=(0,0,0,1);ob=nb.nodes.new('ShaderNodeOutputMaterial');nb.links.new(eb.outputs[0],ob.inputs[0]);sd.materials.append(mb)
        o['shadow']=so
        n.inputs[1].default_value=3.2
    return (o,panel)

def wrap(t,w=52):
    rows=['']
    for word in t.split():
        if rows[-1] and len(rows[-1])+len(word)>w:rows.append('')
        rows[-1]+= (' ' if rows[-1] else '')+word
    return '\n'.join(rows)

def cycles_setup(s):
    """Cycles (chế độ Ảnh thật): dùng card đồ họa nếu có (OptiX > CUDA > HIP > oneAPI > Metal), khử nhiễu OIDN, lấy mẫu thích ứng,
    giữ dữ liệu cảnh giữa các khung (không dựng lại BVH mỗi khung)."""
    c=s.cycles;c.samples=max(8,min(256,int(T.get('samples') or 48)));c.use_adaptive_sampling=True;c.adaptive_threshold=.02
    c.use_denoising=True
    try:c.denoiser='OPENIMAGEDENOISE'
    except Exception:pass
    try:c.denoising_use_gpu=True
    except Exception:pass
    c.max_bounces=6;c.diffuse_bounces=3;c.glossy_bounces=3;c.transmission_bounces=6;c.transparent_max_bounces=160;c.volume_bounces=1
    c.caustics_reflective=False;c.caustics_refractive=False;c.blur_glossy=1.
    try:c.volume_step_rate=2.
    except Exception:pass
    s.render.use_persistent_data=True
    c.device='CPU'
    try:
        pr=bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX','CUDA','HIP','ONEAPI','METAL'):
            try:
                pr.compute_device_type=kind;pr.refresh_devices()
                devs=[d for d in pr.devices if d.type==kind]
                if devs:
                    for d in pr.devices:d.use=(d.type==kind)
                    c.device='GPU';print('CYCLES_DEVICE',kind,[d.name for d in devs],flush=True);break
            except Exception:continue
    except Exception as _e:print('CYCLES_DEVICE_FAIL',_e,flush=True)
    if c.device=='CPU':print('CYCLES_DEVICE CPU (không thấy card đồ họa: sẽ rất chậm)',flush=True)

def fast_haze():
    """Sương nhanh cho Cycles: khối sương tán xạ (mỗi mẫu phải dò tia tới nắng và trời, tốn ~1/3 thời gian vẽ) được thay bằng
    sương hấp thụ + tự phát sáng đồng nhất. Màu phát sáng = độ sáng trung bình của trời + một phần nắng, tức đúng lượng ánh sáng
    mà sương thật tán xạ về máy quay, nên nhìn gần như cũ mà Cycles tính được bằng công thức, không cần dò tia."""
    try:
        import numpy as np
        w=S.world;nt=w.node_tree if w and w.use_nodes else None
        sky=np.array([.5,.55,.6]);st=1.
        if nt:
            et=next((n for n in nt.nodes if n.type=='TEX_ENVIRONMENT' and n.image),None)
            if et is not None:
                im=et.image;key='_mean_'+im.name
                if key not in FAST_HAZE_CACHE:
                    px=np.empty(len(im.pixels),dtype=np.float32);im.pixels.foreach_get(px)
                    FAST_HAZE_CACHE[key]=px.reshape(-1,4)[:,:3].mean(0)
                sky=FAST_HAZE_CACHE[key]
            ma=next((n for n in nt.nodes if n.type=='MATH' and n.operation=='MULTIPLY_ADD'),None)
            bg=nt.nodes.get('Background')
            st=ma.inputs[2].default_value if ma is not None else (bg.inputs['Strength'].default_value if bg else 1.)
        sky=np.asarray(sky,dtype=float);sky=sky.mean()+.5*(sky-sky.mean())  # trời HDRI thường xanh hơn ánh sáng sương thật tán xạ (có cả đất, cỏ phản lại)
        lin=sky*st
        for o in bpy.data.objects:
            if o.type=='LIGHT' and o.data.type=='SUN' and not o.hide_render:lin=lin+np.array(o.data.color)*o.data.energy*.25
        for m in bpy.data.materials:
            if not m.name.startswith('haze volume') or not m.use_nodes:continue
            vt=m.node_tree;vs=next((n for n in vt.nodes if n.type=='VOLUME_SCATTER'),None)
            if vs is None or vs.inputs['Density'].is_linked:continue
            d=vs.inputs['Density'].default_value;out=next(n for n in vt.nodes if n.type=='OUTPUT_MATERIAL')
            ab=vt.nodes.new('ShaderNodeVolumeAbsorption');ab.inputs['Density'].default_value=d;ab.inputs['Color'].default_value=(0,0,0,1)
            em=vt.nodes.new('ShaderNodeEmission');em.inputs['Color'].default_value=(*[float(x) for x in lin],1);em.inputs['Strength'].default_value=d
            ad=vt.nodes.new('ShaderNodeAddShader');vt.links.new(ab.outputs[0],ad.inputs[0]);vt.links.new(em.outputs[0],ad.inputs[1])
            vt.nodes.remove(vs);vt.links.new(ad.outputs[0],out.inputs['Volume'])
            print('FAST_HAZE',round(d,4),[round(float(x),3) for x in lin],flush=True)
    except Exception as _e:print('FAST_HAZE_FAIL',_e,flush=True)
FAST_HAZE_CACHE={}

def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.engine=T['engine']
    s.render.resolution_x=T['W'];s.render.resolution_y=T['H'];s.render.resolution_percentage=100
    s.render.fps=FPS;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=91
    s.render.use_file_extension=True
    s.world=bpy.data.worlds.new('Studio ambient');s.world.use_nodes=True
    s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.32,.39,.48,1)
    s.world.node_tree.nodes.get('Background').inputs[1].default_value=.37
    s.display.shading.light='STUDIO';s.display.shading.color_type='MATERIAL';s.display.shading.background_type='WORLD';s.display.shading.show_shadows=True;s.display.shading.show_cavity=True;s.display.shading.cavity_type='BOTH';s.display.shading.show_specular_highlight=True
    if hasattr(s,'eevee'):s.eevee.taa_render_samples=max(4,min(64,int(T.get('samples') or 24)))
    if T['engine']=='CYCLES':cycles_setup(s)
    s.view_settings.view_transform='AgX' if T['engine']!='BLENDER_WORKBENCH' else 'Standard'
    if FIN and T['engine']!='BLENDER_WORKBENCH':
        for look in ('AgX - Medium High Contrast','Medium High Contrast'):
            try:s.view_settings.look=look;break
            except Exception:pass
    return s

def drop_props(sc,actors,slots):
    drop=next(((a,k) for a in actors for k in a.keys if k['pose']=='drop_bag'),None)
    if not drop:return None
    a,k=drop
    picker=next(((b,l) for b in actors for l in b.keys if l['pose']=='pick_up' and l['f']>=k['f']),None)
    group=bpy.data.objects.new('Falling paper bag',None);S.collection.objects.link(group)
    group.scale=(a.sz,)*3
    shift(rounded(0,0,-.14,.24,.18,.28,'BC8B5C',.028),group)
    shift(rounded(0,0,.012,.23,.17,.027,'704E3B',.008),group)
    fruit=[ball((0,0,0),(.055,.055,.052),c) for c in ('DF8C36','E78137','E59A3F')]
    return a,k,picker,group,fruit

def animate_drop(data,points,pr,dur):
    if not data:return
    a,k,pick,group,fruit=data
    x,y=points[a.id];born=(pr-k['f'])*dur
    age=max(0.,born)
    h=.84*a.sz;ground=.29*a.sz
    t=.34
    g=max(ground,h-.5*9.8*age*age) if age<t else ground+.058*max(0.,1.-(age-t)/.40)*abs(math.sin((age-t)*22.))
    group.location=(x+.27*a.sz,y-.18*a.sz,g)
    group.rotation_euler.y=min(.87,age*2.3)
    group.hide_render=False
    for o in group.children:o.hide_render=born<0.
    pickup=(pr-pick[1]['f'])*dur if pick else -1
    if pickup>=.75:
        b=pick[0];bx,by=points[b.id]
        lift=min(1.,max(0.,(pickup-.75)/.7))
        group.location=(bx+.27*b.sz,by-.24*b.sz,ground+lift*(h-ground))
        group.rotation_euler.y*=1-lift
    for j,o in enumerate(fruit):
        o.hide_render=born<.14 or pickup>1.4
        u=max(0.,min(1.,(age-.14)/1.05)); dist=(1.-(1.-u)**3)
        o.location=(x+.27*a.sz+(-.48+j*.46)*dist,y-.18-.5*dist,max(.054,h-(age-.12)**2*8-.14)+.07*math.sin(u*math.pi))
        o.rotation_euler.x=dist*9

def soft_smoke(o,dark='4A4640',light='9C968E'):
    """Khối khói mềm (viền mờ dần) thay cho khối xám đặc, khi có bộ nền thật."""
    if not ENV_OK:return o
    try:
        o.data.materials.clear();o.data.materials.append(smoke_mat(dark,light));o.visible_shadow=False
    except Exception as _e:print('SOFT_SMOKE_FAIL',_e,flush=True)
    return o

class WarFX:
    """Hieu ung xa o nen cua canh chien tranh: tieng sung (chop lua o chan troi), phao no (bui + lua), khoi troi. Khong bao gio roi vao nhan vat."""
    def __init__(self,kind,seed,dur,times=None):
        self.kind=kind;rng=random.Random(seed);self.items=[];self.blasts=[]
        if kind=='gunfire':
            for _ in range(9):
                o=glow((rng.uniform(-9,9),rng.uniform(8.5,15),rng.uniform(.3,1.3)),(.17,.17,.11),'FFC070',45.)
                self.items.append((o,rng.uniform(5.,11.),rng.uniform(0,6.28)))
        if kind=='shelling':
            n=max(2,min(5,int(dur/3.2)))
            for b in range(n):
                t0=(b+rng.uniform(.15,.8))/n*dur*.93;x=rng.uniform(-8,8);y=rng.uniform(5.5,12)
                if times and b<len(times):t0=float(times[b])   # giờ nổ do life-war-sound.cjs tính để khớp tiếng pháo
                fire=glow((x,y,.5),(.5,.5,.5),'FF9A3C',22.);dust=soft_smoke(ball((x,y,.8),(.6,.6,.55),'5F5A55'))
                lamp=point_light('blast',(x,y-3.,2.4),0.,(1,.62,.30),.6)
                fire.hide_render=dust.hide_render=True
                self.blasts.append((t0,x,y,fire,dust,lamp))
        if kind=='smoke':
            for _ in range(3):
                o=soft_smoke(ball((rng.uniform(-6,6),rng.uniform(4.5,8),rng.uniform(1.2,2.6)),(2.6,1.4,1.2),'6C6864'))
                self.items.append((o,rng.uniform(.25,.5),o.location.x))
    def shake(self,local):
        if self.kind!='shelling':return 0.
        return max([.14*math.exp(-(local-b[0])/.25) for b in self.blasts if 0<=local-b[0]<1.0] or [0.])
    def update(self,local):
        if self.kind=='gunfire':
            for o,rate,ph in self.items:
                o.hide_render=True if HAVE_BATTLE else not(math.sin(local*rate+ph)>.8 and math.sin(local*.7+ph*2)>-.3)   # có bộ giao chiến: chớp nòng thật do life-battle.py vẽ
        elif self.kind=='shelling':
            for t0,x,y,fire,dust,lamp in self.blasts:
                a=local-t0
                fs=(.3+1.7*min(a,.4)/.4)*(1.-max(0.,(a-.4)/.5)) if 0<=a<.9 else 0.
                fire.hide_render=fs<.05 or HAVE_BATTLE;fire.scale=(fs,fs,fs)
                ds=(.5+1.9*min(a/1.6,1.))*(1. if a<1.4 else max(0.,(1.8-a)/.4)) if 0<=a<1.8 else 0.
                dust.hide_render=ds<.05 or HAVE_BATTLE;dust.scale=(ds,ds,ds*.9);dust.location=(x,y,.8+max(0.,a)*1.2)
                lamp.data.energy=7000.*math.exp(-a/.12) if 0<=a<.5 else 0.
        elif self.kind=='smoke':
            for o,v,x0 in self.items:
                o.location.x=((x0+local*v+9.)%18.)-9.

def make_reticle(cam):
    """Khung ngắm tròn: viền đen ngoài vòng, hai vạch chữ thập mảnh, vài vạch chia; gắn vào máy quay (chỉ hiện ở cảnh POV)."""
    mat=bpy.data.materials.new('Reticle');mat.use_nodes=True
    nt=mat.node_tree;nt.nodes.clear()
    em=nt.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=(0,0,0,1);em.inputs[1].default_value=0
    out=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],out.inputs[0])
    d=.30;hh=d*18/70.*9/16;hw=hh*16/9;r=hh*.93;rin=r
    vs,fs=[],[]
    def quad(x0,y0,x1,y1):
        n=len(vs);vs.extend([(x0,y0,-d),(x1,y0,-d),(x1,y1,-d),(x0,y1,-d)]);fs.append((n,n+1,n+2,n+3))
    seg=96;ro=hw*1.6
    for k in range(seg):
        a0=2*math.pi*k/seg;a1=2*math.pi*(k+1)/seg
        n=len(vs);vs.extend([(rin*math.cos(a0),rin*math.sin(a0),-d),(rin*math.cos(a1),rin*math.sin(a1),-d),(ro*math.cos(a1),ro*math.sin(a1),-d),(ro*math.cos(a0),ro*math.sin(a0),-d)]);fs.append((n,n+1,n+2,n+3))
    t=hh*.004;gap=hh*.05
    quad(-r,-t,-gap,t);quad(gap,-t,r,t);quad(-t,gap,t,r);quad(-t,-r,t,-gap)
    for kk in range(1,5):
        o=gap+(r-gap)*kk/5.2;tt=hh*.016
        quad(o-t,-tt,o+t,tt);quad(-o-t,-tt,-o+t,tt);quad(-tt,o-t,tt,o+t);quad(-tt,-o-t,tt,-o+t)
    me=bpy.data.meshes.new('Reticle');me.from_pydata(vs,[],fs);me.update();me.materials.append(mat)
    ob=bpy.data.objects.new('Reticle',me);S.collection.objects.link(ob);ob.parent=cam
    ob.visible_shadow=False;ob.visible_glossy=False;ob.visible_diffuse=False;ob.visible_transmission=False;ob.hide_render=True
    return ob

CARD_ERA={'ancient':'Ancient world','ww2':'World War II','vietnam':'The Vietnam War','fiction':'A world of legend'}
CARD_PLACE={'battlefield':'The battlefield','trench':'The trench line','ruins':'A ruined town','fortress':'The fortress','warcamp':'The army camp','jungle':'The jungle trail','warroom':'The command room','sea':'On the water','sky':'In the air','airfield':'The airfield','hamlet':'The village','mountain':'The mountain pass','landing':'The beachhead','desert':'The desert','snow':'The snowfield','river':'The river crossing'}
CARD_TOD={'morning':'Dawn','day':'Daytime','evening':'Dusk','night':'Night'}

def weather_kind(w):
    w=(w or '').lower()
    for kind,keys in (('snow',('snow','blizzard','frost','sleet','flurr')),('rain',('rain','drizzle','storm','downpour','monsoon','wet','shower')),('fog',('fog','mist','haze','smoke-filled','murk'))):
        if any(k in w for k in keys):return kind
    return ''

def scene_weather(sc):
    """Thời tiết riêng của cảnh (kịch bản ghi trong «war.weather»), không có thì theo thời tiết chung của truyện."""
    w=((sc or {}).get('war') or {}).get('weather')
    if w:return {'rain':'rain','storm':'rain','snow':'snow','fog':'fog','dust':'fog'}.get(w,'')
    return weather_kind(T.get('weather',''))

def scene_overcast(sc):
    return ((sc or {}).get('war') or {}).get('weather') in ('overcast','storm','rain','snow','fog')

def _ui_mat(name,color):
    mat=bpy.data.materials.new(name);mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
    em=nt.nodes.new('ShaderNodeEmission');tr=nt.nodes.new('ShaderNodeBsdfTransparent');mx=nt.nodes.new('ShaderNodeMixShader');out=nt.nodes.new('ShaderNodeOutputMaterial')
    em.inputs[0].default_value=(*color,1);mx.inputs[0].default_value=0.
    nt.links.new(tr.outputs[0],mx.inputs[1]);nt.links.new(em.outputs[0],mx.inputs[2]);nt.links.new(mx.outputs[0],out.inputs[0])
    return mat,mx

def _ui_flags(o):
    o.visible_shadow=False;o.visible_glossy=False;o.visible_diffuse=False;o.visible_transmission=False

def _lift_cam(cam, limit=8.):
    """Máy quay nằm DƯỚI mặt đất / trong khối đặc thì thấy toàn mặt trong (đen), chỉ còn mưa gắn máy quay lòi ra: một vùng nêm sáng có rìa chéo rồi cả khung đen.
    Bắn tia từ máy quay lên trên: trúng mặt sau của một khối (pháp tuyến cùng chiều tia) nghĩa là máy đang ở trong khối đó. Khi ấy nâng máy lên trên mặt đó .3 m.
    Dưới cầu hay tán cây (tia trúng mặt trước, pháp tuyến ngược chiều) thì giữ nguyên. Trả về True nếu đã nâng."""
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        o = Vector(cam.matrix_world.translation)
        moved = False
        for _ in range(4):
            ok, loc, nor, _i, _ob, _m = S.ray_cast(dg, o, Vector((0, 0, 1)), distance=limit)
            if not ok or nor.dot(Vector((0, 0, 1))) <= 0 or _ob is None or _ob.parent is cam:   # đồ gắn máy quay (mưa, chữ, thẻ, ống ngắm) không tính
                break
            o = Vector((o.x, o.y, loc.z + .3))
            moved = True
        if moved and cam.parent is None:
            cam.location.z = o.z
        return moved
    except Exception as _e:
        print('LIFT_CAM_FAIL', _e, flush=True)
        return False


def make_card(line1,line2):
    """Thẻ tiêu đề kiểu phim tài liệu ở góc trên trái: vạch dọc + dòng nhỏ (thời kỳ · thời điểm) + dòng lớn (địa điểm)."""
    mats=[];items=[]
    mw,mxw=_ui_mat('card white',(1,1,1));mg,mxg=_ui_mat('card grey',(.80,.78,.74));mo,mxo=_ui_mat('card bar',(.95,.62,.30))
    mixes=[mxw,mxg,mxo]
    def text(body,size,x,y,mat):
        d=bpy.data.curves.new('card','FONT');d.align_x='LEFT';d.align_y='CENTER';d.size=size;d.body=body;d.materials.append(mat)
        o=bpy.data.objects.new('card',d);S.collection.objects.link(o);o.parent=S.camera;_ui_flags(o);items.append((o,x,y,-1.8));return o
    def quad(cx,cy,w,h,mat):
        me=bpy.data.meshes.new('card bar');me.from_pydata([(-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0)],[],[(0,1,2,3)]);me.materials.append(mat)
        o=bpy.data.objects.new('card bar',me);S.collection.objects.link(o);o.parent=S.camera;_ui_flags(o);items.append((o,cx,cy,-1.8));return o
    text(line1,.036,-.735,.405,mg);text(line2,.066,-.735,.338,mw);quad(-.7615,.371,.011,.165,mo)
    return {'items':items,'mixes':mixes}

def card_apply(card,a,f,L):
    for m in card['mixes']:m.inputs[0].default_value=max(0.,min(1.,a))
    for o,x,y,z in card['items']:
        o.hide_render=a<=.01
        o.location=(x*f*L,y*f*L,z*f*L);o.scale=(f,f,f) if o.type!='MESH' else (f,f,1.)   # vị trí theo f·L, cỡ theo f: cỡ trên khung không đổi khi đổi ống kính / mặt phẳng nét

def make_weather(kind):
    """Mưa / tuyết: một mặt phẳng gắn máy quay, vẽ các vệt (mưa) hoặc hạt (tuyết) bằng nhiễu, trôi theo thời gian."""
    me=bpy.data.meshes.new('Weather');me.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)])
    uv=me.uv_layers.new();[uv.data[k].__setattr__('uv',u) for k,u in enumerate(((0,0),(1,0),(1,1),(0,1)))]
    mat=bpy.data.materials.new('Weather');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
    N=nt.nodes;Lk=nt.links
    tc=N.new('ShaderNodeTexCoord');mp=[];nz=[];mr=[]
    cfg=[((760,9,1),.775,.825),((1150,16,1),.785,.835),((1600,24,1),.79,.84)] if kind=='rain' else [((46,32,1),0,0),((100,70,1),0,0),((210,150,1),0,0)]
    mxn=None
    for k,(sc,lo,hi) in enumerate(cfg):
        m=N.new('ShaderNodeMapping');m.inputs['Scale'].default_value=sc
        if kind=='rain':m.inputs['Rotation'].default_value=(0,0,math.radians((-9,-7,-8)[k]))
        Lk.new(tc.outputs['UV'],m.inputs['Vector'])
        if kind=='snow':    # bông tuyết: chấm tròn mềm, mỗi bông một cỡ (ô Voronoi), không phải mảng nhiễu góc cạnh
            n=N.new('ShaderNodeTexVoronoi');n.inputs['Scale'].default_value=1.;n.inputs['Randomness'].default_value=1.
            Lk.new(m.outputs['Vector'],n.inputs['Vector'])
            bw=N.new('ShaderNodeRGBToBW');Lk.new(n.outputs['Color'],bw.inputs['Color'])
            th=N.new('ShaderNodeMath');th.operation='MULTIPLY_ADD';th.inputs[1].default_value=.24;th.inputs[2].default_value=.04;Lk.new(bw.outputs[0],th.inputs[0])
            dv=N.new('ShaderNodeMath');dv.operation='DIVIDE';Lk.new(n.outputs['Distance'],dv.inputs[0]);Lk.new(th.outputs[0],dv.inputs[1])
            r=N.new('ShaderNodeMapRange');r.inputs['From Min'].default_value=.25;r.inputs['From Max'].default_value=1.0;r.inputs['To Min'].default_value=1.;r.inputs['To Max'].default_value=0.;r.clamp=True
            Lk.new(dv.outputs[0],r.inputs['Value'])
            mp.append(m);nz.append(n);mr.append(r)
        else:
            n=N.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=1.;n.inputs['Detail'].default_value=0.
            r=N.new('ShaderNodeMapRange');r.inputs['From Min'].default_value=lo;r.inputs['From Max'].default_value=hi
            Lk.new(m.outputs['Vector'],n.inputs['Vector']);Lk.new(n.outputs['Fac'],r.inputs['Value'])
            mp.append(m);nz.append(n);mr.append(r)
        if mxn is None:mxn=r
        else:
            mm=N.new('ShaderNodeMath');mm.operation='MAXIMUM';Lk.new(mxn.outputs[0],mm.inputs[0]);Lk.new(r.outputs[0],mm.inputs[1]);mxn=mm
    amt=N.new('ShaderNodeMath');amt.operation='MULTIPLY';amt.inputs[1].default_value=.22 if kind=='rain' else .85;Lk.new(mxn.outputs[0],amt.inputs[0])
    tr=N.new('ShaderNodeBsdfTransparent');em=N.new('ShaderNodeEmission');em.inputs[0].default_value=(.82,.86,.92,1) if kind=='rain' else (1,1,1,1);em.inputs[1].default_value=1.5
    mix=N.new('ShaderNodeMixShader');out=N.new('ShaderNodeOutputMaterial')
    Lk.new(amt.outputs[0],mix.inputs[0]);Lk.new(tr.outputs[0],mix.inputs[1]);Lk.new(em.outputs[0],mix.inputs[2]);Lk.new(mix.outputs[0],out.inputs[0])
    me.materials.append(mat)
    o=bpy.data.objects.new('Weather',me);S.collection.objects.link(o);o.parent=S.camera;_ui_flags(o)
    return {'obj':o,'maps':mp,'noise':nz,'kind':kind}

def weather_apply(w,t,dist,L):
    o=w['obj'];o.location=(0,0,-dist*L);hw=dist*18/39.*1.12
    o.scale=(hw,hw*T['H']/T['W'],1.)
    for k,m in enumerate(w['maps']):
        if w['kind']=='rain':m.inputs['Location'].default_value=(0.37*k,-t*(3.6+1.8*k)+k*.31,0)
        else:m.inputs['Location'].default_value=(math.sin(t*.7+k)*.4,-t*(.25+.15*k)+k*.2,0)

def war_plan(i,sc,a,dur):
    """Gợi ý góc máy kiểu phim tài liệu cho cảnh chiến tranh khi kịch bản chưa chỉ định: mở rộng -> gần, thỉnh thoảng qua ống ngắm."""
    rng=random.Random(stable(T['visualSeed'],'shots',i,sc['place']))
    ids=[o.id for o in a]
    if not ids:return [{'p':0,'type':'wide','focus':''}]
    aimer=next((o.id for o in a for k in o.keys if k['pose'] in AIMS),None)
    n=1 if dur<3.2 else 2 if dur<6.5 else 3
    first=rng.choice(['wide','track','low','wide']);mid=['medium','two' if len(ids)>1 else 'medium','over' if len(ids)>1 else 'medium']
    last=['close','insert','close']
    if aimer:last=['pov','close','pov']
    types=[first]
    if n>1:types.append(rng.choice(mid))
    if n>2:types.append(rng.choice(last))
    cuts={1:[0],2:[0,rng.choice([42,50,58])],3:[0,rng.choice([30,36]),rng.choice([66,72])]}[n]
    out=[]
    for j,(t,pp) in enumerate(zip(types,cuts)):
        foc=aimer if t=='pov' and aimer else ids[(i+j)%len(ids)]
        out.append({'p':pp,'type':t,'focus':foc})
    return out

# ---------------------------------------------------------------- đạo diễn máy quay kiểu phim tài liệu
_AZ_CACHE={}
def _az_seq(seed,n=96):
    """Chuỗi góc quanh chủ thể (độ): hai góc liền kề luôn lệch nhau >= 14 độ nên không lặp lại một hướng quay."""
    if seed in _AZ_CACHE:return _AZ_CACHE[seed]
    r=random.Random(seed);vals=[-38,-28,-18,-8,6,16,26,36];out=[];last=None
    while len(out)<n:
        v=r.choice(vals)
        if last is not None and abs(v-last)<14:continue
        out.append(v);last=v
    _AZ_CACHE[seed]=out;return out

def cam_dir(i,k,mode,motion,n_act,place):
    """Thông số máy quay cho một cú quay: hướng, ống kính, độ cao, kiểu chuyển động (dolly, orbit, crane, truck, trôi nhẹ). Cùng hạt giống thì cho cùng kết quả."""
    seq=_az_seq(stable(T['visualSeed'],'az'))
    az=seq[(i*5+k)%len(seq)]
    r=random.Random(stable(T['visualSeed'],'dir',i,k))
    lim={'wide':26 if n_act>3 else 36,'two':34,'track':14,'medium':38,'close':38,'low':30}.get(mode,30)
    if place=='warroom':lim=12
    az=max(-lim,min(lim,az))
    lf={'wide':r.uniform(.78,1.0),'two':r.uniform(.9,1.2),'medium':r.uniform(1.15,1.55),'close':r.uniform(1.4,1.9),'low':1.,'track':1.,'insert':1.}.get(mode,1.)
    dr={'az':az,'lf':lf,'orbit':0.,'dolly':0.,'boom':0.,'truck':0.,'hf':1.}
    kinds={'push':['dolly_in','dolly_in','orbit'],'pull':['dolly_out','dolly_out','orbit'],'pan_l':['truck_l','orbit'],'pan_r':['truck_r','orbit']}.get(motion,['drift','crane_up','crane_down','orbit','truck','dolly_in','dolly_out'])
    if mode in ('close','medium'):kinds=[x for x in kinds if not x.startswith('crane')] or ['drift']
    kd=r.choice(kinds)
    if kd=='dolly_in':dr['dolly']=-.20
    elif kd=='dolly_out':dr['dolly']=.20
    elif kd=='orbit':dr['orbit']=r.choice((-1,1))*r.uniform(11,18)
    elif kd=='crane_up':dr['boom']=r.uniform(1.0,1.9);dr['hf']=.8
    elif kd=='crane_down':dr['boom']=-r.uniform(.8,1.5);dr['hf']=1.3
    elif kd in ('truck','truck_l','truck_r'):dr['truck']=(-1 if kd=='truck_l' else 1 if kd=='truck_r' else r.choice((-1,1)))*r.uniform(1.0,1.8)
    dr['kind']=kd;dr['ph']=r.uniform(0,50)
    return dr

def cam_drift(t,ph,amp=1.):
    """Rung nhẹ của máy cầm tay, trơn (nhiễu Perlin), không lặp theo chu kỳ cố định."""
    from mathutils import noise as _n
    return Vector((_n.noise(Vector((t*.45,ph,0.)))*.05*amp,_n.noise(Vector((t*.38,ph+7,1.)))*.035*amp,_n.noise(Vector((t*.52,ph+13,2.)))*.035*amp))

def render_all():
    global S,FIN,BAT_SC
    VISITS=[];_seen={};_prev=None
    for _sc in T['scenes']:
        _pl=_sc['place']
        if _pl!=_prev:_seen[_pl]=_seen.get(_pl,0)+1
        VISITS.append(_seen[_pl]-1);_prev=_pl
    for i,sc in enumerate(T['scenes']):
        if 'only' in T and i not in T['only']:continue   # chay song song: moi tien trinh Blender chi dung cac canh duoc giao (so khung van theo toan phim)
        M.clear()
        flag_reset()
        if ENV_OK:env_reset()
        if HUM_OK:hum_reset()
        FIN=sc['place'] in WAR_SETS
        S=setup()
        wk=scene_weather(sc) if FIN else ''
        dur=sc['t1']-sc['t0']
        p=sc['place']
        global ENV_VISIT
        ENV_VISIT=VISITS[i]   # lần ghé thứ mấy vào nơi này: các cảnh liên tiếp ở cùng một nơi giữ nguyên dáng nơi đó, ghé lại lần sau thì vẽ khác
        BAT_SC=sc
        set_scene(p,sc['tod'],stable(T['visualSeed'],p,VISITS[i]))
        if p in OUT:
            world_col={'morning':(.69,.79,.86),'day':(.48,.69,.82),'evening':(.70,.48,.37),'night':(.06,.10,.20)}[sc['tod']]
            S.world.color=world_col
            S.world.node_tree.nodes.get('Background').inputs[0].default_value=(*world_col,1)
            if FIN:
                haze={'morning':(.93,.82,.70),'day':(.70,.83,.93),'evening':(.98,.62,.40),'night':(.16,.20,.34)}[sc['tod']]
                if ENV_OK and p in WAR_OUT:
                    try:
                        env_sky(sc['tod'],overcast=bool(T.get('overcast')) or (scene_overcast(sc) and sc['tod']!='night') or (wk in ('rain','snow','fog') and sc['tod']!='night') or bool(HAVE_BATTLE and BAT.get('overcast') and sc['tod']!='night'))
                        if wk=='fog':
                            _hz=bpy.data.objects.get('Haze')
                            for _n in (_hz.data.materials[0].node_tree.nodes if _hz and _hz.data.materials else []):
                                if _n.type in ('VOLUME_SCATTER','PRINCIPLED_VOLUME'):_n.inputs['Density'].default_value*=5.
                    except Exception as _e:
                        print('ENV_SKY_FAIL',_e,flush=True);sky(tuple(c*.72 for c in world_col),haze,1.0 if sc['tod']!='night' else .6);sun(sc['tod'])
                else:
                    sky(tuple(c*.72 for c in world_col),haze,1.0 if sc['tod']!='night' else .6)
                    sun(sc['tod'])
        a=None
        # người thật (MakeHuman) cho mọi vai ở cảnh chiến tranh, kể cả dân thường (thư lại, người đưa tin...), và luôn luôn khi xuất sang Unreal:
        # người khối không có khung xương nên Unreal nhận như tượng đứng yên (video Tâm 14/12: nhân vật như hình nộm)
        if HUM_OK and sc['actors'] and (T.get('unrealExport') or (ENV_OK and FIN)):
            _before=set(bpy.data.objects.keys())
            try:a=[HumanActor(row,T['visualSeed']) for row in sc['actors']]
            except Exception as _e:
                import traceback;print('HUM_FAIL',_e,traceback.format_exc().splitlines()[-4:],flush=True)
                for _n in set(bpy.data.objects.keys())-_before:
                    try:bpy.data.objects.remove(bpy.data.objects[_n],do_unlink=True)
                    except Exception:pass
                a=None
        if a is None:a=[Actor(row,T['visualSeed']) for row in sc['actors']]
        fx=WarFX(sc['fx'],stable(T['visualSeed'],p,'fx',i),sc['t1']-sc['t0'],sc.get('fxTimes')) if FIN and sc.get('fx') in ('gunfire','shelling','smoke') else None
        slots=locate(sc)
        dt=bpy.data.cameras.new('Camera');cam=bpy.data.objects.new('Camera',dt);S.collection.objects.link(cam);S.camera=cam
        dt.lens=39.;dt.dof.use_dof=FIN;dt.dof.aperture_fstop=9.
        action_props=drop_props(sc,a,slots)
        light('Main window',(-3.3,-4.5,6),1240,5,(1,.81,.60) if sc['tod']!='night' else (.59,.70,1))
        light('Fill',(3.4,-1.9,4),580,5,(.70,.84,1))
        light('Rim',(-.5,2.85,4.2),820,3,(1,.80,.57))
        if sc['tod']=='night':bpy.data.lights['Main window'].energy=435
        if FIN and p in OUT:bpy.data.lights['Main window'].energy*=.45
        cap,panel=add_caption()
        card=None;wx=None
        if FIN:
            try:
                prev=T['scenes'][i-1] if i else None
                if not (SUB.get('burn') and SUB.get('cards',True)) and (i==0 or prev['place']!=sc['place'] or prev['tod']!=sc['tod']):   # thẻ nơi chốn đã in sau cùng bằng ffmpeg (ass) thì không vẽ lại
                    l1=' · '.join(x for x in (CARD_ERA.get(T.get('era',''),''),CARD_TOD.get(sc['tod'],'')) if x)
                    card=make_card(l1,CARD_PLACE.get(sc['place'],''))
                if wk in ('rain','snow'):wx=make_weather(wk)
            except Exception as _e:print('CARD_FAIL',_e,flush=True);card=None;wx=None
        start = math.ceil(sc['t0']*FPS-1e-7)+1
        end = math.ceil((T['total'] if i==len(T['scenes'])-1 else sc['t1'])*FPS-1e-7)
        if end<start:continue
        plan=sc.get('shotPlan') or (war_plan(i,sc,a,dur) if FIN and not T.get('thumbPhase') else None) or ([{'p':0,'type':'wide','focus':sc['cam']['focus']},{'p':58,'type':'close','focus':sc['cam']['focus']}] if sc['cam']['mode']=='close' else [{'p':0,'type':['wide','medium','two','medium'][i%4],'focus':sc['cam']['focus']}])
        ret=[None]
        def update(scene,_deps=None):
            global_t=(scene.frame_current-1)/FPS
            local=max(0.,global_t-sc['t0']); pr=T.get('thumbPhase',min(1.,local/max(.001,dur)));local=pr*T.get('thumbDur',dur) if 'thumbPhase' in T else local
            other={o.id:next((slots[k['at']][:2] for k in reversed(o.keys) if k['f']<=pr),slots[o.keys[0]['at']][:2]) for o in a}
            points={o.id:o.update(local,pr,T.get('thumbDur',dur),slots,other,sc.get('env'),sc) for o in a}
            animate_drop(action_props,points,pr,dur)
            if fx:fx.update(local)
            if HAVE_BATTLE:battle_update(local)
            sh=next((q for q in reversed(plan) if q['p']/100<=pr),plan[0]);mode=sh['type']
            actor=next((o for o in a if o.id==sh.get('focus')),a[0] if a else None)
            if actor:
                x,y=points[actor.id];height=actor.hd.location.z*actor.sz+actor.o.location.z
                if hasattr(actor,'eye_w'):height=max(.35,min(height,actor.eye_w.z+.02))   # người thật đang ngồi / quỳ / nằm: ngắm theo tầm mắt thật, không theo tầm mắt khi đứng (người bị đẩy xuống sát mép dưới)
            else:x,y,height=0.,0.,1.5
            za,dist,side=1.02,5.4,0.
            if mode in ('two','wide'):
                use=list(points.values()) or [(0,0)]
                xs=[v[0] for v in use];x=(max(xs)+min(xs))*.5
                dist=max(5.35 if mode=='wide' else 4.,(max(xs)-min(xs)+1.72)*1.36)
                za=1.;side=(-.67 if i%2 else .68)
            if mode=='medium':za=height-.42;dist=3.10;side=-.44 if i%2 else .44
            if mode=='close':za=height-.10;dist=1.95;side=-.42 if i%2 else .42
            if mode=='insert' and actor:
                k=actor.keys[max(j for j,k in enumerate(actor.keys) if j==0 or k['f']<=pr)]
                za=height-.58;dist=1.60;side=.34;x+=.10 if k['pose']!='hold_photo' else 0
                if action_props and action_props[2]:
                    bag=action_props[3];x,y,za=bag.location;za=max(.22,za-.12);dist=1.95
                elif k['pose'] in ('drop_bag','pick_up'):za=.43;dist=1.96
            lens=39.;fstop=None;povv=False;look_at=None;low=False
            if FIN and mode=='low':
                za=height-.30;dist=3.05;side=-.52 if i%2 else .52;lens=30.;low=True
            if FIN and mode=='track':
                use=list(points.values()) or [(0,0)];xs=[v[0] for v in use];x=(max(xs)+min(xs))*.5
                dist=max(5.0,(max(xs)-min(xs)+1.6)*1.30);za=1.05;side=(pr-.5)*(-3.0 if i%2 else 3.0);lens=34.
            pov_cam=None
            if FIN and mode=='pov' and actor is not None and hasattr(actor,'eye_w'):
                e=actor.eye_w;f=Vector((actor.face.x*.5,1.,0));f.normalize()   # nhìn về phía cảnh vật (ra xa), không nhìn ra mép nền
                pov_cam=(e+f*.20+Vector((0,0,.015)),e+f*12.+Vector((0,0,-.35+.5*pr)));lens=62.;povv=True
            if FIN and mode=='over' and actor is not None and hasattr(actor,'eye_w'):
                oth=next((o for o in a if o is not actor and hasattr(o,'eye_w')),None)
                if oth is not None:
                    e=actor.eye_w;t_=oth.eye_w;dv=Vector((t_.x-e.x,t_.y-e.y,0))
                    if dv.length>.3:
                        # lùi xa sau vai, lệch ngang hơn, ống kính rộng hơn: bản cũ (.62 m, .22 m, 48 mm) đặt máy quay gần như trong vai, mặt người kia chiếm nửa khung
                        dv.normalize();sd=Vector((-dv.y,dv.x,0))*(.42 if i%2 else -.42)
                        pov_cam=(e-dv*1.05+sd+Vector((0,0,.12)),t_+Vector((0,0,-.10)));lens=38.;look_at=True
            motion=sc['cam'].get('mode','hold')
            if motion=='push':dist*=1.04-.08*pr
            if motion=='pull':dist*=.94+.12*pr
            if motion in ('pan_l','pan_r'):side+=(pr-.5)*(.75 if motion=='pan_r' else -.75)
            DIRECT=FIN and not T.get('thumbPhase') and not pov_cam and mode!='insert'
            if DIRECT:
                dk=plan.index(sh);dr=cam_dir(i,dk,mode,motion,len(points),p)
                pe=pr*pr*(3-2*pr)
                lens=lens*dr['lf'];dist=dist*dr['lf']*(1+dr['dolly']*(pe-.5)*2.)
                x=x+dr['truck']*(pe-.5)
                az=math.atan2(side,dist)*.5+math.radians(dr['az']+dr['orbit']*(pe-.5)*2.)
                cam.location=(x+dist*math.sin(az),y-dist*math.cos(az),max(.34,za+max(.09,dist*.105)*dr['hf']+(dr['boom']*pe if dr['boom']>0 else -dr['boom']*(1.-pe))));tz=za
            else:
                cam.location=(x+side,y-dist,za+max(.09,dist*.105));tz=za
            if FIN:   # may cam tay nhe (nhieu tron), rung khi phao no, goc thap cho can gan o cac canh le
                shk=(fx.shake(local) if fx else 0.)+(battle_shake(local) if HAVE_BATTLE else 0.)
                dv=cam_drift(global_t,dr['ph'] if DIRECT else 3.)
                cam.location=(cam.location.x+dv.x+shk*math.sin(global_t*61),cam.location.y+dv.y*.5,cam.location.z+dv.z+shk*.8*math.sin(global_t*47))
                if mode in ('medium','close') and i%2 and not DIRECT:cam.location.z=max(.28,za*.55);tz=za+.12
                elif mode in ('medium','close') and DIRECT and dr['kind'] in ('drift','orbit','dolly_in','dolly_out','truck_l','truck_r','truck') and i%2:cam.location.z=max(.45,za*.6);tz=za+.10   # góc thấp ngước lên nhân vật
            if low:cam.location.z=.30;tz=height-.10
            if HAVE_BATTLE and not pov_cam and 'cam_floor' in globals():   # không để máy quay nằm trong lòng khối đất đắp (ra hình đen)
                try:
                    _cf=cam_floor(cam.location.x,cam.location.y)
                    if _cf is not None and cam.location.z<_cf+.45:cam.location.z=_cf+.45
                except Exception:pass
            if pov_cam:
                cam.location=pov_cam[0]+Vector((.006*math.sin(global_t*1.7),0,.005*math.sin(global_t*2.9)))
                tz=pov_cam[1]
                aim(cam,(tz.x,tz.y,tz.z))
            else:
                _lift_cam(cam)
                aim(cam,(x,y-.07,tz))
            if HAVE_BATTLE and FIN and not pov_cam:
                _rl=battle_roll(global_t)
                if _rl:cam.rotation_euler.rotate_axis('Z',_rl)
            dt.lens=lens;dt.clip_start=.05
            if FIN:
                if povv:dt.dof.use_dof=False
                else:
                    dt.dof.use_dof=True
                    tgt=pov_cam[1] if pov_cam else Vector((x,y-.07,za))
                    dt.dof.focus_distance=max(.5,(Vector(cam.location)-Vector(tgt)).length) if not pov_cam else max(.5,(Vector(cam.location)-Vector(tgt)).length)
                    dt.dof.aperture_fstop=5.0 if look_at else (7.1 if mode=='close' else 8. if mode in ('medium','insert','low') else 16.)
                if ret[0] is None and povv:ret[0]=make_reticle(cam)
                if ret[0] is not None:ret[0].hide_render=not povv
            fd=dt.dof.focus_distance if (FIN and dt.dof.use_dof) else 1.8
            fU=.085 if povv else 1.;LU=lens/39.   # qua ống ngắm: chữ đặt sát máy quay, trước vành đen   # chữ luôn nằm gần máy quay hơn mọi vật (khoảng 1,8 m theo ống kính chuẩn) để không bị người che
            q=None if SUB.get('burn') else next((q for q in sc.get('captions',[]) if q['t0']<=global_t<q['t1']),None)   # phụ đề đã in sau cùng bằng ffmpeg (ass)
            cap.hide_render=not bool(q);panel.hide_render=FIN or not bool(q)
            if q:
                txt=wrap(q['text'],SUB_W);cap.data.body=txt
                rows=txt.splitlines();cy=(-.244 if len(rows)==1 else -.228) if not FIN else (sub_cy(len(rows)) if SUB else (-.372,-.346,-.322)[min(len(rows),3)-1])   # phim tài liệu: phụ đề nằm sát đáy khung (~90% chiều cao), không đè lên người
                panel.scale.x=min(.80,max(.09,.022*max(map(len,rows))))*fU
                panel.scale.y=.038*len(rows)*fU;cap.scale=(fU,fU,fU)
                cap.location=(0,cy*fU*LU,-1.8*fU*LU);panel.location=(0,cy*fU*LU,-1.805*fU*LU)
                if 'shadow' in cap:
                    sh_=cap['shadow'];sh_.data.body=txt;sh_.hide_render=False;sh_.scale=(fU,fU,fU)
                    sh_.location=(0,cy*fU*LU,-1.806*fU*LU)
            elif 'shadow' in cap:cap['shadow'].hide_render=True
            if card:
                shown=min(3.4,dur*.7);ca=min(1.,local/.35,(shown-local)/.35) if local<shown else 0.
                card_apply(card,ca,fU,LU)
            if wx:weather_apply(wx,global_t,min(3.5,max(1.2,.8*fd)) if (dt.dof.use_dof) else 1.5,LU)

        def wrote(scene):
            n=scene.frame_current
            fname=Path(scene.render.frame_path(frame=n))
            expected=dst/('%07d.jpg'%n)
            if fname!=expected:fname.replace(expected)
            print(f'MUSE_FRAME {n}',flush=True)

        # Exactly one Blender renderer; stream compressed frames to the editor as each closes.
        if T['engine']=='CYCLES' and T.get('fastHaze'):fast_haze()
        S.render.filepath=str(dst/'#######')
        S.frame_start=start;S.frame_end=end;S.frame_set(start);update(S)
        if T.get('unrealExport'):   # bản thử Unreal: không vẽ, chỉ xuất cảnh (life-unreal.py) để Unreal vẽ
            exec(compile((HERE/'life-unreal.py').read_text(encoding='utf-8'),'life-unreal.py','exec'),globals())
            unreal_export(i,sc,a,cam,start,end,update)
            continue
        bpy.app.handlers.frame_change_pre.append(update);bpy.app.handlers.render_write.append(wrote)
        try:bpy.ops.render.render(animation=True)
        finally:
            bpy.app.handlers.frame_change_pre.remove(update);bpy.app.handlers.render_write.remove(wrote)
    print('MUSE_DONE',flush=True)

render_all()
