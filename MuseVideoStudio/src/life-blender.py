"""Procedural sets and articulated stylized cast for the Life timeline."""
import bpy, json, math, random, hashlib, sys
from pathlib import Path
from mathutils import Vector

src, dst = map(Path, sys.argv[sys.argv.index('--')+1:])
T = json.loads(src.read_text(encoding='utf-8'))
FPS = T['fps']
R = math.radians
V = Vector
M = {}

def stable(*parts):
    return int.from_bytes(hashlib.sha256(repr(parts).encode()).digest()[:8], 'little')

def material(s):
    if s not in M:
        c = tuple(int(s[i:i+2],16)/255 for i in (0,2,4))
        col=tuple((x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4) for x in c)+(1,)
        m=bpy.data.materials.new(s); m.diffuse_color=col
        m.use_nodes=True
        b=m.node_tree.nodes.get('Principled BSDF'); b.inputs['Base Color'].default_value=col
        b.inputs['Roughness'].default_value=.71
        M[s]=m
    return M[s]

def shape(kind,p,s,c,name=None):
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
    o=bpy.context.object; o.scale=s; o.data.materials.append(material(c))
    if name:o.name=name
    if kind!='box':
        for q in o.data.polygons:q.use_smooth=True
    return o

def box(x,y,z,w,d,h,c):
    return shape('box',(x,y,z),(w/2,d/2,h/2),c)

def rounded(x,y,z,w,d,h,c,bevel=.045):
    o=box(x,y,z,w,d,h,c)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    b=o.modifiers.new('Soft edges','BEVEL');b.width=bevel;b.segments=3
    o.modifiers.new('Face normals','WEIGHTED_NORMAL')
    return o

def ball(p,s,c):return shape('ball',p,s,c)
def limb(p,q,r,c):
    p,q=V(p),V(q); d=q-p
    o=ball((p+q)*.5,(r,r,max(r,d.length*.56)),c)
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

def set_scene(k,tod,seed):
    wall,floor,accent=SETS[k]; rng=random.Random(seed)
    box(0,0,-.105,44,35,.20,floor)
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
    m.materials.append(material(color))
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

