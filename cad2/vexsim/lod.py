"""Görüntü için hafifletilmiş mesh'ler (LOD). Fizik etkilenmez: yalnız çarpışmasız, kütlesiz görüntü geom'larının
mesh'leri değişir; Arena değişimden sonra kütle/eylemsizlik aynı mı diye denetler.

Sadeleştirme `fast_simplification` paketiyle yapılır ve work/lod/ klasöründe önbelleklenir. Paket yoksa önbellekteki
dosyalar kullanılır; o da yoksa özgün mesh kalır. Kapatmak için: VEXSIM_LOD=0.
"""
import hashlib
import os
import struct

import numpy as np

from .yer import KOK, VERI

HAZIR = os.path.join(KOK, "work", "lod")          # programla gelen
CACHE = os.path.join(VERI, "onbellek") if VERI != KOK else HAZIR
MIN_FACES = 6000          # bundan küçük mesh'e dokunma
KEEP = 0.2                # kalan üçgen oranı (en az MIN_FACES)
SKIP = ("field_",)         # saha mesh'leri: düz zemindeki oluklar sadeleşince kırık parçalar görünüyor


def enabled():
    return os.environ.get("VEXSIM_LOD", "1") != "0"


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if 84 + 50 * n == len(data):
            rec = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)
            tri = rec["v"].astype(np.float64)
            return _index(tri)
    txt = data.decode("utf8", "ignore").split()
    pts = []
    for i, w in enumerate(txt):
        if w == "vertex":
            pts.append((float(txt[i + 1]), float(txt[i + 2]), float(txt[i + 3])))
    tri = np.array(pts, float).reshape(-1, 3, 3)
    return _index(tri)


def _index(tri):
    flat = tri.reshape(-1, 3)
    uniq, inv = np.unique(np.round(flat, 7), axis=0, return_inverse=True)
    return uniq, inv.reshape(-1, 3).astype(np.int64)


def write_stl(path, verts, faces):
    tri = verts[faces].astype(np.float32)
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(faces), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = nrm, tri
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(b"vexsim lod".ljust(80, b" "))
        f.write(struct.pack("<I", len(faces)))
        f.write(rec.tobytes())
    os.replace(tmp, path)


def lod_file(path, faces_now):
    """Sadeleştirilmiş dosyanın yolu (yoksa üretir). Üretilemiyorsa None."""
    with open(path, "rb") as f:                       # anahtar içerikten: klasör taşınınca ya da kurulunca da geçerli
        key = hashlib.sha1(f.read() + f"|{KEEP}|{MIN_FACES}".encode()).hexdigest()[:12]
    ad = f"{os.path.splitext(os.path.basename(path))[0]}_{key}.stl"
    for d in (HAZIR, CACHE):
        if os.path.exists(os.path.join(d, ad)):
            return os.path.join(d, ad)
    out = os.path.join(CACHE, ad)
    try:
        import fast_simplification
    except ImportError:
        return None
    v, f = read_stl(path)
    if len(f) <= MIN_FACES:
        return None
    target = max(MIN_FACES, int(len(f) * KEEP))
    v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_reduction=1 - target / len(f))
    if len(f2) == 0:
        return None
    os.makedirs(CACHE, exist_ok=True)
    write_stl(out, np.asarray(v2, float), np.asarray(f2, np.int64))
    return out


def apply(spec, model, meshdir):
    """Görüntü mesh'lerini hafif kopyalarıyla değiştir. Değişen mesh sayısını döndürür (0 = derleme gerekmez)."""
    if not enabled():
        return 0
    m = model
    collide = set()
    for g in range(m.ngeom):
        if m.geom_type[g] == 7 and (m.geom_contype[g] or m.geom_conaffinity[g]):
            collide.add(int(m.geom_dataid[g]))
    n = 0
    for sm in spec.meshes:
        try:
            mid = m.mesh(sm.name).id
        except KeyError:
            continue
        if mid in collide or int(m.mesh_facenum[mid]) <= MIN_FACES or not sm.file or sm.name.startswith(SKIP):
            continue
        path = sm.file if os.path.isabs(sm.file) else os.path.join(meshdir, sm.file)
        if not os.path.exists(path):
            continue
        out = lod_file(path, int(m.mesh_facenum[mid]))
        if out:
            sm.file = out.replace(os.sep, "/")
            n += 1
    return n
