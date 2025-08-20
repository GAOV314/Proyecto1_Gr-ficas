import math
from math3d import *
from shaders import Shaders

POINTS=0; LINES=1; TRIANGLES=2

def vec_add(a,b): return (a[0]+b[0],a[1]+b[1],a[2]+b[2])
def vec_scale(a,s): return (a[0]*s,a[1]*s,a[2]*s)
def vec_norm(v):
    l = math.sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2])
    if l==0: return (0,0,0)
    return (v[0]/l,v[1]/l,v[2]/l)

class Renderer:
    def __init__(self, width, height):
        self.width=width
        self.height=height
        self.color_buffer = [ [ (0,0,0) for _ in range(width) ] for _ in range(height) ]
        self.depth_buffer = [ [ float('inf') for _ in range(width) ] for _ in range(height) ]
        self.models=[]
        self.primitiveType = TRIANGLES
        self.frame=0
        self.fov=60
        self.near=0.1
        self.far=100
        self.proj = perspective(self.fov, width/height, self.near, self.far)
        self.view = mat4_identity()
        self.shaders = Shaders()

    def set_camera(self, eye, target, up):
        self.view = look_at(eye, target, up)

    def clear(self, color=(0,0,0)):
        r,g,b=color
        self.color_buffer = [ [ (r,g,b) for _ in range(self.width) ] for _ in range(self.height) ]
        self.depth_buffer = [ [ float('inf') for _ in range(self.width) ] for _ in range(self.height) ]

    def add_model(self, model):
        self.models.append(model)

    def save_bmp(self, filename):
        w,h = self.width, self.height
        row_padded = (w*3 + 3) & ~3
        filesize = 54 + row_padded*h
        header = bytearray(54)
        header[0:2] = b'BM'
        header[2:6] = filesize.to_bytes(4,'little')
        header[10:14] = (54).to_bytes(4,'little')
        header[14:18] = (40).to_bytes(4,'little')
        header[18:22] = w.to_bytes(4,'little')
        header[22:26] = h.to_bytes(4,'little')
        header[26:28] = (1).to_bytes(2,'little')
        header[28:30] = (24).to_bytes(2,'little')
        with open(filename,'wb') as f:
            f.write(header)
            for y in range(h):
                row_bytes = bytearray()
                for x in range(w):
                    r,g,b = self.color_buffer[h-1-y][x]
                    row_bytes += bytes([int(b*255), int(g*255), int(r*255)])
                while len(row_bytes)%4 != 0:
                    row_bytes += b'\x00'
                f.write(row_bytes)

    def _mat_mul_vec(self, m, v4):
        x,y,z,w = v4
        rx = m[0][0]*x + m[0][1]*y + m[0][2]*z + m[0][3]*w
        ry = m[1][0]*x + m[1][1]*y + m[1][2]*z + m[1][3]*w
        rz = m[2][0]*x + m[2][1]*y + m[2][2]*z + m[2][3]*w
        rw = m[3][0]*x + m[3][1]*y + m[3][2]*z + m[3][3]*w
        return (rx,ry,rz,rw)

    def _pipeline_vertex(self, pos, M):
        v = transform_vec3(M, pos)
        v = self._mat_mul_vec(self.view, v)
        v = self._mat_mul_vec(self.proj, v)
        if v[3]==0: return None
        ndc = (v[0]/v[3], v[1]/v[3], v[2]/v[3])  # z en [-1,1]
        sx = int( (ndc[0]*0.5+0.5) * (self.width-1) )
        sy = int( (1-(ndc[1]*0.5+0.5)) * (self.height-1) )
        return (sx,sy,ndc[2])

    def _barycentric(self, x,y, A,B,C):
        denom = (B[1]-C[1])*(A[0]-C[0]) + (C[0]-B[0])*(A[1]-C[1])
        if abs(denom)<1e-9: return None
        a = ((B[1]-C[1])*(x-C[0]) + (C[0]-B[0])*(y-C[1]))/denom
        b = ((C[1]-A[1])*(x-C[0]) + (A[0]-C[0])*(y-C[1]))/denom
        c = 1 - a - b
        return (a,b,c)

    def _interp_vec3(self, a,b,c, v0,v1,v2):
        return (v0[0]*a + v1[0]*b + v2[0]*c,
                v0[1]*a + v1[1]*b + v2[1]*c,
                v0[2]*a + v1[2]*b + v2[2]*c)

    def _draw_triangle(self, model, face):
        (i0,vt0,vn0),(i1,vt1,vn1),(i2,vt2,vn2) = face

        p0 = model.vertices[i0]
        p1 = model.vertices[i1]
        p2 = model.vertices[i2]

        out0 = self._pipeline_vertex(p0, model.model_matrix)
        out1 = self._pipeline_vertex(p1, model.model_matrix)
        out2 = self._pipeline_vertex(p2, model.model_matrix)
        if (out0 is None) or (out1 is None) or (out2 is None):
            return
        (x0,y0,z0),(x1,y1,z1),(x2,y2,z2) = out0,out1,out2

        uv0 = model.texcoords[vt0] if (vt0>=0 and vt0<len(model.texcoords)) else (0,0)
        uv1 = model.texcoords[vt1] if (vt1>=0 and vt1<len(model.texcoords)) else (0,0)
        uv2 = model.texcoords[vt2] if (vt2>=0 and vt2<len(model.texcoords)) else (0,0)

        # Normales base (si existen)
        n0 = model.normals[vn0] if (vn0>=0 and vn0<len(model.normals)) else (0,0,1)
        n1 = model.normals[vn1] if (vn1>=0 and vn1<len(model.normals)) else (0,0,1)
        n2 = model.normals[vn2] if (vn2>=0 and vn2<len(model.normals)) else (0,0,1)

        # Tangentes / bitangentes
        t0 = model.tangents[i0]; t1 = model.tangents[i1]; t2 = model.tangents[i2]
        b0 = model.bitangents[i0]; b1 = model.bitangents[i1]; b2 = model.bitangents[i2]

        min_x = max(0, min(x0,x1,x2))
        max_x = min(self.width-1, max(x0,x1,x2))
        min_y = max(0, min(y0,y1,y2))
        max_y = min(self.height-1, max(y0,y1,y2))

        t_global = self.frame/60.0

        for py in range(min_y, max_y+1):
            for px in range(min_x, max_x+1):
                bc = self._barycentric(px,py,(x0,y0),(x1,y1),(x2,y2))
                if bc is None: continue
                a,b,c = bc
                if a<0 or b<0 or c<0: continue
                # Interpolación
                u = uv0[0]*a + uv1[0]*b + uv2[0]*c
                v = uv0[1]*a + uv1[1]*b + uv2[1]*c
                z_ndc = z0*a + z1*b + z2*c
                depth = (z_ndc * 0.5) + 0.5  # map [-1,1] -> [0,1]

                # Z test
                if depth < 0 or depth > 1:
                    continue
                if depth >= self.depth_buffer[py][px]:
                    continue

                base_color = model.get_texture_color(u,v)

                # Normal interpolada base
                N_base = self._interp_vec3(a,b,c, n0,n1,n2)
                N_base = vec_norm(N_base)

                # Normal mapping
                if model.has_normal_map and (vt0>=0 and vt1>=0 and vt2>=0):
                    nm_col = model.get_normal_map(u,v)  # (r,g,b)
                    # Convert [0,1] -> [-1,1]
                    nx = nm_col[0]*2.0 - 1.0
                    ny = nm_col[1]*2.0 - 1.0
                    nz = nm_col[2]*2.0 - 1.0
                    # Interp T, B, N
                    T = vec_norm(self._interp_vec3(a,b,c, t0,t1,t2))
                    B = vec_norm(self._interp_vec3(a,b,c, b0,b1,b2))
                    N = N_base
                    # Ortonormaliza (Gram-Schmidt simple)
                    # T = normalize(T - N*dot(T,N))
                    dotTN = T[0]*N[0]+T[1]*N[1]+T[2]*N[2]
                    T = vec_norm( (T[0]-N[0]*dotTN, T[1]-N[1]*dotTN, T[2]-N[2]*dotTN) )
                    # Recalcular B como cross(N,T)
                    B = (N[1]*T[2]-N[2]*T[1],
                         N[2]*T[0]-N[0]*T[2],
                         N[0]*T[1]-N[1]*T[0])
                    B = vec_norm(B)
                    # Tangent Space -> "model/camera" space
                    mapped = (
                        T[0]*nx + B[0]*ny + N[0]*nz,
                        T[1]*nx + B[1]*ny + N[1]*nz,
                        T[2]*nx + B[2]*ny + N[2]*nz
                    )
                    final_normal = vec_norm(mapped)
                else:
                    final_normal = N_base

                if model.composite:
                    col = self.shaders.composite_all(base_color,u,v,px,py,
                                                     z_ndc, (a,b,c),
                                                     t_global, self.frame,
                                                     final_normal)
                else:
                    # Selección por shader_id
                    if model.shader_id == 0:
                        col = self.shaders.hologram(base_color, t_global, px,py)
                    elif model.shader_id == 1:
                        col = self.shaders.xray(base_color, (a,b,c), z_ndc)
                    elif model.shader_id == 2:
                        c2 = self.shaders.water(base_color,u,v,t_global)
                        col = self.shaders.apply_lighting(c2, final_normal)
                    elif model.shader_id == 3:
                        c2 = self.shaders.noise(base_color, px,py, self.frame)
                        col = self.shaders.apply_lighting(c2, final_normal)
                    else:
                        col = base_color

                self._put(px,py,col, depth)

        # end for pixels

    def _put(self,x,y,color, depth):
        if 0<=x<self.width and 0<=y<self.height:
            self.color_buffer[y][x]=color
            self.depth_buffer[y][x]=depth

    def render(self):
        for model in self.models:
            if model.model_matrix is None:
                continue
            for face in model.faces:
                self._draw_triangle(model, face)
        self.frame += 1