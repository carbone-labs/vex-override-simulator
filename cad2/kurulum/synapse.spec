# Synapse'in kurulu hali: Synapse.exe (uygulama) ve synapse-cad.exe (CAD okuyucu), aynı klasörde.
# Kullanım: kurulum/README.md
import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

KOK = os.path.dirname(SPECPATH)                                                     # noqa: F821
j = lambda *a: os.path.join(KOK, *a)


AXON = ("bars", "carriage", "chassis", "claw4", "claw5", "head", "mid", "rollers", "wheel0", "wheel1", "wheel2", "wheel3")


def axon_mu(yol):
    """AXON'un modeli, resmi, kodu ve onu kullanan örnek projeler dağıtılmaz."""
    p = os.path.relpath(yol, KOK).replace(os.sep, "/").lower()
    ad = p.rsplit("/", 1)[-1]
    if ad.endswith(".stl"):
        return p.startswith(("vex3d/", "work/lod/")) and (ad[:-4] in AXON or ad.rsplit("_", 1)[0] in AXON)
    pj = os.path.join(os.path.dirname(yol), "proje.json")
    if p.startswith("otonom/") and os.path.exists(pj):              # örnek projede AXON varsa klasörün tamamı
        import json
        with open(pj, encoding="utf8") as f:
            return any(r["robot"] == "axon" for r in json.load(f)["robotlar"])
    return ad.startswith("axon")


def veri(klasor, uzantilar):
    """Yalnız adı geçen türler girer; projeler, robotlar, takımlar, ölçümler ve erişim anahtarı hiç taranmaz."""
    out = []
    for d, _, L in os.walk(j(klasor)):
        out += [(os.path.join(d, a), os.path.relpath(d, KOK)) for a in L if a.lower().endswith(uzantilar) and not axon_mu(os.path.join(d, a))]
    return out


datas = (veri("otonom", (".cpp", ".py", "proje.json")) + veri("vex3d/assets", (".stl", ".json", ".npz", ".png")) + veri("uygulama/gorsel", (".png", ".jpg", ".svg"))
         + veri("vexsim/robots", (".stl", ".json", ".npz")) + veri("work/lod", (".stl",)) + collect_data_files("imageio_ffmpeg"))
# Üçüncü taraf lisansları: _internal/lisanslar
import sys
from importlib.metadata import distributions
datas += [(j("kurulum", "lisanslar", a), "lisanslar") for a in os.listdir(j("kurulum", "lisanslar"))] + [(os.path.join(sys.base_prefix, "LICENSE.txt"), "lisanslar/Python")]
for d_ in distributions():
    for f_ in d_.files or ():
        if ".dist-info" in str(f_) and any(k in f_.name.upper() for k in ("LICEN", "COPYING", "NOTICE")) and os.path.isfile(d_.locate_file(f_)) and d_.metadata["Name"] != "pip":
            datas.append((str(d_.locate_file(f_)), os.path.join("lisanslar", d_.metadata["Name"], *f_.parent.parts[1:])))
DISLA = ["matplotlib", "OpenGL", "tkinter", "PIL.ImageTk", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf",
         "PySide6.QtMultimedia", "PySide6.Qt3DCore", "PySide6.QtCharts", "IPython", "pytest", "setuptools", "pip"]
UST = [KOK]
a = Analysis([j("kurulum", "synapse.py")], pathex=UST, binaries=collect_dynamic_libs("mujoco") + collect_dynamic_libs("glfw"), datas=datas,                       # noqa: F821
             hiddenimports=collect_submodules("uygulama") + collect_submodules("vexsim") + collect_submodules("vex3d") + ["mujoco.glfw"],
             excludes=DISLA + ["OCP", "vtk", "vtkmodules"])
c = Analysis([j("vexsim", "kayit", "cad.py")], pathex=UST, excludes=DISLA + ["PySide6", "mujoco"])                                  # noqa: F821
ek = dict(icon=j("kurulum", "simge.ico"), version=j("kurulum", "surum.txt"), upx=False, exclude_binaries=True)
e1 = EXE(PYZ(a.pure), a.scripts, [], name="Synapse", console=False, **ek)                                                         # noqa: F821
e2 = EXE(PYZ(c.pure), c.scripts, [], name="synapse-cad", console=True, **ek)                                                      # noqa: F821
COLLECT(e1, a.binaries, a.datas, e2, c.binaries, c.datas, name="Synapse", upx=False)                                              # noqa: F821
