import pygame, os, math
from gl import Renderer
from obj_loader import OBJLoader
from model import rotate_y, rotate_x, translate, matmul, scale_matrix, vec_norm

WIDTH, HEIGHT = 1920, 1080
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
pygame.display.set_caption("Ritual Scene - Combined Shader & Expanded Layout")
clock = pygame.time.Clock()

rend = Renderer(screen)
loader = OBJLoader()
BASE_DIR = os.path.dirname(__file__)

def try_load(name_variants):
    for nm in name_variants:
        full = os.path.join(BASE_DIR, nm)
        if os.path.exists(full):
            print(f"Cargando {full}")
            return loader.load(full)
    print(f"[WARN] Ninguno encontrado: {name_variants}")
    return None

# Carga modelos
model1 = try_load(["model1.obj", "model.obj"])
model2 = try_load(["model2.obj", "model.obj"])
model3 = try_load(["model3.obj", "model.obj"])
model4 = try_load(["model4.obj", "model.obj"])

models = [m for m in [model1, model2, model3, model4] if m]
if not models:
    print("No se cargó ningún modelo.")
    pygame.quit()
    raise SystemExit

# Configurar modelo central con shader combinado
if model1:
    model1.combined_shader = True  # Model1: Combinación de todos los shaders
    central_scale = 1.8
    model1.transform = matmul(scale_matrix(central_scale, central_scale, central_scale), model1.transform)

# NUEVA ASIGNACIÓN DE SHADERS
# Model2: XRay (ID=1), Model3: Hologram (ID=0), Model4: Water (ID=2)
for m, sid in zip([model2, model3, model4], [1, 0, 2]):  # xray, hologram, water
    if m:
        m.shader_id = sid

# CONFIGURACIÓN DE POSICIONES - OPTIMIZADA PARA MÁXIMA VISIBILIDAD
levitateY = 4.5          # Altura de levitación del modelo central

# Configuración mejorada: radio variable y posiciones estratégicas
R_close = 5.5            # Radio para modelos más visibles (model2, model4)
R_far = 4.8              # Radio menor para model3 (que está girado hacia model1)
depth_close = -3.2       # Profundidad para máxima visibilidad (model2, model4)
depth_medium = -2.0      # Profundidad para model3

# Ángulos optimizados para distribución triangular perfecta
a2 = math.radians(-45)   # Model2: Frente-izquierda (muy visible)
a3 = math.radians(120)   # Model3: Atrás-izquierda (radio menor, menos profundidad)
a4 = math.radians(45)    # Model4: Frente-derecha (muy visible)

# Posición del modelo central (sin cambios)
pos1 = (0, levitateY, 0)

# NUEVAS POSICIONES ESTRATÉGICAS PARA MÁXIMA VISIBILIDAD
pos2 = (-R_close * math.sin(a2), 0, R_close * math.cos(a2) + depth_close)  # Frente-izquierda: MUY VISIBLE
pos3 = (-R_far * math.sin(a3), 0, R_far * math.cos(a3) + depth_medium)     # Atrás-izquierda: MODERADO (girado hacia center)
pos4 = ( R_close * math.sin(-a4), 0, R_close * math.cos(-a4) + depth_close) # Frente-derecha: MUY VISIBLE

def build_transform(position, yaw, pitch=0, scale=1.0):
    T = translate(*position)
    Ry = rotate_y(yaw)
    Rx = rotate_x(pitch)
    S = scale_matrix(scale, scale, scale)
    return matmul(T, matmul(Ry, matmul(Rx, S)))

def look_yaw(position, target):
    dx = target[0] - position[0]
    dz = target[2] - position[2]
    return math.atan2(dx, dz)

# Ángulo de reverencia diferenciado por posición
pitch_reverence_close = math.radians(-18)  # Para modelos más cerca (model2, model4)
pitch_reverence_far = math.radians(-25)    # Para modelos más lejos (model3)

