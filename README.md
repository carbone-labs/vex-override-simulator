# VEX Otonom Simülatörü

VEX V5 **Override** otonomunu bilgisayarda deneyen Windows uygulaması. VEXcode kodunuzu yazarsınız, robotunuz gerçek fizikle sahada oynar; puan, AWP ve cezalar kılavuz v2.1'e göre hesaplanır.

![Ana pencere: solda saha, sağda iki robotun kodu](cad2/belgeler/ekran/ana.png)

## Neler yapıyor

- **Kod çalıştırma:** VEXcode C++ ve Python. Çalışan satır işaretlenir, kod değişince maç baştan oynar, hatalar satırıyla ve Türkçe gösterilir.
- **Gerçek fizik:** Motor, teker sürtünmesi, çarpışma ve devrilme (MuJoCo). Kod sahadaki yerini bilmez, gerçek robottaki gibi yalnız sensörlerini okur.
- **100 deneme testi:** Başlangıç hatası ekleyip (±1 cm, ±1°) AWP yüzdesini ve başarısızlık nedenlerini verir.
- **Robot ekleme:** STEP ya da STL dosyasından teker, kaldırma (tek kol, 4 bar, DR4B, asansör) ve kıskaç tanımlama.
- **AWP kodu üretme:** Sağ ve sol robot için plan arar, ayarlar, kodunu yazar.
- **2'ye 2 maç:** Dört robot aynı sahada canlı; puan, 12 puanlık otonom bonusu, kazanma yüzdesi.
- **Takımlar:** Numara, okul, robotlar, otonomlar ve maç geçmişi. Kayıtlar yalnız kendi bilgisayarınızda durur.
- **Video:** Saha ve kod yan yana, mp4.

![2'ye 2 maç: iki ittifak aynı sahada](cad2/belgeler/ekran/mac.png)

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

1. **Proje → Örnek projeler** menüsünden `senaryo_AWP_assembly2_sag_axon_sol` projesini açın.
2. **Çalıştır** (F5) deyin. İki robot 15 saniyede 60 puan ve AWP alır.
3. Kodun başındaki sayılardan birini değiştirin; maç yeni kodla baştan oynar.
4. **Maç → 2'ye 2 maç** (Ctrl+M) ile iki projeyi karşılaştırın.

## Belgeler

| Konu | Sayfa |
|---|---|
| Ekran, kısayollar, projeler | [Uygulamayı kullanma](cad2/belgeler/kullanim.md) |
| Desteklenen C++ ve Python komutları | [VEXcode desteği](cad2/belgeler/vexcode.md) |
| Kendi robotunu ekleme | [Robot kaydı](cad2/belgeler/robot-kaydi.md) |
| Otomatik otonom | [AWP kodu üretme](cad2/belgeler/awp-uretici.md) |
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
- Yalnız 15 saniyelik otonom var, sürücü dönemi yok.
- C++ kodu gerçek VEX derleyicisiyle değil, uygulamanın yorumlayıcısıyla çalışır. İşaretçi, sınıf ve `thread` desteklenmez.
- AWP üretici rakip ittifakı hesaba katmaz ve 7 yarım / 3 goal eşiğine ulaşamaz.
- Kurulum paketi (.exe) henüz yok.

## Yol haritası

- [x] Kod ve simülasyon ekranı
- [x] CAD'den robot kaydı
- [x] AWP kodu üretme
- [x] 2'ye 2 maç ve takım kayıtları
- [ ] Arayüz iyileştirmeleri
- [ ] Gerçek robot ölçümleriyle ayar
- [ ] Takımların gerçek maç istatistikleri
- [ ] Hesap ve paylaşım
- [ ] FRC desteği
