# Otonom kodu üretme

[← Belgeler](README.md)

Otonom planı arar, simülasyonda ayarlar ve kodunu yazar. Üç tür vardır: iki robotluk 15 saniyelik maç otonomu (AWP), [yolunu sizin çizdiğiniz](#yolu-çizerek-üretme) maç otonomu ve tek robotluk 60 saniyelik [Skills](#skills-60-saniye).

![Otonom üretici sayfası](ekran/uret.png)

Bu sayfadaki dosya yolları `cad2/` klasörüne göredir.

Soldaki menüden **Otonom üretici** (Ctrl+G)
1. Üstte sağ ve sol robotu, ön yüklemeyi, AWP eşiğini, dili (C++ / Python) ve en çok süreyi seçin (varsayılan 10 dakika).
2. **Yerler ve şartlar** (isteğe bağlı): başlangıç yerini, görev şartlarını ve ortağın hazır kodunu seçin.
3. **Üretmeye başla:** Bulunan planlar **Planlar** sekmesinde sıralanır: önce AWP oranı, sonra puan, sonra hız. İstediğiniz an durdurabilirsiniz; o ana kadarki planlar kalır.
4. Plan seçilince sahada 2B oynatılır; altta zaman akışı, sağda özeti, kodu ve denemeleri görünür. Bir denemeye tıklayınca o denemenin şartlarıyla oynatılır.
5. **Projeye aç:** Plan `projeler/uretilen_...` klasörüne normal bir proje olarak yazılır. Ayar sayıları kodun başındadır.

Başlangıç ve şartlar:
- **Başlangıç:** Robotu duvar boyunca sürükleyin. Mavi bant başlanabilen yerdir. Uygun olmayan yere bırakılan robot en yakın uygun yere geçer ve nedeni yazılır. Üretilen kod sahada görünen yerden başlar.
- **Başlangıç yönü:** Duvara bakan yüz seçilir: arka, ön, sağ yan, sol yan. Yan duran robotun duvardan dönerek ayrılabildiği simülasyonda ölçülür; ayrılamıyorsa (örneğin AXON) o yön kapalıdır.
- **Toggle'ın önü:** Robot toggle'a değmeden duvara yaslanamıyorsa içi boş mavi bantta, duvardan boşluklu durur. SG1'e uymaz; uyarı gösterilir, denemelerde ceza sayılmaz. Program bu yeri kendisi seçmez. Projede `"duvarsiz": true` olarak yazılır; robot Kod sayfasında başka yere taşınınca silinir.
- **Görev şartı:** Goal'e, toggle'a ya da yığına tıklayın: mutlaka yap, dokunma, serbest. Şartlara uyan plan yoksa program bunu söyler.
- **Sabit ortak:** Bir robota hazır proje kodu seçilirse program o kodu bir kez oynatıp yolunu çıkarır, öbür robotun planını buna göre arar.
- **Plandan devam et:** Seçili planı çizime çevirir; durakları değiştirip yeniden üretirsiniz (Skills'te yoktur).

Nasıl çalışır (`vexsim/uretici/`):
- **Ölçüm (`profil.py`):** Robotun gövde sınırları, dönme merkezi, sürüş ve dönüş süreleri, kıskacın uzandığı yer, toggle'a hangi yüzünün değdiği kaldırması havadayken yatmadan gidebildiği hız ve dönüşü taşırmayan en yüksek dönüş kazancı kısa bir simülasyonla ölçülür.
- **Plan (`plan.py`):** Pin, yığın ve toggle işleri iki robota bütün yollarla paylaştırılır. Yollar engellerden 18 mm boşlukla geçer; iki robotun çakışması çizelgede denetlenir, gerekirse biri bekler.
- **Ayar (`calis.py`, `kod.py`):** Plan simülasyonda sürülür; her dönüş ve mesafe robotun o anki yerine göre hesaplanıp koda sabit sayı olarak yazılır. Kodun kendisi robotun sahadaki yerini bilmez. Yön sensörü olan robotta düz giderken yönü sensörle tutan `duzGit` / `duz_git` fonksiyonu kodun içine yazılır; motorlar eşit güçlü değilken robotun yana kayması böyle azalır.
- **Sıralama (`yonet.py`):** Yazılan kod gerçek şart farklarıyla (`vexsim/sartlar.py`) denenir.

Maç otonomunun sınırları:
- Kullanılan işler: ön yükleme pin'ini kırmızı goal'e koymak, sarı/sarı yığınları (712, 1126) pinli bir goal'e koymak, iki toggle. Yerdeki tek pinler ve duvar dibindeki yığınlar kullanılmaz; bu yüzden 7/3 eşiğine ulaşan plan yoktur, en yüksek puanlı plan denenir.
- Robot duvara arkasını dayayarak başlar.
- Eşiğe ulaşan plan yoksa program nedenini yazar (örneğin robotun toggle'a yetişen parçası yok) ve en yüksek puanlı planları dener.

Doğrulama (1 Ocak 2027, Assembly 2 + AXON, 10 dakika): en iyi plan 60 puan, 13,5 s. Ayarsız hâli 12 denemenin 7'sinde, ince ayarlı hâli ayrıca sınandığı 40 yeni denemenin 36'sında AWP aldı. Bu oran simülasyondaki tahmini şart farklarına göredir.

## Yolu çizerek üretme

**Otonom türü** olarak "Yolu ben çizeyim (15 s)" seçin ve sahaya sırayla tıklayın. Boş yer ara nokta olur; yığın alınır, goal'e konur, toggle çevrilir. Program sırayı ve olayları değiştirmeden kodu yazar (`cizim.py`). Başarı, bütün işlerin yapılması ve ceza olmamasıdır. Yapılamayan durak nedeniyle birlikte gösterilir.

## İnce ayar ve %90 hedefi

İlk denemelerde başarı %90'ın altında kalan en iyi planlar üç basamakta ayarlanır (`incelt.py`): sürüş ve dönüş hızı %88, %80, %70'e iner (pil azalınca ya da bir yan zayıfken iki yan da istenen hızı tutabilsin), kıskaçtan önceki dönüşler hassaslaşır, toggle'a yaslanma ve durulma süresi uzar. İş sırası değişmez; neyin değiştiği planın altında yazar. Hedefe ulaşılamazsa en çok takılan iş söylenir.

Oran simülasyondaki orandır. Şart farklarının büyüklüğü robotta ölçülmedi, tahmindir (`vexsim/sartlar.py`). Yön sensörünün ölçeği ayarlı sayılır: kodun başındaki `JIRO` sayısını gerçek robotta ölçüp yazın.

## Skills (60 saniye)

**Otonom türü** olarak "Skills otonomu" seçilince ikinci robot ve AWP eşiği gizlenir. Plan kartında ortalama puan ve deneme sayısı, özette en düşük puan görünür; planlar ortalama puana göre sıralanır.

Kod burada da yönü sensörle tutar ve hız %88 ile sınırlanır; 60 saniyeye sığmayıp puan kaybeden plan tam hızla yazılır. AXON'un 68 puanlık bir planında, şart farklı aynı 12 denemenin ortalaması böylece 32'den 50 puana çıktı.

- **Plan (`skills.py`):** Bütün saha kullanılır. İşler: ön yükleme pin'i, sarı/sarı yığınlar, dört toggle, orta alanda bitiş; AXON'da arka ruloyla yatan pin alma (önündeki yığını iterek); yükleyiciye sığan robotlarda yükleyiciden pin ya da yığın alma. Yükleyici listesini üretici doldurur, Skills sayfasından değiştirilebilir.
- **Ayar:** Maç üreticisiyle aynı öğretmen sürüşü; sonra kod 60 saniye boyunca bir kez denenir.
- **Sıralama:** Her plan gerçek şart farklarıyla birkaç kez oynatılır.
- **Süre:** Bir deneme bilgisayara göre 20-60 saniye sürer. En az 10 dakika verin. Boş bellek azsa program tek işlemle çalışır ve daha az plan dener.

Sınırlar:
- Yatan pinleri yalnız AXON alabilir; kayıtlı robotlarda rulo tanımı yoktur.
- Üst yükleyicinin önü yatan pinlerle kapalıdır. Büyük robotlar için üretici yalnız alt yükleyiciyi kullanabilir.
- Üretilen kod GPS kullanmaz; yönü jiroskoptan, mesafeyi tekerden hesaplar.
- Yükleyici kullanan planlar yalnız yapay bir deneme robotuyla sınandı (68 puan). Gerçek bir takım robotuyla denenmedi.
