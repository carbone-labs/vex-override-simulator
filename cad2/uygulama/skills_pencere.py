"""Skills sayfası: tek robotla 60 saniyelik otonom. Skills projesini seç, canlı izle, geri sar, 100 denemede ortalama puanı gör.

Oynatma, geri sarma, olaylar ve kod sekmesi Maç sayfasıyla ortaktır (MacPenceresi); burada yalnız farklı olanlar var.
"""
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from uygulama import isci, tema
from uygulama.adlar import RENK_AD, YER_AD, bas_buyuk, goal_adi
from uygulama.dil import C, hata, sayi
from uygulama.mac_pencere import MacPenceresi
from uygulama.skills_ayar import YukleyiciDialog
from uygulama.skor import yaz
from vexsim.game import ORTA_PUAN, WEDGE
from vexsim.proje import Karsilasma, Proje
from vexsim.yer import PROJELER, ornek_mi, proje_adlari, ust_klasor

CEYREKLER = (("left", 1), ("bottom", 1), ("top", -1), ("right", -1))


class Kosu:
    """Bir Skills projesinin diskteki hali, Karsilasma ile aynı arayüzde."""

    def __init__(self, pr):
        self.pr, self.sure, self.awp = pr, pr.sure, pr.awp
        self.kadro = [Karsilasma.uye(pr, 0, "kirmizi")]

    def mac(self, visual=True):
        return self.pr.mac(visual)

    def baslangiclar(self, *a):
        return self.pr.baslangiclar(*a)

    def duvarsizlar(self):
        return self.pr.duvarsizlar()

    def kosucu(self, mac):
        return self.pr.kosucu(mac, {0: self.kadro[0]["kaynak"]})


def skills_projeleri():
    """[(ad, klasör)]: kullanıcının Skills projeleri, sonra örnekler."""
    out = []
    for ust, ek in (("projeler", ""), ("otonom", f" ({C('örnek')})")):
        kok = ust_klasor(ust)
        for d in proje_adlari(ust):
            try:
                pr = Proje.ac(os.path.join(kok, d))
                if pr.skills:
                    out.append((C(pr.ad) + ek, pr.klasor))
            except (OSError, ValueError, KeyError):
                continue
    return out


