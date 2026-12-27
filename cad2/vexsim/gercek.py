"""Gerçek maçlar: VEX Events'in resmî veri servisi (https://events.vex.com/api/v2), yalnız okuma.

gercek/ (Git'e girmez, yalnız bu bilgisayarda):
  anahtar.bin        erişim anahtarı; Windows'un kullanıcıya özel şifrelemesiyle (DPAPI) saklanır
  takim_<no>.json    takımın son okunan maçları, sıralaması, Skills puanları, etkinlikleri
  yarismalar_LISTE.json  yakındaki yarışmaların listesi
  etkinlik_<kod>.json  izlenen etkinliğin seçili grubunun maçları ve sıralaması
Servis maç başına yalnız toplam puanı verir; otonom kazananı ve AWP yoktur. Anahtar hiçbir iletiye, günlüğe ya da önbelleğe yazılmaz.
"""
import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KLASOR = os.path.join(KOK, "gercek")
ADRES = "https://events.vex.com/api/v2"
PROGRAM = 1                                       # V5RC
GERI_GUN, ILERI_GUN = 7, 30                       # yarışma listesi: son bir hafta içinde başlayanlardan gelecek 30 güne kadar
CANLI_SN, ESKI_SN = 60, 1800                      # etkinlik günü yenileme aralığı; öbür günler sayfa açılınca en çok yarım saatte bir
TURLAR = {1: "Antrenman maçı", 2: "Sıralama maçı", 3: "Çeyrek final", 4: "Yarı final", 5: "Final", 6: "Son 16"}
SIRA = {1: 0, 2: 1, 6: 2, 3: 3, 4: 4, 5: 5}


class ServisHatasi(Exception):
    """tur: anahtar | sinir | ag | yok | servis; bekle: servisin istediği bekleme (sn)."""

    def __init__(self, tur, ileti, bekle=0):
        super().__init__(ileti)
        self.tur, self.bekle = tur, bekle


# ---------------------------------------------------------------- anahtar
def _dpapi(veri, coz):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    tampon = ctypes.create_string_buffer(veri, len(veri))
    g, c = Blob(len(veri), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char))), Blob()
    fn = ctypes.windll.crypt32.CryptUnprotectData if coz else ctypes.windll.crypt32.CryptProtectData
    if not fn(ctypes.byref(g), None, None, None, None, 1, ctypes.byref(c)):
        raise OSError("Windows anahtarı şifreleyemedi ya da çözemedi")
    try:
        return ctypes.string_at(c.p, c.n)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree(ctypes.cast(c.p, ctypes.c_void_p))


def _yaz(ad, veri):
    os.makedirs(KLASOR, exist_ok=True)
    yol = os.path.join(KLASOR, ad)
    gec = f"{yol}.{os.getpid()}.tmp"
    with open(gec, "wb") as f:
        f.write(veri)
    for i in range(20):                                      # uygulama iki kez açıksa öbürü dosyayı o an okuyor olabilir
        try:
            os.replace(gec, yol)
            return
        except PermissionError:
            if i == 19:
                os.remove(gec)
                raise
            time.sleep(.05)


def anahtar_temizle(x):
    """Kopyalarken gelen boşluk, tırnak ve "Bearer" sözcüğünü at; biçimi uygun değilse ValueError."""
    x = re.sub(r"\s+", "", re.sub(r"^\s*[\"']?\s*bearer\s+", "", str(x or ""), flags=re.I)).strip("\"'")
    if not re.fullmatch(r"[\x21-\x7e]{20,8000}", x):
        raise ValueError("Bu bir anahtara benzemiyor. Uzun diziyi başından sonuna kadar kopyalayın.")
    return x


def anahtar_kaydet(x):
    _yaz("anahtar.bin", _dpapi(anahtar_temizle(x).encode(), False))


def anahtar_oku():
    try:
        with open(os.path.join(KLASOR, "anahtar.bin"), "rb") as f:
            return _dpapi(f.read(), True).decode()
    except (OSError, UnicodeDecodeError):
        return None


def anahtar_sil():
    yol = os.path.join(KLASOR, "anahtar.bin")
    if os.path.exists(yol):
        os.remove(yol)


def anahtar_var():
    return os.path.exists(os.path.join(KLASOR, "anahtar.bin"))


# ---------------------------------------------------------------- servis
class _Yonlendirme(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):                     # anahtar başka bir adrese gitmesin
        return None


