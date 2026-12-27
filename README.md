# VEX Otonom Simülatörü

VEX V5 **Override** otonomunu bilgisayarda deneyen Windows uygulaması. VEXcode kodunuzu yazarsınız, robotunuz gerçek fizikle sahada oynar; puan, AWP ve cezalar kılavuz v2.1'e göre hesaplanır.

[![İki robotun otonomu oynarken kod ve zaman akışı](cad2/belgeler/tanitim/kod.gif)](cad2/belgeler/tanitim/tanitim.mp4)

**[Tanıtım videosunu izle](cad2/belgeler/tanitim/tanitim.mp4)** (1 dakika): kod, görev etiketleri, 2'ye 2 maç, otonom üretici, robotlar, İngilizce ve açık tema.

## Neler yapıyor

- **Kod çalıştırma:** VEXcode C++ ve Python. Çalışan satır işaretlenir, kod değişince maç baştan oynar, hatalar satırıyla ve Türkçe gösterilir.
- **Gerçek fizik:** Motor, teker sürtünmesi, çarpışma ve devrilme (MuJoCo). Kod sahadaki yerini bilmez, gerçek robottaki gibi yalnız sensörlerini okur.
- **Görev etiketleri:** Zaman akışındaki her görev, onu yapan kod satırlarıyla aynı numarayı taşır. Göreve tıklayınca maç o ana sarılır.
- **100 deneme testi:** Başlangıç hatası ekleyip (±1 cm, ±1°) AWP yüzdesini ve başarısızlık nedenlerini verir.
- **Robot ekleme:** STEP ya da STL dosyasından teker, kaldırma (tek kol, 4 bar, DR4B, asansör) ve kıskaç tanımlama.
- **Skills otonomu:** 60 saniye, tek robot, Skills sahası ve puanlaması. Kendi sayfasında oynatılır. Hazır örnekler: `skills_axon` (68 puan), `skills_assembly2` (48 puan). Kırmızı yükleyiciler, GPS sensörü ve otomatik kod üretme isteğe bağlıdır.
- **AWP kodu üretme:** Sağ ve sol robot için plan arar, ayarlar, kodunu yazar.
- **2'ye 2 maç:** Dört robot aynı sahada canlı; puan, 12 puanlık otonom bonusu, kazanma yüzdesi.
- **Takımlar:** Numara, okul, robotlar, otonomlar ve maç geçmişi. Kayıtlar yalnız kendi bilgisayarınızda durur.
- **Gerçek maçlar:** Takımların ve etkinliklerin resmî sonuçları VEX Events'ten, kendi erişim anahtarınızla.
- **Video:** Saha ve kod yan yana, mp4.
- **Dil ve tema:** Türkçe ve İngilizce, koyu ve açık.

## Ekranlar

**Hangi satır hangi işi yapıyor?** Göreve tıkla, kodu işaretlensin.

![Göreve tıklayınca maçın sarılması ve kodun işaretlenmesi](cad2/belgeler/tanitim/etiket.gif)

**2'ye 2 maç:** iki ittifak aynı sahada, puan ve AWP canlı.

