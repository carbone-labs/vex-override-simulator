"""STEP'i parça tipi başına küçük STEP'lere böler, her birini OCP ile ayrı süreçte ağa çevirir (bellek için).
Çıktı: work/<pd>.npz (v, f, hacim, silindirler: nokta, eksen, yarıçap, boy, dış/iç)
Kullanım (OCP kurulu python ile): python step_parts.py "C:/.../Assembly 2.step" """
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")


def split(path):
    ent, buf, head = {}, "", ""
    for line in open(path, encoding="latin1"):
        s = line.strip()
        if not buf and not s.startswith("#"):
            if not ent:
                head += line
            continue
        buf += s
        if buf.endswith(";"):
            k, v = buf.split("=", 1); ent[int(k[1:])] = v; buf = ""
    refs = lambda i: [int(x) for x in re.findall(r"#(\d+)", re.sub(r"'(?:[^']|'')*'", "", ent[i]))]
    pds = {i: refs(i)[-1] for i, v in ent.items() if v.startswith("PRODUCT_DEFINITION_SHAPE(")}
    sdr = [(i, pds[refs(i)[0]], refs(i)[1]) for i, v in ent.items() if v.startswith("SHAPE_DEFINITION_REPRESENTATION(")]
    srr = {refs(i)[0]: i for i, v in ent.items() if v.startswith("SHAPE_REPRESENTATION_RELATIONSHIP(")}
    want = {p["pd"] for p in json.load(open(os.path.join(HERE, "parts.json")))}
    for i, pd, sr in sdr:
        if pd not in want:
            continue
        seen, todo = set(), [i] + ([srr[sr]] if sr in srr else [])
        while todo:
            j = todo.pop()
            if j not in seen:
                seen.add(j); todo += refs(j)
        with open(os.path.join(WORK, f"{pd}.step"), "w", encoding="latin1") as o:
            o.write(head + "".join(f"#{j}={ent[j]}\n" for j in sorted(seen)) + "ENDSEC;\nEND-ISO-10303-21;\n")


def mesh(pd, lin=0.15, ang=0.35):
    import numpy as np
    from OCP.STEPControl import STEPControl_Reader
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
    from OCP.TopoDS import TopoDS
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    r = STEPControl_Reader(); r.ReadFile(os.path.join(WORK, f"{pd}.step")); r.TransferRoots(); sh = r.OneShape()
    BRepMesh_IncrementalMesh(sh, lin, False, ang, False)
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(sh, g)
    V, F, C, n = [], [], [], 0
    cast = getattr(TopoDS, "Face_s", None) or TopoDS.Face
    e = TopExp_Explorer(sh, TopAbs_FACE)
    while e.More():
        f = cast(e.Current()); e.Next()
        loc = TopLoc_Location(); t = BRep_Tool.Triangulation_s(f, loc)
        rev = f.Orientation() == TopAbs_REVERSED
        if t is None:
            continue
        tr = loc.Transformation()
        pts = np.array([[p.X(), p.Y(), p.Z()] for p in (t.Node(k).Transformed(tr) for k in range(1, t.NbNodes() + 1))])
        tri = np.array([t.Triangle(k).Get() for k in range(1, t.NbTriangles() + 1)]) - 1
        V.append(pts); F.append((tri[:, ::-1] if rev else tri) + n); n += len(pts)
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cylinder:
            c = s.Cylinder(); a = c.Axis(); o, d = a.Location(), a.Direction()
            o, d = np.array([o.X(), o.Y(), o.Z()]), np.array([d.X(), d.Y(), d.Z()])
            h = (pts - o) @ d
            C.append([*(o + d * (h.min() + h.max()) / 2), *d, c.Radius(), np.ptp(h), abs(s.LastUParameter() - s.FirstUParameter()),
                      0 if (rev == bool(c.Position().Direct())) else 1])
    V = np.concatenate(V); ns = 0; e = TopExp_Explorer(sh, TopAbs_SOLID)
    while e.More():
        ns += 1; e.Next()
    np.savez_compressed(os.path.join(WORK, f"{pd}.npz"), v=V.astype("f4"), f=np.concatenate(F).astype("i4"), vol=g.Mass(), cyl=np.array(C).reshape(-1, 10))
    print(pd, "bbox", V.min(0).round(1), V.max(0).round(1), "tri", sum(map(len, F)), f"vol {g.Mass():.0f} mm3 kati {ns} sil {len(C)}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        mesh(int(sys.argv[2]), *map(float, sys.argv[3:]))
    else:
        os.makedirs(WORK, exist_ok=True); split(sys.argv[1])
        for p in {p["pd"]: p for p in json.load(open(os.path.join(HERE, "parts.json")))}.values():
            if not os.path.exists(os.path.join(WORK, f"{p['pd']}.npz")):
                print(p["name"], end=": ", flush=True)
                # delikli sac/bağlantı parçalarında köşe yayları tek parça kalsın: ağ küçülür, biçim bozulmaz
                coarse = [".4", "1.6"] if any(k in p["name"] for k in ("CHANNEL", "Channel", "Angle", "Nut", "Standoff", "Wheel", "Motor", "Gear")) else []
                if subprocess.run([sys.executable, __file__, "--one", str(p["pd"]), *coarse]).returncode:
                    print("HATA", p["pd"], flush=True)
