# Hazır otonom senaryoları

[← Belgeler](README.md)

Örnek senaryoların görevleri, sonuçları ve simülasyonun gerçekçilik sınırları. İki robot, 15 s, Override v2.1 kuralları.

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

```powershell
python otonom_izle.py A
```
```powershell
python otonom_izle.py B
```
- **Pencereler:** Solda 3B saha (fareyle döndürülebilir). Sağda iki robotun VEXcode C++ kodu; o an çalışan satır sarı, altta olay listesi ve puan.
- **Kontroller:** BOŞLUK başlat/duraklat, SAĞ OK bir satır ilerle. `--adim` her yeni satırda durur, `--hiz 0.5` yarı hız.
- **Video:** `python otonom_izle.py A --video a.mp4` pencere açmadan saha + kod videosu üretir. Uygulamanın [tanıtım videosu](tanitim/tanitim.mp4) AWP senaryosunu gösterir.
- **Dayanıklılık testi:** `python otonom_izle.py --test 20` iki senaryoyu başlangıç hatasıyla (±1 cm, ±1°) 20'şer kez dener ve `otonom/test_sonuclari.json` dosyasına yazar.

**Taraflar:** Sağ = alt duvar (alt çeyrek), sol = sol duvar (sol çeyrek); kırmızı ittifak. Kılavuza göre (SG1) her çeyrekte bir robot başlar. Robot duvara değer; toggle'a, goal'e ve oyun parçalarına değmez.

| Senaryo | Sağ robot (alt duvar) | Sol robot (sol duvar) | Kim ne yapıyor |
|---|---|---|---|
| **A** `otonom/senaryo_A_assembly2_sag_axon_sol/` | Assembly 2 (-0.050, -1.631), yüz +y, alt toggle'ın önünde | AXON (-1.590, +0.910), yüz +x, bardak kümesinin kuzeyinde | **Assembly 2:** duvardan ayrılır, döner, ön üst kenarıyla alt toggle'a çarpar, geri çekilir. **AXON:** goal ile duvar küpaları arasındaki geçitten güneye iner, geri geri giderek sol toggle'a çarpar, pin'i kırmızı sol goal'e koyar. |
| **B** `otonom/senaryo_B_assembly2_sol_axon_sag/` | AXON (+0.910, -1.590), yüz +y, bardak kümesinin doğusunda | Assembly 2 (-1.631, -0.050), yüz +x, sol toggle'ın önünde | A'nın köşegene göre aynası: Assembly 2 sol toggle'ı, AXON alt toggle'ı çevirir ve pin'i kırmızı alt goal'e koyar. |

`otonom/senaryo_A_python/` A'nın VEXcode Python karşılığıdır ve aynı sonucu verir.

AXON'un modeli dağıtılmadığı için AXON'lu senaryolar yalnız modeli olan bilgisayarda açılır. Kurulu sürümün hazır örneği `otonom/senaryo_AWP_assembly2_sag_ornek_robot_sol/` klasöründedir; otonom üreticiyle yazılmıştır.

## AWP senaryosu: `otonom/senaryo_AWP_assembly2_sag_axon_sol/` (en hızlı AWP)

```powershell
.venv\Scripts\python -m uygulama
```
Uygulamada **Aç** ile bu klasörü seçin. İki robot da ön yüklemelidir.

| Robot | Başlangıç | Görev (zaman, nominal) |
|---|---|---|
| **Assembly 2** (sağ, alt duvar) | (-0.050, -1.631), yüz +y | Alt toggle'ı çevirir (1,8 s). Batıya bakarak ön yükleme pin'ini kırmızı alt goal'e koyar (5,7 s). Kuzeye çıkar, 682 ve 1126 yığınlarının arasındaki boşluktan batıya gidip sol toggle'ı çevirir (11,6 s) ve duvardan ayrılır (11,7 s). |
| **AXON** (sol, sol duvar) | (-1.590, -0.915), yüz +x | İki yığın ve iki kırmızı goal'ün oluşturduğu karenin ortasına gider ve dört köşeye ortadan uzanır: ön yükleme pin'i kırmızı sol goal'e (3,2 s); yığın 712 (5,2 s) kırmızı alt goal'e (7,2 s); yığın 1126 (9,3 s) kırmızı sol goal'e (11,3 s). Her goal'de ön yüzünü goal tabanına dayayıp konum hatasını sıfırlar. |

