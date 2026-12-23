# VEX Override otonom simülatörü ve eğitim ortamı

- **`cad2/`**: Masaüstü uygulaması (VEX Otonom Simülatörü): VEXcode C++/Python kodunu gerçek fizikle oynatır, AWP senaryoları, CAD'den robot kaydı. Kurulum ve kullanım: [cad2/README.md](cad2/README.md).
- **`pkg/`**: İlk eğitim ortamı ve eğitilmiş çalışmalar. Bkz. [pkg/README.md](pkg/README.md).
- **`site/`**: Web görüntüleyici.

Uygulamayı kurmak (Windows, Python 3.13), `cad2` klasöründe:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r gereksinimler.txt
.\Simulator.bat
```
