# 2'ye 2 maç ve takımlar

[← Belgeler](README.md)

Dört robotlu otonom maçı ve takım kayıtları.

![2'ye 2 maç](ekran/mac.png)

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

## Maç

**Maç** sayfası (Ctrl+M) iki ittifakın otonomunu aynı sahada canlı oynatır.

- **Projeyle:** Kırmızı ve mavi için birer proje seçin (aynı proje de olur).
- **Takımla:** Dört yer için kayıtlı takım seçin (her ittifakta bir sağ, bir sol). Biten maç dört takımın geçmişine yazılır.
- **Mavi:** Kod ve başlangıç yeri kırmızıya göre yazılmış hâliyle kalır; robot sahada 180° döndürülmüş başlar. Mavinin sağı üst duvar, solu sağ duvardır.
- **Skor:** Puan, otonom bonusu, AWP, toggle ve cezalar iki ittifak için ayrı gösterilir. AWP eşiği ve süre kırmızı projeden gelir; takım maçında 6/2 ve 15 saniyedir.
- **Otonom bonusu (SC7, GG13):** Çok puan alan ittifaka 12, eşitlikte 6 + 6. İhlal yapan ittifak bonusu kaybeder; ikisi de yaparsa bonus verilmez.
- **100 deneme:** Robotların yeri, pil, motor, zemin, yön sensörü ve parça yerleri her seferinde biraz değişir; kazanma ve AWP yüzdesini gösterir. Satıra çift tıklayınca o deneme izlenir. Durdurulursa biten denemelerle sonuç verilir.
- **Kod diskten okunur:** Kod sayfasında kaydedilmemiş değişiklik varsa önce sorulur. Kod değişince **Seçilen maçı baştan başlat** deyin.
- **İzleme:** Zaman akışında göreve ya da zamana tıklayınca maç oraya sarılır. **Bir olay geri / ileri** önemli anlar arasında gezer. **Kod** sekmesi seçilen robotun kodunu görev etiketleriyle gösterir.
- Üretici rakibi hesaba katmaz.

## Takımlar

![Takımlar](ekran/takim.png)

**Takımlar** sayfası (Ctrl+T): takım numarası, adı, okul, şehir, robotlar, sağ ve sol otonom, maç geçmişi. Kayıtlar yalnız bu bilgisayarda, `takimlar/<numara>.json` dosyalarında durur ve GitHub'a gönderilmez. Otonom bir kopya değil, projedeki koda bağlantıdır: projede kod değişince takımınki de değişir.

## Gerçek maçlar

**Gerçek maçlar** sayfası, kayıtlı takımların ve izlenen etkinliklerin resmî sonuçlarını VEX Events'in veri servisinden (`https://events.vex.com/api/v2`) yalnız okur. Kod: `vexsim/gercek.py` ve `uygulama/gercek_pencere.py`.

- **Anahtar:** Her kullanıcı kendi erişim anahtarını VEX Events'ten alır ve uygulamaya kendisi girer. Anahtar `gercek/anahtar.bin` dosyasında Windows'un kullanıcıya özel şifrelemesiyle durur; `gercek/` klasörü GitHub'a gönderilmez.
- **Takım:** Bu sezonun maçları, etkinliklerdeki sırası, Skills puanları ve aynı takımın simülasyon sonuçları.
- **Güncel yarışmalar:** Bugün süren ve önümüzdeki 30 günde başlayacak yarışmalar; ülkeye ve ada göre süzülür, **İzle** ile takibe alınır. Listede olmayan etkinlik koduyla (VE-V5-26-67534 gibi) eklenir.
- **Etkinlik:** Seçili grubun bütün maçları ve sıralaması.
- **Sekmeler:** Maçlar (skor tabelası ve puan çubukları), Sıralama, Skills, Takımım. Takım seçilince Etkinlikler ve Simülasyonla karşılaştırma da vardır.
- **Jenerik:** Yeni sonuçta kırmızı, mavi ya da berabere jeneriği oynar; kayıtlı takımın maçında tam sayfadır. Lider ya da Skills birincisi değişince manşet, ardından sıradaki karşılaşma (VS) gelir. Ses Ayarlar'dan açılır. Jenerikler: `uygulama/jenerik.py`, öbür çizimler: `uygulama/gercek_ciz.py`.
- **Sıradaki maç:** Saha, planlanan saat, sahanın gecikmesi, takımların sırası ve ortalamaları. Kazanma tahmini yapılmaz.
- **Finaller:** Final ağacı (`gercek_ciz.Agac`), tur ve şampiyon sahneleri. Final tek maç mı üç maçlık seri mi serviste yazmaz; şampiyon iki galibiyetle ya da ilk final maçından 20 dakika sonra yeni maç yoksa ilan edilir (`gercek.FINAL_BEKLE`).
- **Anlatım:** `uygulama/anlatim.py` cümleleri yalnız gelen sonuçtan kurar. Sesli okuma Windows'un konuşma sesiyledir, başlangıçta kapalıdır.
- **Tam ekran (F11):** Yalnız bu bölüm; tabela büyür, sağda sıralama ve Skills özeti açılır.
- **Yenileme:** Etkinlik günü sayfa açıkken dakikada bir, öbür günler en çok yarım saatte bir. Sayfa kapalıyken istek gönderilmez. Servis "çok sık" derse istediği süre beklenir.
- **Çevrimdışı:** Son okunan bilgiler `gercek/` klasöründen gösterilir.
- **Servisin vermedikleri:** Maçların AWP'si, otonom kazananı ve yalnız otonom puanı. Bu yüzden gerçek maç puanı (otonom + sürücü) simülasyondaki 15 saniyelik otonom puanıyla doğrudan karşılaştırılamaz.
