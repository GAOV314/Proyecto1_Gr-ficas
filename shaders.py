import math

def clamp01(x): return max(0.0, min(1.0, x))

def vec_dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def vec_norm(v):
    l = math.sqrt(vec_dot(v,v))
    if l==0: return (0,0,0)
    return (v[0]/l, v[1]/l, v[2]/l)

class Shaders:
    def __init__(self):
        # Luz direccional (espacio cámara aproximado)
        self.light_dir = vec_norm((-0.2,-1.0,-0.4))

    def hologram(self, base_color, t, x,y):
        c = list(base_color)
        scan = 0.5 + 0.5*math.sin( (y*0.15) + t*8.0 )
        flicker = 0.85 + 0.15*math.sin(t*25.0 + x*0.05)
        c[0] *= 0.4
        c[1] = clamp01(c[1]*1.2 + 0.2)
        c[2] = clamp01(c[2]*1.4 + 0.3)
        c = [clamp01(ci * (0.6+0.4*scan) * flicker) for ci in c]
        return c

    def xray(self, base_color, bary, z):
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

    def water(self, base_color, u,v, t):
        r,g,b = base_color
        wave = 0.5+0.5*math.sin((u+v)*10 + t*4)
        tint = (0.2,0.45,0.8)
        return [
            clamp01(r*0.6 + tint[0]*wave*0.4),
            clamp01(g*0.6 + tint[1]*wave*0.4),
            clamp01(b*0.6 + tint[2]*wave*0.4),
        ]

    def noise(self, base_color, x,y, frame):
        n = math.sin((x*12.9898 + y*78.233 + frame*0.9))*43758.5453
        n -= math.floor(n)
        strength = 0.4
        return [
            base_color[0]*(1-strength) + n*strength,
            base_color[1]*(1-strength) + n*strength,
            base_color[2]*(1-strength) + n*strength,
        ]

    def apply_lighting(self, color, normal):
        ndl = max(0.0, vec_dot(vec_norm(normal), self.light_dir))
        ambient = 0.35
        diff = ndl * 0.65
        return [clamp01(c*(ambient+diff)) for c in color]

    def composite_all(self, base_color, u,v, x,y, z, bary, t, frame, normal):
        # Fases
        holo = self.hologram(base_color, t, x,y)
        water = self.water(base_color, u,v, t)
        xray = self.xray(base_color, bary, z)
        noise_col = self.noise(base_color, x,y, frame)

        def lerp(a,b,w): return [a[i]*(1-w)+b[i]*w for i in range(3)]
        c_hw = lerp(holo, water, 0.5)
        c_hwx = lerp(c_hw, xray, 0.6)

        flicker = 0.85 + 0.15*math.sin(t*6.0)
        c_f = [clamp01(ci * flicker) for ci in c_hwx]

        # Overlay noise
        noise_strength = 0.25
        noise_tint = (0.6,0.9,1.0)
        c_final = [
            clamp01(c_f[0]*(1-noise_strength) + noise_col[0]*noise_strength*noise_tint[0]),
            clamp01(c_f[1]*(1-noise_strength) + noise_col[1]*noise_strength*noise_tint[1]),
            clamp01(c_f[2]*(1-noise_strength) + noise_col[2]*noise_strength*noise_tint[2]),
        ]

        # Lighting con normal (difuso + ambiente)
        lit = self.apply_lighting(c_final, normal)
        return lit