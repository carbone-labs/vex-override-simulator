# Override kuralları: kılavuz ve simülasyon karşılaştırması

**Kaynak:** VEX V5 Override kılavuzu v2.1 (https://manuals.vex.com/v5/override/v2.1/). Kılavuz sitesinde 3 Aralık 2026 tarihli **v2.2** yayımlanmış. v2.2'nin değişiklik listesinde başlangıç, puanlama ve AWP kurallarına dokunan bir madde yok; yalnızca SC7 (otonom bonusu) ve SG7 ihlal notu "açıklık için" yeniden yazılmış.

**Ek A:** Kullanıcı Ek A görsellerini verdi (23 Aralık). Toggle ölçüsü ve başlangıç yönü, pin yıldızları ve goal yerleri buna göre denetlendi. Goal ve parça yerleri simülasyondakiyle aynı.

## Verilen kararlar ve uygulanan değişiklikler (22 Aralık 2026)

| Konu | Karar | Simülasyonda |
|---|---|---|
| Taraflar | Sağ = alt duvar, sol = sol duvar | Örnek senaryolar ve yeni proje varsayılanları buna göre |
| Başlangıç (SG1) | Kural geçerli | İhlal sahada uyarı olarak gösterilir, maç sonunda cezadır (AWP yok). Denetlenenler: 18" kutu, kendi çeyreği, çeyrek başına bir robot, duvara değme, goal/toggle/parçaya değmeme |
| Pin puanı | Kılavuzdaki gibi | Yalnız görünen yarımlar sayılır; goal'e giren alt yarım sayılmaz |
| Toggle | Fiziksel; robotun herhangi bir yüzeyi çarpınca döner; yalnız arkaya döner (Ek A görselleri, 23 Aralık) | Ek A ölçülerinde menteşeli üçgen prizma (51,6 mm kesit, 660,2 mm). Başlangıç: sarı yukarı ve sahaya, taraf rengi dışarı. Değen robotun rengi sahaya gelene kadar arkaya döner (kırmızı tarafta sarı → mavi → kırmızı). Otonom sonunda durgun, oturmuş ve robot değmiyorsa o renk (SC4) |
| Devrilme | Ceza | AWP yok, "CEZA" olarak yazılır |
| Çizgi ihlali | Ceza | AWP yok, "CEZA" olarak yazılır (ölçüm: robotun bir köşesi karşı tarafa 2 cm geçerse) |
| Yerdeki 4'lü pinler | Ek A'daki gibi yatay (23 Aralık) | Dört kümede pinler dik bardağın çevresinde yan yatıyor (önceden yanlışlıkla dik duruyordu) |
| Yığın alma/koyma | İki robot da kıskaçla alır; oturma kural olarak (23 Aralık) | Kavrama ve oturma: eksene 14 mm içinde, robot yavaş, AXON'un kafası dik |
| Parçaların katılığı | Robotlar parçaların içinden geçmez (23 Aralık) | Yığın ve goal'ler katı; istisna yalnız kavrama/bırakma anında kıskaç bölgesi, Assembly 2'de o goal |
| Kılavuz sürümü | v2.1 kalsın; gerekirse sonra güncellenir | — |
| Orta goal ve AWP | Sayılmasın (23 Aralık) | AWP'ye sayılmaz, puana eklenir |
| Eklenen robotların kıskacı | Yalnız kıskaç muaf; tolerans 14 mm, takım değiştirir (23 Aralık) | Çeneler alıp bırakırken çarpmaz, gövde her zaman çarpar |
| Etkinlik türü (6/2 veya 7/3) | Projede seçilsin, varsayılan 6/2 (23 Aralık) | Proje → AWP eşiği |

**Sonuç (23 Aralık güncellemesi):** Yığın (bardak + pin) taşıma kuralları kararlaştırıldı ve AWP alınabiliyor: `otonom/senaryo_AWP_assembly2_sag_axon_sol` (60 puan, 6 yarım, 2 goal). A ve B senaryoları yığın taşımaz, 30 puan alır.

---

Aşağıdaki tablolar kararlardan önceki karşılaştırmadır.

Durum işaretleri:
- ✅ uyumlu
- ⚠️ yaklaşık ya da eksik
- ❌ kılavuzla çelişiyor
- ❓ kılavuzda net değil

## 1. Maç ve saha

| Konu | Kılavuz | Simülasyon | Durum |
|---|---|---|---|
| Otonom süresi | 15 s | 15 s | ✅ |
| Saha | 12 ft × 12 ft, 6×6 karo | 3,58 m iç ölçü (duvar iç yüzü ±1,788 m) | ✅ |
| Goal sayısı ve yükseklikleri | 9 goal: 4 ittifak (82,5 mm), 4 nötr (146,5 mm), 1 orta (222,7 mm) | aynı 9 goal, aynı yükseklikler | ✅ |
| Goal konumları | Her goal bir duvara 1, diğerine 2 karo uzaklıkta (yalnız şekil açıklamasında) | ±0,598 / ±1,196 m | ✅ |
| Toggle | 4 adet, her duvarın ortasında, üçgen kesitli, 656 mm uzunluk | 4 adet, duvar ortalarında | ✅ |
| Başlangıçta nötr goal'ler | İçlerinde birer sarı/sarı pin var | var | ✅ |
| Otonom çizgisi | Köşegen boyunca **iki beyaz bant ve aralarındaki şerit**; orta sahanın etrafından dolanır | Bantlar x+y = ±45 mm'ye kadar, orta saha \|x\|+\|y\| ≤ 612 mm (saha CAD'inden ölçüldü) | ✅ |
| Yükleyiciler (Loader) | 4 adet, köşelerde | Skills'te kırmızı yükleyiciler kullanılabilir (projede liste varsa); 15 saniyelik maçta yok | ⚠️ Maç otonomunda parça konamaz; yalnız engel olarak eksik |