# Ubicar modelo central
if model1:
    model1.transform = matmul(translate(*pos1), model1.transform)

# Orientar adoradores hacia el centro elevado
center_target = (0, levitateY * 0.7, 0)

def place_and_face(model, pos, adorador_scale=1.4, extra_rotation=0.0, use_far_pitch=False):
    """
    Colocar y orientar adorador hacia el centro
    extra_rotation: rotación adicional en radianes
    use_far_pitch: usar ángulo de reverencia para modelos lejanos
    """
    if not model:
        return
    
    pitch = pitch_reverence_far if use_far_pitch else pitch_reverence_close
    yaw = look_yaw(pos, center_target) + extra_rotation
    model.transform = build_transform(pos, yaw, pitch, adorador_scale)
    
    # Auto-corrección si queda mirando al revés (DESHABILITADA cuando hay rotación manual)
    if extra_rotation == 0.0:  # Solo aplicar auto-corrección si no hay rotación manual
        def transform_point(M, p):
            x, y, z = p
            rx = M[0][0]*x + M[0][1]*y + M[0][2]*z + M[0][3]
            ry = M[1][0]*x + M[1][1]*y + M[1][2]*z + M[1][3]
            rz = M[2][0]*x + M[2][1]*y + M[2][2]*z + M[2][3]
            rw = M[3][0]*x + M[3][1]*y + M[3][2]*z + M[3][3]
            if rw != 0: rx/=rw; ry/=rw; rz/=rw
            return (rx, ry, rz)
        
        origin = transform_point(model.transform, (0,0,0))
        forward_pt = transform_point(model.transform, (0,0,1))
        forward_vec = (forward_pt[0]-origin[0], forward_pt[1]-origin[1], forward_pt[2]-origin[2])
        to_center = (center_target[0]-origin[0], center_target[1]-origin[1], center_target[2]-origin[2])
        
        def norm(v):
            l = math.sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]) or 1
            return (v[0]/l, v[1]/l, v[2]/l)
        
        f = norm(forward_vec)
        c = norm(to_center)
        dot = f[0]*c[0]+f[1]*c[1]+f[2]*c[2]
        if dot < 0:  # invertido → rotar 180°
            model.transform = matmul(rotate_y(math.pi), model.transform)

# Colocar adoradores con nuevas posiciones optimizadas
place_and_face(model2, pos2, adorador_scale=1.5)                                           # Model2: FRENTE-IZQ, muy visible - XRAY
place_and_face(model3, pos3, adorador_scale=1.4, extra_rotation=math.pi, use_far_pitch=True) # Model3: ATRÁS-IZQ, girado hacia model1 - HOLOGRAM
place_and_face(model4, pos4, adorador_scale=1.5)                                           # Model4: FRENTE-DER, muy visible - WATER

# ===============================================
# SISTEMA DE FONDO CÓSMICO
# ===============================================