class Actor:
    def __init__(self,data,seed):
        seed=stable(seed,data['id'],data['role']); rng=random.Random(seed); self.seed=seed
        self.role=data['role']; old=self.role in ('elder_man','elder_woman','friend')
        self.keys=data['keys']; self.id=data['id']
        self.sz=(.66 if self.role=='child' else .95 if old else 1.)*rng.uniform(.95,1.045)
        skin=SKINS[seed%len(SKINS)]; top=CLOTH[(seed>>9)%len(CLOTH)]; hair=['D8D1C7','BBB9B7','E1DCD1'][seed%3] if old else rng.choice(HAIR)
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
        female=self.role in {'woman','young_woman','clerk','colleague','elder_woman','friend'}
        style=('bob' if seed%3!=1 else 'bun') if female else 'crop'
        hair_sculpt(hd,face_w,style,hair,seed)
        if style=='bun':face((0,.132,.114),(.092,.082,.081),hair)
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

    def update(self,local,p,dur,slots,other,env,scene):
        keys=self.keys
        i=max(j for j,k in enumerate(keys) if j==0 or k['f']<=p)
        k=keys[i]; prior=keys[max(0,i-1)]
        xy=slots[k['at']][:2]; orig=slots[prior['at']][:2]
        pose=k['pose']; duration=min(3.4,max(.35,math.dist(xy,orig)/.8))
        elapsed=max(0.,(p-k['f'])*dur)
        moving=pose.startswith('walk') and i>0 and xy!=orig and elapsed<duration
        if moving:
            u=elapsed/duration;u=u*u*(3-2*u)
            px,py=[a+(b-a)*u for a,b in zip(orig,xy)]
        else:px,py=xy
        sit=(pose.startswith('sit') or pose in ('offer_seated','hold_menu')) and slots[k['at']][2]
        z=-.39 if sit else 0
        gait=math.sin(local*9.0+self.seed%7) if moving else 0
        self.o.location=(px,py,max(-.39,z)+abs(gait)*.026)
        self.o.scale=(self.sz,)*3
        target=other.get(k.get('look'))
        if not target:target=(px+.38*(1 if px<0 else -1),py-1.8)
        dx,dy=target[0]-px,target[1]-py
        yaw=math.atan2(dx,-dy)
        if moving: yaw=math.atan2(xy[0]-orig[0],orig[1]-xy[1])
        self.o.rotation_euler.z=max(-1.16,min(1.16,yaw))
        self.body.rotation_euler.x=.16 if 'slump' in pose else .025*math.sin(local*2)
        bend=math.sin(min(1.,elapsed/1.7)*math.pi) if pose=='pick_up' else 0.
        get_up=min(1.,elapsed/.44)
        get_up=get_up*get_up*(3-2*get_up)
        was_seated=(prior['pose'].startswith('sit') or prior['pose'] in ('offer_seated','hold_menu')) and slots[prior['at']][2]
        if i>0:self.o.location.z=(-.39 if was_seated else 0.)*(1-get_up)+z*get_up+abs(gait)*.026
        self.body.location.z=.86-.21*bend
        self.body.location.y=-.13*bend
        self.neck.location.z=1.47-.36*bend
        self.hd.location=(.02*math.sin(local*1.9),-.024-.24*bend,1.69-.43*bend+.018*math.sin(local*2.1))
        self.hd.rotation_euler.x=.27 if ('phone' in pose or pose in ('hold_photo','hold_menu','sit_slump')) else .45*bend+.032*math.sin(local*2.+i)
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
        hold=k.get('hold') or next((which for key,which in [('phone','phone'),('sip','cup'),('cup','cup'),('photo','photo'),('menu','menu'),('bag','bag'),('cane','cane'),('hold_up','photo')] if key in pose), '')
        if hold not in self.props:hold=''
        grip=None
        pulse=math.sin(min(1.,elapsed/1.8)*math.pi) if 'sip' in pose else 0.
        for j,s in enumerate((-1,1)):
            shoulder=(s*.18,0,1.33)
            hand=(s*.255,-.054+s*gait*.14,.84+abs(gait)*.03)
            elbow=(s*.25,-.034+s*gait*.056,1.065)
            if sit:hand=(s*.17,-.22,1.00);elbow=(s*.245,-.05,1.10)
            if pose in ('offer','offer_seated','point','wave','wave_rail_cup','chest') and j==1:
                hand=(.31,-.40,1.17)
                if 'wave' in pose:hand=(.42+.055*math.sin(local*13),-.15,1.54)
                if pose=='chest':hand=(.05,-.15,1.24)
                elbow=(.33,-.19,1.08 if 'wave' not in pose else 1.22)
            if pose=='shrug':hand=(s*.41,-.23,1.27);elbow=(s*.29,-.12,1.07)
            if pose=='hug_self':hand=(-s*.17,-.20,1.23);elbow=(s*.20,-.21,1.00)
            if pose in ('drop_bag','pick_up','give_bag') and j==1:
                hand=(.27,-.18-.26*bend,.84-.71*bend+(.29 if pose=='give_bag' else 0))
                elbow=(.28,-.13-.20*bend,1.06-.36*bend)
            shoulder=(shoulder[0],shoulder[1]-.16*bend,shoulder[2]-.29*bend)
            if 'rail' in pose and j==0:hand=(-.31,.01,1.96);elbow=(-.36,-.09,1.60)
            if hold and pose not in ('drop_bag','pick_up','give_bag') and (j==1 or hold in ('phone','photo','menu')):
                if hold in ('phone','photo','menu'):
                    hand=(s*.087,-.29,1.18+(.20 if 'hold_up' in pose else 0));elbow=(s*.22,-.15,1.02)
                if hold=='cup':hand=(.16,-.29+pulse*.08,1.16+pulse*.42);elbow=(.22,-.16,1.02+pulse*.20)
                if hold=='cane':hand=(.30,-.22,.86);elbow=(.27,-.10,1.07)
                if hold=='bag':hand=(.32,-.10,.86+s*gait*.05);elbow=(.24,-.07,1.08)
                if j==1:grip=(0 if hold in ('phone','photo','menu') else hand[0],hand[1]-.030,hand[2]+(.10 if hold in ('phone','photo','menu') else 0))
            arm,hnd=self.arms[j]
            bend_tube(arm,shoulder,elbow,hand,(.089,.076,.064,.061,.056,.048,.039));hnd.location=hand
            foot=(s*.112,-.08+s*gait*.21,.075+max(0,s*gait)*.101)
            knee=(s*.121,-.036+s*gait*.083,.49)
            if sit:foot=(s*.111,-.38,.46);knee=(s*.121,-.38,.83)
            leg,shoe=self.legs[j]
            bend_tube(leg,(s*.100,.022,.98),knee,foot,(.103,.101,.089,.079,.073,.064,.053));shoe.location=foot
        for name,(obj,items) in self.props.items():
            for item in items:item.hide_render=(name!=hold)
            if name==hold and grip:obj.location=grip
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
    data.size=.057
    o=bpy.data.objects.new('English subtitles',data);S.collection.objects.link(o)
    o.parent=S.camera;o.location=(0,-.24,-1.8)
    m=bpy.data.materials.new('subtitle white');m.diffuse_color=(1,1,1,1);m.use_nodes=True
    nt=m.node_tree;n=nt.nodes.new('ShaderNodeEmission');n.inputs[0].default_value=(1,1,1,1);nt.links.new(n.outputs[0],nt.nodes.get('Material Output').inputs[0]);data.materials.append(m)
    panel=box(0,0,0,1.3,.06,.003,'272529');shift(panel,S.camera);panel.location=(0,-.24,-1.805)
    dark=panel.data.materials[0]
    return (o,panel)

