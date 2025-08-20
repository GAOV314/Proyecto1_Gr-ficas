import math

def dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def sub(a,b): return (a[0]-b[0],a[1]-b[1],a[2]-b[2])
def add(a,b): return (a[0]+b[0],a[1]+b[1],a[2]+b[2])
def muls(v,s): return (v[0]*s,v[1]*s,v[2]*s)
def length(v): return math.sqrt(dot(v,v))
def normalize(v):
    l = length(v)
    if l==0: return (0,0,0)
    return (v[0]/l,v[1]/l,v[2]/l)

def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],
            a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])

def mat4_identity():
    return [
        [1,0,0,0],
        [0,1,0,0],
        [0,0,1,0],
        [0,0,0,1],
    ]

def mat4_mul(a,b):
    out = [[0]*4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            out[i][j] = sum(a[i][k]*b[k][j] for k in range(4))
    return out

def translate(tx,ty,tz):
    m = mat4_identity()
    m[0][3]=tx; m[1][3]=ty; m[2][3]=tz
    return m

def scale(sx,sy,sz):
    m = mat4_identity()
    m[0][0]=sx; m[1][1]=sy; m[2][2]=sz
    return m

def rotate_y(angle_rad):
    c=math.cos(angle_rad); s=math.sin(angle_rad)
    return [
        [ c,0, s,0],
        [ 0,1, 0,0],
        [-s,0, c,0],
        [ 0,0, 0,1],
    ]

def rotate_x(angle_rad):
    c=math.cos(angle_rad); s=math.sin(angle_rad)
    return [
        [1,0,0,0],
        [0,c,-s,0],
        [0,s, c,0],
        [0,0,0,1],
    ]

def perspective(fov_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fov_deg)/2)
    m = [[0]*4 for _ in range(4)]
    m[0][0] = f/aspect
    m[1][1] = f
    m[2][2] = (far+near)/(near-far)
    m[2][3] = (2*far*near)/(near-far)
    m[3][2] = -1
    return m

def look_at(eye, target, up):
    f = normalize(sub(target,eye))
    r = normalize(cross(f, up))
    u = cross(r,f)
    m = mat4_identity()
    m[0][0]=r[0]; m[0][1]=r[1]; m[0][2]=r[2]
    m[1][0]=u[0]; m[1][1]=u[1]; m[1][2]=u[2]
    m[2][0]=-f[0];m[2][1]=-f[1];m[2][2]=-f[2]
    translate_part = translate(-eye[0], -eye[1], -eye[2])
    return mat4_mul(m, translate_part)

def transform_vec3(m, v):
    x,y,z = v
    rx = m[0][0]*x + m[0][1]*y + m[0][2]*z + m[0][3]
    ry = m[1][0]*x + m[1][1]*y + m[1][2]*z + m[1][3]
    rz = m[2][0]*x + m[2][1]*y + m[2][2]*z + m[2][3]
    rw = m[3][0]*x + m[3][1]*y + m[3][2]*z + m[3][3]
    return (rx,ry,rz,rw if rw!=0 else 1.0)