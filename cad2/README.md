# Synapse

Masaüstü uygulamasının ve fizik motorunun kodu. Genel tanıtım [ana sayfada](../README.md), ayrıntılar [belgelerde](belgeler/README.md).

## Kurulum ve açma

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r gereksinimler.txt
```
```powershell
.\Simulator.bat
```

## Klasörler

| Klasör | İçerik |
|---|---|
| `uygulama/` | Pencereler (PySide6) |
| `vexsim/` | Fizik, oyun kuralları, VEXcode yürütücüsü, robot kaydı, otonom üretici |
| `otonom/` | Hazır senaryolar ve videoları |
| `projeler/` | Uygulamada oluşturulan projeler |
| `indirme/` | İndirme sitesi (statik sayfa) ve verisini üreten betikler |
| `belgeler/` | Kullanım ve geliştirme belgeleri |
| `oyun/` | Kural karşılaştırması |
| `gorseller/` | Fizik testlerinin görselleri |
| `vex3d/` | Saha modelleri (`pkg/vex3d` kopyası; AXON modeli depoda yoktur) |
| `work/`, `parts.json` | Assembly 2 CAD'inden çıkarılan parçalar |

Kök klasördeki `step_*.py`, `build_groups.py` ve `tools_scan.py` CAD'i işler; `test_sim.py` fizik testidir. Bkz. [Geliştirme](belgeler/gelistirme.md).