class Servis:
    def __init__(self, anahtar, adres=ADRES):
        self._anahtar, self.adres = anahtar, adres
        self._ac = urllib.request.build_opener(_Yonlendirme)
        self._sezon = None

    def _iste(self, yol, p):
        u = f"{self.adres}{yol}?{urllib.parse.urlencode(p, doseq=True)}"
        r = urllib.request.Request(u, headers={"Authorization": f"Bearer {self._anahtar}", "Accept": "application/json", "User-Agent": "VEX-Simulator/1.0"})
        try:
            with self._ac.open(r, timeout=20) as f:
                return json.loads(f.read().decode("utf8"))
        except urllib.error.HTTPError as e:
            if e.code == 403 and "json" not in (e.headers.get("Content-Type") or ""):
                raise ServisHatasi("servis", "VEX Events bu isteği engelledi (kod 403). Bir süre sonra yeniden deneyin.", 900) from None
            if e.code in (401, 403):
                raise ServisHatasi("anahtar", "Servis anahtarı kabul etmedi. Anahtarı yeniden girin.") from None
            if e.code == 404:
                raise ServisHatasi("yok", "Serviste böyle bir kayıt yok.") from None
            if e.code == 429:
                b = e.headers.get("Retry-After") or ""
                raise ServisHatasi("sinir", "Servis çok sık istek yapıldığını bildirdi. Biraz sonra kendiliğinden yeniden denenecek.", int(b) if b.isdigit() else 300) from None
            raise ServisHatasi("servis", f"VEX Events şu an yanıt veremiyor (kod {e.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise ServisHatasi("ag", "VEX Events'e bağlanılamadı. İnternet bağlantınızı kontrol edin.") from None
        except ValueError:
            raise ServisHatasi("servis", "VEX Events beklenmeyen bir yanıt verdi.") from None

    def hepsi(self, yol, en_cok=12, **p):
        """Sayfalı listenin tamamı. Liste parametreleri "ad[]" olarak gönderilir."""
        q = {(f"{k}[]" if isinstance(v, (list, tuple)) else k): v for k, v in p.items()}
        out, s = [], 1
        while s <= en_cok:
            r = self._iste(yol, {**q, "per_page": 250, "page": s})
            if not isinstance(r, dict) or not isinstance(r.get("data"), list):
                raise ServisHatasi("servis", "VEX Events beklenmeyen bir yanıt verdi.")
            out += r["data"]
            if s >= int((r.get("meta") or {}).get("last_page") or 1):
                break
            s += 1
        return out

    def sezon(self):
        """Şu anki V5RC sezonu (id, ad)."""
        if self._sezon is None:
            L = [x for x in self.hepsi("/seasons", program=[PROGRAM]) if tarih(x.get("start"))]
            simdi = dt.datetime.now(dt.timezone.utc)
            uyan = [x for x in L if tarih(x["start"]) <= simdi and (not tarih(x.get("end")) or simdi <= tarih(x["end"]))] or [x for x in L if tarih(x["start"]) <= simdi]
            if not uyan:
                raise ServisHatasi("servis", "Serviste şu anki sezon bulunamadı.")
            x = max(uyan, key=lambda x: tarih(x["start"]))
            self._sezon = (x["id"], x.get("name", ""))
        return self._sezon

    def takim(self, no):
        s, sad = self.sezon()
        T = [t for t in self.hepsi("/teams", number=[no], program=[PROGRAM]) if str(t.get("number", "")).upper() == no.upper()]
        if not T:
            raise ServisHatasi("yok", f"{no} numaralı takım VEX Events'te bulunamadı.")
        t = next((x for x in T if x.get("registered")), T[0])
        i = t["id"]
        yer = t.get("location") or {}
        v = dict(no=no, id=i, ad=t.get("team_name") or "", okul=t.get("organization") or "", yer=", ".join(x for x in (yer.get("city"), yer.get("country")) if x), sezon=sad,
                 etkinlikler=[_etkinlik(e) for e in self.hepsi("/events", team=[i], season=[s])],
                 maclar=sirala(_mac(m) for m in self.hepsi(f"/teams/{i}/matches", season=[s])),
                 siralama=[_sira(r) for r in self.hepsi(f"/teams/{i}/rankings", season=[s])],
                 skills=[dict(tur=x.get("type"), puan=x.get("score") or 0, deneme=x.get("attempts") or 0, sira=x.get("rank"), etkinlik=(x.get("event") or {}).get("id"))
                         for x in self.hepsi(f"/teams/{i}/skills", season=[s])])
        v["etkinlikler"].sort(key=lambda e: e["bas"] or "")
        return _kaydet("takim", no, v)

    def yarismalar(self):
        """Bu sezonun bugün süren ve gelecek 30 gün içindeki yarışmaları (bitenler çıkarılır)."""
        gun = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        yaz = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
        L = [_etkinlik(e) for e in self.hepsi("/events", season=[self.sezon()[0]], start=yaz(gun - dt.timedelta(days=GERI_GUN)), end=yaz(gun + dt.timedelta(days=ILERI_GUN)))]
        L = [e for e in L if e["kod"] and tarih(e["bas"]) and (canli(e) or tarih(e["bas"]) >= gun)]
        return _kaydet("yarismalar", "liste", dict(yarismalar=sorted(L, key=lambda e: (not canli(e), tarih(e["bas"]), e["ad"]))))

    def etkinlik(self, kod, grup=None):
        E = [e for e in self.hepsi("/events", sku=[kod]) if str(e.get("sku", "")).upper() == kod.upper()]
        if not E:
            raise ServisHatasi("yok", f"{kod} kodlu etkinlik VEX Events'te bulunamadı.")
        v = _etkinlik(E[0])
        G = [g["id"] for g in v["gruplar"]]
        v["grup"] = grup if grup in G else G[0] if G else None
        v["maclar"], v["siralama"], v["skills"] = [], [], []
        v["adlar"] = (son("etkinlik", kod) or {}).get("adlar") or {}
        if v["grup"] is not None:
            yol = f"/events/{v['id']}/divisions/{v['grup']}"
            v["maclar"] = sirala(_mac(m) for m in self.hepsi(yol + "/matches"))
            try:
                v["skills"] = etkinlik_skills(self.hepsi(f"/events/{v['id']}/skills"))
            except ServisHatasi as e:                         # Skills yapılmayan etkinlik
                if e.tur != "yok":
                    raise
            v["siralama"] = sorted((_sira(r) for r in self.hepsi(yol + "/rankings")), key=lambda r: r["sira"] or 9999)
        if not v["adlar"] or any(r["takim"] not in v["adlar"] for r in v["siralama"]):      # takım adları bir kez okunur
            v["adlar"] = {t["number"]: (t.get("team_name") or "").strip() for t in self.hepsi(f"/events/{v['id']}/teams") if t.get("number")}
        return _kaydet("etkinlik", kod, v)


# ---------------------------------------------------------------- biçimleme
def tarih(x):
    try:
        d = dt.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def _etkinlik(e):
    yer = e.get("location") or {}
    return dict(id=e["id"], kod=e.get("sku", ""), ad=e.get("name", ""), bas=e.get("start"), son=e.get("end"), suruyor=bool(e.get("ongoing")), ulke=yer.get("country") or "",
                yer=", ".join(x for x in (yer.get("city"), yer.get("country")) if x),
                gruplar=[dict(id=g["id"], ad=g.get("name", "")) for g in sorted(e.get("divisions") or [], key=lambda g: g.get("order") or 0)])


def _mac(m):
    A = {a.get("color"): a for a in m.get("alliances") or []}
    p = lambda c: int((A.get(c) or {}).get("score") or 0)
    t = lambda c: [x["team"]["name"] for x in (A.get(c) or {}).get("teams") or [] if not x.get("sitting") and x.get("team")]
    # servis "scored" alanını çoğu etkinlikte doldurmaz; başlayalı yarım saat olmuş 0-0 maç oynanmış sayılır
    bas = tarih(m.get("started"))
    sifir = bool(bas) and (dt.datetime.now(dt.timezone.utc) - bas).total_seconds() > 1800
    return dict(id=m["id"], plan=m.get("scheduled"), basladi=m.get("started"), saha=m.get("field") or "", etkinlik=(m.get("event") or {}).get("id"), etkinlik_ad=(m.get("event") or {}).get("name", ""), tur=m.get("round") or 0,
                seri=m.get("instance") or 0, no=m.get("matchnum") or 0, ad=m.get("name", ""), saat=m.get("started") or m.get("scheduled"),
                oynandi=bool(m.get("scored")) or p("red") + p("blue") > 0 or sifir, kirmizi=t("red"), mavi=t("blue"), pk=p("red"), pm=p("blue"))


def _sira(r):
    return dict(etkinlik=(r.get("event") or {}).get("id"), takim=(r.get("team") or {}).get("name", ""), sira=r.get("rank"), g=r.get("wins") or 0, m=r.get("losses") or 0,
                b=r.get("ties") or 0, wp=r.get("wp") or 0, ap=r.get("ap") or 0, sp=r.get("sp") or 0, ortalama=r.get("average_points"), en_yuksek=r.get("high_score"))


def sirala(L):
    """Saatine göre; saati olmayanlar sona, kendi içinde tur ve maç sırasına göre."""
    son_ = dt.datetime.max.replace(tzinfo=dt.timezone.utc)
    return sorted(L, key=lambda m: (tarih(m["saat"]) or son_, str(m["etkinlik"]), SIRA.get(m["tur"], 9), m["seri"], m["no"]))


def etkinlik_skills(L):
    """Takım başına en iyi otonom ve sürücü puanı; toplamı büyük olan önde."""
    T = {}
    for x in L:
        ad, tur = (x.get("team") or {}).get("name", ""), dict(programming="otonom", driver="surucu").get(x.get("type"))
        if ad and tur:
            t = T.setdefault(ad, dict(ad=ad, otonom=None, surucu=None, sira=None))
            t[tur] = max(t[tur] or 0, x.get("score") or 0)
            t["sira"] = x.get("rank") or t["sira"]
    return sorted(T.values(), key=lambda t: (-((t["otonom"] or 0) + (t["surucu"] or 0)), t["sira"] or 9999, t["ad"]))


def yeni_sonuclar(eski, yeni):
    """Önceki okumada oynanmamış olup şimdi sonucu gelen maçlar (saatine göre). Önceki okuma yoksa boş."""
    if not eski or eski.get("grup") != yeni.get("grup"):
        return []
    o = {m["id"] for m in eski["maclar"] if m["oynandi"]}
    return [m for m in yeni["maclar"] if m["oynandi"] and m["id"] not in o]


def siradakiler(L):
    """Oynanmamış maçlar oynanış sırasıyla. Sahasında kendinden sonraki en az üç maç oynanmış olan (atlanmış) maç sona kalır."""
    sira = lambda m: (SIRA.get(m["tur"], 9), m["seri"] if m["tur"] not in (1, 2) else 0, m["no"])
    atla = lambda m: sum(x["oynandi"] and x.get("saha") == m.get("saha") and sira(x) > sira(m) for x in L) >= 3
    return sorted((m for m in L if not m["oynandi"]), key=lambda m: (atla(m), sira(m)))


FINAL_BEKLE = 1200      # sn: final tek maç mı, üç maçlık seri mi serviste yazmaz; ilk maçtan bu kadar sonra yenisi yoksa tek maç sayılır


def eleme(L, simdi=None):
    """{tur: {seri: dict(kirmizi, mavi, maclar, kazanan)}} final maçları. Seri birden çok maçsa çok kazanan öndedir; belli değilse kazanan None."""
    T = {}
    for m in L:
        if m["tur"] in (3, 4, 5, 6):
            T.setdefault(m["tur"], {}).setdefault(m["seri"], dict(kirmizi=m["kirmizi"], mavi=m["mavi"], maclar=[]))["maclar"].append(m)
    for tur in T.values():
        for s in tur.values():
            s["maclar"].sort(key=lambda m: m["no"])
            g = {"kirmizi": 0, "mavi": 0}
            for m in s["maclar"]:
                if m["oynandi"] and m["pk"] != m["pm"]:
                    g["kirmizi" if m["pk"] > m["pm"] else "mavi"] += 1
            bitti = all(m["oynandi"] for m in s["maclar"]) or max(g.values()) >= 2
            t = tarih(s["maclar"][-1]["saat"])
            if s["maclar"][0]["tur"] == 5 and max(g.values()) < 2 and t and ((simdi or dt.datetime.now(dt.timezone.utc)) - t).total_seconds() < FINAL_BEKLE:
                bitti = False
            s["g"], s["kazanan"] = g, None if not bitti or g["kirmizi"] == g["mavi"] else max(g, key=g.get)
    return T


def sampiyon(L, simdi=None):
    """Finali kazanan ittifakın takımları ya da None."""
    f = eleme(L, simdi).get(5) or {}
    s = next(iter(f.values()), None)
    return s[s["kazanan"]] if len(f) == 1 and s["kazanan"] else None


def gecikme(L, saha):
    """Bu sahada son başlayan maçın plana göre gecikmesi (dakika) ya da None."""
    B = [m for m in L if m.get("saha") == saha and tarih(m.get("basladi")) and tarih(m.get("plan"))]
    if not B:
        return None
    m = max(B, key=lambda m: tarih(m["basladi"]))
    return round((tarih(m["basladi"]) - tarih(m["plan"])).total_seconds() / 60)


def one_cikan(L):
    """(en yüksek puanlı maç, en az farklı kazanılan maç); deneme maçları sayılmaz."""
    o = [m for m in L if m["oynandi"] and m["tur"] != 1]
    f = [m for m in o if m["pk"] != m["pm"]]
    return max(o, key=lambda m: max(m["pk"], m["pm"]), default=None), min(f, key=lambda m: abs(m["pk"] - m["pm"]), default=None)


def takim_ozeti(v):
    """Takımın oynanmış gerçek maçlarından özet (deneme maçları sayılmaz)."""
    no, g, b, k, P = v["no"].upper(), 0, 0, 0, []
    for m in v["maclar"]:
        if not m["oynandi"] or m["tur"] == 1:
            continue
        kir, mav = no in (x.upper() for x in m["kirmizi"]), no in (x.upper() for x in m["mavi"])
        if not (kir or mav):
            continue
        biz, onlar = (m["pk"], m["pm"]) if kir else (m["pm"], m["pk"])
        P.append(biz)
        g, b, k = g + (biz > onlar), b + (biz == onlar), k + (biz < onlar)
    en = lambda t: max((s["puan"] for s in v["skills"] if s["tur"] == t), default=None)
    return dict(mac=len(P), g=g, b=b, k=k, ortalama=sum(P) / len(P) if P else None, en_yuksek=max(P, default=None), otonom_skills=en("programming"), surucu_skills=en("driver"))


def canli(e, simdi=None):
    """Etkinlik bugün mü sürüyor (başlangıç ve bitiş günleri dahil)?"""
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    a, b = tarih(e.get("bas")), tarih(e.get("son"))
    if not a:
        return bool(e.get("suruyor"))
    b = b or a
    # servis günü ABD saatiyle yazar (00:00-05:00); etkinlik günü hem orada hem bu bilgisayarın saatinde sayılır
    return bool(e.get("suruyor")) or any(a.date() <= g <= b.date() for g in (simdi.astimezone(a.tzinfo).date(), simdi.astimezone().date()))


def canli_mi(v):
    if "yarismalar" in v:
        return False
    return any(canli(e) for e in v["etkinlikler"]) if "etkinlikler" in v else canli(v)


# ---------------------------------------------------------------- önbellek
def _ad(tur, kod):
    return f"{tur}_{re.sub(r'[^A-Za-z0-9-]', '_', kod.upper())}.json"


def _kaydet(tur, kod, v):
    v["okundu"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    _yaz(_ad(tur, kod), json.dumps(v, ensure_ascii=False).encode("utf8"))
    return v


def son(tur, kod):
    """Son okunan kayıt ya da None."""
    try:
        with open(os.path.join(KLASOR, _ad(tur, kod)), encoding="utf8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) and ("maclar" in v or "yarismalar" in v) and tarih(v.get("okundu")) else None
    except (OSError, ValueError):
        return None


def yas(v):
    return (dt.datetime.now(dt.timezone.utc) - tarih(v["okundu"])).total_seconds()


def izlenenler():
    """[{kod, ad, grup}] izlenen etkinlikler."""
    try:
        with open(os.path.join(KLASOR, "izlenen.json"), encoding="utf8") as f:
            return [x for x in json.load(f) if isinstance(x, dict) and x.get("kod")]
    except (OSError, ValueError, TypeError):
        return []


def izlenen_yaz(L):
    _yaz("izlenen.json", json.dumps(L, ensure_ascii=False, indent=1).encode("utf8"))


def kod_duzelt(x):
    """Etkinlik kodu; site adresi yapıştırılırsa kod içinden alınır."""
    m = re.search(r"\b[A-Z]{2}-[A-Z0-9]+-\d{2}-\d{3,6}", str(x or "").upper())
    if not m:
        raise ValueError("Etkinlik kodu VE-V5-26-67534 biçiminde olmalı. Etkinlik sayfasının adresini de yapıştırabilirsiniz.")
    return m[0]