class CosmicBackgroundSystem:
    def __init__(self, renderer):
        self.renderer = renderer
        self.bg_vertices = []
        self.bg_triangles = []
        self.create_background_geometry()
        
    def create_background_geometry(self):
        """Crear un plano de fondo grande que siempre esté detrás de la escena"""
        # Crear un plano muy grande y lejano
        size = 50.0  # Muy grande para cubrir toda la vista
        distance = -30.0  # Muy lejos para estar siempre atrás
        
        # Vértices del plano (quad)
        self.bg_vertices = [
            (-size, -size, distance),  # Bottom-left
            ( size, -size, distance),  # Bottom-right
            ( size,  size, distance),  # Top-right
            (-size,  size, distance),  # Top-left
        ]
        
        # Dos triángulos para formar el quad
        self.bg_triangles = [
            {
                'v': (0, 1, 2),  # Primer triángulo
                'vt': (-1, -1, -1),
                'vn': (-1, -1, -1),
                'mat': None
            },
            {
                'v': (0, 2, 3),  # Segundo triángulo
                'vt': (-1, -1, -1),
                'vn': (-1, -1, -1),
                'mat': None
            }
        ]
    
    def update_background_position(self, camera_pos):
        """Actualizar la posición del fondo para seguir la cámara"""
        # El fondo siempre está centrado en la cámara pero muy lejos
        size = 50.0
        distance = -30.0
        
        # Offset basado en la posición de la cámara para mantener cobertura
        offset_x = camera_pos[0] * 0.1  # Paralax muy sutil
        offset_y = camera_pos[1] * 0.1
        
        self.bg_vertices = [
            (-size + offset_x, -size + offset_y, distance),  # Bottom-left
            ( size + offset_x, -size + offset_y, distance),  # Bottom-right
            ( size + offset_x,  size + offset_y, distance),  # Top-right
            (-size + offset_x,  size + offset_y, distance),  # Top-left
        ]
    
    def render_background(self, frame_count):
        """Renderizar el fondo cósmico"""
        if not self.bg_vertices:
            return
            
        # Actualizar posición del fondo
        self.update_background_position(self.renderer.eye)
        
        # Renderizar cada triángulo del fondo
        for tri in self.bg_triangles:
            self.render_bg_triangle(tri, frame_count)
    
    def render_bg_triangle(self, tri, frame_count):
        """Renderizar un triángulo del fondo cósmico"""
        v_ids = tri['v']
        
        # Transformar vértices del fondo (solo view y projection, no model transform)
        p0 = self.renderer._transform_vertex_background(self.bg_vertices[v_ids[0]])
        p1 = self.renderer._transform_vertex_background(self.bg_vertices[v_ids[1]])
        p2 = self.renderer._transform_vertex_background(self.bg_vertices[v_ids[2]])
        
        if (p0 is None) or (p1 is None) or (p2 is None):
            return
            
        (x0, y0, z0) = p0
        (x1, y1, z1) = p1
        (x2, y2, z2) = p2

        min_x = max(0, min(x0, x1, x2))
        max_x = min(self.renderer.width-1, max(x0, x1, x2))
        min_y = max(0, min(y0, y1, y2))
        max_y = min(self.renderer.height-1, max(y0, y1, y2))

        for py in range(min_y, max_y+1):
            for px in range(min_x, max_x+1):
                bc = self.renderer._barycentric(px, py, (x0, y0), (x1, y1), (x2, y2))
                if bc is None: 
                    continue
                a, b, c = bc
                if a < 0 or b < 0 or c < 0:
                    continue

                # Interpolar z (fondo siempre debe estar atrás)
                z_ndc = z0*a + z1*b + z2*c
                depth = 0.5*z_ndc + 0.5
                if depth < 0 or depth > 1:
                    continue
                
                # El fondo solo se dibuja si no hay nada delante (z-buffer check)
                if depth < self.renderer.zbuffer[py][px]:
                    # Coordenadas normalizadas del pixel para el shader
                    u = (px / self.renderer.width) * 2.0 - 1.0   # [-1, 1]
                    v = (py / self.renderer.height) * 2.0 - 1.0  # [-1, 1]
                    
                    # Aplicar shader cósmico
                    color = self.cosmic_shader(u, v, frame_count)
                    
                    self.renderer.framebuffer[py][px] = color
                    self.renderer.zbuffer[py][px] = depth
    
    def cosmic_shader(self, u, v, frame):
        """Shader procedural para crear un fondo cósmico sutil"""
        t = frame / 60.0
        
        # Distancia desde el centro para crear efectos radiales
        dist_from_center = math.sqrt(u*u + v*v)
        
        # BASE: Gradiente oscuro del espacio profundo
        base_intensity = 0.08 + 0.02 * (1.0 - dist_from_center * 0.5)
        
        # ESTRELLAS: Puntos brillantes dispersos
        star_freq = 15.0
        star_x = math.sin(u * star_freq + 0.5) * math.cos(v * star_freq + 1.2)
        star_y = math.sin(u * star_freq + 2.1) * math.cos(v * star_freq + 3.7)
        star_intensity = 0.0
        
        # Crear estrellas como puntos brillantes
        if star_x > 0.98 and star_y > 0.95:
            twinkle = 0.7 + 0.3 * math.sin(t * 8.0 + u * 10.0)
            star_intensity = 0.6 * twinkle
        elif star_x > 0.995:
            twinkle = 0.8 + 0.2 * math.sin(t * 6.0 + v * 8.0)
            star_intensity = 0.3 * twinkle
        
        # NEBULOSA SUTIL: Nubes de gas muy tenues
        nebula_freq = 3.0
        nebula1 = 0.5 + 0.5 * math.sin(u * nebula_freq + t * 0.3)
        nebula2 = 0.5 + 0.5 * math.sin(v * nebula_freq + t * 0.2)
        nebula_noise = math.sin(u * 8.0) * math.cos(v * 6.0) * 0.3
        nebula_intensity = (nebula1 * nebula2 + nebula_noise) * 0.08  # Muy sutil
        
        # VORTEX MÍSTICO: Efecto espiral muy sutil alrededor del centro
        angle = math.atan2(v, u)
        spiral = math.sin(angle * 3.0 + dist_from_center * 5.0 - t * 0.5)
        vortex_intensity = spiral * 0.03 * (1.0 - dist_from_center)  # Más sutil en el centro
        
        # GRADIENTE DE PROFUNDIDAD: Más oscuro hacia los bordes
        edge_darkening = 1.0 - (dist_from_center * 0.3)
        edge_darkening = max(0.7, edge_darkening)  # No demasiado oscuro
        
        # COMBINAR TODOS LOS EFECTOS
        total_intensity = (base_intensity + nebula_intensity + vortex_intensity) * edge_darkening + star_intensity
        
        # PALETA DE COLORES CÓSMICA SUTIL
        # Azules profundos con toques violeta y cyan
        r = total_intensity * 0.4 + star_intensity * 0.8  # Estrellas más blancas
        g = total_intensity * 0.6 + star_intensity * 0.9  
        b = total_intensity * 1.0 + star_intensity * 1.0  # Dominante azul
        
        # Agregar un toque de color místico cerca del centro (donde está el ritual)
        if dist_from_center < 0.5:
            mystical_glow = (0.5 - dist_from_center) * 0.15
            r += mystical_glow * 0.8  # Toque dorado muy sutil
            g += mystical_glow * 0.6
        
        # Clamp valores
        return (min(1.0, max(0.0, r)), min(1.0, max(0.0, g)), min(1.0, max(0.0, b)))

