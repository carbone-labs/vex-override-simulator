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
- **100 deneme:** Dört robota da başlangıç hatası (±1 cm, ±1°) verir; kazanma ve AWP yüzdesini gösterir. Satıra çift tıklayınca o deneme izlenir. Durdurulursa biten denemelerle sonuç verilir.
- **Kod diskten okunur:** Kod sayfasında kaydedilmemiş değişiklik varsa önce sorulur. Kod değişince **Seçilen maçı baştan başlat** deyin.
- **İzleme:** Zaman akışında göreve ya da zamana tıklayınca maç oraya sarılır. **Bir olay geri / ileri** önemli anlar arasında gezer. **Kod** sekmesi seçilen robotun kodunu görev etiketleriyle gösterir.
- Üretici rakibi hesaba katmaz.

## Takımlar

![Takımlar](ekran/takim.png)

**Takımlar** sayfası (Ctrl+T): takım numarası, adı, okul, şehir, robotlar, sağ ve sol otonom, maç geçmişi. Kayıtlar yalnız bu bilgisayarda, `takimlar/<numara>.json` dosyalarında durur ve GitHub'a gönderilmez. Otonom bir kopya değil, projedeki koda bağlantıdır: projede kod değişince takımınki de değişir.
