import pygame, os, math
from gl import Renderer
from obj_loader import OBJLoader
from model import rotate_y, rotate_x, translate, matmul, scale_matrix

# --------------------------------------------------
# Config ventana
# --------------------------------------------------
WIDTH, HEIGHT = 800, 600
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
pygame.display.set_caption("Ritual Scene - ZBuffer / NormalMap / Orbit Cam")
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

# Reutiliza model.obj si no hay específicos
model1 = try_load(["model1.obj", "model.obj"])
model2 = try_load(["model2.obj", "model.obj"])
model3 = try_load(["model3.obj", "model.obj"])
model4 = try_load(["model4.obj", "model.obj"])
models = [m for m in [model1, model2, model3, model4] if m]

if not models:
    print("No se cargó ningún modelo. Revisa nombres y ubicación.")
    pygame.quit()
    raise SystemExit

# Roles / shaders
if model1: model1.composite = True
for m in [model2, model3, model4]:
    if m: m.shader_id = 3  # Noise

# Escalado central
central_scale = 1.2
if model1:
    model1.transform = matmul(scale_matrix(central_scale,central_scale,central_scale), model1.transform)

# Posiciones
levitateY = 1.5
R = 2.5
a2 = math.radians(30)
a3 = math.radians(60)
a4 = math.radians(-40)

pos1 = (0, levitateY, 0)
pos2 = (-R*math.sin(a2), 0, R*math.cos(a2))
pos3 = (-R*math.sin(a3), 0, R*math.cos(a3))
pos4 = ( R*math.sin(-a4),0, R*math.cos(-a4))

def build_transform(position, yaw, pitch=0):
    T = translate(*position)
    Ry = rotate_y(yaw)
    Rx = rotate_x(pitch)
    return matmul(T, matmul(Ry, Rx))

def look_yaw(position, target):
    dx = target[0] - position[0]
    dz = target[2] - position[2]
    return math.atan2(dx, dz)

pitch_reverence = math.radians(-12)

if model1:
    model1.transform = matmul(translate(*pos1), model1.transform)
if model2:
    yaw2 = look_yaw(pos2, (0,levitateY,0))
    model2.transform = build_transform(pos2, yaw2, pitch_reverence)
if model3:
    yaw3 = look_yaw(pos3, (0,levitateY,0))
    model3.transform = build_transform(pos3, yaw3, pitch_reverence)
if model4:
    yaw4 = look_yaw(pos4, (0,levitateY,0))
    model4.transform = build_transform(pos4, yaw4, pitch_reverence)

rend.models = models

# --------------------------------------------------
# Cámara Orbital Interactiva
# --------------------------------------------------
# Estado de la cámara orbital
orbit_enabled = True
# Yaw/Pitch objetivo (radianes)
orbit_yaw_target = math.radians(35)
orbit_pitch_target = math.radians(10)
# Yaw/Pitch actuales (para suavizado)
orbit_yaw = orbit_yaw_target
orbit_pitch = orbit_pitch_target
# Radio (distancia) y su objetivo (para zoom suave)
orbit_radius_target = 6.0
orbit_radius = orbit_radius_target
orbit_radius_min = 2.5
orbit_radius_max = 12.0

# Sensibilidades
MOUSE_SENS = 0.015      # sensibilidad de rotación
ZOOM_SENS = 0.8         # porcentaje por notch de scroll
SMOOTH = 0.18           # factor de suavizado (0 instantáneo, ~0.15-0.2 agradable)

# Centro de interés
target_point = (0, levitateY * 0.6, 0)

dragging = False
last_mouse_pos = (0,0)

def clamp(x, mn, mx):
    return mn if x < mn else mx if x > mx else x

def update_orbit_camera():
    global orbit_yaw, orbit_pitch, orbit_radius
    # Lerp suave hacia los objetivos
    orbit_yaw   += (orbit_yaw_target   - orbit_yaw) * SMOOTH
    orbit_pitch += (orbit_pitch_target - orbit_pitch) * SMOOTH
    orbit_radius+= (orbit_radius_target- orbit_radius) * SMOOTH

    # Calcula posición
    cy = math.sin(orbit_pitch)
    planar = math.cos(orbit_pitch)
    cam_x = orbit_radius * math.sin(orbit_yaw) * planar
    cam_z = orbit_radius * math.cos(orbit_yaw) * planar
    cam_y = orbit_radius * cy + 0.2  # ligera elevación base

    rend.set_camera(
        (cam_x, cam_y, cam_z),
        target_point,
        (0,1,0)
    )

def set_preset_medium():
    global orbit_enabled
    orbit_enabled = False
    rend.set_camera((0,0,6.0), target_point, (0,1,0))

def set_preset_low():
    global orbit_enabled
    orbit_enabled = False
    rend.set_camera((0,-1.2,5.5), target_point, (0,1,0))

def set_preset_high():
    global orbit_enabled
    orbit_enabled = False
    rend.set_camera((0,2.0,5.5), target_point, (0,1,0))

def set_preset_dutch():
    global orbit_enabled
    orbit_enabled = False
    roll = math.radians(25)
    up = (math.sin(roll), math.cos(roll), 0)
    rend.set_camera((0,0,6.0), target_point, up)

def enable_orbit():
    global orbit_enabled
    orbit_enabled = True

# Inicial: orbital
update_orbit_camera()

print("Controles:")
print("Mouse: LMB arrastrar = orbitar | Rueda = zoom")
print("0 Orbit ON | 1 Medium | 2 Low | 3 High | 4 Dutch | ENTER guardar BMP | ESC salir")

running = True
while running:
    dt_ms = clock.tick(60)  # limit 60 FPS
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            running = False

        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                running = False
            elif e.key == pygame.K_0:
                enable_orbit()
            elif e.key == pygame.K_1:
                set_preset_medium()
            elif e.key == pygame.K_2:
                set_preset_low()
            elif e.key == pygame.K_3:
                set_preset_high()
            elif e.key == pygame.K_4:
                set_preset_dutch()
            elif e.key == pygame.K_RETURN:
                rend.save_bmp("ritual_scene_output.bmp")

        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:  # LMB
                dragging = True
                last_mouse_pos = e.pos
            elif e.button == 4:  # wheel up
                orbit_radius_target *= (1 - ZOOM_SENS*0.15)
                orbit_radius_target = clamp(orbit_radius_target, orbit_radius_min, orbit_radius_max)
            elif e.button == 5:  # wheel down
                orbit_radius_target *= (1 + ZOOM_SENS*0.15)
                orbit_radius_target = clamp(orbit_radius_target, orbit_radius_min, orbit_radius_max)

        elif e.type == pygame.MOUSEBUTTONUP:
            if e.button == 1:
                dragging = False

        elif e.type == pygame.MOUSEMOTION:
            if dragging and orbit_enabled:
                mx, my = e.pos
                lx, ly = last_mouse_pos
                dx = mx - lx
                dy = my - ly
                last_mouse_pos = (mx, my)

                orbit_yaw_target   += dx * MOUSE_SENS
                orbit_pitch_target -= dy * MOUSE_SENS  # invertir para sensación natural
                # Clamp pitch
                orbit_pitch_target = clamp(orbit_pitch_target, math.radians(-85), math.radians(85))

    # Actualizar cámara si orbital
    if orbit_enabled:
        update_orbit_camera()

    # Render
    rend.glClear((0,0,0))
    rend.glRender()
    rend.present()
    pygame.display.flip()

pygame.quit()