"""Put the scanned hand into the canonical hand frame (cm): wrist at origin, +x fingers, +y thumb, +z back."""
import numpy as np, trimesh
from PIL import Image
sc = trimesh.load('/home/user/hand/scan/male_hand.glb', process=False)
node = list(sc.graph.nodes_geometry)[0]
T, g = sc.graph[node]
g = sc.geometry[g]
V = trimesh.transform_points(g.vertices, T)
F = np.asarray(g.faces)
uv = np.asarray(g.visual.uv)
img = g.visual.material.baseColorTexture
img.convert('RGB').save('male_tex.png')
c = V.mean(0)
_, _, vt = np.linalg.svd((V - c), full_matrices=False)
R = vt.copy()
if np.linalg.det(R) < 0:
    R[2] *= -1
q = (V - c) @ R.T
q = q @ np.diag([-1.0, 1.0, -1.0])       # fingers +x, thumb +y, back of the hand +z
q *= 22.0 / np.ptp(q[:, 0])
np.savez('scan_raw.npz', V=q, F=F, uv=uv)
print('verts', len(V), 'tris', len(F), 'extent', q.min(0).round(2), q.max(0).round(2), 'tex', img.size)
