# Uygulamayı kullanma

[← Belgeler](README.md)

Kodu düzenle, **Çalıştır**'a bas, aynı sahada gerçek fizikle izle.

![Kod sayfası](ekran/kod.png)

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

## Kurulum

Bir kez, `cad2` klasöründe (Windows, Python 3.13). Uygulama ayrı bir sanal ortamda (`.venv`) çalışır, genel Python'a dokunmaz.

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r gereksinimler.txt
```

## Açmak

`Simulator.bat` dosyasına çift tıklayın. Komut satırından:
```powershell
.venv\Scripts\python -m uygulama
```

## Sayfalar

Soldaki menü sayfalar arasında geçer. Uygulama ana sayfayla açılır; Ayarlar'dan son projeyle açılması da seçilebilir. İlk açılışta yedi adımlık kısa bir tanıtım turu gelir, istenirse geçilir ve sonradan yeniden başlatılabilir.

| Sayfa | Ne için |
|---|---|
| Ana sayfa | Örnek otonomu izlemek, son projeler, yeni proje |
| Kod | Kodu düzenlemek ve 15 saniyeyi izlemek |
| Maç | 2'ye 2 maç ([ayrıntı](mac-ve-takimlar.md)) |
| Otonom üretici | Maç (AWP) ya da Skills için plan ve kod üretmek ([ayrıntı](awp-uretici.md)) |
| Robotlar | Hazır ve kayıtlı robotlar, CAD'den yeni robot ([ayrıntı](robot-kaydi.md)) |
| Takımlar | Takım kayıtları ve maç geçmişi |
| Gerçek maçlar | Takımların ve etkinliklerin VEX Events'teki resmî sonuçları ([ayrıntı](mac-ve-takimlar.md#gerçek-maçlar)) |
| Kılavuz | Uygulama içi kullanım kılavuzu, arama, kısayollar |
| Ayarlar | Dil, tema, açılış, oynatma, saha görüntüsü |

![Ana sayfa](ekran/ana.png)

## Kod sayfası

- **Üst:** Puan, süre, AWP ilerlemesi ve toggle renkleri. AWP alınamazsa nedeni burada yazar.
- **Orta:** 3B saha. Sol sürükle döndürür, sağ sürükle kaydırır, tekerlek yakınlaştırır.
- **Alt:** Zaman akışı, Olaylar ve Goal'ler sekmeleri.
- **Sağ:** Her robot için başlangıç konumu (x, y, yön), o anki durum, kod ve robot ekranı (`Brain.Screen.print` / `print`).

Aradaki çizgiler sürüklenerek boyutlar değiştirilebilir.

## Zaman akışı ve kod etiketleri

![Göreve tıklayınca kodun işaretlenmesi](tanitim/etiket.gif)

Akıştaki her blok bir görevdir (toggle çevirmek, pin ya da yığın almak, goal'e koymak). Kodda o görevi yapan satırlar **aynı numarayla** etiketlenir.

- Oynatılırken o an yapılan görevin satırları boyanır; görev yardımcı fonksiyon çağırıyorsa fonksiyonun çalışan satırları da boyanır.
- Bloğa ya da koddaki numaraya tıklayınca maç o görevin başına sarılır ve kodu işaretlenir.
- Zaman çizgisine tıklayınca maç o ana sarılır. **Devam** kayıttan oynatır, kaydın sonunda canlı sürer.
- Kırmızı çerçeve başarısız işi, soluk çerçeve önceki tam koşudan gelen sıradaki işleri gösterir.

Görev sınırları koddaki boş satır ve yorumlardan bulunur; kodu işlere göre paragraflara ayırmak etiketleri netleştirir.

## Dil ve tema

![İngilizce arayüz, açık tema](ekran/acik_en.png)

**Ayarlar** sayfasından Türkçe / English ve koyu / açık tema seçilir; proje açık kalır. İngilizcede de Türkçe kalanlar: hazır senaryoların ve üreticinin yazdığı kodun yorumları, kullanıcının verdiği proje ve takım adları, video içindeki yazılar.

## Kontroller

| Komut | Kısayol | Ne yapar |
|---|---|---|
| Çalıştır | F5 | Düzenleyicideki kodu (kaydetmeden) derler ve t = 0'dan başlatır |
| Duraklat / Devam | F6 | |
| Bir satır | F10 | Herhangi bir robotun çalışan satırı değişene kadar ilerler |
| Baştan | Ctrl+R | t = 0, duraklatılmış |
| Hız | | 0,1x – 4x (aşağıdaki nota bakın) |
| Her satırda dur | | Adım adım izleme |
| Yerleşim | | Robotu sahada sürükle; robotun üstünde tekerlek döndürür (Shift ile 1°). Kural dışı konumda kırmızı uyarı çıkar |
| 100 deneme | | Başlangıç hatasıyla (±1 cm, ±1°) 100 kez, arka planda çalıştırır. AWP yüzdesini, puanı ve başarısızlık nedenlerini verir. Bir satıra çift tıklanırsa o deneme sahada izlenir |
| Video kaydet | | Saha + kod panelli mp4 |

## Hatalar

- **Derleme hatası:** Eksik `;`, fazladan `)`, bozuk ifade ya da desteklenmeyen yapı (işaretçi, `class`) Çalıştır'a basınca yakalanır. Hatalı satır kırmızı yanar, program başlamaz.
- **Çalışma hatası:** Yanlış yazılmış komut ya da tanımsız ad çalışırken yakalanır (örnek: `'Surus' için 'setTimeut' diye bir komut yok (bunu mu demek istediniz: setTimeout?)`). Satır kırmızı yanar, o robot durur, diğeri devam eder.
  - Gerçek derleyici bunları baştan yakalar. Burada robot o satıra gelince yakalanıyor.

## Hız ve görüntü

- Simülasyon i5-1335U / Intel UHD'de 1x'te gerçek zamanlı akıyor. 4x seçilince ekran kartına bağlı olarak gerçek hız ~1,3x'te kalıyor; 3B görünümün sol üstünde gerçek hız yazıyor.
- Ayarlar'daki **Gölgeler** görüntüyü güzelleştirir ama tümleşik ekran kartında yavaşlatır; varsayılan kapalı.
- Görüntü için robot mesh'lerinin hafifletilmiş kopyaları kullanılır (`vexsim/lod.py`, önbellek `work/lod/`). Fizik değişmez: yalnız çarpışmasız görüntü parçaları değişir ve model kurulurken kütle, eylemsizlik ve çarpışma kutularının aynı kaldığı denetlenir. İlk açılış bu yüzden ~15 s sürer, sonrakiler ~2 s.

## Projeler

- Bir proje bir klasördür: `proje.json` (robotlar, taraf, başlangıç, ön yükleme, kod dosyası) ve her robotun `.cpp` dosyası.
- **Örnek projeler** (`otonom/` altındaki A ve B senaryoları) değiştirilmez. Kaydet dediğinizde yeni bir klasör sorulur; varsayılan yer `cad2\projeler\`.
- **Yeni proje** (Ctrl+N): robotları ve tarafları seçersiniz. Kod şablonu robotun port yapılandırmasıyla gelir.

## İzlenen deneme

100 deneme testinin bir satırına çift tıklayınca o deneme kendi başlangıç hatasıyla oynar ve pencere başlığında "deneme #2 izleniyor" gibi yazar. **Çalıştır**, **Baştan**, **Yerleşim** ya da başka proje açmak projenin kendi başlangıç yerine döndürür.

## Anlık oynatma

**Anlık oynat** açıkken (varsayılan) kodda bir değer ya da satır değişip yazma 0,7 s durunca kod derlenir ve maç baştan oynar.
- Kod derlenmiyorsa hatalı satır kırmızı olur, son çalışan kod oynamaya devam eder.
- Yazdığınız panelde görünüm çalışan satıra kaymaz; F5 izlemeyi yeniden açar.

## AWP eşiği

Kod sayfasının üstündeki **AWP eşiği:** 6 yarım / 2 goal (varsayılan) ya da 7 yarım / 3 goal. Orta goal AWP'ye sayılmaz, puana eklenir. Hazır AWP senaryosu 6/2'yi alır, 7/3'ü almaz.

## Başlangıç konumu denetimi

- Saha içi, kendi yarı saha, duvar, parça ve robot çakışması.
- Kılavuzun SG1 kuralı:
  - 18" kutu, kendi çeyreği, çeyrek başına bir robot.
  - Duvara değme; goal, toggle ve oyun parçasına değmeme.
- SG1 ihlali sahada uyarı olarak gösterilir; maç sonunda cezadır.
