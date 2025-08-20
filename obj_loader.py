import os
from model import Model

class OBJLoader:
    """
    Loader de OBJ + MTL con soporte para:
    - v, vt, vn
    - usemtl
    - mtllib
    - Polígonos triangulados en fan
    - map_Kd (difusa)
    - map_Bump / bump / map_Kn / norm (normal map)
    """

    NORMAL_KEYS = ("map_Bump", "bump", "map_Kn", "norm")

    def __init__(self):
        pass

    def load(self, obj_path):
        base_dir = os.path.dirname(obj_path)
        model_name = os.path.basename(obj_path)
        model = Model(name=model_name)

        current_material = None
        materials_info = {}  # name -> { 'diffuse': path or None, 'normal': path or None }

        def ensure_material(name):
            if name not in materials_info:
                materials_info[name] = {'diffuse': None, 'normal': None}

        with open(obj_path,'r',encoding='utf-8',errors='ignore') as f:
            for line in f:
                line=line.strip()
                if not line or line.startswith('#'): continue
                if line.startswith('mtllib'):
                    parts = line.split()
                    if len(parts)>=2:
                        mtl_file = os.path.join(base_dir, parts[1])
                        self._parse_mtl(mtl_file, materials_info)
                elif line.startswith('usemtl'):
                    parts = line.split()
                    if len(parts)>=2:
                        current_material = parts[1]
                        ensure_material(current_material)
                elif line.startswith('v '):
                    _,x,y,z = line.split()[:4]
                    model.vertices.append( (float(x), float(y), float(z)) )
                elif line.startswith('vt '):
                    parts = line.split()
                    if len(parts)>=3:
                        u = float(parts[1]); v = float(parts[2])
                        model.texcoords.append( (u,v) )
                elif line.startswith('vn '):
                    parts = line.split()
                    if len(parts)>=4:
                        nx=float(parts[1]); ny=float(parts[2]); nz=float(parts[3])
                        model.normals.append( (nx,ny,nz) )
                elif line.startswith('f '):
                    # soporta v/vt/vn o v//vn o v/vt
                    tokens = line.split()[1:]
                    face_indices=[]
                    for t in tokens:
                        comps = t.split('/')
                        v_i = int(comps[0]) -1
                        vt_i = int(comps[1])-1 if len(comps)>1 and comps[1] else -1
                        vn_i = int(comps[2])-1 if len(comps)>2 and comps[2] else -1
                        face_indices.append( (v_i, vt_i, vn_i) )
                    # triangulación en fan
                    for i in range(1, len(face_indices)-1):
                        tri = [face_indices[0], face_indices[i], face_indices[i+1]]
                        model.triangles.append({
                            'v': (tri[0][0], tri[1][0], tri[2][0]),
                            'vt':(tri[0][1], tri[1][1], tri[2][1]),
                            'vn':(tri[0][2], tri[1][2], tri[2][2]),
                            'mat': current_material
                        })

        # Cargar texturas de materiales
        for mname, info in materials_info.items():
            model.load_material_texture(mname,
                                        diffuse_path=info['diffuse'],
                                        normal_path=info['normal'])

        # Centrar/escala y tangentes
        model.center_and_scale()
        model.compute_tangents()
        return model

    def _parse_mtl(self, mtl_path, materials_info):
        if not os.path.exists(mtl_path):
            print(f"[WARN] MTL no encontrado: {mtl_path}")
            return
        current = None
        base_dir = os.path.dirname(mtl_path)
        with open(mtl_path,'r',encoding='utf-8',errors='ignore') as f:
            for line in f:
                line=line.strip()
                if not line or line.startswith('#'): continue
                if line.startswith('newmtl'):
                    parts = line.split()
                    if len(parts)>=2:
                        current = parts[1]
                        if current not in materials_info:
                            materials_info[current] = {'diffuse': None, 'normal': None}
                elif line.startswith('map_Kd') and current:
                    parts = line.split()
                    tex = parts[1]
                    materials_info[current]['diffuse'] = os.path.join(base_dir, tex)
                else:
                    # Normal map keys
                    for nk in self.NORMAL_KEYS:
                        if line.startswith(nk) and current:
                            parts = line.split()
                            tex = parts[-1]
                            materials_info[current]['normal'] = os.path.join(base_dir, tex)
                            break