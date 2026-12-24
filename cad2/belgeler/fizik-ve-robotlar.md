# Fizik modeli ve hazır robotlar

[← Belgeler](README.md)

Assembly 2 CAD'inden çıkarılan eklemler, varsayımlar, fizik testleri ve bilinen sınırlar.

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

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

## Fotoğraflarla karşılaştırma

- **Uyuşanlar:**
  - 6 teker: önde ve arkada omni, ortada gri düz teker; yanlarda kırmızı 36T dişli dizisi.
  - DR4B'nin çapraz kolları ve arkadaki orta kulede dört 5.5W motor ile büyük 60T dişliler.
  - Öndeki yatay iki çeneli kıskaç ve kaldırma kollarının boyları.
- **Fotoğrafta olup CAD'de olmayanlar (uydurulmadı, modele eklenmedi):**
  - Birinci fotoğraf arkadan çekilmiş. Arkada, altta, birbirine geçmiş iki kırmızı dişliyle aşağı sarkan iki kollu bir mekanizma var (pin/goal tutucu olabilir). CAD'de karşılığı yok.
  - V5 beyin, pil, telsiz ve pnömatik parçalar. Beyin ve pil yalnız kütle kutusu olarak eklendi.
- **Pin alma ve bırakma:** Assembly 2'nin parçayı nasıl tuttuğu CAD'den anlaşılmıyor. Kullanıcı kararıyla iki çeneli pnömatik kıskaç kabul edildi; kurallar [senaryo belgesinde](otonom-senaryolari.md).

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