class SkillsPenceresi(MacPenceresi):
    IKILI, SURE = False, 60
    BOS_YAZI = "Sağdan bir Skills projesi seçip başlatın"
    KURULUYOR = "Saha ve robot kuruluyor..."
    KURULAMADI = "Skills başlatılamadı"
    BASLAT, BASTAN = "Skills'i başlat", "Baştan başlat"
    ILK_SEKME = "Koşu"
    TEST_YAZISI = "Seçili projeyi 100 kez oynatır; her seferinde robotun yeri, pil, motor, zemin, yön sensörü ve parça yerleri biraz değişir."
    TEST_SUTUN = ("Deneme", "Neden", "Puan", "Orta alan")

    # ------------------------------------------------------------------ arayüz
    def _kadro_kur(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(6)
        x = QLabel(C("Skills projesi"))
        x.setFont(tema.baslik(17))
        v.addWidget(x)
        self.c_pr = QComboBox()
        self.c_pr.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.c_pr.setMinimumContentsLength(16)
        v.addWidget(self.c_pr)
        h = QHBoxLayout()
        for t, fn in (("Klasör seç...", self._klasor_sec), ("Kodu düzenle", self.duzenle), ("Yeni proje", lambda: self.ana.yeni_proje(True))):
            b = QPushButton(C(t))
            b.clicked.connect(lambda _, fn=fn: fn())
            h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        h = QHBoxLayout()
        b = QPushButton(C("Yükleyiciler..."))
        b.clicked.connect(lambda: self.yukleyiciler())
        h.addWidget(b)
        self.yuk_ozet = QLabel()
        self.yuk_ozet.setStyleSheet(f"color:{tema.SOLUK}")
        h.addWidget(self.yuk_ozet, 1)
        v.addLayout(h)
        self.c_pr.currentIndexChanged.connect(self._yuk_ozeti)
        v.addSpacing(6)
        self.b_basla = QPushButton(C(self.BASLAT))
        self.b_basla.setProperty("ana", "1")
        self.b_basla.setMinimumHeight(42)
        self.b_basla.setToolTip("F5")
        self.b_basla.clicked.connect(lambda: self.basla())
        v.addWidget(self.b_basla)
        v.addSpacing(8)
        self.sonuc = QLabel(C("Puan dökümü"))
        self.sonuc.setFont(tema.baslik(18))
        self.sonuc.setWordWrap(True)
        v.addWidget(self.sonuc)
        g = QGridLayout()
        g.setVerticalSpacing(5)
        g.setHorizontalSpacing(16)
        g.setColumnStretch(0, 1)
        self.satir, n = {}, 0

        def ekle(k, ad, alt=False):
            nonlocal n
            a, b = QLabel(ad), QLabel("-")
            a.setContentsMargins(14 if alt else 0, 0, 0, 0)
            a.setStyleSheet(f"color:{tema.SOLUK if alt else tema.YAZI}")
            b.setAlignment(Qt.AlignRight)
            g.addWidget(a, n, 0)
            g.addWidget(b, n, 1)
            self.satir[k], n = b, n + 1
        for c, _ in CEYREKLER:                              # çeyrek: toggle'ın rengi ve altında iki goal'ü
            ekle("tg_" + c, bas_buyuk(C("{yer} toggle", yer=YER_AD(c))))
            for q in (q for q, y in WEDGE.items() if y == c):
                ekle(q, bas_buyuk(C("{ad} goal", ad=goal_adi(q))), True)
        ekle("center", bas_buyuk(C("{ad} goal", ad=goal_adi("center"))))
        ekle("orta", C("Orta alanda bitirmek"))
        ekle("ceza", C("Ceza"))
        v.addLayout(g)
        v.addStretch(1)
        return w

    def _kod_kur(self):
        w = super()._kod_kur()
        self.c_robot.setVisible(False)                      # tek robot: seçim gerekmez
        return w

    def _test_kur(self):
        w, tb = super()._test_kur(), self.test_tablo
        for k, en in ((0, 74), (2, 54), (3, 84)):
            tb.setColumnWidth(k, en)
        return w

    # ------------------------------------------------------------------ seçim
    def secenekleri_doldur(self):
        """Skills projelerini tazele. Kod sayfasında açık olan proje Skills ise o seçilir, değilse seçili olan korunur."""
        ps, c = skills_projeleri(), self.c_pr
        ayni = lambda a, b: a and b and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
        pr = self.ana.pr
        eski = c.currentData() or (pr.klasor if pr is not None and pr.skills else None)
        elle = [(c.itemText(i), c.itemData(i)) for i in range(c.count()) if not any(ayni(c.itemData(i), k) for _, k in ps)]
        if pr is not None and pr.skills and not any(ayni(pr.klasor, k) for _, k in ps + elle):
            elle.append((C(pr.ad), pr.klasor))
        c.clear()
        for ad, k in ps + elle:
            c.addItem(ad, k)
        c.setCurrentIndex(max(0, next((i for i in range(c.count()) if ayni(c.itemData(i), eski)), 0)) if c.count() else -1)
        self._yuk_ozeti()

    def _klasor_sec(self, _=None):
        d = QFileDialog.getExistingDirectory(self, C("Proje klasörü (içinde proje.json olan)"), PROJELER)
        if not d:
            return
        try:
            pr = Proje.ac(d)
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, C("Proje değil"), C("Bu klasördeki proje açılamadı:") + f"\n{hata(e)}")
            return
        if not pr.skills:
            QMessageBox.information(self, C("Maç projesi"), C("Bu proje 15 saniyelik maç otonomu. Skills için Yeni proje ile bir Skills projesi açın."))
            return
        i = next((i for i in range(self.c_pr.count()) if os.path.normcase(os.path.abspath(self.c_pr.itemData(i))) == os.path.normcase(os.path.abspath(d))), -1)
        if i < 0:
            self.c_pr.addItem(C(pr.ad), d)
            i = self.c_pr.count() - 1
        self.c_pr.setCurrentIndex(i)

    def duzenle(self):
        """Seçili projeyi Kod sayfasında aç."""
        k = self.c_pr.currentData()
        if not k:
            return
        acik = self.ana.pr is not None and os.path.normcase(os.path.abspath(self.ana.pr.klasor)) == os.path.normcase(os.path.abspath(k))
        if acik or self.ana.proje_ac(k):
            self.ana.sayfa("kod")

    def _yuk_ozeti(self, _=None):
        """Seçili projenin yükleyici listesinin kısa özeti."""
        try:
            pr = Proje.ac(self.c_pr.currentData())
            self.saha.bos_robotlar, self.saha.bos_adlar = pr.robotlar, self.adlar
            self.saha.update()
            y = pr.veri.get("yukleyiciler") or {}
            a, b = len(y.get("alt") or []), len(y.get("ust") or [])
        except (OSError, ValueError, KeyError, TypeError):
            a = b = 0
        yaz(self.yuk_ozet, C("altta {a}, üstte {b} parça", a=a, b=b) if a or b else C("kullanılmıyor"))

    def yukleyiciler(self):
        """Seçili projenin yükleyici listesini düzenle ve proje.json'a yaz. Örnek projeler değişmez, kopyası alınır."""
        k, ana = self.c_pr.currentData(), self.ana
        if not k:
            return
        ayni = lambda a, b: os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
        try:
            pr = Proje.ac(k)
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, C("Proje açılamadı"), hata(e))
            return
        d = YukleyiciDialog(self, pr.veri.get("yukleyiciler"))
        if d.exec() != QDialog.Accepted:
            return
        y = d.deger()
        if not y["alt"] and not y["ust"]:
            pr.veri.pop("yukleyiciler", None)
        else:
            pr.veri["yukleyiciler"] = y
        if ornek_mi(k):
            QMessageBox.information(self, C("Örnek proje"), C("Örnek projeler değiştirilmez. Değişiklikleri yeni bir klasöre kaydedin."))
            kok = PROJELER
            os.makedirs(kok, exist_ok=True)
            yeni = QFileDialog.getExistingDirectory(self, C("Projeyi kaydetmek için boş bir klasör seçin"), kok)
            if not yeni:
                return
            if os.listdir(yeni):
                QMessageBox.warning(self, C("Klasör dolu"), C("Lütfen boş bir klasör seçin."))
                return
            pr.kaydet(klasor=yeni)
            self.secenekleri_doldur()
            i = next((i for i in range(self.c_pr.count()) if ayni(self.c_pr.itemData(i), yeni)), -1)
            if i < 0:
                self.c_pr.addItem(C(pr.ad), yeni)
                i = self.c_pr.count() - 1
            self.c_pr.setCurrentIndex(i)
        else:
            pr.kaydet()
            if ana.pr is not None and ayni(ana.pr.klasor, k):          # Kod sayfasında da açık: sahası yeni listeyle kurulsun
                ana.pr.veri.pop("yukleyiciler", None)
                if "yukleyiciler" in pr.veri:
                    ana.pr.veri["yukleyiciler"] = pr.veri["yukleyiciler"]
                ana.model_eski = True
                ana.proje_ac(k)
        self._yuk_ozeti()

    def karsilasma(self):
        k = self.c_pr.currentData()
        if not k:
            raise ValueError(C("Önce bir Skills projesi seçin."))
        try:
            return Kosu(Proje.ac(k)), False
        except (OSError, ValueError, KeyError) as e:
            raise ValueError(C("Proje açılamadı") + f": {self.c_pr.currentText()}\n{hata(e)}") from e

    # ------------------------------------------------------------------ ekran
    def _tabela_adlari(self):
        yaz(self.skor.ad[1], self._serit_adi(0))

    def _uye_adi(self, u):
        return self.adlar.get(u["robot"], u["robot"])

    def _robot_adi(self, i):
        return self._serit_adi(i)

    def _sonuc_yaz(self, skor, r):
        a = skor["ittifak"][1]
        ceza = "; ".join(self._metin(x) for x in r["ceza"]) if r else C("devrilme") if a["ceza"] else ""
        self.skor.guncelle(skor, ceza)
        yaz(self.sonuc, C("Sonuç: {p} puan", p=a["puan"]) if r else C("Puan dökümü"), f"color:{tema.BASLIK}")
        for c, al in CEYREKLER:
            t = skor["toggles"][c]
            yaz(self.satir["tg_" + c], RENK_AD(t), f"color:{ {1: tema.KIRMIZI_YAZI, -1: tema.MAVI_YAZI}[t] if t == al else tema.SOLUK}")
        for ad, p, _ in a["goller"]:
            yaz(self.satir[ad], str(p), f"color:{tema.YAZI if p else tema.SOLUK}")
        yaz(self.satir["orta"], str(ORTA_PUAN) if skor["ortada"] else "0", f"color:{tema.YAZI if skor['ortada'] else tema.SOLUK}")
        yaz(self.satir["ceza"], ceza or C("yok"), f"color:{tema.HATA if ceza else tema.SOLUK}")

    def _gecmise_yaz(self):
        """Skills koşusu takım geçmişine yazılmaz."""

    # ------------------------------------------------------------------ sapmalı denemeler
    @staticmethod
    def _deneme_isi(K):
        return isci.deneme, (K.pr.klasor, json.loads(json.dumps(K.pr.veri)), {0: K.kadro[0]["kaynak"]})

    def _sonuclari_yaz(self, sonuc, sure):
        self.sonuclar = sonuc
        oz = isci.ozet(sonuc)
        nom = next((r["puan"] for t, _, r in sonuc if t == 0), None)
        tam = sum(r["puan"] >= (nom or 0) for t, _, r in sonuc if t)
        self.test_ozet.setText(f"<span style='font-size:22px'><b>{C('ortalama {p} puan', p=sayi(oz['puan_ort'], 1))}</b></span><br>"
                               + C("En az {a}, en çok {b}. Hatasız koşu {p} puan.", a=oz["puan_min"], b=oz["puan_max"], p="-" if nom is None else nom) + "<br>"
                               + C("{k} / {n} deneme hatasız koşu kadar puan aldı.", k=tam, n=oz["n"]) + " "
                               + C("{n} deneme, {s} saniye sürdü.", n=oz["n"], s=f"{sure:.0f}") + "<br>"
                               + C("Bir denemeyi izlemek için satırına çift tıklayın."))
        tb = self.test_tablo
        tb.show()
        tb.setRowCount(len(sonuc))
        for s, (t, _, r) in enumerate(sonuc):
            neden = [self._metin(x) if self.K else x for x in (r.get("neden") or []) + ([] if r["puan"] >= (nom or 0) else r.get("ayrinti") or [])]
            for k, d in enumerate((C("hatasız") if t == 0 else f"#{t}", "; ".join(neden), r["puan"], C("evet") if r.get("ortada") else C("hayır"))):
                it = QTableWidgetItem(str(d))
                it.setToolTip("\n".join(neden))
                tb.setItem(s, k, it)
