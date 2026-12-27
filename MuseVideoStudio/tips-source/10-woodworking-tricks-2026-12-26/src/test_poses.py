import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from scene import *
import props
props.setup_materials()
material("oak", WOOD, srgb(214,170,116), srgb(170,118,70), spacing=0.55, warp=1.1, fiber=0.55, pore=0.14, rough=0.4)
material("wall", PLASTER, srgb(226,224,218), fiber=0.05, pore=0.04, f0=0.0, rough=0.9)
ground = box(-200, -150, 200, 250, -2, 0, mat=mat("wall"), bevel=0, obj=1)
tiles = []
for name in ("grab", "grip", "flat", "point"):
    e = props.poses()[name]
    yaw = 2.2
    objs = [ground]
    if name == "grab":
        strip = prism([(-16,-4),(16,-4),(16,4),(-16,4)], 0, 1.2, mat=mat("oak"), bevel=0.1, obj=2)
        R = rot_z(yaw)
        strip = strip.xform(rot_z(yaw), (0,0,0))
        objs += [strip, props.placed_hand(name, (0,0,0.6), yaw=yaw)]
    elif name == "grip":
        h = props.placed_hand(name, (0,0,6), yaw=yaw)
        ax = rot_z(yaw) @ np.array(e["axis"])
        objs += [h, rod(np.array((0,0,6)) - ax*6, np.array((0,0,6)) + ax*6, 1.5, mat("tool_handle"), seg=24, obj=3)]
    else:
        strip = prism([(-16,-6),(16,-6),(16,6),(-16,6)], 0, 1.2, mat=mat("oak"), bevel=0.1, obj=2)
        objs += [strip, props.placed_hand(name, (0,0,1.2), yaw=yaw)]
    for cam in (Camera(target=(2,-3,3), dist=70, tilt=14, fov=28), Camera(target=(2,-3,3), dist=60, tilt=55, azim=-40, fov=30)):
        img = render(objs, cam, Light(radius=55), size=(960,540))
        tiles.append(Image.fromarray(img))
sheet = Image.new('RGB', (1920, 2160))
for i, t in enumerate(tiles):
    sheet.paste(t, ((i%2)*960, (i//2)*540))
sheet.save('/home/user/tips-video/test_poses.png')
