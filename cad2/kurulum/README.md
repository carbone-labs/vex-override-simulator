# Kurulum dosyasını yapmak

Araçlar uygulamanın ortamına kurulmaz: PyInstaller ayrı bir klasöre (`pip install --target <klasör> pyinstaller`), Inno Setup 6 `/PORTABLE=1` ile ayrı bir klasöre.

`cad2` klasöründe, `PYTHONPATH` PyInstaller klasörünü gösterirken:

```powershell
.venv\Scripts\python -m PyInstaller --noconfirm --distpath <dist> --workpath <build> kurulum\synapse.spec
```
```powershell
<inno>\ISCC.exe /DDIST=<dist>\Synapse /O<hedef> kurulum\synapse.iss
```

- `synapse.spec` yalnız adı geçen klasörleri paketler. `projeler`, `robotlar`, `takimlar`, `olcumler` ve `gercek` (erişim anahtarı) pakete girmez.
- AXON'un modeli, resmi, kodu ve örnek projeleri pakete girmez (`synapse.spec`, `axon_mu`). Yerine `vexsim/robots/ornek_robot` gelir.
- Sürüm numarası üç yerdedir: `synapse.iss`, `surum.txt` ve `indirme/site.js` (`SURUM`).
- Üçüncü taraf lisansları `_internal/lisanslar` klasörüne konur: `kurulum/lisanslar` ve kurulu paketlerin kendi metinleri. Paket sürümü değişince `UCUNCU_TARAF.txt` güncellenir.
- Dosya imzalı değildir; Windows SmartScreen ilk açılışta uyarır.