# Crear sistema de fondo cósmico
cosmic_bg = CosmicBackgroundSystem(rend)

# ===============================================
# SISTEMA DE AUREOLA BRILLANTE CON PHONG SHADER
# ===============================================

class HaloSystem:
    def __init__(self, renderer):
        self.renderer = renderer
        self.halo_vertices = []
        self.halo_triangles = []
        self.halo_normals = []  # Para el shader Phong
        self.create_halo_geometry()
        
    def create_halo_geometry(self):
        """Crear geometría de anillo para la aureola"""
        segments = 24  
        inner_radius = 0.5  
        outer_radius = 0.7  
        thickness = 0.03    
        
        # Crear vértices del anillo y sus normales
        for i in range(segments):
            angle = (i / segments) * 2 * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Vértices exteriores (arriba)
            self.halo_vertices.append((outer_radius * cos_a, thickness, outer_radius * sin_a))
            self.halo_normals.append((0, 1, 0))  # Normal hacia arriba
            
            # Vértices interiores (arriba)
            self.halo_vertices.append((inner_radius * cos_a, thickness, inner_radius * sin_a))
            self.halo_normals.append((0, 1, 0))
            
            # Vértices exteriores (abajo)
            self.halo_vertices.append((outer_radius * cos_a, -thickness, outer_radius * sin_a))
            self.halo_normals.append((0, -1, 0))  # Normal hacia abajo
            
            # Vértices interiores (abajo)
            self.halo_vertices.append((inner_radius * cos_a, -thickness, inner_radius * sin_a))
            self.halo_normals.append((0, -1, 0))
        
        # Crear triángulos del anillo
        for i in range(segments):
            next_i = (i + 1) % segments
            
            # Índices de vértices
            base = i * 4
            next_base = next_i * 4
            
            # Cara superior del anillo
            self.halo_triangles.append({
                'v': (base, base + 1, next_base),
                'vt': (-1, -1, -1),
                'vn': (base, base + 1, next_base),  # Usar normales calculadas
                'mat': None
            })
            self.halo_triangles.append({
                'v': (next_base, base + 1, next_base + 1),
                'vt': (-1, -1, -1),
                'vn': (next_base, base + 1, next_base + 1),
                'mat': None
            })
            
            # Cara inferior del anillo
            self.halo_triangles.append({
                'v': (base + 2, next_base + 2, base + 3),
                'vt': (-1, -1, -1),
                'vn': (base + 2, next_base + 2, base + 3),
                'mat': None
            })
            self.halo_triangles.append({
                'v': (next_base + 2, next_base + 3, base + 3),
                'vt': (-1, -1, -1),
                'vn': (next_base + 2, next_base + 3, base + 3),
                'mat': None
            })
    
    def update_and_render(self, model1_transform, frame_count):
        """Actualizar posición de la aureola y renderizarla"""
        if not self.halo_vertices:
            return
            
        # Calcular posición de la cabeza del modelo1
        head_offset_y = 1.5  
        halo_float_height = 0.3  
        
        # Posición base de la aureola
        halo_y = levitateY + head_offset_y + halo_float_height
        
        # Animación sutil de flotación
        float_animation = math.sin(frame_count * 0.02) * 0.05  
        rotation_animation = frame_count * 0.008  
        
        # Matriz de transformación de la aureola
        halo_pos = (0, halo_y + float_animation, 0)
        halo_transform = matmul(
            translate(*halo_pos),
            rotate_y(rotation_animation)
        )
        
        # Renderizar cada triángulo de la aureola
        for tri in self.halo_triangles:
            self.render_halo_triangle(tri, halo_transform, frame_count)
    
    def render_halo_triangle(self, tri, transform, frame_count):
        """Renderizar un triángulo de la aureola con shader Phong"""
        v_ids = tri['v']
        vn_ids = tri['vn']
        
        # Transformar vértices
        p0 = self.renderer._transform_vertex_halo(self.halo_vertices[v_ids[0]], transform)
        p1 = self.renderer._transform_vertex_halo(self.halo_vertices[v_ids[1]], transform)
        p2 = self.renderer._transform_vertex_halo(self.halo_vertices[v_ids[2]], transform)
        
        if (p0 is None) or (p1 is None) or (p2 is None):
            return
            
        (x0,y0,z0) = p0
        (x1,y1,z1) = p1
        (x2,y2,z2) = p2

        # Obtener normales
        n0 = self.halo_normals[vn_ids[0]] if vn_ids[0] >= 0 else (0,1,0)
        n1 = self.halo_normals[vn_ids[1]] if vn_ids[1] >= 0 else (0,1,0)
        n2 = self.halo_normals[vn_ids[2]] if vn_ids[2] >= 0 else (0,1,0)

        min_x = max(0, min(x0,x1,x2))
        max_x = min(self.renderer.width-1, max(x0,x1,x2))
        min_y = max(0, min(y0,y1,y2))
        max_y = min(self.renderer.height-1, max(y0,y1,y2))

        for py in range(min_y, max_y+1):
            for px in range(min_x, max_x+1):
                bc = self.renderer._barycentric(px,py,(x0,y0),(x1,y1),(x2,y2))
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
                if depth >= self.renderer.zbuffer[py][px]:
                    continue

                # Interpolar normal
                Nx = n0[0]*a + n1[0]*b + n2[0]*c
                Ny = n0[1]*a + n1[1]*b + n2[1]*c
                Nz = n0[2]*a + n1[2]*b + n2[2]*c
                interpolated_normal = vec_norm((Nx, Ny, Nz))

                # Usar shader Phong para la aureola
                color = self.halo_phong_shader(px, py, frame_count, interpolated_normal, (a,b,c))
                
                # Blend aditivo para efecto de brillo
                current_color = self.renderer.framebuffer[py][px]
                blended_color = (
                    min(1.0, current_color[0] + color[0] * 0.6),
                    min(1.0, current_color[1] + color[1] * 0.6),
                    min(1.0, current_color[2] + color[2] * 0.6)
                )
                
                self.renderer.framebuffer[py][px] = blended_color
                self.renderer.zbuffer[py][px] = depth
    
    def halo_phong_shader(self, x, y, frame, normal, bary):
        """Shader Phong para la aureola con color dorado brillante"""
        t = frame / 60.0
        a, b, c = bary
        
        # Color dorado base
        base_color = (1.0, 0.9, 0.3)  # Dorado
        
        # Direcciones para el modelo de iluminación
        view_dir = (0, 0, 1)  # Dirección hacia la cámara
        light_dir = (-0.2, -1.0, -0.4)  # Misma luz que el resto de la escena
        
        # Aplicar shader Phong del renderer
        phong_color = self.renderer.shader_phong(
            base_color, 
            normal, 
            view_dir, 
            light_dir, 
            shininess=64.0  # Alta brillantez para efecto metálico
        )
        
        # Efectos adicionales para la aureola
        # Pulsación de brillo
        pulse = 0.8 + 0.2 * math.sin(t * 2.5)
        
        # Ondas de energía más sutiles
        wave1 = 0.9 + 0.1 * math.sin(x * 0.05 + t * 3.0)
        wave2 = 0.9 + 0.1 * math.sin(y * 0.05 + t * 2.5)
        
        # Combinar efectos
        final_color = [
            phong_color[0] * pulse * wave1,
            phong_color[1] * pulse * wave2,
            phong_color[2] * pulse * ((wave1 + wave2) * 0.5)
        ]
        
        # Clamp valores
        return (min(1.0, final_color[0]), min(1.0, final_color[1]), min(1.0, final_color[2]))

