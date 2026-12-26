"""Üretimi yöneten durum makinesi: ölç -> plan ara -> planları ayarla -> sapmalı denemelerle sırala.

Arayüz birkaç yüz ms'de bir adim() çağırır; uzun işler ayrı süreçlerde koşar. İstenen an dur() ile kesilir, o ana kadarki en iyi plan kalır.
"""
import concurrent.futures as cf
import ctypes
import os
import time

from . import calis, plan, skills

ILK_DENEME, PARCA, EN_COK_DENEME = 12, 4, 60
AYAR_COK = 14                   # en çok bu kadar plan simülasyonda ayarlanır


def bos_bellek_mb():
    try:
        class D(ctypes.Structure):
            _fields_ = [("n", ctypes.c_ulong), ("yuk", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in "abcdefg"]
        d = D()
        d.n = ctypes.sizeof(D)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(d))
        return d.b / 2 ** 20
    except Exception:
        return 4000.0


class Uretim:
    """robotlar: [sağ, sol] kimlikleri; yuk: [bool, bool] ön yükleme; esik: '6/2' | '7/3'; dil: 'cpp' | 'py'; sure: toplam süre (s)"""

    def __init__(self, robotlar, yuk, esik="6/2", dil="cpp", sure=600.0):
        self.robotlar, self.yuk, self.esik, self.dil, self.sure = list(robotlar), list(yuk), esik, dil, sure
        n = int(min(3, max(1, (os.cpu_count() or 2) - 1), max(1, bos_bellek_mb() // 300)))
        self.havuz = cf.ProcessPoolExecutor(max_workers=n)
        self.isci = n
        self.t0 = time.time()
        self.asama, self.mesaj, self.bitti, self.hata = "olcum", "Robotlar ölçülüyor", False, None
        self.profil, self.aday, self.sira = {}, [], 0
        self.sonuc = []                                     # [dict(pl, ozet, kaynak, awp, puan, son, denemeler=[...])]
        self.isler = {self.havuz.submit(calis.profil_isi, r): ("olcum",) for r in dict.fromkeys(self.robotlar)}
        self.elenen = 0

    # ------------------------------------------------------------ durum
    def gecen(self):
        return time.time() - self.t0

    @staticmethod
    def oran(s):
        n = len(s["denemeler"])
        return sum(d[1] for d in s["denemeler"]) / n if n else 0.0

    def anahtar(self, s):
        """Önce güvenilirlik (az denemeye temkinli), sonra puan, sonra hız."""
        n, a = len(s["denemeler"]), sum(d[1] for d in s["denemeler"])
        p = sum(d[2] for d in s["denemeler"]) / n if n else s["puan"]
        return (round((a + 1) / (n + 2), 2) if s["awp"] or a else 0.0, round(p), -s["son"])

    def siralama(self):
        return sorted(self.sonuc, key=self.anahtar, reverse=True)

    def dur(self, mesaj="Durduruldu"):
        if not self.bitti:
            self.bitti, self.mesaj, self.asama = True, mesaj, "bitti"
            surecler = list((getattr(self.havuz, "_processes", None) or {}).values())
            self.havuz.shutdown(wait=False, cancel_futures=True)
            for p in surecler:                              # süren koşuları beklemeden kes (yalnız bu üretimin süreçleri)
                try:
                    p.terminate()
                except Exception:
                    pass
            self.isler = {}

    # ------------------------------------------------------------ ilerlet
    def adim(self):
        """Biten işleri topla, yenilerini ver. Değişiklik olduysa True."""
        if self.bitti:
            return False
        degisti = False
        for f in [f for f in self.isler if f.done()]:
            tur = self.isler.pop(f)
            degisti = True
            try:
                r = f.result()
            except Exception as e:
                if tur[0] in ("olcum", "ara"):
                    self.hata = f"{type(e).__name__}: {e}"
                    self.dur("Üretim başarısız: " + self.hata)
                    return True
                self.elenen += 1
                continue
            getattr(self, "_" + tur[0])(r, *tur[1:])
            if self.bitti:
                return True
        if self.gecen() > self.sure:
            self.dur("Süre doldu")
            return True
        if self.asama == "calis":
            while len(self.isler) < self.isci and self._is_ver():
                degisti = True
            if not self.isler:
                self.dur("Tamamlandı")
                return True
        return degisti

    def _olcum(self, r):
        self.profil[r[0]] = r[1]
        if len(self.profil) == len(set(self.robotlar)):
            self.asama, self.mesaj = "ara", "Yollar ve iş paylaşımları aranıyor"
            self.isler[self.havuz.submit(calis.ara_isi, self.robotlar, self.yuk, self.esik, self.profil)] = ("ara",)

    def _ara(self, r):
        A, self.mesaj = r
        self.plan_mesaji = self.mesaj
        # aynı iş paylaşımının ikizlerini geriye at: önce farklı fikirler denensin
        say, sirali = {}, []
        for a in A:
            k = tuple(plan.ozet(a))
            say[k] = say.get(k, 0) + 1
            sirali.append((say[k], a["sure"], len(sirali), a))
        sirali.sort(key=lambda x: (x[0] > 1, x[0], x[1], x[2]))
        self.aday = [x[3] for x in sirali][:AYAR_COK]
        self.asama = "calis"
        if not self.aday:
            self.dur(self.mesaj)

    def _ayar(self, r, a):
        if r["kaynak"] is None or not (r["awp"] or (not a["awp"] and r["puan"] > 0 and not any(str(n).startswith("CEZA") for n in r["neden"]))):
            self.elenen += 1
            return
        self.sonuc.append(dict(pl=a, ozet=plan.ozet(a), kaynak=r["kaynak"], awp=r["awp"], puan=r["puan"], son=r["son"], neden=r["neden"],
                               hata=r["hata"], denemeler=[], verilen=0))

    def _dene(self, r, s):
        s["denemeler"] += r

    def _is_ver(self):
        kalan = self.sure - self.gecen()
        ayarda = sum(1 for t in self.isler.values() if t[0] == "ayar")
        eksik = [s for s in self.sonuc if s["verilen"] < ILK_DENEME]
        # önce ayarlanmış planların ilk denemeleri; süre varken yeni plan; sonra en iyilerin güvenini artır
        if eksik and not (self.sira < len(self.aday) and ayarda == 0 and kalan > .45 * self.sure):
            return self._deneme_ver(eksik[0])
        if self.sira < len(self.aday) and kalan > .35 * self.sure and len(self.sonuc) < 6:
            a = self.aday[self.sira]
            self.sira += 1
            self.isler[self.havuz.submit(calis.ogret, self.robotlar, self.yuk, self.esik, self.profil, a, self.dil)] = ("ayar", a)
            self.mesaj = f"{self.plan_mesaji}; {self.sira}. plan simülasyonda ayarlanıyor"
            return True
        if eksik:
            return self._deneme_ver(eksik[0])
        if ayarda or not self.sonuc:
            return False
        for s in self.siralama()[:2]:
            if s["verilen"] < EN_COK_DENEME:
                return self._deneme_ver(s)
        return False

    def _deneme_ver(self, s):
        t = list(range(s["verilen"] + 1, s["verilen"] + 1 + PARCA))
        s["verilen"] += PARCA
        self.isler[self.havuz.submit(calis.dene, self.robotlar, self.yuk, self.esik, s["pl"], s["kaynak"], self.dil, t)] = ("dene", s)
        self.mesaj = "Planlar başlangıç hatasıyla deneniyor"
        return True


S_ILK, S_COK, S_AYAR, S_PLAN = 4, 20, 9, 5      # Skills: planın ilk/en çok deneme sayısı, ayarlanacak en çok plan, tutulacak en çok plan


class SkillsUretim(Uretim):
    """60 saniyelik tek robotlu otonom: planlar sapmalı denemelerdeki ortalama puana göre sıralanır. denemeler: [(tohum, puan, orta alanda mı)]"""

    def __init__(self, robot, yuk, dil="cpp", sure=600.0):
        super().__init__([robot], [yuk], dil=dil, sure=sure)
        self.robot, self.on = robot, bool(yuk)
        self.mesaj = "Robot ölçülüyor"

    @staticmethod
    def oran(s):
        n = len(s["denemeler"])
        return sum(d[1] for d in s["denemeler"]) / n if n else 0.0

    def anahtar(self, s):
        """Ortalama puan (henüz denenmemiş plan sapmasız puanının %85'iyle), sonra en düşük puan, sonra hız."""
        n = len(s["denemeler"])
        return (round(self.oran(s) if n else .85 * s["puan"], 1), min((d[1] for d in s["denemeler"]), default=0), -s["son"])

    def _olcum(self, r):
        self.profil[r[0]] = r[1]
        self.asama, self.mesaj = "ara", "60 saniyelik planlar aranıyor"
        self.isler[self.havuz.submit(skills.ara_isi, self.robot, self.on, r[1])] = ("ara",)

    def _ara(self, r):
        self.aday, self.mesaj = r
        self.plan_mesaji = self.mesaj
        self.aday, self.asama = self.aday[:S_AYAR], "calis"
        if not self.aday:
            self.dur(self.mesaj)

    def _ayar(self, r, a):
        if r["kaynak"] is None or r["puan"] <= 0:
            self.elenen += 1
            return
        self.sonuc.append(dict(pl=a, ozet=a["ozet"], kaynak=r["kaynak"], awp=False, puan=r["puan"], son=r["son"], neden=r["neden"], hata=r["hata"],
                               gorev=r["gorev"], denemeler=[], verilen=0))

    def _is_ver(self):
        kalan = self.sure - self.gecen()
        ayarda = sum(1 for t in self.isler.values() if t[0] == "ayar")
        eksik = sorted((s for s in self.sonuc if s["verilen"] < S_ILK), key=self.anahtar, reverse=True)
        yeni = self.sira < len(self.aday) and kalan > .3 * self.sure and len(self.sonuc) + ayarda < S_PLAN
        if yeni and (not eksik or not ayarda and self.isci > 1):         # tek işlemle: önce hazır planın denemeleri bitsin
            a = self.aday[self.sira]
            self.sira += 1
            self.isler[self.havuz.submit(skills.ogret, self.robot, self.on, self.profil[self.robot], a, self.dil)] = ("ayar", a)
            self.mesaj = f"{self.plan_mesaji}; {self.sira}. plan simülasyonda ayarlanıyor"
            return True
        if eksik:
            return self._deneme_ver(eksik[0])
        if ayarda or not self.sonuc:
            return False
        for s in self.siralama()[:2]:
            if s["verilen"] < S_COK:
                return self._deneme_ver(s)
        return False

    def _deneme_ver(self, s):
        s["verilen"] += 1
        self.isler[self.havuz.submit(skills.dene, self.robot, self.on, s["pl"], s["kaynak"], self.dil, [s["verilen"]])] = ("dene", s)
        self.mesaj = "Planlar başlangıç hatasıyla deneniyor"
        return True
