import math, pygame
from model import vec_norm, vec_dot, vec_cross

POINTS=0
LINES=1
TRIANGLES=2

def clamp01(x): return max(0.0, min(1.0, x))

class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.width = screen.get_width()
        self.height = screen.get_height()
        self.models = []
        self.fov_deg = 60
        self.near = 0.1
        self.far = 100
        self.primitiveType = TRIANGLES
        self.shader_mode = 0
        self.frame_count = 0

        self.eye=(0,0,5)
        self.target=(0,0,0)
        self.up=(0,1,0)

        # Matrices
        self.view_matrix = self.look_at(self.eye, self.target, self.up)
        self.proj_matrix = self.perspective(self.fov_deg, self.width/self.height, self.near, self.far)

        # Buffers
        self.framebuffer = [ [ (0,0,0) for _ in range(self.width) ] for _ in range(self.height) ]
        self.zbuffer =     [ [ float('inf') for _ in range(self.width) ] for _ in range(self.height) ]

        # Luz
        self.light_dir = vec_norm( (-0.2,-1.0,-0.4) )

    # --------------------------------------------------
    # Cámara y matrices
    # --------------------------------------------------
    def set_camera(self, eye, target, up):
        self.eye=eye; self.target=target; self.up=up
        self.view_matrix = self.look_at(eye,target,up)

    def perspective(self, fov_deg, aspect, near, far):
        f = 1.0 / math.tan(math.radians(fov_deg)/2)
        m = [[0]*4 for _ in range(4)]
        m[0][0] = f/aspect
        m[1][1] = f
        m[2][2] = (far+near)/(near-far)
        m[2][3] = (2*far*near)/(near-far)
        m[3][2] = -1
        return m

    def look_at(self, eye, target, up):
        def sub(a,b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
        def add(a,b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
        def cross(a,b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
        def norm(v):
            l = math.sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2])
            if l==0: return (0,0,0)
            return (v[0]/l, v[1]/l, v[2]/l)
        f = norm(sub(target,eye))
        r = norm(cross(f, up))
        u = cross(r, f)
        M = [
            [ r[0], r[1], r[2], - (r[0]*eye[0]+r[1]*eye[1]+r[2]*eye[2]) ],
            [ u[0], u[1], u[2], - (u[0]*eye[0]+u[1]*eye[1]+u[2]*eye[2]) ],
            [-f[0],-f[1],-f[2],   (f[0]*eye[0]+f[1]*eye[1]+f[2]*eye[2]) ],
            [ 0,0,0,1]
        ]
        return M

    # --------------------------------------------------
    # Limpieza
    # --------------------------------------------------
    def glClear(self, color=(0,0,0)):
        r,g,b = color
        self.framebuffer = [ [ (r,g,b) for _ in range(self.width) ] for _ in range(self.height) ]
        self.zbuffer =     [ [ float('inf') for _ in range(self.width) ] for _ in range(self.height) ]

    def glPoint(self,x,y,color):
        if 0<=x<self.width and 0<=y<self.height:
            self.framebuffer[y][x] = color

    def save_bmp(self, filename):
        # Exporta usando pygame Surface
        surf = pygame.Surface((self.width,self.height))
        for y in range(self.height):
            for x in range(self.width):
                r,g,b = self.framebuffer[y][x]
                surf.set_at((x,y),(int(r*255),int(g*255),int(b*255)))
        pygame.image.save(surf, filename)
        print(f"Guardado {filename}")

    # --------------------------------------------------
    # Motor
    # --------------------------------------------------
    def glRender(self):
        # Recalcular proyección (por si cambió size FOV)
        self.proj_matrix = self.perspective(self.fov_deg, self.width/self.height, self.near, self.far)

        tri_index_global = 0
        for model in self.models:
            for tri in model.triangles:
                self._draw_triangle(model, tri, tri_index_global)
                tri_index_global += 1

        self.frame_count += 1

    # --------------------------------------------------
    # Transform y proyección
    # --------------------------------------------------
    def _transform_vertex(self, model, v):
        # v local -> world -> view -> clip -> NDC -> screen
        # Convert to vec4
        x,y,z = v
        # Model
        M = model.transform
        vx = M[0][0]*x + M[0][1]*y + M[0][2]*z + M[0][3]
        vy = M[1][0]*x + M[1][1]*y + M[1][2]*z + M[1][3]
        vz = M[2][0]*x + M[2][1]*y + M[2][2]*z + M[2][3]
        vw = M[3][0]*x + M[3][1]*y + M[3][2]*z + M[3][3]

        # View
        VM = self.view_matrix
        rx = VM[0][0]*vx + VM[0][1]*vy + VM[0][2]*vz + VM[0][3]*vw
        ry = VM[1][0]*vx + VM[1][1]*vy + VM[1][2]*vz + VM[1][3]*vw
        rz = VM[2][0]*vx + VM[2][1]*vy + VM[2][2]*vz + VM[2][3]*vw
        rw = VM[3][0]*vx + VM[3][1]*vy + VM[3][2]*vz + VM[3][3]*vw

        # Projection
        PM = self.proj_matrix
        cx = PM[0][0]*rx + PM[0][1]*ry + PM[0][2]*rz + PM[0][3]*rw
        cy = PM[1][0]*rx + PM[1][1]*ry + PM[1][2]*rz + PM[1][3]*rw
        cz = PM[2][0]*rx + PM[2][1]*ry + PM[2][2]*rz + PM[2][3]*rw
        cw = PM[3][0]*rx + PM[3][1]*ry + PM[3][2]*rz + PM[3][3]*rw

        if cw == 0: 
            return None

        ndc_x = cx / cw
        ndc_y = cy / cw
        ndc_z = cz / cw  # [-1,1]

        sx = int( (ndc_x*0.5 + 0.5) * (self.width-1) )
        sy = int( (1 - (ndc_y*0.5 + 0.5)) * (self.height-1) )
        return (sx, sy, ndc_z)

    # --------------------------------------------------
    def _barycentric(self, x,y, A,B,C):
        denom = (B[1]-C[1])*(A[0]-C[0]) + (C[0]-B[0])*(A[1]-C[1])
        if abs(denom)<1e-12:
            return None
        a = ((B[1]-C[1])*(x-C[0]) + (C[0]-B[0])*(y-C[1]))/denom
        b = ((C[1]-A[1])*(x-C[0]) + (A[0]-C[0])*(y-C[1]))/denom
        c = 1 - a - b
        return (a,b,c)

    # --------------------------------------------------
    def _sample_texture(self, surf, u,v):
        if surf is None:
            return (1,1,1)
        u = max(0,min(1,u))
        v = max(0,min(1,v))
        w = surf.get_width()
        h = surf.get_height()
        x = int(u*(w-1))
        y = int((1-v)*(h-1))
        c = surf.get_at((x,y))
        return (c.r/255.0, c.g/255.0, c.b/255.0)

    def _sample_normal_map(self, surf, u,v):
        if surf is None:
            return None
        r,g,b = self._sample_texture(surf,u,v)
        nx = r*2-1
        ny = g*2-1
        nz = b*2-1
        return (nx,ny,nz)

    # --------------------------------------------------
    # Shaders base (derivados de tu README, adaptados)
    # --------------------------------------------------
    def shader_hologram(self, base, x,y,t):
        r,g,b = base
        scan = 0.5 + 0.5*math.sin(y*0.15 + t*8.0)
        flick = 0.85 + 0.15*math.sin(t*25.0 + x*0.05)
        r *= 0.4
        g = clamp01(g*1.2 + 0.2)
        b = clamp01(b*1.4 + 0.3)
        return [clamp01(c*(0.6+0.4*scan)*flick) for c in (r,g,b)]

    def shader_xray(self, base, bary, z):
        a,b,c = bary
        edge = min(a,b,c)
        edge_intensity = math.exp(- (edge*18.0))
        core = 0.15 + 0.85*math.exp(-abs(z)*0.5)
        glow = edge_intensity
        return [
            clamp01(core*0.3 + glow),
            clamp01(core*0.9 + glow*0.5),
            clamp01(core*1.0 + glow*0.7),
        ]

    def shader_water(self, base, u,v,t):
        r,g,b = base
        wave = 0.5+0.5*math.sin((u+v)*10 + t*4)
        tint = (0.2,0.45,0.8)
        return [
            clamp01(r*0.6 + tint[0]*wave*0.4),
            clamp01(g*0.6 + tint[1]*wave*0.4),
            clamp01(b*0.6 + tint[2]*wave*0.4),
        ]

    def shader_noise(self, base, x,y, frame):
        r,g,b = base
        n = math.sin((x*12.9898 + y*78.233 + frame*0.9))*43758.5453
        n -= math.floor(n)
        strength = 0.4
        return [
            r*(1-strength) + n*strength,
            g*(1-strength) + n*strength,
            b*(1-strength) + n*strength,
        ]

    # --------------------------------------------------
    # NUEVO: Shader Phong para la aureola
    # --------------------------------------------------
    def shader_phong(self, base_color, normal, view_dir, light_dir, shininess=32.0):
        """
        Shader Phong con componentes ambient, diffuse y specular
        base_color: color base del material (r,g,b)
        normal: normal del fragmento (normalizada)
        view_dir: dirección hacia la cámara (normalizada)  
        light_dir: dirección hacia la luz (normalizada)
        shininess: exponente especular
        """
        # Normalizar vectores
        N = vec_norm(normal)
        L = vec_norm(light_dir)
        V = vec_norm(view_dir)
        
        # Reflejar luz respecto a la normal
        # R = 2 * (N·L) * N - L
        dot_NL = vec_dot(N, L)
        R = (
            2 * dot_NL * N[0] - L[0],
            2 * dot_NL * N[1] - L[1], 
            2 * dot_NL * N[2] - L[2]
        )
        R = vec_norm(R)
        
        # Componentes del modelo Phong
        ambient_strength = 0.3
        diffuse_strength = 0.7
        specular_strength = 1.0
        
        # Ambient
        ambient = [base_color[i] * ambient_strength for i in range(3)]
        
        # Diffuse (Lambert)
        diff_factor = max(0.0, dot_NL)
        diffuse = [base_color[i] * diffuse_strength * diff_factor for i in range(3)]
        
        # Specular (Phong)
        spec_factor = max(0.0, vec_dot(V, R))
        spec_factor = pow(spec_factor, shininess)
        specular = [specular_strength * spec_factor for _ in range(3)]
        
        # Combinar componentes
        final_color = [
            clamp01(ambient[0] + diffuse[0] + specular[0]),
            clamp01(ambient[1] + diffuse[1] + specular[1]),
            clamp01(ambient[2] + diffuse[2] + specular[2])
        ]
        
        return final_color

    def apply_lighting(self, color, normal):
        ndl = max(0.0, vec_dot(vec_norm(normal), self.light_dir))
        ambient=0.35
        diff = ndl*0.65
        return [clamp01(c*(ambient+diff)) for c in color]

    def shader_composite(self, base, u,v, x,y, z, bary, frame, normal):
        """
        Shader combinado mejorado que integra XRay, Hologram y Water
        """
        t = frame/60.0
        
        # Aplicar los tres shaders individualmente
        xray_result = self.shader_xray(base, bary, z)
        hologram_result = self.shader_hologram(base, x, y, t)
        water_result = self.shader_water(base, u, v, t)
        
        # Sistema de mezclado dinámico basado en tiempo y posición
        def lerp(a, b, w): 
            return [a[i]*(1-w) + b[i]*w for i in range(3)]
        
        # Factores de mezclado que cambian con el tiempo
        time_cycle = math.sin(t * 0.5) * 0.5 + 0.5  # [0, 1]
        spatial_factor = (math.sin(x * 0.01) * math.cos(y * 0.01) + 1.0) * 0.5  # [0, 1]
        
        # Mezclado progresivo de los tres efectos
        # Fase 1: XRay + Hologram
        phase1_weight = (math.sin(t * 1.2) + 1.0) * 0.5
        xray_holo = lerp(xray_result, hologram_result, phase1_weight)
        
        # Fase 2: Resultado anterior + Water
        phase2_weight = (math.cos(t * 0.8 + spatial_factor * 3.0) + 1.0) * 0.5
        triple_blend = lerp(xray_holo, water_result, phase2_weight)
        
        # Efectos adicionales combinados
        # Pulsación general
        pulse = 0.7 + 0.3 * math.sin(t * 3.0)
        
        # Ondas de energía que recorren el modelo
        energy_wave = math.sin(x * 0.02 + y * 0.02 + t * 4.0) * 0.15 + 0.85
        
        # Flickering místico
        mystical_flicker = 0.9 + 0.1 * math.sin(t * 15.0 + spatial_factor * 10.0)
        
        # Aplicar efectos combinados
        enhanced_result = [
            clamp01(triple_blend[0] * pulse * energy_wave * mystical_flicker),
            clamp01(triple_blend[1] * pulse * energy_wave * mystical_flicker),
            clamp01(triple_blend[2] * pulse * energy_wave * mystical_flicker)
        ]
        
        # Tinte dorado místico para el personaje central
        golden_tint = (1.0, 0.9, 0.3)
        golden_strength = 0.2 + 0.1 * math.sin(t * 2.0)
        
        final_result = [
            clamp01(enhanced_result[0] * (1 - golden_strength) + golden_tint[0] * golden_strength),
            clamp01(enhanced_result[1] * (1 - golden_strength) + golden_tint[1] * golden_strength),
            clamp01(enhanced_result[2] * (1 - golden_strength) + golden_tint[2] * golden_strength)
        ]
        
        # Aplicar iluminación final
        return self.apply_lighting(final_result, normal)

    # --------------------------------------------------
    def _draw_triangle(self, model, tri, tri_index):
        v_ids = tri['v']
        vt_ids = tri['vt']
        vn_ids = tri['vn']
        mat_name = tri['mat']
        mat_data = model.materials.get(mat_name, None)

        # Difusa y normal map (superficies)
        diffuse_surf = mat_data['diffuse'] if mat_data else None
        normal_surf  = mat_data['normal']  if mat_data else None

        p0 = self._transform_vertex(model, model.vertices[v_ids[0]])
        p1 = self._transform_vertex(model, model.vertices[v_ids[1]])
        p2 = self._transform_vertex(model, model.vertices[v_ids[2]])
        if (p0 is None) or (p1 is None) or (p2 is None):
            return
        (x0,y0,z0) = p0
        (x1,y1,z1) = p1
        (x2,y2,z2) = p2

        # UVs
        uv0 = model.texcoords[vt_ids[0]] if vt_ids[0]>=0 and vt_ids[0]<len(model.texcoords) else (0,0)
        uv1 = model.texcoords[vt_ids[1]] if vt_ids[1]>=0 and vt_ids[1]<len(model.texcoords) else (0,0)
        uv2 = model.texcoords[vt_ids[2]] if vt_ids[2]>=0 and vt_ids[2]<len(model.texcoords) else (0,0)

        # Normales base (si existen indices)
        n0 = model.normals[vn_ids[0]] if vn_ids[0]>=0 and vn_ids[0]<len(model.normals) else (0,0,1)
        n1 = model.normals[vn_ids[1]] if vn_ids[1]>=0 and vn_ids[1]<len(model.normals) else (0,0,1)
        n2 = model.normals[vn_ids[2]] if vn_ids[2]>=0 and vn_ids[2]<len(model.normals) else (0,0,1)

        # Tangente/bitangente por vértice
        t0 = model.tangents[v_ids[0]] if model.tangents else (1,0,0)
        t1 = model.tangents[v_ids[1]] if model.tangents else (1,0,0)
        t2 = model.tangents[v_ids[2]] if model.tangents else (1,0,0)
        b0 = model.bitangents[v_ids[0]] if model.bitangents else (0,1,0)
        b1 = model.bitangents[v_ids[1]] if model.bitangents else (0,1,0)
        b2 = model.bitangents[v_ids[2]] if model.bitangents else (0,1,0)

        min_x = max(0, min(x0,x1,x2))
        max_x = min(self.width-1, max(x0,x1,x2))
        min_y = max(0, min(y0,y1,y2))
        max_y = min(self.height-1, max(y0,y1,y2))

        frame = self.frame_count

        for py in range(min_y, max_y+1):
            for px in range(min_x, max_x+1):
                bc = self._barycentric(px,py,(x0,y0),(x1,y1),(x2,y2))
                if bc is None: continue
                a,b,c = bc
                if a<0 or b<0 or c<0:
                    continue

                # Interpolar z
                z_ndc = z0*a + z1*b + z2*c
                depth = 0.5*z_ndc + 0.5
                if depth < 0 or depth > 1:
                    continue
                # Z test
                if depth >= self.zbuffer[py][px]:
                    continue

                # UV
                u = uv0[0]*a + uv1[0]*b + uv2[0]*c
                v = uv0[1]*a + uv1[1]*b + uv2[1]*c
                base_color = self._sample_texture(diffuse_surf, u,v)

                # Normal interpolada base
                Nx = n0[0]*a + n1[0]*b + n2[0]*c
                Ny = n0[1]*a + n1[1]*b + n2[1]*c
                Nz = n0[2]*a + n1[2]*b + n2[2]*c
                N_base = vec_norm( (Nx,Ny,Nz) )

                # Tangent / bitangent interp
                Tx = t0[0]*a + t1[0]*b + t2[0]*c
                Ty = t0[1]*a + t1[1]*b + t2[1]*c
                Tz = t0[2]*a + t1[2]*b + t2[2]*c
                T = (Tx,Ty,Tz)
                Bx = b0[0]*a + b1[0]*b + b2[0]*c
                By = b0[1]*a + b1[1]*b + b2[1]*c
                Bz = b0[2]*a + b1[2]*b + b2[2]*c
                B = (Bx,By,Bz)

                # Normal mapping (si hay normal map)
                nm_vec = self._sample_normal_map(normal_surf, u,v) if normal_surf else None
                if nm_vec:
                    # Ortonormalizar (Gram-Schmidt)
                    dotTN = T[0]*N_base[0] + T[1]*N_base[1] + T[2]*N_base[2]
                    T_ortho = (T[0] - N_base[0]*dotTN,
                               T[1] - N_base[1]*dotTN,
                               T[2] - N_base[2]*dotTN)
                    T_ortho = vec_norm(T_ortho)
                    # Recalcular B como cross(N,T)
                    B_corr = vec_cross(N_base, T_ortho)
                    B_corr = vec_norm(B_corr)
                    nx,ny,nz = nm_vec
                    final_normal = (
                        T_ortho[0]*nx + B_corr[0]*ny + N_base[0]*nz,
                        T_ortho[1]*nx + B_corr[1]*ny + N_base[1]*nz,
                        T_ortho[2]*nx + B_corr[2]*ny + N_base[2]*nz
                    )
                    final_normal = vec_norm(final_normal)
                else:
                    final_normal = N_base

                # NUEVO SISTEMA DE SHADERS
                # Verificar si el modelo tiene combined_shader habilitado
                if hasattr(model, 'combined_shader') and model.combined_shader:
                    # Model1: Shader combinado de todos los efectos
                    color = self.shader_composite(base_color,u,v, px,py,z_ndc,(a,b,c),frame, final_normal)
                else:
                    # Otros modelos: shader individual según su ID
                    sid = getattr(model, 'shader_id', -1)
                    t = frame/60.0
                    if sid == 0:  # Hologram
                        col = self.shader_hologram(base_color, px,py,t)
                        color = self.apply_lighting(col, final_normal)
                    elif sid == 1:  # XRay
                        col = self.shader_xray(base_color,(a,b,c),z_ndc)
                        color = self.apply_lighting(col, final_normal)
                    elif sid == 2:  # Water
                        col = self.shader_water(base_color,u,v,t)
                        color = self.apply_lighting(col, final_normal)
                    elif sid == 3:  # Noise
                        col = self.shader_noise(base_color,px,py,frame)
                        color = self.apply_lighting(col, final_normal)
                    else:
                        # Sin shader especial, solo color base con iluminación
                        color = self.apply_lighting(base_color, final_normal)

                # Write
                self.framebuffer[py][px] = color
                self.zbuffer[py][px] = depth

    # --------------------------------------------------
    def present(self):
        # Copiar framebuffer a la pantalla
        surf = self.screen
        for y in range(self.height):
            row = self.framebuffer[y]
            for x in range(self.width):
                r,g,b = row[x]
                surf.set_at((x,y),(int(r*255),int(g*255),int(b*255)))