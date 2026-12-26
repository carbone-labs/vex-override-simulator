# Otonom kodu üretme

[← Belgeler](README.md)

Otonom planı arar, simülasyonda ayarlar ve kodunu yazar. İki tür vardır: iki robotluk 15 saniyelik maç otonomu (AWP) ve tek robotluk 60 saniyelik [Skills](#skills-60-saniye).

![Otonom üretici sayfası](ekran/uret.png)

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

Soldaki menüden **Otonom üretici** (Ctrl+G)
1. Sağ ve sol robotu, ön yüklemeyi, AWP eşiğini, dili (C++ / Python) ve en çok süreyi seçin (varsayılan 10 dakika).
2. **Üretmeye başla:** Bulunan planlar tabloda sıralanır: önce AWP oranı, sonra puan, sonra hız. İstediğiniz an durdurabilirsiniz; o ana kadarki planlar kalır.
3. Tabloda bir plan seçince altta zaman akışı ve iki robotun kodu görünür; göreve tıklayınca kodu işaretlenir (süreler tahmindir).
4. **Projeye aç:** Plan `projeler/uretilen_...` klasörüne normal bir proje olarak yazılır. Ayar sayıları kodun başındadır.

Nasıl çalışır (`vexsim/uretici/`):
- **Ölçüm (`profil.py`):** Robotun gövde sınırları, dönme merkezi, sürüş ve dönüş süreleri, kıskacın uzandığı yer, toggle'a hangi yüzünün değdiği kaldırması havadayken yatmadan gidebildiği hız ve dönüşü taşırmayan en yüksek dönüş kazancı kısa bir simülasyonla ölçülür.
- **Plan (`plan.py`):** Pin, yığın ve toggle işleri iki robota bütün yollarla paylaştırılır. Yollar engellerden 18 mm boşlukla geçer; iki robotun çakışması çizelgede denetlenir, gerekirse biri bekler.
- **Ayar (`calis.py`, `kod.py`):** Plan simülasyonda sürülür; her dönüş ve mesafe robotun o anki yerine göre hesaplanıp koda sabit sayı olarak yazılır. Kodun kendisi robotun sahadaki yerini bilmez.
- **Sıralama (`yonet.py`):** Yazılan kod ±1 cm, ±1° başlangıç hatasıyla denenir.

Maç otonomunun sınırları:
- Kullanılan işler: ön yükleme pin'ini kırmızı goal'e koymak, sarı/sarı yığınları (712, 1126) pinli bir goal'e koymak, iki toggle. Yerdeki tek pinler ve duvar dibindeki yığınlar kullanılmaz; bu yüzden 7/3 eşiğine ulaşan plan yoktur, en yüksek puanlı plan denenir.
- Robot duvara arkasını dayayarak başlar.
- Eşiğe ulaşan plan yoksa program nedenini yazar (örneğin robotun toggle'a yetişen parçası yok) ve en yüksek puanlı planları dener.

Doğrulama (23 Aralık): Assembly 2 + AXON için 7 dakikada 6 plan üretti; en iyisi 60 puan, 12,7 s, 40 sapmalı denemede 40 AWP. Elle ayarlanan `senaryo_AWP` 12,0 s ile biraz daha hızlı.

## Skills (60 saniye)

**Otonom türü** olarak "Skills otonomu" seçilince ikinci robot ve AWP eşiği gizlenir. Tabloda ortalama puan, deneme sayısı ve en düşük puan görünür; planlar ortalama puana göre sıralanır.

- **Plan (`skills.py`):** Bütün saha kullanılır. İşler: ön yükleme pin'i, sarı/sarı yığınlar, dört toggle, orta alanda bitiş; AXON'da arka ruloyla yatan pin alma (önündeki yığını iterek); yükleyiciye sığan robotlarda yükleyiciden pin ya da yığın alma. Yükleyici listesini üretici doldurur, Skills sayfasından değiştirilebilir.
- **Ayar:** Maç üreticisiyle aynı öğretmen sürüşü; sonra kod 60 saniye boyunca bir kez denenir.
- **Sıralama:** Her plan ±1 cm, ±1° başlangıç hatasıyla birkaç kez oynatılır.
- **Süre:** Bir deneme bilgisayara göre 20-60 saniye sürer. En az 10 dakika verin. Boş bellek azsa program tek işlemle çalışır ve daha az plan dener.

Sınırlar:
- Yatan pinleri yalnız AXON alabilir; kayıtlı robotlarda rulo tanımı yoktur.
- Üst yükleyicinin önü yatan pinlerle kapalıdır. Büyük robotlar için üretici yalnız alt yükleyiciyi kullanabilir.
- Üretilen kod GPS kullanmaz; yönü jiroskoptan, mesafeyi tekerden hesaplar.
- Yükleyici kullanan planlar yalnız yapay bir deneme robotuyla sınandı (68 puan). Gerçek bir takım robotuyla denenmedi.