# Crear sistema de aureola
halo_system = HaloSystem(rend)

# Agregar métodos auxiliares al renderer para la aureola y el fondo
def _transform_vertex_halo(self, v, transform):
    """Transformar vértice de la aureola (método auxiliar)"""
    x,y,z = v
    # Model transform
    M = transform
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
    ndc_z = cz / cw

    sx = int( (ndc_x*0.5 + 0.5) * (self.width-1) )
    sy = int( (1 - (ndc_y*0.5 + 0.5)) * (self.height-1) )
    return (sx, sy, ndc_z)

def _transform_vertex_background(self, v):
    """Transformar vértice del fondo (sin model transform)"""
    x,y,z = v

    # View (directamente world space)
    VM = self.view_matrix
    rx = VM[0][0]*x + VM[0][1]*y + VM[0][2]*z + VM[0][3]
    ry = VM[1][0]*x + VM[1][1]*y + VM[1][2]*z + VM[1][3]
    rz = VM[2][0]*x + VM[2][1]*y + VM[2][2]*z + VM[2][3]
    rw = VM[3][0]*x + VM[3][1]*y + VM[3][2]*z + VM[3][3]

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
    ndc_z = cz / cw

    sx = int( (ndc_x*0.5 + 0.5) * (self.width-1) )
    sy = int( (1 - (ndc_y*0.5 + 0.5)) * (self.height-1) )
    return (sx, sy, ndc_z)

