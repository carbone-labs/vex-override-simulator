# AWP kodu üretme

[← Belgeler](README.md)

İki robot için otonom planı arar, simülasyonda ayarlar ve kodunu yazar.

![AWP üretici sayfası](ekran/uret.png)

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

Soldaki menüden **AWP üretici** (Ctrl+G)
1. Sağ ve sol robotu, ön yüklemeyi, AWP eşiğini, dili (C++ / Python) ve en çok süreyi seçin (varsayılan 10 dakika).
2. **Üretmeye başla:** Bulunan planlar tabloda sıralanır: önce AWP oranı, sonra puan, sonra hız. İstediğiniz an durdurabilirsiniz; o ana kadarki planlar kalır.
3. Tabloda bir plan seçince altta zaman akışı ve iki robotun kodu görünür; göreve tıklayınca kodu işaretlenir (süreler tahmindir).
4. **Projeye aç:** Plan `projeler/uretilen_...` klasörüne normal bir proje olarak yazılır. Ayar sayıları kodun başındadır.

Nasıl çalışır (`vexsim/uretici/`):
- **Ölçüm (`profil.py`):** Robotun gövde sınırları, dönme merkezi, sürüş ve dönüş süreleri, kıskacın uzandığı yer, toggle'a hangi yüzünün değdiği kaldırması havadayken yatmadan gidebildiği hız ve dönüşü taşırmayan en yüksek dönüş kazancı kısa bir simülasyonla ölçülür.
- **Plan (`plan.py`):** Pin, yığın ve toggle işleri iki robota bütün yollarla paylaştırılır. Yollar engellerden 18 mm boşlukla geçer; iki robotun çakışması çizelgede denetlenir, gerekirse biri bekler.
- **Ayar (`calis.py`, `kod.py`):** Plan simülasyonda sürülür; her dönüş ve mesafe robotun o anki yerine göre hesaplanıp koda sabit sayı olarak yazılır. Kodun kendisi robotun sahadaki yerini bilmez.
- **Sıralama (`yonet.py`):** Yazılan kod ±1 cm, ±1° başlangıç hatasıyla denenir.

Sınırlar:
- Kullanılan işler: ön yükleme pin'ini kırmızı goal'e koymak, sarı/sarı yığınları (712, 1126) pinli bir goal'e koymak, iki toggle. Yerdeki tek pinler ve duvar dibindeki yığınlar kullanılmaz; bu yüzden 7/3 eşiğine ulaşan plan yoktur, en yüksek puanlı plan denenir.
- Robot duvara arkasını dayayarak başlar.
- Eşiğe ulaşan plan yoksa program nedenini yazar (örneğin robotun toggle'a yetişen parçası yok) ve en yüksek puanlı planları dener.

Doğrulama (23 Aralık): Assembly 2 + AXON için 7 dakikada 6 plan üretti; en iyisi 60 puan, 12,7 s, 40 sapmalı denemede 40 AWP. Elle ayarlanan `senaryo_AWP` 12,0 s ile biraz daha hızlı.
