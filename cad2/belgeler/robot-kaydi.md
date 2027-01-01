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
- Lastik sürtünmesi bütün robotlarda aynı varsayımdır; sürüş hızı [gerçek ölçümle](#gerçek-robot-ölçümü) ayarlanabilir.
- Kayıtlı robot, Robotlar sayfasındaki **Düzenle...** ile kaydedildiği andaki seçimlerle açılır. Eski sürümde kaydedilen ya da paylaşım dosyasından gelen robot düzenlenemez, çünkü CAD bilgisi yoktur.

Doğrulama: Assembly 2 bu yolla kaydedildi. Kıskaç yüksekliği beş duruşta elle hazırlanan modelle en çok 1 mm fark etti. Yapay 4 bar ve asansör robotları ön yükleme pin'ini ve bir yığını goal'e yaklaşık 2 mm hatayla koydu.

## CAD'siz robot

**Robotlar** sayfasında **CAD'siz robot kur**. Ölçüler yazıldıkça robotun üstten ve yandan çizimi değişir.

- Robot kutu ve silindirlerden kurulur, CAD'den eklenen robotla aynı biçimde kaydedilir; kod yazma, maç, AWP üretimi ve gerçek ölçüm onunla da çalışır.
- Kıskaç pnömatiktir. Kaldırma düşey hareket eder; kol ya da DR4B'nin öne arkaya kaçması modelde yoktur.
- Kütle parça hacmine göre dağıtılır, toplam yazdığınız değerdir.
- Robotlar sayfasındaki **Düzenle...** ölçüleri yeniden açar.

## Gerçek robot ölçümü

**Robotlar** sayfasında robotu seçip **Gerçek ölçüm...** Hazır robotlarda da çalışır. Bilinmeyen alan boş kalabilir.

| Ölçüm | Nasıl ölçülür | Simülasyonda ayarlanan |
|---|---|---|
| Kütle | Bataryayla birlikte tartılır | Bütün gövdelerin kütlesi ve ataleti, aynı oranda |
| 2 metre | Durur halden tam güç, çizgiyi geçince biter | Tekerin ulaşabildiği en yüksek hız |
| 360° dönüş | Yerinde tam güç, tam turu geçince biter | Dönerken yana sürtünme direnci |
| Kaldırma | En alttan en üste, yüksüz | Mekanizmanın en yüksek hızı |
| Kıskaç | Tam açıktan tam kapalıya, boş | Pnömatikte söndürme, motorluda en yüksek hız |

- Ayarlar bu sırayla bulunur (`vexsim/olcum.py`), çünkü kütle hızı, hız da dönüşü etkiler. Kayıt `olcumler/<robot>.json`; Git'e girmez.
- Simülasyondan daha hızlı bir süre girilirse değer uydurulmaz; alan kırmızı olur ve kartuşu, dişliyi, tekeri kontrol etmeniz istenir. Pnömatik kıskaç iki yönde de ayarlanır.
- **Videodan ölç...** çekilen videoda başlangıç ve bitiş karesini işaretletir, süreyi karelerin gerçek zamanından hesaplar; ağır çekimi ve birkaç ölçümün ortalamasını destekler.
- Ölçüm yoksa ya da kapalıysa sonuçlar önceki sürümle birebir aynıdır.

Doğrulama: AXON, Assembly 2 ve yapay bir asansörlü robotta, simülasyondakinden %15-80 farklı örnek süreler girildi; ayarlı süreler 10 ms içinde tuttu. **Gerçek bir robotun ölçümüyle henüz denenmedi.**
