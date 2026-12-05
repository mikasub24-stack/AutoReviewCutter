"""Original transparent social animations, drawn locally from vector-like shapes."""
import math
from bisect import bisect_right
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

ITEMS = (
    ("motion_pink", "Like + Subscribe hồng"),
    ("motion_click", "Like + Subscribe đỏ · tay bấm"),
    ("motion_bar", "Thanh Like · Subscribe · Chuông"),
    ("motion_bell", "Chuông đỏ rung"),
    ("motion_stack", "Like · Share · Subscribe đổi màu"),
    ("motion_bubble", "Bong bóng Like → Subscribe"),
    ("motion_console", "Thanh tương tác · đổi trạng thái"),
)
SIZE = (640, 300)
FRAME_MS = 50
FRAMES = 70
RED = "#ee1739"
BLUE = "#185bf2"
PINK = "#e7459a"
DARK = "#162032"
WHITE = "#ffffff"

def clamp(x):
    return max(0., min(1., x))

def ease(x):
    return 1. - (1. - clamp(x)) ** 3

def lerp(a,b,x):
    return a + (b-a)*x

def rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))

def mix(a,b,x):
    return tuple(round(lerp(i,j,x)) for i,j in zip(rgb(a),rgb(b)))+(255,)

@lru_cache(maxsize=24)
def font(sz):
    # Main app bundles Be Vietnam Pro. Keep source checkout usable without fonts.
    from edit_stickers import _font
    test = _font("Be Vietnam Pro", sz, "Bold")
    if getattr(test, "size", 0) == sz:
        return test
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", sz)
    except OSError:
        return ImageFont.load_default(size=sz)

def label(d, text, x, y, sz=38, color=WHITE):
    d.text((x,y),text,font=font(sz),anchor="mm",fill=color)

def icon(d, typ, x, y, size, fill):
    from edit_stickers import draw_thumb, draw_bell, draw_share
    if typ == "like":
        draw_thumb(d,x-size/2,y-size/2,size/100,fill)
    elif typ == "bell":
        draw_bell(d,x,y-size*.12,size/105,fill)
    elif typ == "share":
        draw_share(d,x-size/2,y-size/2,size/100,fill)
    elif typ == "check":
        d.line([(x-size*.40,y),(x-size*.10,y+size*.30),(x+size*.42,y-size*.34)],fill=fill,width=max(2,round(size*.14)),joint="curve")

def density(t, at, span=.46):
    x=(t-at)/span
    return 0. if not 0<=x<=1 else math.sin(math.pi*x)**.7

def rays(d, x, y, power, color="#ffdf49"):
    if not power: return
    for angle in (-2.8,-2.25,-1.72,-1.17,-.58):
        a=12 + 11*power
        b=a+12*power
        d.line([(x+a*math.cos(angle),y+a*math.sin(angle)),(x+b*math.cos(angle),y+b*math.sin(angle))],fill=color,width=max(1,round(4*power)))

def cursor(d,x,y,pressed=0.,yellow=False,hand=False):
    from edit_stickers import draw_cursor
    if not hand:
        draw_cursor(d,x,y,.78*(1-.12*pressed),"#ffdd55" if yellow else WHITE,DARK)
        return
    k=.72*(1-.12*pressed)
    pts=[(0,2),(0,37),(-8,30),(-17,35),(-17,45),(0,66),(1,73),(31,73),(34,48),(32,34),(24,31),(19,34),(12,27),(9,30),(9,2),(6,-4),(2,-4)]
    xy=[(x+i*k,y+j*k) for i,j in pts]
    d.polygon(xy, fill="#ffdc4d" if yellow else WHITE)
    d.line(xy+[xy[0]],fill=DARK,width=2,joint="curve")

def button(d, x,y,w,h,text,fill,typ=None,mode="round",sz=38,color=WHITE):
    x0,y0,x1,y1=x-w/2,y-h/2,x+w/2,y+h/2
    if mode=="slant":
        pts=[(x0+20,y0),(x1,y0),(x1-20,y1),(x0,y1)]
        d.polygon([(a,b+5) for a,b in pts],fill=(12,18,30,112))
        d.polygon(pts,fill=fill)
    else:
        r=int(h/2) if mode in ("pill","bubble") else 13
        d.rounded_rectangle((x0,y0+5,x1,y1+5),radius=r,fill=(12,18,30,95))
        if mode=="bubble": d.polygon([(x-16,y1-3),(x+16,y1-3),(x,y1+16)],fill=fill)
        d.rounded_rectangle((x0,y0,x1,y1),radius=r,fill=fill)
    if typ:
        icon(d,typ,x0+h*.56,y,h*.51,color)
    if text:
        label(d,text,x+(h*.22 if typ else 0),y-1,sz,color)

def dot(d,x,y,r,color,typ,ic=WHITE):
    d.ellipse((x-r,y-r,x+r,y+r),fill=color)
    icon(d,typ,x,y,r*1.28,ic)

