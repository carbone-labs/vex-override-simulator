"""İndirme sitesinin ekran görüntüleri: uygulama gizli pencerede, boş bir veri klasörüyle açılır (kişisel kayıt görünmez).

    .venv\\Scripts\\python indirme\\ekran_uret.py tr|en koyu|acik
"""
import os
import sys
import tempfile
import time

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(BURASI)
sys.path.insert(0, KOK)


def main(dil, tema_ad):
    gecici = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    os.environ.update(SYNAPSE_AXONSUZ="1", SYNAPSE_VERI=gecici.name, QT_QPA_PLATFORM="offscreen", QT_QPA_FONTDIR="C:/Windows/Fonts")
    import PySide6.QtCore as QC
    asil, ini = QC.QSettings, os.path.join(gecici.name, "ayar.ini")
    QC.QSettings = lambda *a, **k: asil(ini, asil.IniFormat)
    q = QC.QSettings()
    for k, v in dict(tur_goruldu="1", dil=dil, tema=tema_ad).items():
        q.setValue(k, v)
    q.sync()
    from PIL import Image
    from uygulama import ana
    from vexsim.yer import ornek_awp
    app = ana.uygulama_kur()
    w = ana.Ana(ornek_awp(), sayfa="kod")
    w.resize(1500, 900)
    w.sb.hide()                                             # durum satırında klasör yolu olmasın
    w.show()

    def bekle(kosul, sn):
        t = time.time()
        while not kosul() and time.time() - t < sn:
            app.processEvents()
            time.sleep(.004)

    def cek(ad):
        bekle(lambda: False, .5)
        yol = os.path.join(gecici.name, ad + ".png")
        w.grab().save(yol)
        Image.open(yol).convert("RGB").save(os.path.join(BURASI, "gorsel", f"{ad}_{dil}.webp"), quality=88)
    bekle(lambda: False, 1)
    w.calistir()
    bekle(lambda: w.mac.t > 9.6, 60)
    w.duraklat_devam()
    cek("kod")
    w.sayfa("mac")
    d = w.sayfalar["mac"]
    for c in d.c_proje.values():
        for i in range(c.count()):
            if "AWP" in c.itemText(i):
                c.setCurrentIndex(i)
    d.basla()
    bekle(lambda: getattr(d, "mac", None) is not None and d.mac.t > 9.5, 60)
    d.calisiyor = False
    cek("mac")
    w.sayfa("ur")
    u = w.sayfalar["ur"]
    bekle(lambda: not u._olcum_isi, 60)
    u.tur.setCurrentIndex(1)                                # yol çizme: örnek bir yol
    u.yol.yukle([dict(bas=None, durak=[dict(tur="tg", ad="bottom"), dict(tur="koy", ad="red_bottom")]),
                 dict(bas=None, durak=[dict(tur="gec", x=-.9, y=-.9), dict(tur="koy", ad="red_left"), dict(tur="al", ad="stack712"), dict(tur="koy", ad="red_bottom")])])
    u.yol.robot_sec(1)
    cek("ur")
    print(dil, tema_ad, "kod", round(w.mac.t, 1), "mac", round(d.mac.t, 1))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main(*sys.argv[1:3])