# Añadir métodos al renderer
rend._transform_vertex_halo = _transform_vertex_halo.__get__(rend, Renderer)
rend._transform_vertex_background = _transform_vertex_background.__get__(rend, Renderer)

rend.models = models

# CÁMARAS OPTIMIZADAS PARA LA NUEVA CONFIGURACIÓN
def set_medium():
    # Vista principal optimizada para mostrar bien model2 y model4
    rend.set_camera((0, 3.0, 10.5), center_target, (0,1,0))

def set_low():
    # Vista desde abajo para apreciar la levitación y todos los modelos
    rend.set_camera((0, 1.0, 9.5), center_target, (0,1,0))

def set_high():
    # Vista desde arriba ajustada
    rend.set_camera((0, 6.5, 10.0), center_target, (0,1,0))

def set_dutch():
    # Vista inclinada
    roll = math.radians(25)
    up = (math.sin(roll), math.cos(roll), 0)
    rend.set_camera((0, 3.0, 10.5), center_target, up)

def set_top():
    # Vista cenital
    eye = (0, 16.0, 0.01)
    rend.set_camera(eye, center_target, (0,0,1))

def set_closeup():
    # Vista close-up de model1
    eye = (0, levitateY * 0.9, 4.5)
    target = (0, levitateY, 0)
    rend.set_camera(eye, target, (0,1,0))

