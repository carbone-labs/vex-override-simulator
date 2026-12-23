# cad2: robot seçilebilen VEX Override fizik ortamı

Aynı VEX sahasında iki robot var: **assembly2** (yeni, `Assembly 2.step`) ve **axon** (eski, `pkg` ile aynı robot).
Fizik katmanı (`vexsim/arena.py`) yalnız fizikten oluşuyor: sürüş, eklemler, katı temaslar.
15 s otonom için ayrıca bir maç katmanı var (`vexsim/game.py`: fiziksel toggle, pin oturtma, puan, AWP, cezalar). Kurallar V5 Override kılavuzu v2.1'e göre; kılavuzla karşılaştırma ve verilen kararlar `oyun/KURAL_KARSILASTIRMA.md` dosyasında. Ayrıntılar **Otonom senaryoları** bölümünde.
RL eğitimi yok.
`pkg` klasörüne hiçbir şey yazılmadı; başlangıçtaki sha256 listesi `pkg_before.sha256` ile karşılaştırıldı ve tüm dosyalar aynı çıktı.

## Komutlar (cad2 klasöründe, genel Python: mujoco 3.17, numpy, pillow)

```powershell
python view.py --robots assembly2 axon
```
Görüntüleyici: her robot sırayla ileri, geri, sola ve sağa dönüş, ardından her eklemini uçtan uca oynatır. Tuşlar:
BOŞLUK duraklat, SAĞ OK kamerayı sıradaki robota geçir, AŞAĞI OK baştan başlat, `3` çarpışma kutularını göster.

```powershell
python test_sim.py
```
Fizik testleri. Görseller `gorseller/` klasörüne, sayılar `test_sonuclari.json` dosyasına yazılır (yaklaşık 1 dakika).

```powershell
python tools_scan.py
```
Kaldırma ve kıskaç için çarpışma taramasıyla hareket sınırlarını bulur.

Kodda kullanım:
```python
from vexsim.arena import Arena
a = Arena(["assembly2", "axon"])            # robotlar r0_, r1_ önekiyle tek MuJoCo modelinde
r = a.robots[0]
r.set_command(left=1, right=1, kaldirma=1)  # taraf hızları -1..1, mekanizma hız komutu -1..1
r.set_command(kiskac=+1)                    # pnömatik kıskaç: +1 aç, -1 kapat (iki konumlu)
r.set_target(kaldirma=1.2)                  # ya da doğrudan hedef açı (kaldırma motor hızıyla gider)
a.step(0.1)                                 # 0.1 s (fizik adımı 2 ms)
```

## Yapı