**Sonuç: AWP kazanıldı, 60 puan.** Başlangıç hatasıyla (±1 cm, ±1°): 100 denemenin 100’ünde AWP.
- Kırmızı sol ve kırmızı alt goal: ön yükleme pin'i + üstünde bardak + pin. Bardağın koyu yarısı alttaki pin'in üst yarımını örter; yığındaki pin'in iki sarı yarımı görünür. Her goal 2 yarım.
- Nötr sol ve nötr alt goal'deki hazır sarı pin'ler 1'er yarım.
- Toplam 6 yarım ve 2'şer yarımlı 2 goal. İki toggle kırmızı; robotlar duvara ve toggle'a değmiyor; ceza yok.

**Neden bu dağılım:**
- Ek A'ya göre kırmızı çeyreklerdeki yığınlar 712 (-1.196, -1.196) ve 1126 (-0.598, -0.598). İkisinde de bardağın şeffaf yarısı yukarıda, içindeki pin sarı/sarı. Kırmızı sol ve kırmızı alt goal ile birlikte 0,598 m'lik bir kare oluşturuyorlar.
- İki yığını AXON taşıyor, Assembly 2 pin ve iki toggle işini alıyor. Bütün işler 12. saniyede bitiyor (önce 13,6 s idi).
- **Assembly 2 de yığın taşıyabilir** (23 Aralık'ta denendi): kıskacı 155–694 mm arasında çalışır, yığını pinli goal'e yaklaşık 2 mm hatayla koydu. Ama iki robotun da yığın taşıdığı dağılım yaklaşık 13 saniye sürdü; sol toggle AXON'a kalıyor. Bu yüzden bu senaryoda kullanılmadı.
- **7/3 eşiği:** 7 yarım için üçüncü bir sarı/sarı yığın gerekir. Kendi yarımızda 712 ve 1126 dışındaki sarı/sarı yığınlar duvar dibinde (706, 1027, 1036, 1063). Modelde bunlar sabit, ve pin duvara 47 mm uzakta; Assembly 2'nin kıskacı ön kenarından 67 mm içeride olduğu için oraya yetişemez.
- Bardak boş goal'e konamaz: kılavuza göre bardağın sayılması için içinde yerleşmiş (Placed) bir pin olmalı (SC2).

**Sonuç: A ve B senaryoları 30 puan alır, AWP yok (yığın taşımıyorlar):**
- **Puan:** İki toggle kırmızı. Kendi taraftaki iki nötr goal'deki hazır sarı pin'lerin üst yarımları bize sayılır (2 × 10). AXON'un ön yükleme pin'inin görünen sarı yarımı da sayılır (10). Toplam 3 yarım, 30 puan.
- **AWP neden yok:** AWP için 6 yarım ve en az 2 goal'de 2'şer yarım gerekir. Kılavuza göre (SC2, SC3) bir goal'e en fazla bir pin yarımı girer ve goal'e giren alt yarım görünmez. Bir goal'den 2 yarım almanın yolu pin → bardak → pin yığınıdır. A ve B yığın taşımaz; AWP için yukarıdaki AWP senaryosu var.
- **Bitiş şartları:** Otonom sonunda robotlar duvara ve toggle'a değmiyor, ceza yok.

**Kod dosyaları** (`otonom/<senaryo>/assembly2_main.cpp`, `axon_main.cpp`):
- Her biri tek dosyalık, gerçek bir VEXcode V5 C++ projesi: robot-config, `pre_auton`, `autonomous`, `usercontrol`, `main`.
- Port ve piston numaraları `otonom/PORTLAR.md` dosyasında.
- Ayarlanacak mesafe ve açılar her dosyanın başında `const double` olarak duruyor.
- Simülasyon bu dosyaların **kendisini** çalıştırır (`vexsim/vexcode/cpp.py`): dosyada değiştirdiğiniz sayı simülasyonda da değişir.

**Gerçekçilik: ne fiziksel, ne kurallı**
- **Fiziksel (MuJoCo):**
  - Sürüş: motor moment–hız eğrisi, frenleme, teker başına sürtünme sınırı, omni yanal kayma.
  - Dönüşler: jiroskopla.
  - Çarpışmalar: robot-robot, saha, parçalar ve toggle.
  - Duvara karelenme, kaldırma ve kafa, devrilme.
  - **Toggle (Ek A):**
    - Duvarın üstünde, menteşeli eşkenar üçgen prizma: kesit yüksekliği 51,6 mm, uzunluğu 660,2 mm.
    - Başlangıç yönü: tepe yukarıda; sarı yüz yukarıya ve sahaya, taraf rengi dışarı, öbür renk aşağı bakar.
    - Duvardan sahaya ~7 mm taşar ve robotlarla çarpışır.
  - **Yerdeki 4'lü pin yıldızları (Ek A):** Otonom çizgisindeki dört kümede, dik bir bardağın çevresinde dört pin yan yatmış durur. Renkli uçları dışa bakar.
  - Kod yalnız robotun kendi sensörlerini görür: enkoder (teker dönüşü), inertial (yön), zaman. Saha konumunu bilmez; gerçek robottaki gibi ölü hesapla gider.
- **Kurallı (kararlar `oyun/KURAL_KARSILASTIRMA.md`):**
  - **Toggle'ın çevrilmesi:** Robotun herhangi bir parçası toggle'a değince toggle menteşesinde **yalnız arkaya** (duvara doğru) döner. O robotun ittifak rengindeki yüz sahaya gelince durur. Kırmızı taraftaki bir toggle'da sıra sarı → mavi → kırmızıdır; yani kırmızı yüz sahaya gelene kadar 240° döner. Dönerken renk sayılmaz.
  - **Toggle'ın sayılması:** Otonom sonunda bir konuma oturmuş olmalı ve ona hiçbir robot değmemeli; yoksa nötr sayılır (SC4).
  - **Puan:** Yalnız görünen pin yarımları sayılır (SC3): ittifak rengi 5, sahip olunan sarı 10.
  - **Ceza:** Çizgi ihlali, devrilme ve başlangıç kuralı (SG1) ihlali cezadır; AWP alınamaz.
  - **Otonom çizgisi (SG7, SG8):** Karşı taraftaki karoya, oyun parçasına, saha öğesine ya da orada rakip robota **değmek** ihlaldir. Havadan geçmek değildir. Çizgi bantları (x+y = 0'ın iki yanında 45 mm), orta saha ve maça çizgide başlayan 28 parça iki tarafa da açıktır.
  - **Kıskaçlar (kullanıcı kararları, 23 Aralık):**
    - AXON'un kıskaç noktası kafada. Assembly 2'nin kıskaç noktası taşıyıcıda, iki çenenin arasında.
    - İkisi de ön yüklemeli olabilir; ön yükleme pin'i kıskaca kaynaklıdır.
  - **Yığın (bardak + pin) kavrama:**
    - Kıskaç kapandıktan 0,12 s sonra şu şartlar aranır:
      - Kıskaç noktası, yığındaki pin'in ekseninde 14 mm içinde ve pin boyu içinde (AXON pin'in üst ucundan tutabilir).
      - Robot 38 mm/s'den yavaş, AXON'un kafası dik.
      - Elde başka parça yok (SG6).
    - Şartlar tutarsa çeneler pin'i ortalar ve yığın tek parça taşınır.
    - **Çarpışma:** Yığınlar ve goal'ler (oturmuş parçalar dahil) robotlara katıdır. Tek istisna kıskaç bölgesi: kıskaç açık ve boşken, yığının eksenine 16 cm'den yakınken AXON'un kafası (Assembly 2'nin kıskacı gövde içinde olduğundan gövdesi) o yığına çarpmaz; 20 cm uzaklaşınca yeniden katıdır.
    - Taşınan yığın öbür robota, goal'lere ve parçalara çarpar.
  - **Goal'e oturma:**
    - Kıskaç açıldıktan 0,12 s sonra şu şartlar aranır: parça goal ekseninde 14 mm içinde, robot 38 mm/s'den yavaş, AXON'un kafası dik.
    - **Pin:** Goal boş olmalı. Oturunca alt yarısı goal'ün içine girer, yalnız üst yarısı görünür.
    - **Yığın:** Goal'de pin olmalı ve bardağın altı o pin'in ucunun üstünde olmalı. Oturunca bardağın koyu yarısı alttaki pin'in üst yarımını örter (sayılmaz); yığındaki pin'in iki yarımı görünür.
    - Şartlar tutmazsa parça fiziksel olarak sahaya düşer.
  - **Assembly 2 ve goal'ler:** Kıskacı gövdenin içinde olduğu için, kıskacıyla parça koyduğu goal'le ve o goal'e oturmuş pin'le çarpışması yalnız o sırada (16–20 cm içinde) yok sayılır (kullanıcı kararı). Öbür goal'ler ona da katıdır.
