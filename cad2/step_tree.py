"""STEP'i CAD çekirdeği olmadan satır satır okur: parça adları, adetleri ve 4x4 dönüşümleri -> parts.json
Kullanım: python step_tree.py "C:/.../Assembly 2.step" """
import collections, json, os, re, sys
import numpy as np

T = ("PRODUCT_DEFINITION_SHAPE", "PRODUCT_DEFINITION", "NEXT_ASSEMBLY_USAGE_OCCURRENCE", "ITEM_DEFINED_TRANSFORMATION",
     "CONTEXT_DEPENDENT_SHAPE_REPRESENTATION", "AXIS2_PLACEMENT_3D", "CARTESIAN_POINT", "DIRECTION")


def clean(s):
    s = re.sub(r"\\X2\\([0-9A-F]+)\\X0\\", lambda m: "".join(chr(int(m[1][i:i + 4], 16)) for i in range(0, len(m[1]), 4)), s)
    return re.sub(r"\s+", " ", re.sub(r"[\u200e\u200f]", "", s)).strip()


def main(path):
    ent, rel, buf = {t: {} for t in T}, {}, ""
    for line in open(path, encoding="latin1"):
        buf += line.strip()
        if not buf.endswith(";"):
            continue
        s, buf = buf, ""
        m = re.match(r"#(\d+)\s*=\s*([A-Z_0-9]*)\s*\((.*)\);$", s)
        if not m:
            continue
        if m[2] in ent:
            ent[m[2]][int(m[1])] = m[3]
        elif not m[2] and "REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION" in m[3]:
            rel[int(m[1])] = int(re.search(r"REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION\(#(\d+)", m[3])[1])
    refs = lambda a: [int(x) for x in re.findall(r"#(\d+)", re.sub(r"'(?:[^']|'')*'", "", a))]
    vec = lambda a: np.array([float(x) for x in re.sub(r"'(?:[^']|'')*'", "", a).strip(" ,()").split(",")])

    def place(i):
        r = refs(ent["AXIS2_PLACEMENT_3D"][i])
        z = vec(ent["DIRECTION"][r[1]]); x = vec(ent["DIRECTION"][r[2]])
        x = x - z * (x @ z); x /= np.linalg.norm(x)
        M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, np.cross(z, x), z, vec(ent["CARTESIAN_POINT"][r[0]])
        return M
    pds = {i: refs(a)[-1] for i, a in ent["PRODUCT_DEFINITION_SHAPE"].items()}
    tf = {}
    for a in ent["CONTEXT_DEPENDENT_SHAPE_REPRESENTATION"].values():
        r, p = refs(a)
        a1, a2 = refs(ent["ITEM_DEFINED_TRANSFORMATION"][rel[r]])[-2:]
        M1, M2 = place(a1), place(a2)       # HOOPS/Onshape: 1. öğe montajdaki yer, 2. öğe parçanın orijini (birim)
        tf[pds[p]] = M1 @ np.linalg.inv(M2) if np.allclose(M2, np.eye(4)) else M2 @ np.linalg.inv(M1)
    out = []
    for i, a in ent["NEXT_ASSEMBLY_USAGE_OCCURRENCE"].items():
        q = [clean(x) for x in re.findall(r"'((?:[^']|'')*)'", a)]
        out.append(dict(inst=q[0], name=q[1], pd=refs(a)[1], T=tf[i].round(9).tolist()))
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parts.json"), "w"), indent=0)
    for (pd, n), c in sorted(collections.Counter((o["pd"], o["name"]) for o in out).items()):
        print(f"{c:3d} x {n}  (#{pd})")


if __name__ == "__main__":
    main(sys.argv[1])