| Yol | İçerik |
|---|---|
| `vexsim/arena.py` | Saha (pkg'deki saha ve parçalar) ve seçilen robotlar; robotlar `MjSpec` ile önekle takılır |
| `vexsim/robots/base.py` | Robot sözleşmesi ve ortak teker modeli (motor eğrisi, ayak başına normal kuvvet, sürtünme sınırı, omni yanal kayması) |
| `vexsim/robots/assembly2/` | Yeni robot: `meshes/*.stl` (26 grup), `groups.json` (kütle, çarpışma kutuları, eksen noktaları), `joints.json` |
| `vexsim/robots/axon.py` | Eski robot; `vex3d/` kopyasındaki `_robot()`'tan üretilir, pkg ile aynı parametreler |
| `vex3d/` | `pkg/vex3d` kopyası (saha mesh'leri, layout, AXON mesh'leri) |
| `vexsim/game.py` | Maç katmanı: menteşeli toggle, AXON ön yükleme pin'i ve goal'e oturma, görünen yarım puanı, AWP, cezalar (çizgi, devrilme, başlangıç kuralı SG1), temas kaydı |
| `vexsim/vexcode/` | VEXcode C++ çevirmeni (`cpp.py`: ayrıştırıcı + Python'a çeviri), VEXcode Python yürütücüsü (`pyrun.py`), koşucu ve hata iletileri (`interp.py`), simüle V5 API'si (`api.py`), robotların port kablolaması (`hardware.py`) |
| `oyun/` | Kılavuz karşılaştırması ve kurallarla ilgili kararlar (`KURAL_KARSILASTIRMA.md`) |
| `vexsim/senaryo.py`, `otonom/`, `otonom_izle.py` | Otonom senaryoları, C++ kodları, canlı izleyici / video / test |
| `vexsim/proje.py` | Proje klasörü (`proje.json` + kodlar): aç/kaydet, maç ve program kurulumu, başlangıç konumu denetimi |
| `uygulama/` | Masaüstü uygulaması (PySide6): `ana.py` pencere, `editor.py` kod düzenleyici (C++/Python), `saha.py` gömülü 3B saha, `isci.py` arka plan test/video, `tema.py` koyu tema |
| `step_tree.py` → `step_parts.py` → `build_groups.py` | STEP → `parts.json` → `work/*.npz` → grup STL'leri. OCP ayrı sanal ortamda (aşağıda) |

**Yeni robot eklemek** (sonraki uygulama için): `vexsim/robots/` altına `Robot` sınıfından türeyen bir sınıf yaz.
`xml()` kök gövdesi `base`, serbest eklemi `root`, teker küreleri `foot<i>` olsun. Sonra `arena.py` içindeki `REGISTRY`'ye ekle.
Arena çarpışma bitlerini kendisi dağıtır: robot kendi parçalarına çarpmaz, ama başka robota, sahaya ve oyun parçalarına çarpar.

## STEP'te ne var

- Onshape dışa aktarımı, birim mm, AP242. Tek düzeyli montaj: 31 parça tipi, 193 parça. **Eklem ya da mate bilgisi yok:** aşağıdaki her eklem geometriden çıkarıldı.
- Ölçek denetimi: teker çapı 69,8 mm (2,75 inç), delik aralığı 12,7 mm, dişli merkez uzaklıkları 38,1 mm (12T–60T) ve 63,5 mm (60T–60T), kol boyları 127 / 203,2 / 209,6 mm (10 / 16 / 16,5 delik).
- Eksenler şöyle bulundu: her mil ve vidanın ekseninin hangi profil deliklerinden geçtiği hesaplandı. Kol mafsallarında çakışma 0–1,2 mm.
- Montaj orijininde unutulmuş 5 vida/somun modele alınmadı.

## Eklem tablosu (robot çerçevesi: x sağ, y ileri/kıskaç, z yukarı; açı radyan)

| Eklem | Tür | Eksen | Aralık | Eyleyici | Güven |
|---|---|---|---|---|---|
| `teker_{on,orta,arka}_{sag,sol}` | döner | −x | sınırsız | taraf başına 2× V5 11W 200 rpm, 36T aktarma 1:1 | yüksek |
| `ara_disli_*` (4) | döner | +x | sınırsız | tekerle ters yönde | yüksek |
| **`kaldirma`** (DR4B, tek serbestlik) | döner | −x | **−0,22 … 1,70** | 4× V5 5.5W, 12T→60T 5:1, en fazla 10 N·m (tahmin) | yüksek |
| `alt_kol_*`, `ust_kol_*` | `kaldirma`'ya bağlı (4. derece polinom) | +x | – | – | yüksek |
| `pinyon_*` (4× 12T) | bağlı, −5× 60T | +x | – | – | yüksek |
| `ust_cubuk_sag/sol` | bağlı (üst kolla paralel) | +x | – | – | orta |
| `alt_cubuk_sol` | bağlı (paralelkenar varsayımı) | +x | – | – | **düşük** |
| **`kiskac`** / `kiskac_sol` | döner, 36T–36T ters | −z / +z | **−0,35 (kapalı) … 0,70 (açık)** | **pnömatik silindir (varsayım, CAD'de yok)**: iki konumlu, sabit moment 1,3 N·m açma / 1,1 N·m kapama, valf gecikmesi 30 ms | orta |

- **Taşıyıcı yüksekliği** (çene menteşesi, zeminden): q = −0,22'de 0,115 m; 0,5'te 0,32 m; 1,0'da 0,49 m; 1,70'te 0,65 m.
- **Sınırların kaynağı (`tools_scan.py`):**
  - q = −0,24'te taşıyıcı sürüş motorlarına oturuyor.
  - q = 1,75'te üst paralel çubuklar üst kollarla kesişiyor.
  - Kıskaç −0,40'ta iki çene birbirine değiyor; +0,75'te kaldırma kollarına çarpıyor.
- **Kütle 4,6 kg:**
  - CAD parçaları 3,96 kg. Hacim × yoğunluk ile hesaplandı (Al 2,70, çelik 7,85, dişli 1,35); motor ve teker kütleleri katalog değerine yakın **tahmin**.
  - Beyin ve pil 0,64 kg, **tahmin**. Fotoğrafta görünüyorlar ama CAD'de yoklar.

### Emin olunmayan eksenler ve yerler
1. **`alt_cubuk_sol`:** orta kule ucu mile oturuyor (1,1 mm). Kule ucu hiçbir deliğe oturmuyor ve kol tam paralel değil (−34,4° ve −37,0°). Sağdaki karşılığı CAD'de hiç yok. Modelde paralelkenar varsayıldı.
2. **Sağ ve sol kaldırma yanları özdeş değil:** sol yan yarım delik kaydırılmış takılmış. Aynı q'da iki yanın kol boyu gereksinimi 0 → 9,1 mm ayrışıyor (q = 1,7'de). Gerçek robotta bu ya boşlukla ya da zorlanmayla karşılanıyor olmalı. Modelde her kol kendi pimini izliyor, zorlanma oluşmuyor.
3. **Kıskaç eyleyicisi:** CAD'de çeneleri süren motor ya da piston yok. Kullanıcının kararıyla **pnömatik** kabul edildi (fotoğraf 2'deki pirinç bağlantı da bunu destekliyor).
   - **Model:** iki konumlu valf; çeneye sabit moment uygulanıyor (sert dayanakla sınırlı), açma +1,3 N·m, kapama −1,1 N·m.
   - **Tahminin dayanağı:** VEX silindiri ~10 mm çap, 100 psi → itme ~54 N, çekme ~45 N; silindirin menteşeye kolu ~25 mm varsayıldı.
   - **Bilinmeyenler:** silindirin yeri, kolu, sayısı ve tank hacmi. Değerler `vexsim/robots/assembly2/__init__.py` içindeki `PNEU_*` sabitlerinde.
   - **Hava tüketimi modellenmedi;** valf değişimleri `r.mech["kiskac"]["shots"]` ile sayılıyor (tank sınırı istenirse buradan eklenebilir).
4. **Taşıyıcının üstündeki köşebentler** (CAD'de 119, 167, 132, 31, 76): yalnız birbirine vidalı, taşıyıcıya bağlantıları görünmüyor. Taşıyıcıya bağlı varsayıldı.
5. **Beyin ve pilin yeri:** fotoğraftan kaba olarak tahmin edildi.

## Uygulama: VEX Otonom Simülatörü (ilk sürüm)

Kod düzenle, Çalıştır'a bas, aynı sahada gerçek fizikle izle. Uygulama ayrı bir sanal ortamda çalışır (`cad2\.venv`); genel Python'a dokunmaz.

**İlk kurulum** (bir kez, cad2 klasöründe):
```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r gereksinimler.txt
```
**Açmak:** `Simulator.bat` dosyasına çift tıklayın. Komut satırından:
```powershell
.venv\Scripts\python -m uygulama
```

**Ekran düzeni:**
- **Sol üst:** 3B saha. Sol sürükle döndürür, sağ sürükle kaydırır, tekerlek yakınlaştırır.
- **Sol alt:** Skor satırı (süre, toggle'lar, yarım/goal, puan, AWP) ve olay listesi.
- **Sağ (dar sütun):** Her robot için alt alta bir panel. Panelde başlık, başlangıç konumu (x, y, yön), o anki durum, kod düzenleyici ve robot ekranı (`Brain.Screen.print` / `print`) var.
- Tema koyudur. Paneller arasındaki çizgiler sürüklenerek boyutlar değiştirilebilir.

**Kontroller:**

| Komut | Kısayol | Ne yapar |
|---|---|---|
| ▶ Çalıştır | F5 | Düzenleyicideki kodu (kaydetmeden) derler ve t = 0'dan başlatır |
| ❚❚ Duraklat / Devam | F6 | |
| ↓ Bir satır | F10 | Herhangi bir robotun çalışan satırı değişene kadar ilerler |
| ⟲ Baştan | Ctrl+R | t = 0, duraklatılmış |
| Hız | | 0,1x – 4x (aşağıdaki nota bakın) |
| Her satırda dur | | Adım adım izleme |
| ✥ Yerleşim | | Robotu sahada sürükle; robotun üstünde tekerlek döndürür (Shift ile 1°). Kural dışı konumda kırmızı uyarı çıkar |
| 100 deneme testi | | Başlangıç hatasıyla (±1 cm, ±1°) 100 kez, arka planda çalıştırır. AWP yüzdesini, puanı ve başarısızlık nedenlerini verir. Bir satıra çift tıklanırsa o deneme sahada izlenir |
| Video kaydet | | Saha + kod panelli mp4 |

**Hatalar:**
- **Derleme hatası:** Eksik `;`, fazladan `)`, bozuk ifade ya da desteklenmeyen yapı (`for`, `switch`) Çalıştır'a basınca yakalanır. Hatalı satır kırmızı yanar, program başlamaz.
- **Çalışma hatası:** Yanlış yazılmış komut ya da tanımsız ad çalışırken yakalanır (örnek: `'Surus' için 'setTimeut' diye bir komut yok (bunu mu demek istediniz: setTimeout?)`). Satır kırmızı yanar, o robot durur, diğeri devam eder.
  - Gerçek derleyici bunları baştan yakalar. Burada robot o satıra gelince yakalanıyor.

**Hız ve görüntü:**
- Simülasyon i5-1335U / Intel UHD'de 1x'te gerçek zamanlı akıyor. 4x seçilince ekran kartına bağlı olarak gerçek hız ~1,3x'te kalıyor; 3B görünümün sol üstünde gerçek hız yazıyor.
- **Gölgeler** kutusu görüntüyü güzelleştirir ama tümleşik ekran kartında yavaşlatır; varsayılan kapalı.
- Görüntü için robot mesh'lerinin hafifletilmiş kopyaları kullanılır (`vexsim/lod.py`, önbellek `work/lod/`). Fizik değişmez: yalnız çarpışmasız görüntü parçaları değişir ve model kurulurken kütle, eylemsizlik ve çarpışma kutularının aynı kaldığı denetlenir. İlk açılış bu yüzden ~15 s sürer, sonrakiler ~2 s.

**Projeler:**
- Bir proje bir klasördür: `proje.json` (robotlar, taraf, başlangıç, ön yükleme, kod dosyası) ve her robotun `.cpp` dosyası.
- **Örnek projeler** (`otonom/` altındaki A ve B senaryoları) değiştirilmez. Kaydet dediğinizde yeni bir klasör sorulur; varsayılan yer `cad2\projeler\`.
- **Yeni proje** (Ctrl+N): robotları ve tarafları seçersiniz. Kod şablonu robotun port yapılandırmasıyla gelir.

**VEXcode Python:**
- Proje dosyası `.py` ise kod Python olarak çalışır. Yeni projede dil seçilebilir. Örnek: `otonom/senaryo_A_python` (C++ senaryo A'nın aynısı, aynı sonucu verir).
- **Dil:** Kod gerçek Python olarak çalışır; `for`, listeler, fonksiyonlar, `print` (robot ekranı listesine yazar) kullanılabilir.
- **Kütüphane:** `from vex import *` ile VEX adları gelir:
  - Nesneler: `Brain`, `Motor`, `MotorGroup`, `SmartDrive`, `Inertial`, `DigitalOut`, `Pneumatics`, `Competition`.
  - Sabitler: `Ports.PORT1`, `GearSetting.RATIO_18_1`, `FORWARD`, `MM`, `PERCENT`, `MSEC` ...
  - Komutlar: `drive_for`, `turn_to_heading`, `spin_to_position(..., wait=False)`, `is_done()`, `brain.timer.time(MSEC)`, `wait(...)`, `sleep(...)`.
- **Yükleme:** Yalnız `vex`, `math`, `random` modülleri yüklenebilir.
- **Çalışma sırası:** En üst düzey kod (aygıt tanımları, kalibrasyon) maç öncesi anında çalışır. Sonra `Competition(driver_control, autonomous)` ile verilen ya da `autonomous` adlı fonksiyon çağrılır.
- **Beklemesiz döngüler:** Beklemeden dönen bir döngü simülasyonu kilitlemez; 400 satırda bir sıra simülasyona geçer.
- **Hatalar:** Sözdizimi hataları (`':' eksik`, girinti, kapatılmamış parantez) çalıştırmadan önce yakalanır. Yanlış komut çalışırken öneriyle bildirilir: `'surus' için 'set_stoping' diye bir komut yok (bunu mu demek istediniz: set_stopping?)`.
- **Henüz yok:** `Thread` ve kumanda (Controller) girdileri, çünkü otonomda gerekmiyor.

**VEXcode C++:**
- **Nasıl çalışır:** Kod gerçek bir ayrıştırıcıyla okunur, Python'a çevrilir ve Python yürütücüsüyle aynı altyapıda çalışır. Çalışan satır sarı yanar; adım adım izleme, test ve video C++ ile de çalışır.
- **Dil:**
  - Değişken türleri: `int/double/float/bool/long/char/auto/std::string`, `const`.
  - Diziler (`{...}` ilk değerle, çok boyutlu), `enum`, `#define` sabitleri ve makrolar.
  - Değer döndüren, parametreli ve özyinelemeli fonksiyonlar.
  - Denetim yapıları: `if/else`, `while`, `do-while`, `for`, `switch/case`, `break/continue/return`, `?:`.
  - Dönüşüm ve işleçler: tür dönüşümleri (`(int)x`, `static_cast<int>(x)`), tüm işleçler, `++/--`, `+=`...
  - Hazır komutlar: `waitUntil`, `repeat`, `printf`, `fabs/sqrt/pow/round/fmin...`.
- **C++ kuralları:** Tamsayı bölmesi ve kalanı C++ gibi sıfıra doğru, `int`'e atamada ondalık kesilir.
- **API'de ayrıca:**
  - Yönsüz yazımlar: `driveFor(300, mm)`, `turnFor(90, degrees)`, `spinFor(90, degrees)`.
  - Diğer komutlar: süreli `spinFor(2, seconds)`, `printAt`, `timer T;`, `setReversed`, volt birimi.
  - Jiroskopsuz `drivetrain`: dönüşü tekerlerden hesaplar.
  - Kumanda girdileri 0 okunur.
- **Çalışma sırası:** `main()` ilk döngüsüne kadar maç öncesi anında çalışır: `Competition.autonomous(...)`, `pre_auton()`, kalibrasyon. Sonra otonom fonksiyonu çağrılır.
- **Beklemesiz döngüler:** Simülasyonu kilitlemez; 5000 satırda bir sıra simülasyona geçer.
- **Derleme anında yakalananlar** (çalıştırmadan önce, satır numarasıyla):
  - Eksik `;`, kapanmamış `{`.
  - Tanımsız ad, öneriyle: `'ILERI_M' tanımlı değil (bunu mu demek istediniz: ILERI_MM?)`.
  - Olmayan komut, öneriyle: `'Surus' için 'driveFr' diye bir komut yok (bunu mu demek istediniz: driveFor?)`.
  - Yanlış argüman sayısı, `const`'a atama, aynı adı iki kez tanımlama, `double % int`, ifade içinde atama.
- **Çalışırken yakalananlar:** Sıfıra bölme, dizi sınırı aşımı, yanlış birim ya da argüman, bitmeyen özyineleme. Satırı ve Türkçe açıklamasıyla bildirilir.
- **Desteklenmeyenler** (açık hata verir): işaretçi, `struct/class`, şablon, lambda, `thread/task` (henüz), `std::vector`, `cout`.
- **Deneme seti:** 42 durum (26 dil/API, 16 hata iletisi); hepsi geçiyor.

**Bu sürümde olmayanlar:** CAD yükleme, senaryo üretici, 4 robotlu maç, hesaplar, kurulum paketi (.exe).
**Başlangıç konumu denetimi:**
- Saha içi, kendi yarı saha, duvar, parça ve robot çakışması.
- Kılavuzun SG1 kuralı:
  - 18" kutu, kendi çeyreği, çeyrek başına bir robot.
  - Duvara değme; goal, toggle ve oyun parçasına değmeme.
- SG1 ihlali sahada uyarı olarak gösterilir; maç sonunda cezadır.

### Robot kaydı

Menü: **Robot → Robot ekle (CAD'den)...**
1. **CAD aç:** Tek bir STEP/STP ya da birden çok STL (STL'de her teker ve hareketli parça ayrı dosya, birim mm). 75 MB'lık Assembly 2 yaklaşık 2 dakikada okunur.
2. **Yön + teker:** Program tekerleri, omni/düz türünü ve yukarı yönü önerir. **Robotun önünü siz seçin** (kırmızı ok).
3. **Sürüş:** Motor, kartuş, dişli oranı, portlar.
4. **Kaldırma:** Tür seçin (tek kol / 4 bar, DR4B, asansör).
   - Milleri gösterin: milin geçtiği parçayı tıklayıp **Seçili parça**; CAD'de mil parçası yoksa deliğin kenarına tıklayıp **Tıklanan nokta**.
   - **Kolları öner** miller arasındaki kolları bulur; öbür parçaları seçip rol düğmeleriyle atayın. Vida gibi küçük parçalar komşusuna kendiliğinden katılır.
   - Kaydırıcıyla oynatıp **En alçak = burası** ve **En yüksek = burası** deyin.
5. **Kıskaç:** Pnömatik ya da motorlu. Çeneleri ve milleri seçin, oynatıp **Kapalı** ve **Açık** duruşu işaretleyin. Sarı hayalet pin, pin'in tutulduğu yeri gösterir. Tutma toleransı 14 mm gelir, değiştirilebilir.
6. **Kaydet ve sahada dene:** Robot `robotlar/<ad>/` klasörüne yazılır, `projeler/<ad>_deneme` projesinde port ayarları hazır kod şablonuyla açılır.

Kurallar ve varsayımlar:
- Parça alıp bırakırken yalnız çeneler çarpışmadan muaftır; gövde goal'e ve yığına her zaman çarpar.
- Kıskaç ya da tutulan parça 5°'den fazla eğikse kavrama ve oturma olmaz (düz tek kolda kol kalkınca kıskaç eğilir).
- Motorlu kıskaç, açılış yolunun yarısını geçince açık sayılır.
- Maç CAD'deki duruşla, kıskaç kapalı başlar.
- Çarpışma büyük parçaların kutularından oluşur. Kütle dağılımı parça hacmiyle orantılıdır; toplam, formdaki değerdir. Lastik/yay desteği yoktur.
- Lastik sürtünmesi bütün robotlarda aynı varsayımdır; 2 m ve 360° ölçümüyle ayar henüz yok.
- Kayıtlı robot sonradan düzenlenemez; aynı adla yeniden kaydedilir.

Doğrulama: Assembly 2 bu yolla kaydedildi. Kıskaç yüksekliği beş duruşta elle hazırlanan modelle en çok 1 mm fark etti. Yapay 4 bar ve asansör robotları ön yükleme pin'ini ve bir yığını goal'e yaklaşık 2 mm hatayla koydu.

### AWP eşiği

**Proje → AWP eşiği:** 6 yarım / 2 goal (varsayılan) ya da 7 yarım / 3 goal. Orta goal AWP'ye sayılmaz, puana eklenir. Hazır AWP senaryosu 6/2'yi alır, 7/3'ü almaz.

### Anlık oynatma

Araç çubuğundaki **Anlık oynat** açıkken (varsayılan) kodda bir değer ya da satır değişip yazma 0,7 s durunca kod derlenir ve maç baştan oynar.
- Kod derlenmiyorsa hatalı satır kırmızı olur, son çalışan kod oynamaya devam eder.
- Yazdığınız panelde görünüm çalışan satıra kaymaz; F5 izlemeyi yeniden açar.

## Otonom senaryoları (iki robot, 15 s, Override v2.1 kuralları)

```powershell
python otonom_izle.py A
```
```powershell
python otonom_izle.py B
```
- **Pencereler:** Solda 3B saha (fareyle döndürülebilir). Sağda iki robotun VEXcode C++ kodu; o an çalışan satır sarı, altta olay listesi ve puan.
- **Kontroller:** BOŞLUK başlat/duraklat, SAĞ OK bir satır ilerle. `--adim` her yeni satırda durur, `--hiz 0.5` yarı hız.
- **Video:** `python otonom_izle.py A --video a.mp4` pencere açmadan saha + kod videosu üretir. Hazır videolar `otonom/video/` klasöründe.
- **Dayanıklılık testi:** `python otonom_izle.py --test 20` iki senaryoyu başlangıç hatasıyla (±1 cm, ±1°) 20'şer kez dener ve `otonom/test_sonuclari.json` dosyasına yazar.

**Taraflar:** Sağ = alt duvar (alt çeyrek), sol = sol duvar (sol çeyrek); kırmızı ittifak. Kılavuza göre (SG1) her çeyrekte bir robot başlar. Robot duvara değer; toggle'a, goal'e ve oyun parçalarına değmez.

| Senaryo | Sağ robot (alt duvar) | Sol robot (sol duvar) | Kim ne yapıyor |
|---|---|---|---|
| **A** `otonom/senaryo_A_assembly2_sag_axon_sol/` | Assembly 2 (-0.050, -1.631), yüz +y, alt toggle'ın önünde | AXON (-1.590, +0.910), yüz +x, bardak kümesinin kuzeyinde | **Assembly 2:** duvardan ayrılır, döner, ön üst kenarıyla alt toggle'a çarpar, geri çekilir. **AXON:** goal ile duvar küpaları arasındaki geçitten güneye iner, geri geri giderek sol toggle'a çarpar, pin'i kırmızı sol goal'e koyar. |
| **B** `otonom/senaryo_B_assembly2_sol_axon_sag/` | AXON (+0.910, -1.590), yüz +y, bardak kümesinin doğusunda | Assembly 2 (-1.631, -0.050), yüz +x, sol toggle'ın önünde | A'nın köşegene göre aynası: Assembly 2 sol toggle'ı, AXON alt toggle'ı çevirir ve pin'i kırmızı alt goal'e koyar. |

`otonom/senaryo_A_python/` A'nın VEXcode Python karşılığıdır ve aynı sonucu verir.

### AWP senaryosu: `otonom/senaryo_AWP_assembly2_sag_axon_sol/` (en hızlı AWP)

```powershell
.venv\Scripts\python -m uygulama
```
Uygulamada **Aç** ile bu klasörü seçin. İki robot da ön yüklemelidir.

| Robot | Başlangıç | Görev (zaman, nominal) |
|---|---|---|
| **Assembly 2** (sağ, alt duvar) | (-0.050, -1.631), yüz +y | Alt toggle'ı çevirir (2,0 s). Batıya bakarak ön yükleme pin'ini kırmızı alt goal'e koyar (5,9 s). Kuzeye çıkar, 682 ve 1126 yığınlarının arasındaki boşluktan batıya gidip sol toggle'ı çevirir (11,3 s) ve duvardan ayrılır (13,0 s). |
| **AXON** (sol, sol duvar) | (-1.590, -0.915), yüz +x | İki yığın ve iki kırmızı goal'ün oluşturduğu karenin ortasına gider ve dört köşeye ortadan uzanır: ön yükleme pin'i kırmızı sol goal'e (3,5 s); yığın 712 (6,1 s) kırmızı alt goal'e (8,6 s); yığın 1126 (11,1 s) kırmızı sol goal'e (13,6 s). Her goal'de ön yüzünü goal tabanına dayayıp konum hatasını sıfırlar. |

**Sonuç: AWP kazanıldı, 60 puan.** Başlangıç hatasıyla (±1 cm, ±1°): 100 denemenin 100’ünde AWP.
- Kırmızı sol ve kırmızı alt goal: ön yükleme pin'i + üstünde bardak + pin. Bardağın koyu yarısı alttaki pin'in üst yarımını örter; yığındaki pin'in iki sarı yarımı görünür. Her goal 2 yarım.
- Nötr sol ve nötr alt goal'deki hazır sarı pin'ler 1'er yarım.
- Toplam 6 yarım ve 2'şer yarımlı 2 goal. İki toggle kırmızı; robotlar duvara ve toggle'a değmiyor; ceza yok.

**Neden bu dağılım:**
- Ek A'ya göre kırmızı çeyreklerdeki yığınlar 712 (-1.196, -1.196) ve 1126 (-0.598, -0.598). İkisinde de bardağın şeffaf yarısı yukarıda, içindeki pin sarı/sarı. Kırmızı sol ve kırmızı alt goal ile birlikte 0,598 m'lik bir kare oluşturuyorlar.
- İki yığını AXON taşıyor, Assembly 2 pin ve iki toggle işini alıyor. (Düzeltme, 23 Aralık: önceki sürümde Assembly 2'nin kıskacının en fazla 238 mm'ye çıktığı yazıyordu; bu ölçüm yanlıştı. Kaldırma 155–694 mm arasında çalışıyor, yani yükseklik Assembly 2'nin yığın koymasına engel değil. Bu senaryoda denenmedi.)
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
  - **Assembly 2 ve goal'ler:** Kıskacı gövdenin içinde olduğu için, kıskacıyla pin koyduğu goal'le çarpışması yalnız o sırada (16–20 cm içinde) yok sayılır (kullanıcı kararı). Öbür goal'ler ona da katıdır.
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
- **Yükleme bölgeleri:** Köşelerdeki yükleyiciler (Load Zone) modelde yok. Başlangıç yerleri köşelerden uzak seçildi.

## Fotoğraflarla karşılaştırma
- **Uyuşanlar:**
  - 6 teker: önde ve arkada omni, ortada gri düz teker; yanlarda kırmızı 36T dişli dizisi.
  - DR4B'nin çapraz kolları ve arkadaki orta kulede dört 5.5W motor ile büyük 60T dişliler.
  - Öndeki yatay iki çeneli kıskaç ve kaldırma kollarının boyları.
- **Fotoğrafta olup CAD'de olmayanlar (uydurulmadı, modele eklenmedi):**
  - Birinci fotoğraf arkadan çekilmiş. Arkada, altta, birbirine geçmiş iki kırmızı dişliyle aşağı sarkan iki kollu bir mekanizma var (pin/goal tutucu olabilir). CAD'de karşılığı yok.
  - V5 beyin, pil, telsiz ve pnömatik parçalar. Beyin ve pil yalnız kütle kutusu olarak eklendi.
- **Pin alma ve bırakma:** AXON'daki rulo intake ve kavrama kuralları (`pkg/vex3d/env3d.py`) bu robota uymuyor. Assembly 2'nin parçayı nasıl tuttuğu (dikey çeneler mi, arka mekanizma mı) belli değil. Bu yüzden bu ortamda parça tutma kuralı yok; çeneler parçalara yalnız fiziksel olarak değiyor.

## Test sonuçları (`test_sonuclari.json`, `gorseller/`)
| Test | Assembly 2 | AXON |
|---|---|---|
| Denge, 3 s (kol aşağı / kol yukarı) | dik 1,000, z oynaması 0,0 mm, teker gömülmesi 0,23 mm, gövde-zemin teması yok | dik 1,000, gömülme 0,17 mm |
| İleri / geri azami hız | 0,731 m/s (200 rpm × 2,75") | 0,549 m/s (pkg ile aynı) |
| Yerinde dönüş | 3,88 rad/s (kuramsal 3,9), merkez 8 mm kayıyor | 3,73 rad/s |
| Kol en yukarıda tam hız + ani fren | en az diklik 0,956, devrilmiyor | – |
| Kaldırma uçtan uca | 0,3 s / adım, kapalı zincir sapması en fazla 1,3° | lift 0,29 m, pitch 1,49 rad |
| Pnömatik kıskaç | açma 0,14 s, kapama 0,16 s; sınırda duruyor (−0,351 / 0,701) | – |
| 76 mm silindiri sıkma | çeneler silindirde duruyor (0,139 rad), toplam temas 17,0 N, girişim 0,17 mm | – |
| Duvara sürme | duvarda duruyor (ön yüz 1,788 m'de), içinden geçmiyor | – |
| İki robot kafa kafaya 3 s | en derin girişim 0,95 mm, ikisi de dik; A2 AXON'u itiyor (taraf başına ~120 N'a karşı 14 N) | |
| Saha parçası itme | 2 parça kıpırdadı, biri 0,65 m itildi | – |

- **Görseller:**
  - `a2_kaldirma.png`: 4 kaldırma konumu.
  - `a2_kiskac.png`: pnömatik kıskaç kapalı / açık / 76 mm silindiri sıkarken.
  - `assembly2_surus.png`, `axon_surus.png`: sürüş adımları.
  - `temas.png`: duvar, iki robot ve parça itme.
  - `axon.png`: AXON aynı sahada.
- **Hız:** gerçek zamanın yaklaşık 5–8 katı (i5-1335U, tek robot). RL için fizik adımı 4 ms'ye çıkarılırsa temas `solref` değeri de 0,008'e çıkmalı.

## Bilinen sınırlar
- Kaldırma, hız sınırlı konum servosu olarak modellendi (motor moment–hız eğrisi yalnız sürüşte var). Kıskaç sabit momentli pnömatik.
- Teker temas küreleri sürtünmesiz; boyuna ve yanal kuvveti `base.py` uyguluyor (pkg'deki yaklaşımın aynısı, 6 tekere genellenmiş hali).
- Robot çarpışmaları parça başına bir kutuyla yapılıyor. C profil kutuları açık iç kısmı da kapattığı için temas 2–4 mm erken başlayabilir.

## STEP'i yeniden işlemek
OCP yalnız ayrı bir sanal ortamda kurulu; genel Python'a dokunulmadı:
```powershell
python -m venv $env:TEMP\ocpenv
```
```powershell
& "$env:TEMP\ocpenv\Scripts\python" -m pip install cadquery-ocp trimesh fast-simplification scipy
```
Sonra cad2 klasöründe sırayla `step_tree.py "<STEP>"`, `step_parts.py "<STEP>"` (parçaları ayrı süreçlerde ağlar, en fazla birkaç yüz MB bellek), `build_groups.py` ve `python -m vexsim.robots.assembly2` (`joints.json`) çalıştırılır.
Grup atamaları (`build_groups.py` içindeki `G`) bu CAD'e özgüdür; başka bir CAD için yeniden yazılmalı.