- **VEX API'si:**
  - `driveFor`, `turnToHeading`, `spinToPosition` gibi komutlar V5 motorunun hız denetleyicisi gibi çalışır.
  - Konum komutları ivme sınırlı bir profille hedefe gider.
  - `setTimeout` desteklenir: duvara itilince komut zaman aşımıyla biter.

**Test sonucu:**
- **Nominal:** A ve B 30 puan, cezasız. Pin hizası A'da 5,3 mm, B'de 4,9 mm. A'nın Python sürümü de aynı.
- **Bitiş süreleri:** Assembly 2 4,9 s'de, AXON 13,9 s'de bitiriyor.
- **Başlangıç hatasıyla (±1 cm, ±1°, 15 deneme):**
  - Pin ve toggle'lar 15/15'te tamam, puan hep 30.
  - Duvara yaslı robotun başlangıç hatası yalnız duvar boyunca uygulanıyor; başlangıç kuralı cezası yok.
- **Bilinen temas:** AXON ilk dönüşte, yatık 4'lü yıldızın bir pin'ine (A'da pin970, B'de pin1006) hafifçe sürtünüyor.

**Varsayımlar ve sınırlar:**
- **Toggle:**
  - Boyutlar ve başlangıç yönü Ek A'dan alındı.
  - Menteşe yeri pkg'deki çubukla aynı: duvar merkezinden 1,806 m, 0,336 m yükseklik.
  - "Çarpınca çarpanın rengine döner" basitleştirmesi kullanıcı kararıdır; gerçek toggle yalnız itilen yüze göre döner.
