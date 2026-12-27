import sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from scene import *
import props

props.setup_materials()
material("oak", WOOD, srgb(214,170,116), srgb(170,118,70), spacing=0.55, warp=1.1, fiber=0.55, pore=0.14, rough=0.4)
material("wall", PLASTER, srgb(226,224,218), fiber=0.05, pore=0.04, f0=0.0, rough=0.9)
ground = box(-200, -150, 200, 250, -2, 0, mat=mat("wall"), bevel=0, obj=1)
board = prism([(-30,-7),(30,-7),(30,7),(-30,7)], 0, 2.0, mat=mat("oak"), bevel=0.12, obj=2)
line = ribbon([(-6,-4),(0,2)], 0.12, mat("graphite"), z=2.02)
h = props.pen_hand((0, 2, 2.02), yaw=float(sys.argv[1]) if len(sys.argv)>1 else 2.35)
t = time.time()
for name, cam in (("a", Camera(target=(2,-1,3), dist=75, tilt=18, fov=24)),
                  ("b", Camera(target=(3,-1,5), dist=60, tilt=55, azim=35, fov=30))):
    img = render([ground, board, line, h], cam, Light(radius=55))
    Image.fromarray(img).save('/home/user/tips-video/test_%s.png' % name)
print(time.time()-t)
for name, cam in (("c", Camera(target=(1,1,4), dist=40, tilt=35, azim=-20, fov=28)),):
    img = render([ground, board, line, h], cam, Light(radius=55))
    Image.fromarray(img).save('/home/user/tips-video/test_%s.png' % name)