def set_worship_view():
    # Vista desde el nivel de los adoradores
    eye = (1.5, 0.2, 3.5)
    target = (0, levitateY, 0)
    rend.set_camera(eye, target, (0,1,0))

def set_halo_view():
    # Vista centrada en la aureola
    eye = (0, levitateY + 1.0, 6.0)
    target = (0, levitateY + 1.5, 0)
    rend.set_camera(eye, target, (0,1,0))

def set_behind_view():
    # Vista desde atrás 
    eye = (0, 3.0, -9.0)
    target = center_target
    rend.set_camera(eye, target, (0,1,0))

def set_model2_focus():
    # Vista enfocada en model2 (ahora XRay shader)
    eye = (-7.0, 2.0, 1.0)
    target = pos2
    rend.set_camera(eye, target, (0,1,0))

def set_model3_focus():
    # Vista enfocada en model3 (ahora Hologram shader)
    eye = (-7.0, 2.0, 1.0)
    target = pos3
    rend.set_camera(eye, target, (0,1,0))

def set_model4_focus():
    # Vista enfocada en model4 (ahora Water shader)
    eye = (7.0, 2.0, 1.0)
    target = pos4
    rend.set_camera(eye, target, (0,1,0))

def set_triangular_view():
    # Nueva vista que muestra la formación triangular perfecta
    eye = (0, 4.0, 8.0)
    target = (0, 1.5, 0)
    rend.set_camera(eye, target, (0,1,0))

# Cámara inicial
set_medium()

print("=== ESCENA RITUAL - SHADERS INTERCAMBIADOS ===")
print("Controles:")
print("1: Medium | 2: Low | 3: High | 4: Dutch | 5: Top")
print("6: Close-up | 7: Worship | 8: Halo | 9: Behind")
print("Q: Model2 Focus | W: Model3 Focus | E: Model4 Focus | T: Triangular View")
print("F5: Toggle shader combinado (model1) | ENTER: Guardar BMP | ESC: Salir")
print(f"Resolución: {WIDTH}x{HEIGHT}")
print("🎨 NUEVA CONFIGURACIÓN DE SHADERS:")
print("- Model1 (centro flotante): COMBINACIÓN de todos los shaders")
print("- Model2 (frente-izq): XRAY shader (era Hologram)")
print("- Model3 (atrás-izq): HOLOGRAM shader (era XRay)")
print("- Model4 (frente-der): WATER shader (mantiene el mismo)")
print("\n✨ Vistas actualizadas:")
print("- Model2 Focus (tecla Q): Para apreciar el shader XRay")
print("- Model3 Focus (tecla W): Para apreciar el shader Hologram")
print("- Model4 Focus (tecla E): Para apreciar el shader Water")
print("- Triangular View (tecla T): Formación triangular perfecta")

