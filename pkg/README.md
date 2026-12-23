# VEX V5 Override – 3D Eğitim Ortamı (Gymnasium + PyBullet)

Robot: `VEX Override Concept Robot - Fielding Mode.stp` (CAD'den: 0.431 × 0.367 × 0.427 m, kütle merkezi (−15, 1, 104) mm).
Saha: verdiğin üstten görünüş resmi (`vex_override_env/assets/field_reference.png`) → `field_layout.json`.

## Kurulum ve çalıştırma
```bash
pip install -r requirements.txt
python evaluate.py --scripted --episodes 10                 # referans (elle yazılmış) politika, AWP doğrulaması
python train_trpo.py --mode awp --stage 1 --timesteps 1_000_000   # önce basit: partner yok, rastgelelik yok
python train_trpo.py --mode awp --stage 2 --timesteps 5_000_000 --resume runs/trpo/final_model.zip
python evaluate.py --model runs/trpo/final_model.zip --vecnorm runs/trpo/vecnormalize.pkl --episodes 100
```
Kodda kullanım:
```python
import gymnasium as gym, vex_override_env
env = gym.make("VexOverride-awp-v0")      # veya VexOverride-auton-v0, VexOverride-skills-v0
obs, _ = env.reset(seed=0)
```

## Klavyeyle sürüş (WASD)
```bash
python drive.py                 # serbest sürüş; --mode awp (15 sn) | --mode skills (60 sn) | --partner | --start top
```
W/S ileri-geri, A/D dönüş, SHIFT yavaş, E pin al (basılı tut), SPACE skorla/bırak, F toggle, R sıfırla, ESC çıkış.
PyBullet kuruluysa onu, değilse `planar_physics.py` içindeki basit 2D fiziği kullanır (yaklaşıktır).

## Eğitim ve aşamaları izleme
```bash
python train_trpo.py --mode awp --stage 1 --jitter --timesteps 1_000_000 --out runs/trpo   # her %10'da kayıt alır
python watch.py --run runs/trpo              # 10 aşamayı test eder, sonra her birini 15 sn ekranda oynatır
python watch.py --run runs/trpo --no-test    # yalnızca gösterim
```
PyBullet yoksa eğitim de `planar_physics.py` ile yapılır; bu politika PyBullet'te ayrıca doğrulanmalıdır.

## 3D ortam (MuJoCo + AXON CAD robotu)

```
python -m vex3d.import_axon <AXON-Studio.html>                          # bir kez: CAD mesh'leri ve saha dizilimi -> vex3d/assets
python watch3d.py --scripted                                            # elle yazılmış referans otonomu izle
python -m vex3d.scripted --episodes 50                                  # referansın AWP oranı
python train_trpo.py --env 3d --timesteps 1_000_000 --out runs/trpo3d   # eğitim (10 aşama kaydedilir)
python watch3d.py --run runs/trpo3d                                     # aşamaları test et, sonra 15'er sn oynat
```

Gerçek fizik: robot gövdesi (devrilebilir), kaldırma, kafa hareketi, çarpışmalar, yerdeki parçalar. Ölçü ve kütleler CAD'den,
hız / kuvvet / oturma eşikleri AXON kodundan gelir.
Kurallı (yaklaşık): rulo intake, kavrama, goal'e oturma, toggle teması.
Varsayımlar (gerçek robotta ölçülmeli): kaldırma hızı 0.35 m/s, toggle'a 25 mm yaklaşınca dönmesi,
maç başında nötr goal'lerdeki hazır sarı pin'lerin AWP sayımına girmesi, hizasızken kıskacın açılmaması (yazılım kilidi).
Eğitimde oturma toleransı 60 mm'den başlar, robot başardıkça gerçek 14 mm'ye iner; testler her zaman 14 mm ile yapılır.
`--demo 0.7` ile bölümlerin bir kısmı referans otonomun yolunun ortasından başlar (eğitimin yarısında sıfıra iner).

## Menü

`python menu.py` (veya masaüstündeki "VEX Egitimleri" kısayolu): sunucudaki yeni aşamaları indirir, seçilen eğitimi ve aşamayı ekranda açar.

## Dosyalar
| Dosya | Görevi |
|---|---|
| `vex_override_env/env.py` | Ortam: fizik (PyBullet 3D) + oyun mantığı (intake, goal, toggle, loader, AWP, puan) |
| `vex_override_env/config.py` | **Tüm değişkenler tek yerde** (robot, ödül, rastgelelik, mekanizma) |
| `vex_override_env/field_layout.json` | Saha yerleşimi (inç): goal'ler, toggle'lar, pin'ler, loader'lar, başlangıç pozları |
| `vex_override_env/partner_cards/*.json` | Partner otonom kartları (`none`, `score_only`, `toggle_and_score`) |
| `vex_override_env/assets/` | CAD'den üretilen robot mesh'leri + `robot_info.json` + saha resmi |
| `vex_override_env/scripted_policy.py` | Ortamın AWP verdiğini doğrulayan, elle yazılmış referans politika |
| `train_trpo.py`, `evaluate.py` | TRPO eğitimi ve değerlendirme |
| `TRAINING_VARIABLES.md` | Eğitim için gerekli tüm değişkenlerin ayrıntılı listesi |

## Bu ortamda ne gerçek fizik, ne soyutlama?
- **Gerçek 3D fizik:** zemin, çevre duvarları, goal'ler, serbest pin'ler (itilebilir), robotun CAD kutusu (çarpışma), partner robot.
- **Soyutlama (sembolik):** intake (pin robotun ön bölgesine girince envantere alınır), pin'i goal'e yerleştirme, toggle çevirme, loader'dan pin alma.
  Mekanizmanın gerçek kinematiği simüle edilmez; bunlar `config.py` içindeki menzil/süre değişkenleriyle ayarlanır.
- **Rakip robot yok.** Otonom bonusu (12 puan) için rakip skoru gerekir; bu sürümde yalnızca **AWP** ve kendi puanımız hesaplanır.
- Ajan her zaman **KIRMIZI** oynar. Mavi için sahayı 180° döndür (saha noktasal simetrik), aynı politikayı kullan.

## Doğrulama sonuçları
- Elle yazılmış referans politika (rastgelelik kapalı, partner yok): **10/10 AWP** (6 yarım pin, 2 goal).
- Rastgelelik + partner açıkken referans politika sadece `bottom` başlangıçta çalışır (top başlangıç için yazılmadı): ~%50 – bu beklenen.
- TRPO 20 bin adımlık duman testi: boru hattı çalışıyor, ~560 adım/sn (2 çekirdek).

## DOĞRULANMASI GEREKENLER (resimden/CAD'den çıkaramadım)
1. Pin ve goal ölçüleri (`pin_length_m`, `pin_radius_m`, `goal_radius_m`, goal yükseklikleri) – manual'daki Appendix çizimlerinden girin.
2. Bir pin'in **iki yarısının** da aynı anda skorlanması (planın `toggle` + 3 pin ile 6 yarım mantığı buna dayanıyor). Cup'ların yarımları örtmesi **modellenmedi**.
3. Başlangıç kutuları (özellikle `top` başlangıç pozu), Autonomous Line = `x+y=0` (resimdeki çift çapraz çizgi) varsayımı.
4. Toggle'ın "set" mı "cycle" mı olduğu (`toggle_mode`). Hangi duvardaki toggle hangi Quadrant'ı yönetiyor: şu an her duvar kendi kama (wedge) bölgesini yönetiyor.
5. Robotun ileri ekseni: CAD'de Z ekseni ileri alındı; intake aslında yandaysa `intake_zone_*` ve mesh dönüşümünü değiştirin.
6. Hız/ivme (`v_max`, `accel_max`), robot kütlesi, mekanizma menzilleri gerçek robottan ölçülüp güncellenmeli.
7. AWP eşikleri: standart etkinlik 6 yarım/2 goal, Region/Signature için 7/3 (`awp_halves`, `awp_goals`).
8. Üst/alt duvardaki 4 loader grubu etkin değil (`enabled:false`); manual dört Loader diyor, resimde sekiz grup var.
