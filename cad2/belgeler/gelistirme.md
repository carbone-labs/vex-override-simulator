# Geliştirme

[← Belgeler](README.md)

Kod yapısı, komut satırı araçları ve CAD'i yeniden işleme.

`pkg` klasörü ilk ortamdır ve değiştirilmez; başlangıçtaki dosya özetleri `pkg_before.sha256` dosyasındadır.

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

## Yapı

| Yol | İçerik |
|---|---|
| `vexsim/arena.py` | Saha (pkg'deki saha ve parçalar) ve seçilen robotlar; robotlar `MjSpec` ile önekle takılır |
| `vexsim/robots/base.py` | Robot sözleşmesi ve ortak teker modeli (motor eğrisi, ayak başına normal kuvvet, sürtünme sınırı, omni yanal kayması) |
| `vexsim/robots/assembly2/` | Yeni robot: `meshes/*.stl` (26 grup), `groups.json` (kütle, çarpışma kutuları, eksen noktaları), `joints.json` |
| `vexsim/robots/axon.py` | Eski robot; `vex3d/` kopyasındaki `_robot()`'tan üretilir, pkg ile aynı parametreler |
| `vex3d/` | `pkg/vex3d` kopyası (saha mesh'leri, layout). AXON mesh'leri dağıtılmaz: `vexsim/yer.py` `AXON_VAR`, denemek için `SYNAPSE_AXONSUZ=1` |
| `vexsim/game.py` | Maç katmanı: menteşeli toggle, AXON ön yükleme pin'i ve goal'e oturma, görünen yarım puanı, AWP, cezalar (çizgi, devrilme, başlangıç kuralı SG1), temas kaydı |
| `vexsim/vexcode/` | VEXcode C++ çevirmeni (`cpp.py`: ayrıştırıcı + Python'a çeviri), VEXcode Python yürütücüsü (`pyrun.py`), koşucu ve hata iletileri (`interp.py`), simüle V5 API'si (`api.py`), robotların port kablolaması (`hardware.py`), sensörler (`sensorler.py`, `gps.py`), Python kum havuzu (`guvenlik.py`), dışarıdan kod getirme (`aktar.py`) |
| `oyun/` | Kılavuz karşılaştırması ve kurallarla ilgili kararlar (`KURAL_KARSILASTIRMA.md`) |
| `vexsim/senaryo.py`, `otonom/`, `otonom_izle.py` | Otonom senaryoları, C++ kodları, canlı izleyici / video / test |
| `vexsim/proje.py` | Proje klasörü (`proje.json` + kodlar): aç/kaydet, maç ve program kurulumu, başlangıç konumu denetimi |
| `vexsim/kayit/`, `vexsim/robots/kayitli.py` | CAD'den robot kaydı: okuma, teker ve eklem önerisi, kayıt; `kayit/basit.py` CAD'siz robot |
| `vexsim/uretici/` | AWP planı arama, ayarlama ve kod yazma; `cizim.py` çizilen yol, `incelt.py` ince ayar |
| `vexsim/sartlar.py` | Denemelerdeki gerçek şart farkları (pil, motor, zemin, yön sensörü, parça yerleri); sınırlar tahmindir |
| `vexsim/gecmis.py`, `vexsim/paket.py`, `vexsim/yer.py` | Projenin eski halleri; `.synapse` paylaşım dosyası; program ve kullanıcı klasörleri |
| `vexsim/takim.py`, `vexsim/parcalar.py` | Takım kayıtları; 2'ye 2 maçta bütün sahanın serbest parçaları |
| `uygulama/` | Masaüstü uygulaması (PySide6): `ana.py` pencere, `editor.py` kod düzenleyici (C++/Python), `saha.py` gömülü 3B saha, `isci.py` arka plan test/video, `robot_kayit.py` robot kaydı, `basit_robot.py` CAD'siz robot, `sensor_pencere.py` sensörler, `karsilastir.py` koşu karşılaştırma, `yol.py` yol çizme, `plan.py` saha planı ve yerleşim föyü, `olcu.py` mm / inç kutusu, `uretici_pencere.py` AWP üretici, `mac_pencere.py` 2'ye 2 maç, `takim_pencere.py` takımlar, `sayfalar.py` ana sayfa, robotlar, kılavuz ve ayarlar, `tur.py` tanıtım turu, `akis.py` görev izleyici ve zaman akışı, `oynatici.py` geri sarma ve görev etiketleri (Kod ve Maç ortak), `skor.py` skor göstergeleri, `adlar.py` olay metinleri, `dil.py` ve `ceviri_en.py` İngilizce, `kilavuz_metni.py` kılavuz, `tema.py` koyu ve açık tema |
| `step_tree.py` → `step_parts.py` → `build_groups.py` | STEP → `parts.json` → `work/*.npz` → grup STL'leri. OCP ayrı sanal ortamda (aşağıda) |

**Elle robot eklemek** (uygulamadaki robot kaydı yetmezse): `vexsim/robots/` altına `Robot` sınıfından türeyen bir sınıf yaz.
`xml()` kök gövdesi `base`, serbest eklemi `root`, teker küreleri `foot<i>` olsun. Sonra `arena.py` içindeki `REGISTRY`'ye ekle.
Arena çarpışma bitlerini kendisi dağıtır: robot kendi parçalarına çarpmaz, ama başka robota, sahaya ve oyun parçalarına çarpar.

## Komutlar

Komutlar `cad2` klasöründe çalıştırılır.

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