# Mostrar coordenadas finales optimizadas
print(f"\nPosiciones finales con NUEVOS SHADERS:")
print(f"- Model1 (centro flotante): {pos1} - COMBINED SHADER")
print(f"- Model2 (frente-izq): ({pos2[0]:.1f}, {pos2[1]:.1f}, {pos2[2]:.1f}) - XRAY SHADER")
print(f"- Model3 (atrás-izq): ({pos3[0]:.1f}, {pos3[1]:.1f}, {pos3[2]:.1f}) - HOLOGRAM SHADER")  
print(f"- Model4 (frente-der): ({pos4[0]:.1f}, {pos4[1]:.1f}, {pos4[2]:.1f}) - WATER SHADER")

combined_enabled = True

running = True
while running:
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                running = False
            elif e.key == pygame.K_1:
                set_medium()
                print("[CAMERA] Vista medium - Optimizada para visibilidad")
            elif e.key == pygame.K_2:
                set_low()
                print("[CAMERA] Vista low - Desde abajo")
            elif e.key == pygame.K_3:
                set_high()
                print("[CAMERA] Vista high - Desde arriba")
            elif e.key == pygame.K_4:
                set_dutch()
                print("[CAMERA] Vista dutch - Inclinada")
            elif e.key == pygame.K_5:
                set_top()
                print("[CAMERA] Vista top - Cenital")
            elif e.key == pygame.K_6:
                set_closeup()
                print("[CAMERA] Vista close-up - Model1 con shader combinado")
            elif e.key == pygame.K_7:
                set_worship_view()
                print("[CAMERA] Vista worship - Adoración")
            elif e.key == pygame.K_8:
                set_halo_view()
                print("[CAMERA] Vista halo - Aureola dorada")
            elif e.key == pygame.K_9:
                set_behind_view()
                print("[CAMERA] Vista behind - Desde atrás")
            elif e.key == pygame.K_q:
                set_model2_focus()
                print("[CAMERA] Vista Model2 Focus - Shader XRay visible")
            elif e.key == pygame.K_w:
                set_model3_focus()
                print("[CAMERA] Vista Model3 Focus - Shader Hologram visible")
            elif e.key == pygame.K_e:
                set_model4_focus()
                print("[CAMERA] Vista Model4 Focus - Shader Water visible")
            elif e.key == pygame.K_t:
                set_triangular_view()
                print("[CAMERA] Vista Triangular - Formación perfecta")
            elif e.key == pygame.K_F5:
                combined_enabled = not combined_enabled
                if model1:
                    model1.combined_shader = combined_enabled
                print(f"[INFO] Shader combinado {'ON' if combined_enabled else 'OFF'} para model1")
            elif e.key == pygame.K_RETURN:
                filename = f"ritual_scene_{WIDTH}x{HEIGHT}_shaders_swapped.bmp"
                rend.save_bmp(filename)
                print(f"[SAVE] Guardado como {filename}")

    rend.glClear((0,0,0))
    
    # ORDEN DE RENDERIZADO:
    # 1. Fondo cósmico (primero, más lejano)
    cosmic_bg.render_background(rend.frame_count)
    
    # 2. Modelos principales
    rend.glRender()
    
    # 3. Aureola (último, para blend aditivo)
    if model1:
        halo_system.update_and_render(model1.transform, rend.frame_count)
    
    rend.present()
    pygame.display.flip()
    clock.tick(60)

pygame.quit()