def layer(sid,t):
    i=Image.new("RGBA",SIZE)
    d=ImageDraw.Draw(i)
    a=density(t,.62)
    b=density(t,1.52)
    if sid in ("motion_pink","motion_click"):
        slant=sid=="motion_click"
        theme=RED if slant else PINK
        mode="slant" if slant else "round"
        button(d,320,100,414-11*a,72-5*a,"Like" if slant else "LIKE",mix(theme,DARK,.18*a),"like",mode)
        button(d,320,193,414-11*b,72-5*b,"Subscribed" if t>1.77 else ("Subscribe" if slant else "SUBSCRIBE"),
               "#354662" if t>1.77 else mix(theme,DARK,.19*b),"check" if t>1.77 else "bell",mode)
        m=ease((t-1.13)/.44)
        x=lerp(555,459,ease(t/.62))
        y=lerp(238,110,ease(t/.62))+82*m
        rays(d,x,y,max(a,b))
        cursor(d,x,y,max(a,b),slant,slant)
    elif sid=="motion_bar":
        dot(d,109,144,38,RED if t<.86 else BLUE,"like")
        button(d,320,144,333,76,"SUBSCRIBE" if t<1.72 else "SUBSCRIBED",RED if t<1.72 else "#314464",
               None if t<1.72 else "check","pill",31)
        dot(d,531,144,38,RED if t<2.55 else "#f0a915","bell")
        x=lerp(109,312,ease((t-1.0)/.45))+219*ease((t-1.91)/.49)
        y=149+44*(1-ease(t/.6))
        rays(d,x,y,max(a,b,density(t,2.37)))
        cursor(d,x,y,max(a,b),hand=True)
    elif sid=="motion_bell":
        pulse=1+.17*math.sin(10*t)*math.exp(-1.2*abs(t-1.18))
        r=78*pulse
        d.ellipse((320-r,150-r,320+r,150+r),fill=RED,outline=WHITE,width=5)
        ic=Image.new("RGBA",(144,144))
        icon(ImageDraw.Draw(ic),"bell",72,70,106,WHITE)
        ic=ic.rotate(math.sin(12*t)*17*math.exp(-.36*t),resample=Image.Resampling.BICUBIC)
        i.alpha_composite(ic,(248,80))
        phase=.6+.4*math.sin(10*t)
        for k in (0,1):
            rr=r+15+15*k*phase
            d.arc((320-rr,150-rr,320+rr,150+rr),204,250,fill="#ffd452",width=4)
            d.arc((320-rr,150-rr,320+rr,150+rr),290,336,fill="#ffd452",width=4)
    elif sid=="motion_stack":
        for k,(text,typ,col) in enumerate((("Like","like",BLUE),("Share","share","#00a984"),("Subscribe","bell",RED))):
            at=.24+.66*k
            active=ease((t-at)/.25)
            button(d,320,69+79*k,361,62,text,mix("#666f83",col,active),typ,sz=36)
            rays(d,482,57+79*k,density(t,at),"#ffffff")
    elif sid=="motion_bubble":
        act=t>=1.65
        tt=t-1.65 if act else t
        power=density(tt,.15,.68)
        h=84+7*power
        button(d,320,149,431+25*power,h,"SUBSCRIBE" if act else "LIKE",
               RED if act else "#4235ef","bell" if act else "like","bubble",39)
        rays(d,322,98,power,"#ffffff")
    elif sid=="motion_console":
        box=(42,94,598,204)
        d.rounded_rectangle((42,101,598,211),radius=20,fill=(15,24,42,95))
        d.rounded_rectangle(box,radius=20,fill="#f7f9ff",outline="#ced8eb",width=2)
        d.ellipse((57,112,134,189),fill="#562bd1")
        d.polygon([(86,132),(86,169),(111,150)],fill=WHITE)
        icon(d,"like",176,150,55,BLUE if t>.82 else DARK)
        button(d,356,150,246,57,"SUBSCRIBED" if t>1.75 else "SUBSCRIBE",
               "#3a475c" if t>1.75 else RED,"check" if t>1.75 else None,"pill",27)
        icon(d,"bell",547,150,51,"#cf8012" if t>2.58 else DARK)
        x=176+180*ease((t-.99)/.46)+191*ease((t-1.94)/.45)
        rays(d,x,148,max(a,b,density(t,2.39)),"#f4aa19")
        cursor(d,x,148,max(a,b),hand=True)
    else:
        raise KeyError(sid)
    return i

def poster(sid):
    return layer(sid, .9 if sid!="motion_stack" else 2.18)

def save(sid,dest):
    # Start visible: both the picker and FFmpeg can decode the first frame.
    frames=[layer(sid,k*FRAME_MS/1000.) for k in range(FRAMES)]
    frames[0].save(dest,format="PNG",save_all=True,append_images=frames[1:],duration=FRAME_MS,loop=0,
                   disposal=0,blend=0,compress_level=5)


@lru_cache(maxsize=24)
def frame_times(path):
    ends = []
    with Image.open(path) as im:
        for n in range(im.n_frames):
            im.seek(n)
            ends.append((ends[-1] if ends else 0) + max(1,im.info.get("duration",FRAME_MS)))
    return tuple(ends)


def frame_index(path, elapsed):
    ends = frame_times(path)
    return bisect_right(ends,max(0.,elapsed)*1000 % ends[-1])
