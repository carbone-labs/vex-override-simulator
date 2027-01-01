"""Kurulu programın kendini denemesi: Synapse.exe --sina rapor.json [cad.step]

Örnek AWP projesini oynatır, arka planda deneme ve video yapar, sayfaları açar, CAD okuyucuyu çalıştırır; sonuçları rapora yazar.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback


def calistir(app, rapor, cad=None):
    from uygulama import ana, isci
    from vexsim.yer import KOK, ORNEKLER, PAKET, VERI, ornek_awp, ornekler
    R = dict(paket=PAKET, kok=KOK, veri=VERI, hata=[])
    sys.excepthook = lambda t, d, iz: R["hata"].append("".join(traceback.format_exception(t, d, iz)))

    def bekle(kosul, sn):
        t = time.time()
        while not kosul() and time.time() - t < sn:
            app.processEvents()
            time.sleep(.003)

    def adim(ad, fn):
        t = time.time()
        try:
            R[ad] = fn()
        except Exception:
            R["hata"].append(f"{ad}: {traceback.format_exc()}")
        R[ad + "_s"] = round(time.time() - t, 1)
    proje = ornek_awp()
    w = app.pencere = ana.Ana(proje, sayfa="kod")
    w.resize(1500, 900)
    w.show()

    def oynat(ad=None):
        if ad:
            w.proje_ac(os.path.join(ORNEKLER, ad))
        w.hiz.setValue(40)
        w.calistir()
        bekle(lambda: w.mac.result is not None, 90)
        return dict(puan=w.mac.result and w.mac.result["puan"], awp=w.mac.result and w.mac.result["awp"], program=[str(k.error) for k in w.kos.progs if k and k.error])

    def sayfalar():
        for a, _ in ana.SAYFALAR + ana.ALT_SAYFALAR:
            if a != "ger":                                     # internete bağlanmasın
                w.sayfa(a)
                bekle(lambda: False, .3)
        return len(w.sayfalar)

    def arka_plan():
        veri = json.loads(json.dumps(w.pr.veri))
        f = [w._havuz().submit(isci.deneme, proje, veri, {}, [0, 1]), w._havuz().submit(isci.deneme, proje, veri, {}, [2, 3])]
        bekle(lambda: all(g.done() for g in f), 200)                 # pencere bu sırada da yanıt versin
        return [dict(awp=bool(x[2]["awp"]), puan=x[2]["puan"], neden=x[2].get("neden")) for g in f for x in g.result(1)]

    def video():
        yol = os.path.join(tempfile.mkdtemp(prefix="synapse_"), "a.mp4")
        g = w._havuz().submit(isci.video, proje, json.loads(json.dumps(w.pr.veri)), {}, yol)
        bekle(g.done, 300)
        g.result(1)
        return os.path.getsize(yol)

    def cad_oku():
        npz = os.path.join(tempfile.mkdtemp(prefix="synapse_"), "a.npz")
        exe = [os.path.join(os.path.dirname(sys.executable), "synapse-cad.exe")] if PAKET else [sys.executable, "-m", "vexsim.kayit.cad"]
        r = subprocess.run([*exe, npz, cad], capture_output=True, timeout=600, cwd=None if PAKET else KOK, creationflags=subprocess.CREATE_NO_WINDOW)
        return dict(kod=r.returncode, son=(r.stdout + r.stderr).decode("utf8", "replace")[-300:], bayt=os.path.exists(npz) and os.path.getsize(npz))
    adim("oynat", oynat)
    for ad in (d for d in ornekler() if "python" in d):
        adim("oynat_python", lambda ad=ad: oynat(ad))
    w.proje_ac(proje)
    adim("sayfalar", sayfalar)
    adim("arka_plan", arka_plan)
    adim("video", video)
    if cad:
        adim("cad", cad_oku)
    with open(rapor, "w", encoding="utf8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    w.havuz.shutdown(wait=True)
    os._exit(1 if R["hata"] else 0)
