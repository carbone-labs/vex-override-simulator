"""Kaldırma ve kıskaç hareketi: kayıt penceresindeki önizleme ile fizik modeli aynı kinematiği kullanır.

Çerçeve robotunki (x sağ, y ileri, z yukarı, m); q = 0 ve c = 0 CAD'deki duruştur.
Roller: kol, orta, ust, tasiyici, cene_sag, cene_sol (gerisi gövde).
  tek_kol : kol, P mili etrafında +x'e göre q kadar döner. duz=True (4 bar): taşıyıcı E milinde düz kalır; değilse kolla birlikte döner.
  dr4b    : alt kollar P'de +q, üst kollar U'da -q döner; ara kule (A ile bağlı) ve taşıyıcı (C ile bağlı) düz kalır.
  asansor : taşıyıcı q metre yükselir, ara kademe yarısı kadar.
  kıskaç  : çeneler kendi milleri etrafında birbirinin tersine c kadar döner; mili olmayan çene taşıyıcıya sabittir.
"""
import math

import numpy as np

TURLER = {"yok": "Kaldırma yok", "tek_kol": "Tek kol / 4 bar", "dr4b": "DR4B", "asansor": "Asansör"}
ROLLER = {"kol": "Kol (alt)", "orta": "Ara kule / kademe", "ust": "Üst kol", "tasiyici": "Taşıyıcı", "cene_sag": "Sağ çene", "cene_sol": "Sol çene"}
TUR_ROL = {"yok": (), "tek_kol": ("kol", "tasiyici"), "dr4b": ("kol", "orta", "ust", "tasiyici"), "asansor": ("orta", "tasiyici")}
MILLER = {"P": "Gövde mili", "E": "Taşıyıcı mili", "A": "Kol – ara kule mili", "U": "Ara kule – üst kol mili", "C": "Üst kol – taşıyıcı mili"}


def mil_listesi(tur, duz):
    return {"tek_kol": ("P", "E") if duz else ("P",), "dr4b": ("P", "A", "U", "C")}.get(tur, ())


def donme(eksen, a):
    """Rodrigues dönüş matrisi."""
    x, y, z = np.asarray(eksen, float) / np.linalg.norm(eksen)
    c, s = math.cos(a), math.sin(a)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s], [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def _don(eksen, a, nokta):
    T = np.eye(4)
    T[:3, :3] = donme(eksen, a)
    T[:3, 3] = nokta - T[:3, :3] @ nokta
    return T


def _ote(v):
    T = np.eye(4)
    T[:3, 3] = v
    return T


def donusumler(kal, kis, q=0.0, c=0.0):
    """{rol: 4x4}: CAD duruşundan (q, c) duruşuna. 'kol' ve 'ust' dönüşümleri ofset verilince kendi miline kayar (bkz. kol_donusumu)."""
    out = {"govde": np.eye(4)}
    tur = kal["tur"]
    X = (1.0, 0, 0)
    if tur == "tek_kol":
        P = np.array(kal["miller"]["P"])
        out["kol"] = _don(X, q, P)
        if kal.get("duz"):
            L = np.array(kal["miller"]["E"]) - P
            out["tasiyici"] = _ote(donme(X, q) @ L - L)
        else:
            out["tasiyici"] = out["kol"]
    elif tur == "dr4b":
        P, A, U, C = (np.array(kal["miller"][k]) for k in "PAUC")
        d = donme(X, q) @ (A - P) - (A - P)
        out["kol"], out["orta"] = _don(X, q, P), _ote(d)
        out["ust"] = _ote(d) @ _don(X, -q, U)
        out["tasiyici"] = _ote(d + donme(X, -q) @ (C - U) - (C - U))
    elif tur == "asansor":
        out["orta"], out["tasiyici"] = _ote([0, 0, q / 2]), _ote([0, 0, q])
    else:
        out["tasiyici"] = np.eye(4)
    for y, s in (("sag", 1), ("sol", -1)):
        T = out["tasiyici"]
        if kis and kis["miller"].get(y):
            T = T @ _don(kis["eksen"][y], s * c, np.array(kis["miller"][y]))
        out["cene_" + y] = T
    return out


def kol_ofseti(mil, uc, merkez, eksen=None):
    """Paralel kolların ikinci çubuğu kendi milinde döner. Çubuğun doğrultusu mil->uc ile aynı; kendi mili, ana milin
    dikey hizasında varsayılır. Döndürür: ana milden kendi miline z farkı (m); ana kol için 0."""
    L = (np.asarray(uc) - np.asarray(mil))[1:]
    if abs(L[0]) < .25 * np.linalg.norm(L):                 # kol CAD'de dike yakın: kesişim güvenilmez
        return 0.0
    m = (np.asarray(merkez) - np.asarray(mil))[1:]
    z = m[1] - m[0] * L[1] / L[0]
    return 0.0 if abs(z) < .015 or abs(z) > .2 else round(float(z), 3)


def kol_donusumu(kal, D, rol, ofset):
    """Ofsetli (paralel) çubuğun dönüşümü."""
    if not ofset:
        return D[rol]
    p = np.array(kal["miller"]["P" if rol == "kol" else "U"]) + [0, 0, ofset]
    T = _don((1.0, 0, 0), 0, p)
    T[:3, :3] = D[rol][:3, :3]
    T[:3, 3] = p - T[:3, :3] @ p
    return T if rol == "kol" else D["orta"] @ T


def eksik(kal, kis, roller):
    """Tanımdaki eksikler (Türkçe liste). roller: {rol: parça sayısı}"""
    h, tur = [], kal["tur"]
    for r in TUR_ROL[tur]:
        if not roller.get(r) and not (tur == "asansor" and r == "orta"):
            h.append(f"Kaldırma: '{ROLLER[r]}' parçaları seçilmedi")
    for k in mil_listesi(tur, kal.get("duz")):
        if not kal["miller"].get(k):
            h.append(f"Kaldırma: '{MILLER[k]}' seçilmedi")
    if tur != "yok":
        a = kal.get("aralik") or [None, None]
        if a[0] is None or a[1] is None:
            h.append("Kaldırma: en alçak ve en yüksek yer işaretlenmedi")
        elif abs(a[1] - a[0]) < (.01 if tur == "asansor" else math.radians(3)):
            h.append("Kaldırma: en alçak ve en yüksek yer neredeyse aynı")
    if kis:
        if not (roller.get("cene_sag") or roller.get("cene_sol")):
            h.append("Kıskaç: çene parçaları seçilmedi")
        elif not (kis["miller"].get("sag") or kis["miller"].get("sol")):
            h.append("Kıskaç: en az bir çenenin mili seçilmeli")
        if any(kis["miller"].get(y) and not roller.get("cene_" + y) for y in ("sag", "sol")):
            h.append("Kıskaç: mili seçilen çenenin parçaları seçilmedi")
        a = kis.get("aralik") or [None, None]
        if a[0] is None or a[1] is None:
            h.append("Kıskaç: kapalı ve açık duruş işaretlenmedi")
        elif abs(a[1] - a[0]) < math.radians(3):
            h.append("Kıskaç: kapalı ve açık duruş neredeyse aynı")
    return h