## 2. Başlangıç (SG1, SG5)

| Konu | Kılavuz | Simülasyon | Durum |
|---|---|---|---|
| Robot boyutu | En fazla 18"×18"×18" (457 mm) | denetlenmiyor | ⚠️ |
| Duvara temas | Robot kendi tarafında **hem karolara hem saha duvarına değmeli** | denetlenmiyor | ⚠️ |
| Çeyrek kuralı | Robot, başka bir robotla **aynı çeyrekte olamaz**. Çeyrek, her biri 2 goal ve 1 toggle içeren dört üçgen alandan biridir. | denetlenmiyor | ❌ **Senaryo A ve B'de iki robot da aynı (sol) çeyrekte başlıyor** |
| Temas yasakları | Başlangıçta goal'e, toggle'a, yükleyiciye ve ön yükleme dışında oyun parçasına değmemeli | yalnız örtüşme denetleniyor | ⚠️ |
| Ön yükleme | Robot başına 1 pin; kırmızıda kırmızı/sarı | AXON'da 1 kırmızı/sarı; Assembly 2'de yok | ✅ (Assembly 2'nin pin düzeni belirsiz) |
| Hareketsizlik | Başlangıçta motorlar dönmemeli | maç öncesi kod anında çalışıyor | ✅ |

**Çeyrekler (kırmızı taraf):**
- **sol çeyrek** (x < −|y|): `neu_left`, `red_left`, sol toggle
- **alt çeyrek** (y < −|x|): `neu_bottom`, `red_bottom`, alt toggle

Kılavuzdaki SG-1 şeklinde de her çeyrekte duvara dayalı bir robot var. Kurala uymak için iki robottan biri sol çeyrekte, diğeri alt çeyrekte başlamalı.

## 3. Puanlama (SC1–SC6)

| Konu | Kılavuz | Simülasyon | Durum |
|---|---|---|---|
| Ana renkli pin yarımı | 5 puan | 5 | ✅ |
| Sarı pin yarımı | 10 puan; o çeyreğin toggle rengine sahip ittifakın | 10; toggle kırmızıysa kırmızının | ✅ |
| Görünürlük | Goal'in ya da bardağın opak yarısının içinde kalan yarım puan almaz | her pin yarımı sayılıyor | ⚠️ Goal'e giren alt yarım sayılmamalı mı? Aşağıda soru 7 |
| Pin "yerleşti" (Placed) | Pin, goal'in ya da yerleşik bir bardağın iç hacmine kısmen girmişse yerleşmiştir. Goal başına en fazla 1 pin yarımı. | Kural: kıskaç açıldığında pin goal eksenine 14 mm içinde, robot 38 mm/s'den yavaş, kafa dik ve goal boşsa pin goal'e kilitlenir | ⚠️ Fiziksel değil, eşikli kural |
| Toggle rengi | Toggle tam oturmuş, bir yüzü duvardaki yuvaya paralel ve **hiçbir robota değmiyorsa** "ayarlıdır". Yalnız 3 konum geçerli; aksi hâlde sarı (nötr). | Robot toggle'a 25 mm yaklaşınca kırmızı olur ve öyle kalır | ❌ Gerçekte toggle döndürülerek çevrilir; maç sonunda robot değiyorsa nötr sayılır |
| Puanın alındığı an | Maç bitiminden 5 s sonra ya da her şey durunca | 15. saniyede | ⚠️ Otonom için kılavuz "otonom biter bitmez" diyor (SC7); bu doğru |
| Orta saha (Midfield) | Maç sonunda orta sahada olan robot 8 puan alır (otonomda sayılmaz) | yok | ✅ Otonomu etkilemez |
| Bardaklar | 56 adet; pin bardağa da konabilir. Bardak yalnız yerleşmiş bir pin'le iç içeyse yerleşir (SC2) | İçinde pin olan bardak tek parça taşınır ve pinli goal'e konur; koyu yarı alttaki pin'in üst yarımını örter. Boş bardağa pin koymak tanımlı değil | ⚠️ Eşikli kural |

## 4. Otonom ve AWP (SC7, SC8, SG7)

| Konu | Kılavuz | Simülasyon | Durum |
|---|---|---|---|
| AWP: pin yarımı | Kendi tarafındaki çeyreklerde ittifakına sayılan **en az 6** pin yarımı | ≥ 6 (kendi taraftaki 4 goal) | ✅ |
| AWP: goal sayısı | En az **2 goal**'de, her birinde ittifakına sayılan ≥ 2 yarım | ≥ 2 | ✅ |
| AWP: duvar | Otonom sonunda iki robot da **saha duvarına değmiyor** | Duvar iç yüzüne 1 cm'den yakın bir parça yok (30 cm'nin altında) | ⚠️ Yaklaşık; toggle duvarın parçası sayılır mı belirsiz |
| AWP: ihlal | Otonomda hiçbir ihlal (küçük ya da büyük) olmamalı | yalnız çizgi ihlali | ⚠️ |
| AWP: devrilme | **Kılavuzda yok** | Robot devrilirse AWP yok | ❌ Simülasyon fazladan bir koşul koyuyor |
| Bölgesel şampiyona / Signature etkinlikleri | 7 yarım ve 3 goal | yok | ⚠️ Seçenek olabilir |
| Çizgi ihlali (SG7) | Otonomda karşı taraftaki **karolara, oyun parçalarına ya da saha öğelerine değmek** yasak; havada geçmek değmek sayılmaz | Değme ihlaldir, havadan geçme değildir (karar 24 Aralık) | ✅ |
| Çizgi üzerindeki parçalar | Çizgide başlayan 28 parça nötr | aynı 28 parça (Şekil SG-7) | ✅ |
| Otonom bonusu | En çok puanı alan ittifaka 12 puan; eşitlikte 6+6; ihlal yapan kaybeder, ikisi de yaparsa bonus yok (GG13) | aynı (2'ye 2 maçta) | ✅ |

## 5. Hareketi etkileyen diğer kurallar

| Konu | Kılavuz | Simülasyon | Durum |
|---|---|---|---|
| Yatay genişleme (SG2) | Maç boyunca en fazla 24"×24" | denetlenmiyor | ⚠️ |
| Yükseklik (SG3) | En fazla 50" | denetlenmiyor | ⚠️ |
| Sahip olma (SG6) | Aynı anda en fazla 1 pin ve 1 bardak | Kıskaç doluyken ikinci parça kavranmaz | ✅ |
| Saha öğesine tutunma (GG9) | Goal'e, toggle'a vb. kancalanmak yasak | denetlenmiyor | ⚠️ |
| Rakip ittifak goal'leri (SG9) | Rakip renkli goal'lere dokunmak yasak | rakip tarafa geçmek zaten ihlal | ✅ |
| Parçanın sahadan çıkması (SG4) | Kasıtlı çıkarmak yasak | denetlenmiyor | ⚠️ |

## 6. Karar bekleyen sorular

1. **Kılavuz sürümü:** v2.1 mi, yeni v2.2 mi?
2. **Başlangıç kuralı (SG1):** Bugünkü iki senaryoda robotlar aynı çeyrekte başlıyor, bu yüzden kılavuza göre geçersizler.
   - "Sağ/sol" başlangıç ne demek: "sol çeyrek / alt çeyrek" mi?
   - İhlal uyarı olarak mı gösterilsin, yoksa çalıştırma engellensin mi?
3. **Toggle:** Bugünkü "25 mm yaklaşınca kırmızı" kuralı mı kalsın, yoksa toggle menteşeli fiziksel bir parça mı olsun? Fiziksel olursa üç konumda durur ve robot değerken nötr sayılır.
4. **Devrilme:** Kılavuzda AWP koşulu değil. Bu koşul kaldırılsın mı?
5. **Çizgi ihlali:**
   - "Karşı tarafa değme" mi ölçülsün, bugünkü gibi "karşı tarafa geçme" mi?
   - Bant genişliği için Ek A gerekiyor. Ek A'nın bağlantısını ya da PDF'ini gönderebilir misin?
6. **Pin oturması:** 14 mm / 38 mm/s eşik kuralı mı kalsın, yoksa pin goal'e fiziksel olarak girip girmediğine mi bakılsın?
7. **Görünürlük:** Goal'in içine giren alt yarım puan almıyor gibi okunuyor. Bu durumda goal'deki her pin 1 yarım mı sayılmalı? Bugün 2 sayılıyor; bu, AWP hesabını değiştirir. Kılavuz şekline bakmadan karar vermek istemiyorum.
8. **Orta goal:** Orta goal'deki yarımlar AWP'ye sayılsın mı? Kılavuz "karşı taraftaki çeyrekler sayılmaz" diyor; orta goal hiçbir çeyrekte değil.
9. **Etkinlik türü:** Normal (6/2) ve şampiyona eleme (7/3) seçeneği eklensin mi?

## Skills

60 saniyelik otonom, v2.1 RSC1-RSC5. v2.2'de bu bölüm aynı (25 Aralık 2026'da karşılaştırıldı).

