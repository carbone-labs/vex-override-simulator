# Port ve piston numaralandırması (önerilen kablolama)

Bu numaralar bu projede belirlendi: CAD'de port bilgisi yok. Gerçek robotu buna göre kablolayın
ya da hem C++ kodundaki `robot-config` bölümünü hem de `vexsim/vexcode/hardware.py` dosyasını birlikte değiştirin.

Simülasyon fiziksel kablolamayı `hardware.py`'den okur. C++ kodundaki port ya da `reversed` değeri bu tabloyla uyuşmazsa
simülasyonda da yanlış şey olur (motor ters döner, mekanizma kıpırdamaz). Bu da gerçek robottaki hatanın aynısıdır.

## Assembly 2

| Port | Ad (C++) | Görev | Motor | Ters? | Not |
|---|---|---|---|---|---|
| 1 | `SolOn` | Sol ön sürüş | 11W, 200 rpm (yeşil) | hayır | 36T-36T, 2.75" teker |
| 2 | `SolArka` | Sol arka sürüş | 11W, 200 rpm | hayır | |
| 3 | `SagOn` | Sağ ön sürüş | 11W, 200 rpm | **evet** | ayna montaj |
| 4 | `SagArka` | Sağ arka sürüş | 11W, 200 rpm | **evet** | ayna montaj |
| 5 | `KaldirSolAlt` | DR4B sol alt | 5.5W | hayır | 12T -> 60T (5:1) |
| 6 | `KaldirSolUst` | DR4B sol üst | 5.5W | hayır | |
| 7 | `KaldirSagAlt` | DR4B sağ alt | 5.5W | **evet** | ayna montaj |
| 8 | `KaldirSagUst` | DR4B sağ üst | 5.5W | **evet** | ayna montaj |
| 10 | `Imu` | Inertial sensör | - | - | gövde ortası |
| 3 telli A | `Kiskac` | Kıskaç pistonu (tek valf, çift etkili) | - | - | `true` = AÇIK, `false` = kapalı (açılışta kapalı) |

Sürüş: `smartdrive(SolSurus, SagSurus, Imu, 219.44, 374, 152, mm, 1)`.
Değerler: teker turu 219.44 mm (2.75"), iz 374 mm, dingil 152 mm (CAD), oran 1:1.

## AXON

| Port | Ad (C++) | Görev | Motor | Ters? | Not |
|---|---|---|---|---|---|
| 1 | `SolOn` | Sol ön sürüş | 11W, 200 rpm | hayır | motor 36T -> teker 48T |
| 2 | `SolArka` | Sol arka sürüş | 11W, 200 rpm | hayır | |
| 3 | `SagOn` | Sağ ön sürüş | 11W, 200 rpm | **evet** | ayna montaj |
| 4 | `SagArka` | Sağ arka sürüş | 11W, 200 rpm | **evet** | ayna montaj |
| 5 | `KaldirSol` | Dikey kaldırma sol | 11W, 200 rpm | hayır | tam hız 0.35 m/s (pkg varsayımı) |
| 6 | `KaldirSag` | Dikey kaldırma sağ | 11W, 200 rpm | **evet** | ayna montaj |
| 7 | `Kafa` | Kafayı dikleştirme | 11W, 200 rpm | hayır | 1386° = 90° kafa |
| 8 | `Rulo` | Arka rulo intake | 11W | hayır | yerde yatan pini kıskaca çeker; simülasyonda yalnız Skills'te çalışır |
| 10 | `Imu` | Inertial sensör | - | - | |
| 3 telli A | `PinKiskac` | Pin kıskacı pistonu | - | - | `true` = AÇIK (bırak), `false` = kapalı (tutar, açılışta kapalı) |

Sürüş: `smartdrive(SolSurus, SagSurus, Imu, 219.44, 298, 241, mm, 1.3333)`.
Oran 1.3333, motor turu / teker turu demek (36T -> 48T).

## Varsayımlar (gerçek robotta doğrulanmalı)

- **Motor sayısı ve türü:** Assembly 2'de CAD'den sayıldı (4 sürüş 11W, 4 kaldırma 5.5W). AXON'da pkg'deki modelden alındı. AXON'un kaldırma ve kafa oranları pkg varsayımı (0.35 m/s, 1.36 rad/s).
- **Ters montaj:** Hangi motorun ters monte olduğu varsayım: sağ taraflar ayna. Gerçek robotta tekerleri yerden kaldırıp `spin(forward)` ile kontrol edin.
- **Pistonlar:** Valf ve silindir CAD'de yok. Kullanıcı kararıyla pnömatik kabul edildi. "Açılışta kapalı", 3 telli portun açılıştaki `false` durumuna göre seçildi.
