# VEXcode desteği

[← Belgeler](README.md)

Uygulamada VEXcode C++ ve Python kodu çalışır. Hangi komutların desteklendiği ve hataların nasıl gösterildiği burada.

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

## VEXcode C++

- **Nasıl çalışır:** Kod gerçek bir ayrıştırıcıyla okunur, Python'a çevrilir ve Python yürütücüsüyle aynı altyapıda çalışır. Çalışan satır sarı yanar; adım adım izleme, test ve video C++ ile de çalışır.
- **Dil:**
  - Değişken türleri: `int/double/float/bool/long/char/auto/std::string`, `const`.
  - `struct` ve `class`: kurucu, başlatma listesi, tek üst sınıf ve `virtual`, statik üye, gövdesi dışarıda yazılan yöntem.
  - `std::vector`, `std::array`, `for (double x : liste)`, lambda, aynı adlı fonksiyonlar, `static` yerel değişken.
  - Nesne işaretçileri ve referansları (`motor*`, `Foo&`, `new`, `->`).
  - `thread`, `task`, `mutex`: ana programla birlikte çalışır.
  - Diziler (`{...}` ilk değerle, çok boyutlu), `enum`, `enum class`, `#define` sabitleri ve makrolar.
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
  - Yanlış argüman sayısı, `const`'a atama, aynı adı iki kez tanımlama, `double % int`, koşulda `==` yerine `=`.
- **Çalışırken yakalananlar:** Sıfıra bölme, dizi sınırı aşımı, yanlış birim ya da argüman, bitmeyen özyineleme. Satırı ve Türkçe açıklamasıyla bildirilir.
- **Sensörler (isteğe bağlı):** `distance`, `optical`, `rotation`, `encoder`, `line`, `limit`, `bumper`. Kod sayfasında robotun panelindeki **Sensörler** penceresinden eklenir; `proje.json` içinde robotun `sensorler` bölümüne yazılır (`vexsim/vexcode/sensorler.py`).
  - Mesafe 20-2000 mm ölçer. 100 denemede sabit bir hata eklenir: 200 mm altında en çok ±15 mm, üstünde en çok %5 ([VEX belgesi](https://api.vex.com/v5/home/cpp/Smart_Port_Devices/Distance_Sensor.html)). Hatasız koşuda okuma tamdır.
  - Varsayımlar: hiçbir şey görmeyince 9999 mm; mesafe sensörünün görüş açısı ±4°; renk sensörü 100 mm'ye, çizgi sensörü yerden 15 mm'ye kadar görür; robot kendi sensörünü kapatmaz.
  - `pressed()`, `changed()` gibi olaya fonksiyon bağlama ve `objectSize` çalışmaz; uyarı yazılır.
- **Robota eklenmemiş sensörler:** bunları ya da `potV2` kullanan kod derlenir ve çalışır. Sensör hep aynı değeri okur ve olay listesine uyarı yazılır.
- **Başka dosyadaki tanımlar:** `Brain`, `Competition` ve `Controller1` dosyada yoksa kendiliğinden tanımlanır. Motor ve `Drivetrain` tanımları (robot-config.cpp) bu kodun başına yapıştırılmalıdır.
- **Desteklenmeyenler** (açık hata verir): sayı işaretçisi (`double*`), değiştirilen sayı referansı (`double &x`), şablon tanımı, `operator`, `try/catch`, `cout`; PROS, LemLib ve JAR-Template kütüphaneleri.

## VEXcode Python

- Proje dosyası `.py` ise kod Python olarak çalışır. Yeni projede dil seçilebilir. Örnek: `otonom/senaryo_A_python` (C++ senaryo A'nın aynısı, aynı sonucu verir).
- **Dil:** Kod gerçek Python olarak çalışır; `for`, listeler, fonksiyonlar, `print` (robot ekranı listesine yazar) kullanılabilir.
- **Kütüphane:** `from vex import *` ile VEX adları gelir:
  - Nesneler: `Brain`, `Motor`, `MotorGroup`, `SmartDrive`, `Inertial`, `Gps`, `DigitalOut`, `Pneumatics`, `Competition`.
  - Sabitler: `Ports.PORT1`, `GearSetting.RATIO_18_1`, `FORWARD`, `MM`, `PERCENT`, `MSEC` ...
  - Komutlar: `drive_for`, `turn_to_heading`, `spin_to_position(..., wait=False)`, `is_done()`, `brain.timer.time(MSEC)`, `wait(...)`, `sleep(...)`.
- **Görevler:** `Thread(f)` ana programla birlikte çalışır.
- **Yükleme:** Yalnız `vex`, `math`, `random` (`urandom`), `time`, `enum` ve `sys` modülleri yüklenebilir. `time` simülasyonun saatini kullanır.
- **Güvenlik:** Robot kodu, C++ ya da Python, bilgisayardaki dosyalara, programlara ve ağa erişemez.
- **Çalışma sırası:** En üst düzey kod (aygıt tanımları, kalibrasyon) maç öncesi anında çalışır. Sonra `Competition(driver_control, autonomous)` ile verilen ya da `autonomous` adlı fonksiyon çağrılır.
- **Beklemesiz döngüler:** Beklemeden dönen bir döngü simülasyonu kilitlemez; 400 satırda bir sıra simülasyona geçer.
- **Hatalar:** Sözdizimi hataları (`':' eksik`, girinti, kapatılmamış parantez) çalıştırmadan önce yakalanır. Yanlış komut çalışırken öneriyle bildirilir: `'surus' için 'set_stoping' diye bir komut yok (bunu mu demek istediniz: set_stopping?)`.
- **Henüz yok:** Kumanda (Controller) girdileri, çünkü otonomda gerekmiyor.