- **AXON'un mekanizma oranları:** Varsayım (`PORTLAR.md`).
- **Assembly 2 kıskacı:** CAD'de eyleyici yok; pnömatik kıskaç ve tutma noktası (çene arası) kullanıcı kararıdır.
- **Yükleme bölgeleri:** Köşelerdeki yükleyiciler (Load Zone) 15 saniyelik maçta modelde yok (Skills'te isteğe bağlı). Başlangıç yerleri köşelerden uzak seçildi.

## Skills (60 saniye)

Skills'te bütün goal'ler boş başlar. Boş goal'e yalnız pin konur, yığın (bardak + pin) o pin'in üstüne gelir. Bardaktaki pin tek başına alınamaz. Bu yüzden puanı, robotun kaç goal'e pin götürebildiği belirler.

### AXON: 68 puan (`otonom/skills_axon`)

Üç goal'e birer pin ve üstüne birer sarı/sarı yığın koyar; işi 56. saniyede biter.

| Goal | Alttaki pin | Üstteki yığın |
|---|---|---|
| Kırmızı sol | ön yükleme | 712 |
| Kırmızı alt | yerde yatan 982 | 1126 |
| Nötr alt | yerde yatan 1003 | 1138 |

- Yatan pinleri **arka rulo** (port 8) alır: kafa yatık, kaldırma aşağıda, robot geri geri pinin eksenine yanaşır. Pin kıskaca gelince kod kıskacı kapatır ve kafayı dikler.
- Pinlere yanaşabilmek için iki kırmızı/mavi yığını (682 ve 691) önce iterek yoldan çeker.
- Sol ve alt toggle'ı arkasıyla çarparak kırmızıya çevirir, orta alanda bitirir: 6 sarı yarım (60) + 8.
- Dördüncü goal için süre yetmiyor: bir pin ve bir yığın daha yaklaşık 15 saniye ister.

### Assembly 2: 48 puan (`otonom/skills_assembly2`)

Ön yükleme pin'ini kırmızı sol goal'e koyar, üstüne üç sarı/sarı yığını (712, 1126, 1138) üst üste dizer, sol toggle'ı çevirir ve orta alanda bitirir. İşi 47. saniyede biter: 4 sarı yarım (40) + 8.

Kalan süre puan getirmez. Bu robot yatan pini alamadığı için ikinci bir goal'e başlayamaz; kaldırması da (en çok 694 mm) dördüncü yığına yetmez.

Bu puanlar hesapla ve denemeyle bulunan en iyi planlardır; daha iyisinin olmadığı kanıtlanmadı.

Skills kuralları ve karşılıkları: [Kural karşılaştırması](../oyun/KURAL_KARSILASTIRMA.md#skills).
