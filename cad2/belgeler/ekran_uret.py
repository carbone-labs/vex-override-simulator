"""Belgelerdeki ekran görüntüleri (belgeler/ekran/*.png): gizli pencere, boş veri klasörü, örnek takımlar; dağıtılan sürümdeki robotlar.

    .venv\\Scripts\\python belgeler\\ekran_uret.py kod | mac | uret | en
"""
import os
import sys
import tempfile
import time

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(BURASI)
sys.path.insert(0, KOK)


def main(ne):
    gecici = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    os.environ.update(SYNAPSE_AXONSUZ="1", SYNAPSE_VERI=gecici.name, QT_QPA_PLATFORM="offscreen", QT_QPA_FONTDIR="C:/Windows/Fonts")
    import PySide6.QtCore as QC
    asil, ini = QC.QSettings, os.path.join(gecici.name, "ayar.ini")
    QC.QSettings = lambda *a, **k: asil(ini, asil.IniFormat)
    q = QC.QSettings()
    for k, v in dict(tur_goruldu="1", dil="en" if ne == "en" else "tr", tema="acik" if ne == "en" else "koyu").items():
        q.setValue(k, v)
    q.sync()
    from uygulama import ana
    from vexsim import takim
    from vexsim.yer import ornek_awp
    ornek = ornek_awp()
    for no, ad, taraf in (("1001A", "Örnek Takım A", "sağ"), ("1002B", "Örnek Takım B", "sol"), ("2001A", "Örnek Rakip A", "sağ"), ("2002B", "Örnek Rakip B", "sol")):
        r = "assembly2" if taraf == "sağ" else "ornek_robot"
        takim.Takim(no, ad, robotlar=[r], otonomlar={taraf: dict(proje="otonom/" + os.path.basename(ornek), sira=0 if r == "assembly2" else 1)}).kaydet(yeni=True)
    app = ana.uygulama_kur()
    w = ana.Ana(ornek, sayfa="kod")
    w.resize(1600, 900)
    w.sb.hide()
    w.show()

    def bekle(kosul, sn):
        t = time.time()
        while not kosul() and time.time() - t < sn:
            app.processEvents()
            time.sleep(.004)

    def cek(ad):
        bekle(lambda: False, .8)
        w.grab().save(os.path.join(BURASI, "ekran", ad + ".png"))
        print(ad, flush=True)
    bekle(lambda: False, 1)
    if ne in ("kod", "en"):
        w.calistir()
        bekle(lambda: w.mac.t > 9.6, 60)
        w.duraklat_devam()
        cek("kod" if ne == "kod" else "acik_en")
        if ne == "kod":
            for s, ad in (("ana", "ana"), ("rob", "robot"), ("tak", "takim"), ("kil", "kilavuz")):
                w.sayfa(s)
                x = w.sayfalar[s]
                if hasattr(getattr(x, "liste", None), "setCurrentRow"):
                    x.liste.setCurrentRow(0)
                cek(ad)
    elif ne == "mac":
        for s, ad, sn in (("mac", "mac", 9.5), ("sk", "skills", 30.0)):
            w.sayfa(s)
            d = w.sayfalar[s]
            for c in getattr(d, "c_proje", {}).values():
                for i in range(c.count()):
                    if "AWP" in c.itemText(i) or "(60" in c.itemText(i):
                        c.setCurrentIndex(i)
            d.basla()
            d.hiz.setValue(40)
            bekle(lambda: getattr(d, "mac", None) is not None and d.mac.t > sn, 70)
            d.calisiyor = False
            cek(ad)
    else:
        w.sayfa("ur")
        u = w.sayfalar["ur"]
        bekle(lambda: not u._olcum_isi, 60)
        u.basla_dur()
        bekle(lambda: not u.suruyor() or any(len(s["denemeler"]) >= 12 for s in u.sira), 600)
        if u.suruyor():
            u.basla_dur()
            bekle(lambda: not u.suruyor(), 15)
        bekle(lambda: u._kos is None, 60)
        u.oyna.git(8.0)
        cek("uret")
        u.kapat()
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
