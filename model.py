import math
import pygame

def identity_matrix():
    return [
        [1,0,0,0],
        [0,1,0,0],
        [0,0,1,0],
        [0,0,0,1]
    ]

def matmul(a,b):
    r = [[0]*4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            r[i][j] = a[i][0]*b[0][j] + a[i][1]*b[1][j] + a[i][2]*b[2][j] + a[i][3]*b[3][j]
    return r

def translate(tx,ty,tz):
    m = identity_matrix()
    m[0][3]=tx; m[1][3]=ty; m[2][3]=tz
    return m

def rotate_y(angle):
    c=math.cos(angle); s=math.sin(angle)
    return [
        [ c,0, s,0],
        [ 0,1, 0,0],
        [-s,0, c,0],
        [ 0,0, 0,1]
    ]

def rotate_x(angle):
    c=math.cos(angle); s=math.sin(angle)
    return [
        [1,0,0,0],
        [0,c,-s,0],
        [0,s, c,0],
        [0,0,0,1]
    ]

def scale_matrix(sx,sy,sz):
    return [
        [sx,0,0,0],
        [0,sy,0,0],
        [0,0,sz,0],
        [0,0,0,1]
    ]

def vec_sub(a,b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def vec_add(a,b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def vec_scale(a,s): return (a[0]*s, a[1]*s, a[2]*s)
def vec_dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def vec_cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],
            a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])
def vec_norm(v):
    l = math.sqrt(vec_dot(v,v))
    if l==0: return (0,0,0)
    return (v[0]/l, v[1]/l, v[2]/l)

class Model:
    """
    Modelo con soporte para:
    - Múltiples materiales (difuso + normal map).
    - Vértices, UVs, normales separadas.
    - Tangentes / bitangentes por vértice.
    - Lista de triángulos con índices (v, vt, vn, material).
    """

    def __init__(self, name=""):
        self.name = name
        self.vertices = []       # list[(x,y,z)]
        self.texcoords = []      # list[(u,v)]
        self.normals = []        # list[(nx,ny,nz)]
        self.triangles = []      # list of dict: { 'v':(i0,i1,i2), 'vt':(t0,t1,t2), 'vn':(n0,n1,n2), 'mat': material_name }

        # Materiales: material_name -> { 'diffuse': Surface, 'normal': Surface or None }
        self.materials = {}
        self.default_material = None

        # Tangent basis por vértice
        self.tangents = []
        self.bitangents = []

        # Transform
        self.transform = identity_matrix()

        # Flags de shading
        self.composite = False   # shader compuesto
        self.shader_id = 3       # 0:Hologram 1:X-Ray 2:Water 3:Noise

        # Bounding
        self.bounding_radius = 1.0

    # --------------------------------------------------
    # Texturas
    # --------------------------------------------------
    def load_material_texture(self, material_name, diffuse_path=None, normal_path=None):
        if material_name not in self.materials:
            self.materials[material_name] = {'diffuse': None, 'normal': None}
        if diffuse_path:
            try:
                self.materials[material_name]['diffuse'] = pygame.image.load(diffuse_path)
                print(f"[{self.name}] Diffuse '{material_name}': {diffuse_path}")
            except Exception as e:
                print(f"[{self.name}] Error diffuse {diffuse_path}: {e}")
        if normal_path:
            try:
                self.materials[material_name]['normal'] = pygame.image.load(normal_path)
                print(f"[{self.name}] Normal '{material_name}': {normal_path}")
            except Exception as e:
                print(f"[{self.name}] Error normal {normal_path}: {e}")

    # --------------------------------------------------
    def center_and_scale(self, target_diameter=2.0):
        if not self.vertices:
            return
        xs=[v[0] for v in self.vertices]
        ys=[v[1] for v in self.vertices]
        zs=[v[2] for v in self.vertices]
        minx,maxx = min(xs),max(xs)
        miny,maxy = min(ys),max(ys)
        minz,maxz = min(zs),max(zs)
        cx = (minx+maxx)/2
        cy = (miny+maxy)/2
        cz = (minz+maxz)/2
        extents = (maxx-minx, maxy-miny, maxz-minz)
        max_extent = max(extents)
        scale = target_diameter / max_extent if max_extent>0 else 1
        new_vertices=[]
        for (x,y,z) in self.vertices:
            new_vertices.append(((x-cx)*scale, (y-cy)*scale, (z-cz)*scale))
        self.vertices = new_vertices
        # bounding radius
        self.bounding_radius = max(math.sqrt(v[0]**2+v[1]**2+v[2]**2) for v in self.vertices)

    # --------------------------------------------------
    def compute_tangents(self):
        nv = len(self.vertices)
        self.tangents = [(0,0,0)]*nv
        self.bitangents = [(0,0,0)]*nv

        accum_t = [ [0.0,0.0,0.0] for _ in range(nv) ]
        accum_b = [ [0.0,0.0,0.0] for _ in range(nv) ]

        for tri in self.triangles:
            v_ids = tri['v']
            vt_ids = tri['vt']
            if vt_ids[0] < 0 or vt_ids[1] < 0 or vt_ids[2] < 0:
                continue
            p0 = self.vertices[v_ids[0]]
            p1 = self.vertices[v_ids[1]]
            p2 = self.vertices[v_ids[2]]

            uv0 = self.texcoords[vt_ids[0]]
            uv1 = self.texcoords[vt_ids[1]]
            uv2 = self.texcoords[vt_ids[2]]

            dp1 = vec_sub(p1,p0)
            dp2 = vec_sub(p2,p0)
            duv1 = (uv1[0]-uv0[0], uv1[1]-uv0[1])
            duv2 = (uv2[0]-uv0[0], uv2[1]-uv0[1])

            denom = (duv1[0]*duv2[1] - duv1[1]*duv2[0])
            if abs(denom) < 1e-10:
                continue
            r = 1.0 / denom
            tangent = (
                (dp1[0]*duv2[1] - dp2[0]*duv1[1]) * r,
                (dp1[1]*duv2[1] - dp2[1]*duv1[1]) * r,
                (dp1[2]*duv2[1] - dp2[2]*duv1[1]) * r
            )
            bitangent = (
                (dp2[0]*duv1[0] - dp1[0]*duv2[0]) * r,
                (dp2[1]*duv1[0] - dp1[1]*duv2[0]) * r,
                (dp2[2]*duv1[0] - dp1[2]*duv2[0]) * r
            )

            for vi in v_ids:
                accum_t[vi][0] += tangent[0]
                accum_t[vi][1] += tangent[1]
                accum_t[vi][2] += tangent[2]
                accum_b[vi][0] += bitangent[0]
                accum_b[vi][1] += bitangent[1]
                accum_b[vi][2] += bitangent[2]

        self.tangents=[]
        self.bitangents=[]
        for i in range(nv):
            t = vec_norm( (accum_t[i][0],accum_t[i][1],accum_t[i][2]) )
            b = vec_norm( (accum_b[i][0],accum_b[i][1],accum_b[i][2]) )
            self.tangents.append(t)
            self.bitangents.append(b)

    # --------------------------------------------------
    def set_transform(self, M):
        self.transform = M

    def apply_translation(self, tx,ty,tz):
        self.transform = matmul(translate(tx,ty,tz), self.transform)

    def apply_rotation_y(self, angle):
        self.transform = matmul(rotate_y(angle), self.transform)

    def apply_rotation_x(self, angle):
        self.transform = matmul(rotate_x(angle), self.transform)

    def apply_scale_uniform(self, s):
        self.transform = matmul(scale_matrix(s,s,s), self.transform)