| Konu | Kılavuz | Simülasyon |
|---|---|---|
| Süre, robot | 60 s, tek robot | aynı |
| Başlangıç (RSC2) | Kırmızı istasyonun yanındaki çeyrek, 1 kırmızı/sarı ön yükleme | Sol çeyrek; başka yerde başlarsa ceza yazılır |
| Saha (RSC4) | Bütün goal'ler boş | aynı; iki yarı sahadaki parçalar da serbest |
| Kırmızı/mavi yarım | 5; kendi renginin çeyreğinde ya da ortada | aynı |
| Sarı yarım | 10; toggle çeyreğin rengindeyse, ortada ise robot orta alanda bitirirse | aynı |
| Orta alan | 8; robotun bir parçası orta alandaysa (bantların iç kenarı) | aynı, \|x\|+\|y\| ≤ 584 mm. İç kenar, ölçülen dış kenardan (612 mm) bant genişliği düşülerek bulundu |
| Toggle | Robot istediği renge çevirebilir | Çarpılan toggle çeyreğin rengine döner (yalnız o renk puan getirir) |
| Otonom çizgisi, AWP | Robot başladıktan sonra serbest; AWP yok | denetlenmez |
| Yerde yatan pin | Robot alabilir | Yalnız AXON'un arka rulosu alır (kural: kafa yatık, pin robotun ekseninde). Şimdilik yalnız Skills'te açık |
| Bardaktaki pin | - | Tek başına alınamaz; bardağıyla birlikte taşınır (kullanıcı kararı, 25 Aralık) |
| Yükleyiciler | 3 kırmızı/sarı, 4 mavi/sarı pin ve 7 bardak, yalnız kırmızı yükleyicilerden. Otonom Skills'te de konabilir (Soru-Cevap 3196, 6 Ağustos 2026) | İsteğe bağlı, sırası projede. Yükleyici katıdır, parça altında dik durur; robot uzaklaşınca ayarlanan süre sonra (başta 2 s) yenisi konur. AXON ve Assembly 2 sığmaz |
| GPS | Sahada şerit zorunlu | İsteğe bağlı robot ayarı. Hata büyüklüğü (yaklaşık 15 mm, 0,5°) varsayımdır; VEX mm değeri yayımlamıyor |
| Durma süresi (RSC5) | Eşitlik bozmada kullanılır | **yok** |
