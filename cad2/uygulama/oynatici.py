"""Kod ve Maç ekranlarının ortak oynatması: canlı simülasyon, geri sarma, görev seçimi, zaman akışı ve olay şeridi.

Geri sarma kayıttan gösterir (akis.Izleyici.kareler); simülasyon ileride kaldığı yerde bekler. Kayıt bitince canlı devam eder.
"""
import re

from uygulama import tema
from uygulama.adlar import bas_buyuk, okunur, tur
from uygulama.akis import skor_al, toggle_seridi


class Oynatici:
    """Sınıfa eklenen parça. Kullanan pencere: self.mac, kos, saha, akis, olaylar, izleyici, bak_t, sabit, onceki ve aşağıdaki üç işlev:
    _robot_adi(i), _serit_adi(i), _toggle_gruplari() -> [(ad, (toggle, ...))]"""

    def oynatici_kur(self):
        self.izleyici = None
        self.bak_t = None               # geri sarılan an (None: canlı)
        self.sabit = None               # kullanıcının seçtiği görev (robot, no)
        self.onceki = None              # [(görevler)]: aynı kodun önceki tam koşusu
        self.gorevler = []
        self.akis.zamana_git.connect(self.zamana_git)
        self.akis.gorev_secildi.connect(self.gorev_sec)

    def ittifak_renk(self, i):
        return tema.KIRMIZI if self.mac.alliance[i] == 1 else tema.MAVI

    def izlemeye_basla(self, kaynaklar):
        from uygulama.akis import Izleyici
        self.izleyici = Izleyici(self.mac, self.kos, kaynaklar)
        self.bak_t = self.sabit = None
        self.olaya_kadar = None
        imza = (list(kaynaklar.values()) if isinstance(kaynaklar, dict) else list(kaynaklar), [r.pose()[0][:2].round(3).tolist() for r in self.mac.robots])
        if imza != getattr(self, "_kosu_imza", None):      # kod ya da başlangıç değişti: önceki koşunun görevleri geçersiz
            self._kosu_imza, self.onceki = imza, None
        self.saha.gecmis = self.saha.son_olay = None

    # ------------------------------------------------------------ geri sarma
    def zamana_git(self, t):
        """Kaydedilen bir ana git; henüz oynanmamış an istenirse canlı uca döner."""
        if self.izleyici is None:
            return
        self.oynatmayi_durdur()
        self.sabit = None
        self._bak(t)

    def _bak(self, t):
        self.bak_t = None if t >= self.mac.t - 1e-6 else max(0.0, t)
        self.saha.gecmis = None
        if self.bak_t is not None:
            k = self.izleyici.kare(self.bak_t)
            self.saha.gecmis = (k["qpos"], k["poz"])
        self.saha.ciz()
        self._guncelle()

    def olaya_git(self, yon):
        """Bir önceki / sonraki önemli olaya git. İleride olay yoksa simülasyon o olaya kadar yürütülür."""
        if self.izleyici is None:
            return
        t = self.goruntu_t()
        L = [a for a, x in self.mac.events if tur(x) != "soluk"]
        self.oynatmayi_durdur()
        self.sabit = None
        if yon < 0:
            self._bak(max([a for a in L if a < t - .06], default=0.0))
        elif any(a > t + .06 for a in L):
            self._bak(min(a for a in L if a > t + .06) + .01)
        elif not self.kos.over:
            self._bak(self.mac.t)
            self.olaya_kadar = len(self.mac.events)
            self.oynatmayi_surdur()

    def goruntu_t(self):
        return self.mac.t if self.bak_t is None else self.bak_t

    def kayittan_oynat(self, dt):
        """Geri sarılmış görüntüyü dt kadar ilerlet. True: kayıt bitti, canlıya geçildi."""
        t = self.bak_t + dt
        if t >= self.mac.t:
            self.bak_t = None
            self.saha.goster(None)
            return True
        self.bak_t = t
        k = self.izleyici.kare(t)
        self.saha.gecmis = (k["qpos"], k["poz"])
        return False

    # ------------------------------------------------------------ görevler
    def gorev_sec(self, i, no):
        """Görevi seç: kodu işaretlensin, saha görevin başına sarılsın (oynandıysa)."""
        if self.izleyici is None:
            return
        self.oynatmayi_durdur()
        g = next((g for g in self.gorevler[i] if g.no == no), None)
        self.sabit = (i, no)
        if g is not None and g.t0 < self.mac.t:
            self._bak(g.t0)
        else:
            self._guncelle()

    def etkin_gorev(self, i, t):
        """t anında i. robotun yaptığı görevin numarası."""
        if self.sabit is not None and self.sabit[0] == i:
            return self.sabit[1]
        return next((g.no for g in self.gorevler[i] if g.t0 <= t < g.t1 or g.durum == "suruyor" and t >= g.t0), None)

    def etiket_gorevleri(self, i):
        """Kodda işaretlenecek görevler: önceki tam koşu varsa tamamı, yoksa şimdiye kadar yapılanlar."""
        return self.onceki[i] if self.onceki and len(self.onceki[i]) >= len(self.gorevler[i]) else self.gorevler[i]

    # ------------------------------------------------------------ ekran
    def goruntu(self):
        """Ekranda gösterilecek (skor, satırlar, durum yazıları, olay sayısı): canlı ya da geri sarılan andaki."""
        if self.bak_t is not None:
            k = self.izleyici.kare(self.bak_t)
            return k["skor"], k["satir"], k["durum"], k["n_olay"]
        P = self.kos.progs if self.kos is not None else [None] * len(self.mac.robots)
        return skor_al(self.mac), [p.current_line if p else None for p in P], [p.status if p else "" for p in P], len(self.mac.events)

    def akisi_ciz(self):
        m, n = self.mac, len(self.mac.robots)
        iz = self.izleyici
        self.gorevler = [iz.gorevler(i) for i in range(n)] if iz is not None else [[] for _ in range(n)]
        t = self.goruntu_t()
        _, _, durum, _ = self.goruntu()
        S = [dict(ad=self._serit_adi(i), ittifak=m.alliance[i], gorevler=self.gorevler[i], hayalet=self.onceki[i] if self.onceki and self.bak_t is None else None, durum=durum[i])
             for i in range(n)]
        G = self._toggle_gruplari()
        T = toggle_seridi(iz.toggles if iz is not None else [], [g for _, g in G], min(m.t, m.seconds)) if iz is not None else [[] for _ in G]
        self.akis.ayarla(t, S, [(a, L) for (a, _), L in zip(G, T)], self.sabit, m.seconds)

    def olaylari_yaz(self, n_goster):
        """Yeni olayları listeye ekle; sahadaki şeritte görünen andaki son önemli olay yazar."""
        m = self.mac
        while self.n_olay < len(m.events):
            t, x = m.events[self.n_olay]
            self.olaylar.olay(t, x, self._robot_adi, self.kimlikler)
            self.n_olay += 1
        son = next(((t, x) for t, x in reversed(m.events[:n_goster]) if tur(x) != "soluk"), None)
        if son is None or self.goruntu_t() - son[0] > 4 and m.result is None:
            self.saha.son_olay = None
            return
        t, x = son
        r = re.match(r"r(\d)", x)
        renk = self.ittifak_renk(int(r[1])) if r else tema.KIRMIZI if "KIRMIZI" in x else tema.MAVI if "MAVİ" in x else "#38414e"
        self.saha.olay_yaz(t, bas_buyuk(okunur(x, self._robot_adi, self.kimlikler)), renk)

    def kosu_bitti(self):
        """Tam koşunun görevlerini sakla: sonraki koşuda ileride yapılacaklar önceden görünür."""
        self.onceki = [self.izleyici.gorevler(i) for i in range(len(self.mac.robots))]