def wrap(t,w=52):
    rows=['']
    for word in t.split():
        if rows[-1] and len(rows[-1])+len(word)>w:rows.append('')
        rows[-1]+= (' ' if rows[-1] else '')+word
    return '\n'.join(rows)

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
    if hasattr(s,'eevee'):s.eevee.taa_render_samples=24
    s.view_settings.view_transform='AgX' if T['engine']!='BLENDER_WORKBENCH' else 'Standard'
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

def render_all():
    global S
    for i,sc in enumerate(T['scenes']):
        if 'only' in T and i not in T['only']:continue   # chay song song: moi tien trinh Blender chi dung cac canh duoc giao (so khung van theo toan phim)
        M.clear()
        S=setup()
        dur=sc['t1']-sc['t0']
        p=sc['place']
        set_scene(p,sc['tod'],stable(T['visualSeed'],p))
        if p in OUT:
            world_col={'morning':(.69,.79,.86),'day':(.48,.69,.82),'evening':(.70,.48,.37),'night':(.06,.10,.20)}[sc['tod']]
            S.world.color=world_col
            S.world.node_tree.nodes.get('Background').inputs[0].default_value=(*world_col,1)
        a=[Actor(row,T['visualSeed']) for row in sc['actors']]
        slots=locate(sc)
        dt=bpy.data.cameras.new('Camera');cam=bpy.data.objects.new('Camera',dt);S.collection.objects.link(cam);S.camera=cam
        dt.lens=39.
        action_props=drop_props(sc,a,slots)
        light('Main window',(-3.3,-4.5,6),1240,5,(1,.81,.60) if sc['tod']!='night' else (.59,.70,1))
        light('Fill',(3.4,-1.9,4),580,5,(.70,.84,1))
        light('Rim',(-.5,2.85,4.2),820,3,(1,.80,.57))
        if sc['tod']=='night':bpy.data.lights['Main window'].energy=435
        cap,panel=add_caption()
        start = math.ceil(sc['t0']*FPS-1e-7)+1
        end = math.ceil((T['total'] if i==len(T['scenes'])-1 else sc['t1'])*FPS-1e-7)
        if end<start:continue
        plan=sc.get('shotPlan') or ([{'p':0,'type':'wide','focus':sc['cam']['focus']},{'p':58,'type':'close','focus':sc['cam']['focus']}] if sc['cam']['mode']=='close' else [{'p':0,'type':['wide','medium','two','medium'][i%4],'focus':sc['cam']['focus']}])
        def update(scene,_deps=None):
            global_t=(scene.frame_current-1)/FPS
            local=max(0.,global_t-sc['t0']); pr=T.get('thumbPhase',min(1.,local/max(.001,dur)));local=pr*T.get('thumbDur',dur) if 'thumbPhase' in T else local
            other={o.id:next((slots[k['at']][:2] for k in reversed(o.keys) if k['f']<=pr),slots[o.keys[0]['at']][:2]) for o in a}
            points={o.id:o.update(local,pr,T.get('thumbDur',dur),slots,other,sc.get('env'),sc) for o in a}
            animate_drop(action_props,points,pr,dur)
            sh=next((q for q in reversed(plan) if q['p']/100<=pr),plan[0]);mode=sh['type']
            actor=next((o for o in a if o.id==sh.get('focus')),a[0] if a else None)
            if actor:
                x,y=points[actor.id];height=actor.hd.location.z*actor.sz+actor.o.location.z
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
            motion=sc['cam'].get('mode','hold')
            if motion=='push':dist*=1.04-.08*pr
            if motion=='pull':dist*=.94+.12*pr
            if motion in ('pan_l','pan_r'):side+=(pr-.5)*(.75 if motion=='pan_r' else -.75)
            cam.location=(x+side,y-dist,za+max(.09,dist*.105));aim(cam,(x,y-.07,za))
            q=next((q for q in sc.get('captions',[]) if q['t0']<=global_t<q['t1']),None)
            cap.hide_render=panel.hide_render=not bool(q)
            if q:
                txt=wrap(q['text']);cap.data.body=txt
                rows=txt.splitlines(); panel.scale.x=min(.80,max(.09,.022*max(map(len,rows))))
                panel.scale.y=.038*len(rows);cap.location.y=panel.location.y=-.244 if len(rows)==1 else -.228

        def wrote(scene):
            n=scene.frame_current
            fname=Path(scene.render.frame_path(frame=n))
            expected=dst/('%07d.jpg'%n)
            if fname!=expected:fname.replace(expected)
            print(f'MUSE_FRAME {n}',flush=True)

        # Exactly one Blender renderer; stream compressed frames to the editor as each closes.
        S.render.filepath=str(dst/'#######')
        S.frame_start=start;S.frame_end=end;S.frame_set(start);update(S)
        bpy.app.handlers.frame_change_pre.append(update);bpy.app.handlers.render_write.append(wrote)
        try:bpy.ops.render.render(animation=True)
        finally:
            bpy.app.handlers.frame_change_pre.remove(update);bpy.app.handlers.render_write.remove(wrote)
    print('MUSE_DONE',flush=True)

render_all()
