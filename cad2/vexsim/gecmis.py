"""Projenin eski halleri: her tam koşuda ve kaydetmede kod ve yerleşim VERI/gecmis/<proje>/ altına yazılır. Yalnız bu bilgisayarda durur, paylaşım dosyasına girmez."""
import datetime
import hashlib
import json
import os
import re

from .yer import VERI

KLASOR = os.path.join(VERI, "gecmis")
EN_COK = 60                     # proje başına saklanan hal


def yeri(klasor):
    y = os.path.normcase(os.path.abspath(klasor))
    ad = re.sub(r"[^a-z0-9]+", "_", os.path.basename(y).lower()).strip("_")[:40] or "proje"
    return os.path.join(KLASOR, f"{ad}-{hashlib.sha1(y.encode('utf8')).hexdigest()[:8]}")


def _oz(h):
    """Koşuyu etkileyen içerik (aynıysa yeni hal yazılmaz)."""
    v = h["veri"]
    return json.dumps([v.get("robotlar"), v.get("sure_s"), v.get("awp"), v.get("mod"), v.get("yukleyiciler"), {str(k): x for k, x in h["kaynaklar"].items()}], sort_keys=True)


def liste(klasor):
    """Yeniden eskiye: [dict(t, veri, kaynaklar {0: kod}, sonuc, yol)]"""
    d, out = yeri(klasor), []
    if os.path.isdir(d):
        for n in sorted((n for n in os.listdir(d) if n.endswith(".json")), reverse=True):
            try:
                with open(os.path.join(d, n), encoding="utf8") as f:
                    h = json.load(f)
                h["kaynaklar"] = {int(k): str(x) for k, x in h["kaynaklar"].items()}
                h["veri"]["robotlar"][0]["robot"]
                out.append(dict(h, yol=os.path.join(d, n)))
            except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
                continue
    return out


def ekle(klasor, veri, kaynaklar, sonuc=None):
    """Şimdiki hali sakla; son halle aynıysa yalnız sonucunu yeniler."""
    h = dict(t=datetime.datetime.now().isoformat(timespec="seconds"), veri=json.loads(json.dumps(veri)), kaynaklar={int(k): x for k, x in kaynaklar.items()}, sonuc=sonuc)
    L, d = liste(klasor), yeri(klasor)
    os.makedirs(d, exist_ok=True)
    if L and _oz(L[0]) == _oz(h):
        if sonuc is None:
            return L[0]["yol"]
        h["t"], yol = L[0]["t"], L[0]["yol"]
    else:
        ad = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        yol = os.path.join(d, ad + ".json")
        for eski in L[EN_COK - 1:]:
            os.remove(eski["yol"])
    with open(yol + ".tmp", "w", encoding="utf8") as f:
        json.dump(h, f, ensure_ascii=False)
    os.replace(yol + ".tmp", yol)
    return yol
