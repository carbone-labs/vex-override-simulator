# Robot kaydı

[← Belgeler](README.md)

Kendi robotunuzu CAD dosyasından uygulamaya ekleme.

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

**Robotlar** sayfasında **CAD'den robot ekle** (Ctrl+Shift+N)

![Robotlar sayfası](ekran/robot.png)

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
