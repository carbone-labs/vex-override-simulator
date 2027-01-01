"""CAD okuma: STEP ya da STL -> parca listesi (ayrı süreçte çalışır; OCP belleği uygulamayı şişirmez).

    python -m vexsim.kayit.cad cikti.npz dosya.step
    python -m vexsim.kayit.cad cikti.npz sase.stl teker1.stl ...      # STL: her dosya bir parça, birim mm

Çıktı (npz): bicim i -> v{i} (N,3 mm), f{i} (M,3), hacim[i] (mm3), olcu[i] (alt/üst köşe), yaricap[i] (x, y, z eksenine göre); parca k -> bicim_no[k], T[k] (4x4, mm), ad[k].
İlerleme standart çıktıya "ILERLEME <yüzde> <metin>" satırlarıyla yazılır.
"""
import os
import re
import sys

import numpy as np


def ilerleme(y, t):
    print(f"ILERLEME {int(y)} {t}", flush=True)


def _hacim(v, f):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    return abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6)


def stl_oku(path):
    raw = open(path, "rb").read()
    n = int(np.frombuffer(raw[80:84], "<u4")[0]) if len(raw) >= 84 else -1
    if n > 0 and len(raw) == 84 + 50 * n:
        d = np.frombuffer(raw[84:], np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
        t = d["v"].reshape(-1, 3).astype(float)
    else:
        try:
            t = np.array([[float(x) for x in s.split()[1:4]] for s in raw.decode("ascii").splitlines() if s.strip().startswith("vertex")])
        except (UnicodeDecodeError, ValueError):
            raise ValueError(f"{os.path.basename(path)}: STL okunamadı (dosya bozuk olabilir)") from None
    if len(t) < 3 or len(t) % 3 or not np.isfinite(t).all():
        raise ValueError(f"{os.path.basename(path)}: STL içinde üçgen yok ya da dosya bozuk")
    v, inv = np.unique(t.round(4), axis=0, return_inverse=True)
    return v, inv.reshape(-1, 3)


def step_oku(path):
    """Montaj ağacını gez: her benzersiz biçim bir kez ağlanır, her kopya kendi dönüşümüyle yazılır."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDF import TDF_Label, TDF_Tool
    try:
        from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence      # OCP 8
    except ImportError:
        from OCP.TDF import TDF_LabelSequence
    from OCP.TCollection import TCollection_AsciiString
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
    cast = getattr(TopoDS, "Face_s", None) or TopoDS.Face
    ilerleme(2, "STEP okunuyor")
    r = STEPCAFControl_Reader()
    r.SetNameMode(True)
    r.SetColorMode(False)
    r.SetLayerMode(False)
    if r.ReadFile(path) != IFSelect_RetDone:
        raise ValueError("STEP dosyası okunamadı (bozuk ya da STEP değil)")
    ilerleme(30, "montaj kuruluyor")
    doc = TDocStd_Document(TCollection_ExtendedString("robot"))
    if not r.Transfer(doc):
        raise ValueError("STEP içindeki montaj kurulamadı")
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    sekil, sira, parca = {}, [], []

    def isim(lab):
        n = TDataStd_Name()
        return n.Get().ToExtString() if lab.FindAttribute(TDataStd_Name.GetID_s(), n) else ""

    def giris(lab):
        s = TCollection_AsciiString()
        TDF_Tool.Entry_s(lab, s)
        return s.ToCString()

    def gez(lab, loc, ad):
        if XCAFDoc_ShapeTool.IsReference_s(lab):
            ref = TDF_Label()
            XCAFDoc_ShapeTool.GetReferredShape_s(lab, ref)
            adlar = [n for n in (isim(ref), isim(lab), ad) if re.search(r"[^\W\d_]{2}", n) and n not in ("COMPOUND", "SOLID", "SHELL")]      # Onshape ürün adını "0" yazabiliyor
            return gez(ref, loc.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(lab)), adlar[0] if adlar else "")
        if XCAFDoc_ShapeTool.IsAssembly_s(lab):
            cs = TDF_LabelSequence()
            XCAFDoc_ShapeTool.GetComponents_s(lab, cs)
            for i in range(1, cs.Length() + 1):
                gez(cs.Value(i), loc, ad)
            return
        k = giris(lab)
        if k not in sekil:
            sekil[k] = len(sira)
            sira.append(XCAFDoc_ShapeTool.GetShape_s(lab))
        t = loc.Transformation()
        T = np.eye(4)
        T[:3] = [[t.Value(i, j) for j in range(1, 5)] for i in range(1, 4)]
        parca.append((sekil[k], T, re.sub(r"[\u200e\u200f]", "", ad or isim(lab)).strip() or f"parça {len(parca) + 1}"))

    kok = TDF_LabelSequence()
    st.GetFreeShapes(kok)
    for i in range(1, kok.Length() + 1):
        gez(kok.Value(i), TopLoc_Location(), "")
    B = []
    for si, sh in enumerate(sira):
        ilerleme(35 + 60 * si / max(1, len(sira)), f"parça {si + 1}/{len(sira)}")
        BRepMesh_IncrementalMesh(sh, .4, False, .6, True)
        V, F, n = [], [], 0
        e = TopExp_Explorer(sh, TopAbs_FACE)
        while e.More():
            fc = cast(e.Current())
            e.Next()
            loc = TopLoc_Location()
            t = BRep_Tool.Triangulation_s(fc, loc)
            if t is None:
                continue
            tr = loc.Transformation()
            pts = np.array([[p.X(), p.Y(), p.Z()] for p in (t.Node(k).Transformed(tr) for k in range(1, t.NbNodes() + 1))])
            tri = np.array([t.Triangle(k).Get() for k in range(1, t.NbTriangles() + 1)]) - 1
            V.append(pts)
            F.append((tri[:, ::-1] if fc.Orientation() == TopAbs_REVERSED else tri) + n)
            n += len(pts)
        if not V:
            B.append((np.zeros((0, 3)), np.zeros((0, 3), int), 0.0))
            continue
        V, F = np.concatenate(V), np.concatenate(F)
        B.append((V, F, _hacim(V, F)))                   # OCP'nin kesin hacmi ayrıntılı motorda saniyeler sürüyor
    return B, parca


def _sadelestir(v, f, hedef):
    """Görüntü ağını küçült (biçim ve sınır kutusu korunur). Köşeler önce birleştirilir."""
    v, inv = np.unique(np.asarray(v, float).round(3), axis=0, return_inverse=True)
    f = inv.reshape(-1)[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    if len(f) > hedef * 1.1:
        try:
            import fast_simplification as fs
        except ImportError:
            return v, f
        for agg in (5, 8, 10):
            if len(f) > hedef * 1.2:
                v, f = fs.simplify(v.astype("f4"), f.astype("i4"), target_reduction=1 - hedef / len(f), agg=agg)
    return v, f


def hafiflet(B, parca, butce=350_000):
    """Toplam üçgen (kopyalar dahil) bütçeyi aşıyorsa en ayrıntılı biçimlere ortak bir üst sınır koy."""
    adet = np.bincount([p[0] for p in parca], minlength=len(B))
    yuz = np.array([len(b[1]) for b in B])
    lo, hi = 200, max(200, int(yuz.max()))
    while lo < hi:
        o = (lo + hi + 1) // 2
        lo, hi = (o, hi) if (adet * np.minimum(yuz, o)).sum() <= butce else (lo, o - 1)
    out = []
    for i, (v, f, h) in enumerate(B):
        if i % 10 == 0:
            ilerleme(95, "görüntü sadeleştiriliyor")
        out.append((*_sadelestir(v, f, lo), h))
    return out


def cevir(cikti, dosyalar):
    uz = os.path.splitext(dosyalar[0])[1].lower()
    if uz in (".step", ".stp"):
        B, parca = step_oku(dosyalar[0])
    elif uz == ".stl":
        B, parca = [], []
        for i, p in enumerate(dosyalar):
            ilerleme(90 * i / len(dosyalar), os.path.basename(p))
            v, f = stl_oku(p)
            B.append((v, f, _hacim(v, f)))
            parca.append((i, np.eye(4), os.path.splitext(os.path.basename(p))[0]))
    else:
        raise ValueError(f"{uz}: yalnız STEP (.step, .stp) ve STL desteklenir")
    parca = [p for p in parca if len(B[p[0]][1])]
    if not parca:
        raise ValueError("Dosyada katı parça bulunamadı")
    olcu = np.array([[b[0].min(0), b[0].max(0)] if len(b[0]) else np.zeros((2, 3)) for b in B])      # sadeleştirmeden önceki sınırlar
    yaricap = np.array([[np.linalg.norm(np.delete(b[0] - o.mean(0), a, 1), axis=1).max() if len(b[0]) else 0. for a in range(3)]
                        for b, o in zip(B, olcu)])                 # her eksene göre en büyük yarıçap (yuvarlaklık denetimi)
    B = hafiflet(B, parca)
    parca = [p for p in parca if len(B[p[0]][1])]
    d = dict(bicim_no=np.array([p[0] for p in parca]), T=np.array([p[1] for p in parca]), ad=np.array([p[2] for p in parca]),
             hacim=np.array([b[2] for b in B]), olcu=olcu, yaricap=yaricap)
    for i, (v, f, _) in enumerate(B):
        d[f"v{i}"], d[f"f{i}"] = v.astype("f4"), f.astype("i4")
    np.savez_compressed(cikti, **d)
    ilerleme(100, f"{len(parca)} parça")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")        # kurulu programda PYTHONIOENCODING okunmaz
    try:
        cevir(sys.argv[1], sys.argv[2:])
    except ValueError as e:
        print("HATA " + str(e), flush=True)
        sys.exit(1)