![2'ye 2 maç](cad2/belgeler/ekran/mac.png)

**Skills:** tek robot, 60 saniye; puan çeyrek çeyrek dökülür.

![Skills sayfası, AXON 68 puan](cad2/belgeler/ekran/skills.png)

**Otonom üretici:** planlar, seçili planın akışı ve iki robotun kodu.

![Otonom üretici](cad2/belgeler/ekran/uret.png)

| | |
|---|---|
| ![Ana sayfa](cad2/belgeler/ekran/ana.png) Ana sayfa | ![Robotlar](cad2/belgeler/ekran/robot.png) Robotlar |
| ![Takımlar](cad2/belgeler/ekran/takim.png) Takımlar ve maç geçmişi | ![Kılavuz](cad2/belgeler/ekran/kilavuz.png) Uygulama içi kılavuz |

**İngilizce ve açık tema**

![İngilizce arayüz, açık tema](cad2/belgeler/ekran/acik_en.png)

## Kurulum

Gerekenler: Windows ve Python 3.13. Komutları `cad2` klasöründe sırayla çalıştırın.

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r gereksinimler.txt
```
```powershell
.\Simulator.bat
```

Sonraki açılışlarda yalnız `Simulator.bat` dosyasına çift tıklayın.

## İlk deneme

1. Ana sayfada **Örnek otonomu izle** düğmesine basın. İki robot 15 saniyede 60 puan ve AWP alır.
2. Zaman akışında bir göreve tıklayın; kodu işaretlenir.
3. Kodun başındaki sayılardan birini değiştirin; maç yeni kodla baştan oynar.
4. Soldaki menüden **Maç** (Ctrl+M) ile iki projeyi karşılaştırın.

## Belgeler

| Konu | Sayfa |
|---|---|
| Ekran, kısayollar, projeler | [Uygulamayı kullanma](cad2/belgeler/kullanim.md) |
| Desteklenen C++ ve Python komutları | [VEXcode desteği](cad2/belgeler/vexcode.md) |
| Kendi robotunu ekleme | [Robot kaydı](cad2/belgeler/robot-kaydi.md) |
| Otomatik otonom | [Otonom kodu üretme](cad2/belgeler/awp-uretici.md) |
| Dört robotlu maç, takımlar | [2'ye 2 maç ve takımlar](cad2/belgeler/mac-ve-takimlar.md) |
| Örnek senaryolar ve gerçekçilik | [Hazır otonom senaryoları](cad2/belgeler/otonom-senaryolari.md) |
| Kılavuzla farklar | [Kural karşılaştırması](cad2/oyun/KURAL_KARSILASTIRMA.md) |
| Eklemler, varsayımlar, testler | [Fizik ve hazır robotlar](cad2/belgeler/fizik-ve-robotlar.md) |
| Kod yapısı | [Geliştirme](cad2/belgeler/gelistirme.md) |

## Depo düzeni

| Klasör | İçerik |
|---|---|
| [`cad2/`](cad2/README.md) | **Uygulama.** Güncel geliştirme burada |
| [`pkg/`](pkg/README.md) | İlk eğitim ortamı ve eğitilmiş modeller (değiştirilmiyor) |
| `site/` | Eğitim sonuçlarının web görüntüleyicisi |

## Bilinen sınırlar

- Sonuçlar gerçek robotla karşılaştırılarak ayarlanmadı. Lastik sürtünmesi ve bazı kütleler varsayımdır; gerçek robotta mesafeleri yeniden deneyin.
- Yalnız otonom var (15 saniye maç, 60 saniye Skills), sürücü dönemi yok.
- C++ kodu gerçek VEX derleyicisiyle değil, uygulamanın yorumlayıcısıyla çalışır. İşaretçi, sınıf ve `thread` desteklenmez.
- Otonom üretici rakip ittifakı hesaba katmaz ve 7 yarım / 3 goal eşiğine ulaşamaz.
- İngilizce arayüzde hazır kodların yorumları ve dışa aktarılan videonun içindeki yazılar Türkçe kalır.
- Kurulum paketi (.exe) henüz yok.

## Yol haritası

- [x] Kod ve simülasyon ekranı
- [x] CAD'den robot kaydı
- [x] AWP kodu üretme
- [x] 2'ye 2 maç ve takım kayıtları
- [x] Yeni arayüz: ana sayfa, zaman akışı, görev etiketleri, kılavuz, İngilizce, açık tema
- [x] 60 saniyelik Skills otonomu
- [x] Skills: yükleyiciler, GPS, otomatik kod üretme
- [x] Gerçek robot ölçümleriyle ayar (kütle ve süreler)
- [ ] Ölçüm videosunda kare işaretleme
- [x] Takımların gerçek maç istatistikleri (VEX Events)
- [ ] Hesap ve paylaşım
- [ ] FRC desteği
