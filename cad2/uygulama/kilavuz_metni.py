"""Uygulama içi kılavuzun konuları: (kimlik, {dil: (başlık, Markdown metni)}). İlk konu (İlk 5 dakika) sayfalar.py'de resimli çizilir."""

KONULAR = (
    ("ilk", dict(
        tr=("İlk 5 dakika", "Hazır bir otonomu izleyip bir sayısını değiştirerek başla. Hiçbir şey bozulmaz, örnek projeler korunur."),
        en=("First 5 minutes", "Start by watching a ready-made autonomous and changing one number in it. Nothing breaks, the sample projects are protected."))),
    ("akis", dict(
        tr=("Zaman akışı ve kod etiketleri", """
Saha görüntüsünün altındaki **Zaman akışı**, her robotun 15 saniyede ne yaptığını gösterir. Her blok bir görevdir: toggle çevirmek, pin ya da yığın almak, goal'e koymak.

**Görev ile kod aynı numarayı taşır.** Akışta 2 numaralı blok neyse, koddaki 2 numaralı etiket de odur.

- Kodun solundaki şerit görevin hangi satırlardan oluştuğunu, görevin başındaki etiket ise ne yaptığını gösterir.
- O an yapılan görevin satırları boyanır. Görev bir yardımcı fonksiyon çağırıyorsa fonksiyonun çalışan satırları da boyanır.
- Akışta bir bloğa tıkla: maç o görevin başına sarılır, kodu işaretlenir. Koddaki numaraya tıklamak da aynı işi yapar.
- Zaman çizgisinde boş bir yere tıkla ya da sürükle: maç o ana sarılır. **Devam** kayıttan oynatır, sonuna gelince canlı sürer.
- Çerçeveli soluk bloklar bir önceki tam koşudan gelir: sırada ne olduğunu gösterir.
- Kırmızı çerçeveli blok başarısız olan iştir (parça alınamadı ya da düştü).

Görev sınırları koddaki boş satır ve yorumlardan bulunur. Kodunu işlere göre paragraflara ayırırsan etiketler tam oturur.
"""),
        en=("Timeline and code labels", """
The **Timeline** under the field shows what each robot does during the 15 seconds. Every block is a task: turning a toggle, picking up a pin or stack, placing it on a goal.

**A task and its code carry the same number.** Block 2 in the timeline is label 2 in the code.

- The strip to the left of the code shows which lines belong to the task; the label at its start says what it does.
- The lines of the task being done right now are tinted. If the task calls a helper function, the lines that ran in it are tinted too.
- Click a block: the match rewinds to the start of that task and its code is marked. Clicking the number in the code does the same.
- Click or drag on an empty part of the timeline to rewind to that moment. **Resume** plays from the recording and goes live when it reaches the end.
- Faint outlined blocks come from the previous complete run: they show what is next.
- A block with a red outline is a task that failed (the piece was not grabbed, or it fell).

Task boundaries are found from the blank lines and comments in your code. If you split your code into one paragraph per task, the labels fit exactly.
"""))),
    ("skills", dict(
        tr=("Skills (60 saniye)", """
Tek robotla oynanan 60 saniyelik otonom. Sol menüdeki **Skills** sayfasında oynatılır: projeyi seç, **Skills'i başlat**. AXON ve Assembly 2 için hazır örnek var; kendininki için aynı sayfadaki **Yeni proje** düğmesini kullan. **Kodu düzenle** projeyi Kod sayfasında açar.

- **Başlangıç:** sol çeyrek (kırmızı istasyonun yanı), 1 kırmızı/sarı ön yükleme pin'i. Bütün goal'ler boş başlar.
- **Kırmızı ya da mavi yarım, 5 puan:** kendi renginin çeyreğinde ya da orta goal'de.
- **Sarı yarım, 10 puan:** çeyreğin toggle'ı o çeyreğin rengindeyse. Orta goal'de robot maçı orta alanda bitirirse.
- **Orta alanda bitirmek, 8 puan.** Robotun bir parçasının beyaz bantların içinde olması yeter.
- AWP ve otonom çizgisi yoktur; robot bütün sahada gezebilir. Çarptığın toggle bulunduğu çeyreğin rengine döner.
- Boş goal'e yalnız pin konur; bardak + pin yığını onun üstüne gelir. Bardaktaki pin tek başına alınamaz.
- AXON yerde yatan pinleri arka rulosuyla (port 8) alır: kafa yatık ve kaldırma aşağıdayken geri geri yanaş, `Rulo.spin(forward)`; pin kıskaca gelince kıskacı kapat.

**Yükleyiciler:** sol duvarın iki köşesinde birer tane. Skills sayfasındaki **Yükleyiciler...** düğmesinden her birine sırayla hangi parçaların konacağını yaz (tek pin ya da bardak + pin). Parça yükleyicinin altında dik durur; robot onu alıp uzaklaşınca ayarladığın süre sonra yenisi konur. Sınır: toplam 3 kırmızı/sarı pin, 4 mavi/sarı pin ve 7 bardak. Yükleyici katı bir engeldir: AXON ve Assembly 2 yüksek kaldığı için oradan parça alamaz, alçak robotlar alabilir.

**Kodu program yazsın:** **Otonom üretici** sayfasında türü "Skills otonomu" seç.
"""),
        en=("Skills (60 seconds)", """
A 60-second autonomous played with one robot. It is played on the **Skills** page in the left menu: pick a project and press **Start Skills**. There are samples for AXON and Assembly 2; for your own, use the **New project** button on the same page. **Edit code** opens the project on the Code page.

- **Start:** left quadrant (next to the red station), 1 red/yellow preload pin. All goals start empty.
- **Red or blue half, 5 points:** in a quadrant of its own colour or on the center goal.
- **Yellow half, 10 points:** if the quadrant's toggle shows the quadrant's colour. On the center goal, if the robot ends in the Midfield.
- **Ending in the Midfield, 8 points.** Any part of the robot inside the white tape is enough.
- There is no AWP and no autonomous line; the robot may use the whole field. A toggle you hit turns to the colour of its quadrant.
- Only a pin can go on an empty goal; a cup + pin stack goes on top of it. A pin cannot be taken out of its cup.
- AXON picks up pins lying on the floor with its rear roller (port 8): with the head flat and the lift down, back up to the pin and run `Rulo.spin(forward)`; close the claw when the pin reaches it.

**Loaders:** one in each corner of the left wall. With the **Loaders...** button on the Skills page, list the pieces to place in each one, in order (a single pin or a cup + pin). The piece stands upright under the loader; when the robot takes it and drives away, the next one is placed after the time you set. Limits: 3 red/yellow pins, 4 blue/yellow pins and 7 cups in total. The loader is a solid obstacle: AXON and Assembly 2 are too tall to take pieces from it, low robots can.

**Let the program write the code:** on the **Code generator** page choose the "Skills autonomous" type.
"""))),
    ("kisayol", dict(
        tr=("Kısayollar", """
| Kısayol | Ne yapar |
|---|---|
| F5 | Çalıştır: kodu derler, maçı baştan başlatır |
| F6 | Duraklat, devam |
| F10 | Bir satır ilerle |
| Ctrl+R | Baştan (duraklatılmış) |
| Ctrl+S | Kaydet |
| Ctrl+Shift+S | Farklı kaydet |
| Ctrl+O | Proje aç |
| Ctrl+N | Yeni proje |
| Ctrl+Shift+N | CAD'den robot ekle |
| Ctrl+G | Otonom üretici |
| Ctrl+M | Maç |
| Ctrl+K | Skills |
| Ctrl+T | Takımlar |
| F1 | Kılavuz |

**Sahada fare:** sol sürükle döndürür, sağ sürükle kaydırır, tekerlek yakınlaştırır.
"""),
        en=("Shortcuts", """
| Shortcut | What it does |
|---|---|
| F5 | Run: compiles the code and starts the match from the beginning |
| F6 | Pause, resume |
| F10 | Step one line |
| Ctrl+R | Restart (paused) |
| Ctrl+S | Save |
| Ctrl+Shift+S | Save as |
| Ctrl+O | Open project |
| Ctrl+N | New project |
| Ctrl+Shift+N | Add a robot from CAD |
| Ctrl+G | Code generator |
| Ctrl+M | Match |
| Ctrl+K | Skills |
| Ctrl+T | Teams |
| F1 | Guide |

**Mouse on the field:** left drag rotates, right drag pans, the wheel zooms.
"""))),
    ("kod", dict(
        tr=("Kod yazma ve hatalar", """
**Çalıştır** kodu kaydetmeden derler ve maçı 0. saniyeden oynatır. Çalışan satır sarı yanar.

**Anlık oynat** açıkken kodu değiştirip durduğunda maç kendiliğinden baştan oynar. Kod derlenmiyorsa hatalı satır kırmızı olur, son çalışan kod oynamaya devam eder.

**Kırmızı satır iki şey olabilir:**
- *Derleme hatası:* eksik `;`, tanımsız ad, olmayan komut. Program başlamaz. Panelin üstünde nedeni ve önerisi yazar.
- *Çalışma hatası:* sıfıra bölme, yanlış birim gibi. O robot durur, öbürü devam eder.

**Yerleşim** açıkken robotu sahada sürükleyebilirsin; üstünde tekerlek robotu döndürür (Shift ile 1 derece). Başlangıç kuralına uymayan yer sahada kırmızı yazıyla belirtilir.

**100 deneme** kodu başlangıç hatasıyla (±1 cm, ±1 derece) 100 kez oynatır ve AWP yüzdesini verir. Bir satıra çift tıklarsan o denemeyi izlersin.

Örnek projeler değiştirilmez; Kaydet dediğinde yeni bir klasör sorulur.
"""),
        en=("Writing code and errors", """
**Run** compiles the code without saving it and plays the match from second 0. The running line lights up yellow.

With **Live play** on, the match restarts by itself when you change the code and stop typing. If the code does not compile, the faulty line turns red and the last working code keeps playing.

**A red line can mean two things:**
- *Compile error:* a missing `;`, an undefined name, a command that does not exist. The program does not start. The reason and a suggestion are shown above the code.
- *Runtime error:* such as division by zero or a wrong unit. That robot stops, the other one continues.

With **Placement** on you can drag the robot on the field; the wheel over it turns it (1 degree with Shift). A position that breaks the starting rule is flagged in red on the field.

**100 trials** plays the code 100 times with starting error (±1 cm, ±1 degree) and gives the AWP percentage. Double-click a row to watch that trial.

Sample projects are never changed; when you press Save you are asked for a new folder.
"""))),
    ("vex", dict(
        tr=("Desteklenen VEXcode komutları", """
**C++ dili:** değişkenler, diziler, fonksiyonlar, `if`, `while`, `for`, `switch`, `#define`, `enum`. Desteklenmeyenler (açık hata verir): işaretçi, `class`, şablon, lambda, `std::vector`, `cout`, `thread`.

**Python dili:** kod gerçek Python olarak çalışır; `from vex import *`, `math` ve `random` kullanılabilir.

| Aygıt | Örnek |
|---|---|
| Sürüş (`smartdrive`, `drivetrain`) | `driveFor`, `turnToHeading`, `turnFor`, `setTimeout` |
| Motor, motor grubu | `spin`, `spinFor`, `spinToPosition`, `isDone` |
| Inertial | `calibrate`, `heading`, `rotation` |
| GPS (isteğe bağlı) | `xPosition`, `yPosition`, `heading`, `quality`, `setLocation` |
| Piston (3 telli port) | `set(true)`, `set(false)` |
| Brain | `Timer`, `Screen.print` |
| Bekleme | `wait`, `waitUntil` |

**GPS** Kod sayfasında robotun panelinden açılır: port, robottaki yeri, baktığı yön ve ölçüm hatası. Sahanın ortası (0, 0), 0 derece yukarı (+y) yönüdür. Duvara çok yakınken şeridi göremez, `quality` düşer ve konum donar. VEX hata payını mm olarak yayımlamadığı için hata büyüklüğü bir varsayımdır, ayardan değiştirebilirsin.

Program `main()` ve `pre_auton()` bölümünü maçtan önce çalıştırır, sonra `autonomous()` çağrılır.
"""),
        en=("Supported VEXcode commands", """
**C++ language:** variables, arrays, functions, `if`, `while`, `for`, `switch`, `#define`, `enum`. Not supported (you get a clear error): pointers, `class`, templates, lambdas, `std::vector`, `cout`, `thread`.

**Python language:** the code runs as real Python; `from vex import *`, `math` and `random` are available.

| Device | Example |
|---|---|
| Drive (`smartdrive`, `drivetrain`) | `driveFor`, `turnToHeading`, `turnFor`, `setTimeout` |
| Motor, motor group | `spin`, `spinFor`, `spinToPosition`, `isDone` |
| Inertial | `calibrate`, `heading`, `rotation` |
| GPS (optional) | `xPosition`, `yPosition`, `heading`, `quality`, `setLocation` |
| Piston (3-wire port) | `set(true)`, `set(false)` |
| Brain | `Timer`, `Screen.print` |
| Waiting | `wait`, `waitUntil` |

**GPS** is turned on in the robot's panel on the Code page: port, place on the robot, facing direction and measurement error. The field centre is (0, 0) and 0 degrees points up (+y). Very close to a wall it cannot see the strip: `quality` drops and the position freezes. VEX does not publish an accuracy in mm, so the error size is an assumption; you can change it in the settings.

The program runs `main()` and `pre_auton()` before the match, then `autonomous()` is called.
"""))),
    ("robot", dict(
        tr=("Kendi robotunu ekleme", """
**Robotlar** sayfasında **CAD'den robot ekle** düğmesine bas.

1. **CAD dosyasını aç.** STEP önerilir. STL kullanıyorsan her teker ve hareketli parça ayrı dosya olmalı. Büyük montajların okunması birkaç dakika sürebilir.
2. **Yön ve tekerler.** Program tekerleri önerir; robotun önünü sen seçersin (kırmızı ok).
3. **Sürüş.** Motor, kartuş, dişli oranı, portlar.
4. **Kaldırma.** Tek kol, 4 bar, DR4B ya da asansör. Milleri göster, kaydırıcıyla oynatıp en alçak ve en yüksek yeri işaretle.
5. **Kıskaç.** Pnömatik ya da motorlu. Çeneleri ve milleri seç, açık ve kapalı duruşu işaretle.
6. **Kaydet ve sahada dene.** Robot, port ayarları hazır bir kod şablonuyla açılır.

Kütleyi tartıp yaz; tahmin etme. Kayıtlı robot sonradan düzenlenmez, aynı adla yeniden kaydedilir.

## Gerçek robot ölçümü

Gerçek robotun simülasyondakinden yavaşsa **Robotlar** sayfasında robotu seçip **Gerçek ölçüm...** düğmesine bas. Kütleyi ve bildiğin süreleri yaz: 2 metre, 360 derece dönüş, kaldırma, kıskaç. **Simülasyonu ayarla** simülasyondaki robotu bu sürelere getirir (yaklaşık yarım dakika).

- Süreler durur haldeyken başlar ve çizgi geçilince biter; frenleme sayılmaz.
- Kutuyu kapatırsan robot ölçümsüz haliyle çalışır, ölçümler silinmez.
- Ayardan sonra eski otonomlar farklı sonuç verebilir; yeniden dene ya da yeniden üret.
"""),
        en=("Adding your own robot", """
On the **Robots** page press **Add robot from CAD**.

1. **Open the CAD file.** STEP is recommended. With STL, every wheel and moving part must be a separate file. Large assemblies can take a few minutes to read.
2. **Direction and wheels.** The program suggests the wheels; you choose the front of the robot (red arrow).
3. **Drive.** Motor, cartridge, gear ratio, ports.
4. **Lift.** Single arm, 4-bar, DR4B or elevator. Show the shafts, move it with the slider and mark the lowest and highest position.
5. **Claw.** Pneumatic or motorised. Select the jaws and shafts, mark the open and closed position.
6. **Save and try on the field.** The robot opens with a code template that already has the port settings.

Weigh the robot and enter the mass; do not guess. A saved robot cannot be edited later, save it again under the same name.

## Real robot measurements

If your real robot is slower than the simulated one, select it on the **Robots** page and press **Real measurements...**. Enter the mass and the times you know: 2 meters, 360 degree turn, lift, claw. **Tune simulation** makes the simulated robot match those times (about half a minute).

- Times start from rest and end when the line is crossed; braking does not count.
- Switch the box off and the robot runs as it did without measurements. They are not deleted.
- After tuning, older autonomous routines can give different results. Try them again or generate new ones.
"""))),
    ("uret", dict(
        tr=("Otonom üretici", """
Otonom planı arar, simülasyonda ayarlar ve kodunu yazar. **Otonom türü** iki robotluk 15 saniyelik maç otonomu (AWP) ya da tek robotluk 60 saniyelik Skills olabilir.

1. Sağ ve sol robotu, ön yüklemeyi, AWP eşiğini, dili ve en çok süreyi seç.
2. **Üretmeye başla.** Planlar bulundukça tabloya gelir: önce AWP oranı, sonra puan, sonra hız. İstediğin an durdurabilirsin.
3. Tabloda bir plan seç: altta akışı ve iki robotun kodu görünür. Göreve tıklayınca kodu işaretlenir.
4. **Projeye aç** planı normal bir proje olarak yazar.

Planın akışındaki süreler tahmindir; projeye açıp çalıştırınca gerçek süreleri görürsün.

**Skills'te** planlar ortalama puana göre sıralanır: her plan, başlangıç yeri biraz kaydırılarak birkaç kez oynatılır. 60 saniyelik bir deneme uzun sürdüğü için en az 10 dakika ver. AXON yatan pinleri arka rulosuyla alır.

**Maç otonomunda sınırlar:** yerdeki tek pinler ve duvar dibindeki yığınlar kullanılmaz, rakip hesaba katılmaz. Bu yüzden 7/3 eşiğine ulaşan plan şimdilik yoktur.
"""),
        en=("Code generator", """
It searches for an autonomous plan, tunes it in simulation and writes the code. The **autonomous type** can be the 15-second match autonomous for two robots (AWP) or the 60-second Skills run for one robot.

1. Choose the right and left robot, the preload, the AWP threshold, the language and the maximum time.
2. **Start generating.** Plans appear in the table as they are found: first by AWP rate, then points, then speed. You can stop at any time.
3. Select a plan in the table: its timeline and the code of both robots appear below. Click a task to mark its code.
4. **Open as project** writes the plan as a normal project.

The times in the plan's timeline are estimates; open it as a project and run it to see the real ones.

**In Skills** plans are ranked by average points: each plan is played several times with the starting place slightly shifted. A 60-second trial takes a while, so give it at least 10 minutes. AXON picks up lying pins with its rear roller.

**Limits in the match autonomous:** single pins on the floor and stacks along the wall are not used, and the opponent is not considered. For that reason no plan reaches the 7/3 threshold for now.
"""))),
    ("mac", dict(
        tr=("2'ye 2 maç ve takımlar", """
**Maç** sayfası iki ittifakın otonomunu aynı sahada oynatır.

- **Projeyle:** kırmızı ve mavi için birer proje seç. Aynı proje de olur.
- **Takımla:** dört yer için kayıtlı takım seç. Biten maç takımların geçmişine yazılır.
- Mavinin kodu değişmez; robotu sahada 180 derece döndürülmüş başlar.
- **Bir olay geri** ve **Bir olay ileri** önemli anlar arasında gezer.
- **Kod** sekmesinde dört robottan birini seçip kodunu görev etiketleriyle izlersin.
- **100 deneme** kazanma ve AWP yüzdesini verir.

Maç kodları diskten okur: Kod sayfasında kaydedilmemiş değişiklik varsa önce sorulur.

**Takımlar** sayfasında takım numarası, adı, robotları ile sağ ve sol otonomu kaydedilir. Kayıtlar yalnız bu bilgisayarda durur.
"""),
        en=("2v2 match and teams", """
The **Match** page plays the autonomous of both alliances on the same field.

- **By project:** pick one project for red and one for blue. The same project works too.
- **By team:** pick a registered team for each of the four positions. The finished match is written to the teams' history.
- Blue's code is not changed; its robots start rotated 180 degrees on the field.
- **Previous event** and **Next event** move between the important moments.
- On the **Code** tab you choose one of the four robots and follow its code with task labels.
- **100 trials** gives the win and AWP percentages.

The match reads the code from disk: if there are unsaved changes on the Code page you are asked first.

The **Teams** page stores the team number, name, robots and the right and left autonomous. Records stay on this computer only.
"""))),
    ("puan", dict(
        tr=("Puan, AWP ve cezalar", """
Kurallar VEX V5 *Override* oyun kılavuzuna göredir (v2.1).

- **Puan:** goal'lerdeki görünen kırmızı ya da mavi pin yarımı 5, sahip olunan sarı yarım 10 puan.
- **Toggle:** o çeyreğin sarı yarımlarının kime sayılacağını belirler. Tam çevrilip oturmuş olması gerekir.
- **AWP:** kendi tarafında en az 6 yarım ve 2 dolu goal, bitişte duvara değmemek ve ihlal yapmamak. Dünya Şampiyonası'na doğrudan eleme veren etkinliklerde 7 yarım, 3 goal. Projede seçilir.
- **Otonom bonusu:** 2'ye 2 maçta çok puan alan ittifaka 12, eşitlikte 6 + 6.
- **Ceza:** otonom çizgisini geçip rakip tarafa değmek, devrilmek, kurala uymayan başlangıç.

AWP alınamadıysa skorun yanında hangi koşulun eksik kaldığı yazar.
"""),
        en=("Points, AWP and penalties", """
The rules follow the VEX V5 *Override* game manual (v2.1).

- **Points:** each visible red or blue pin half in a goal is 5 points, each owned yellow half is 10.
- **Toggle:** decides who the yellow halves in that quadrant count for. It must be fully turned and seated.
- **AWP:** at least 6 halves and 2 filled goals on your own side, not touching the wall at the end, and no violations. At events that qualify directly for Worlds it is 7 halves and 3 goals. You choose it in the project.
- **Autonomous bonus:** in a 2v2 match 12 points for the alliance with more points, 6 + 6 for a tie.
- **Penalty:** crossing the autonomous line and touching the opponent's side, tipping over, an illegal start.

If the AWP was not earned, the missing condition is shown next to the score.
"""))),
    ("gercek", dict(
        tr=("Simülasyon ne kadar gerçek", """
Hareket, çarpışma, ağırlık ve motor gücü fizik motoruyla (MuJoCo) hesaplanır. Bazı şeyler ise varsayımdır:

- **Sürüş** motor bilgisinden hesaplanır; lastik sürtünmesi bütün robotlarda aynıdır. Robotunu ölçüp **Gerçek ölçüm** ile ayarlayabilirsin. Hazır robotların ölçümü yoktur.
- **Parça goal'e otururken** kural uygulanır: kıskaç yeterince ortada, yavaş ve dikse oturur.
- **Hazır robotların** motor sayısı ve kütlesinin bir kısmı tahmindir.
- **Sensörler** kusursuzdur, gürültü yoktur.

Burada çalışan otonom gerçek robotta iyi bir başlangıçtır ama mesafeleri sahada yeniden denemen gerekir. 100 deneme, küçük yerleştirme hatalarına ne kadar dayanıklı olduğunu gösterir.
"""),
        en=("How real is the simulation", """
Motion, collisions, weight and motor power are computed by a physics engine (MuJoCo). Some things are assumptions:

- **Driving** is computed from the motor data; tyre friction is the same for every robot. You can measure your robot and tune it with **Real measurements**. The built-in robots have not been measured.
- **Seating a piece on a goal** follows a rule: it seats if the claw is centred enough, slow and upright.
- **The built-in robots** use partly estimated motor counts and mass.
- **Sensors** are perfect, there is no noise.

An autonomous that works here is a good start for the real robot, but you need to re-check the distances on the field. 100 trials shows how well it tolerates small placement errors.
"""))),
    ("resmi", dict(
        tr=("Gerçek maçlar", """
**Gerçek maçlar** sayfası kayıtlı takımlarınızın ve izlediğiniz etkinliklerin resmî sonuçlarını VEX Events'ten gösterir.

1. VEX Events'e girip **Erişim Jetonları** sayfasından anahtarınızı kopyalayın.
2. **Gerçek maçlar** sayfasında **Anahtarı gir** deyip yapıştırın, **Dene ve kaydet** deyin.
3. Takım izlemek için takımı **Takımlar** sayfasında gerçek numarasıyla kaydedin.
4. Etkinlik izlemek için **Güncel yarışmalar** listesinde ülkeyi seçip yarışmanın yanındaki **İzle** düğmesine basın. Listede bugün süren ve önümüzdeki 30 günde başlayacak yarışmalar vardır. Listede olmayan bir etkinliğin kodunu (VE-V5-26-67534 gibi) soldaki kutuya yazabilirsiniz.

- **Maçlar:** Üstte son maçın skor tabelası, altında akan sonuç şeridi, sıradaki maç kartı ve bütün maçların puan çubukları vardır. Kart sahayı, planlanan saati, gecikmeyi ve iki ittifakın şimdiye kadarki istatistiklerini gösterir, tahmin yapmaz. Bir maça tıklayınca tabelada açılır, tabelaya tıklayınca jeneriği yeniden oynar.
- **Jenerik:** Yeni sonuç gelince kazananın rengiyle oynar, beraberlikte sarıdır. Kayıtlı takımınızın maçında bütün sayfayı kaplar. Ardından lider ya da Skills birincisi değiştiyse o, sonra sıradaki karşılaşma gösterilir. Tıklayınca ya da Esc ile geçilir. **Jenerikler** düğmesi hepsini gerçek maçlarla oynatır. Sesi **Ayarlar**'dan açılır, başlangıçta kapalıdır.
- **Finaller:** Son 16'dan kupaya final ağacı. Kazananlar ilerledikçe çizgiler altına döner, sıradaki maçın çerçevesi yanıp söner, kutuya tıklayınca o maçın jeneriği oynar. Final maçlarının jenerikleri hep büyüktür. Final üç maçlık seri olabildiği için şampiyon, iki galibiyette ya da ilk final maçından 20 dakika sonra yeni maç yayımlanmamışsa ilan edilir.
- **Anlatım:** Tabelanın altında maçın yazılı anlatımı vardır. **Jenerikler** menüsünden ya da **Ayarlar**'dan **Sesli anlatım** açılırsa Windows'un konuşma sesi okur. Servis maç sürerken bilgi vermez, anlatım sonuç gelince başlar.
- **Tam ekran** (F11): Yalnız bu bölüm ekranı kaplar, sağda sıralama ve Skills özeti açılır, bütün jenerikler tam ekran oynar. Esc ile çıkılır.
- **Sıralama, Skills ve Takımım** ayrı sekmelerdedir. Takımım, kayıtlı takımınızın sırasını ve maç maç puan farkını gösterir.
- Etkinlik günü sayfa açıkken bilgiler dakikada bir yenilenir. Öbür günler en çok yarım saatte bir okunur. **Yenile** hemen okur.
- Son okunan bilgiler bilgisayarınızda kalır, internet yokken de görünür.
- Anahtar yalnız bu bilgisayarda, şifreli durur. Kimseyle paylaşmayın.
- Gerçek maç puanı otonom ve sürücü bölümünün toplamıdır. Simülasyon yalnız 15 saniyelik otonomu oynar, puanlar doğrudan karşılaştırılamaz. Otonom Skills ikisinde de 60 saniyedir.
- VEX Events maçların AWP'sini ve otonom kazananını vermez.
"""),
        en=("Real matches", """
The **Real matches** page shows the official results of your saved teams and the events you follow, from VEX Events.

1. Sign in to VEX Events and copy your key from the **Access Tokens** page.
2. On the **Real matches** page choose **Enter key**, paste it and choose **Test and save**.
3. To follow a team, save it on the **Teams** page with its real number.
4. To follow an event, choose the country in the **Current events** list and press **Follow** next to the event. The list has events running today and starting in the next 30 days. For an event that is not listed, type its code (like VE-V5-26-67534) in the box on the left.

- **Matches:** The scoreboard of the latest match is at the top, with the moving results strip, the next match card and the score bars of every match below it. The card shows the field, the scheduled time, the delay and both alliances' statistics so far. It makes no prediction. Click a match to open it on the scoreboard, click the scoreboard to replay its animation.
- **Result animation:** Plays in the winner's colour when a new result arrives, yellow for a tie. It fills the whole page for a match of your saved team. A new rankings or Skills leader comes next, then the next matchup. Click or press Esc to skip. The **Animations** button plays them all with real matches. The sound is turned on in **Settings** and is off at first.
- **Finals:** The bracket from the round of 16 to the trophy. Lines turn gold as winners advance, the frame of the next match blinks, and clicking a box plays that match. Finals animations are always large. A final can be a best of three, so the champions are announced after two wins, or 20 minutes after the first final if no new match is published.
- **Commentary:** A written commentary of the match is under the scoreboard. Turn on **Spoken commentary** in the **Animations** menu or in **Settings** to have the Windows voice read it. The service sends nothing while a match is running, so commentary starts when the result arrives.
- **Full screen** (F11): Only this section fills the screen, with a rankings and Skills summary on the right, and every animation plays full screen. Esc leaves it.
- **Rankings, Skills and My team** have their own tabs. My team shows the rank of your saved team and its margin match by match.
- On event days the data is refreshed every minute while the page is open. On other days it is read at most every half hour. **Refresh** reads it now.
- The last data read stays on your computer and is shown without internet too.
- The key is stored encrypted on this computer only. Do not share it.
- A real match score is the total of the autonomous and driver periods. The simulation only plays the 15 second autonomous period, so the scores cannot be compared directly. Autonomous Skills is 60 seconds in both.
- VEX Events does not report match AWPs or the autonomous winner.
"""))),
    ("sorun", dict(
        tr=("Sorun giderme", """
**Görüntü yavaş:** Ayarlar'dan gölgeleri kapat, öbür programları kapat. Sahanın sol üstünde gerçek hız yazar; 2'ye 2 maç 1x'in altında kalabilir.

**İlk açılış uzun sürüyor:** robotların hafif görüntü kopyaları bir kez hazırlanır, sonraki açılışlar hızlıdır.

**Robot kıpırdamıyor:** port numaraları robotunkiyle uyuşmuyor olabilir. Hazır robotların kablolaması `otonom/PORTLAR.md` dosyasındadır.

**Parça alınamadı ya da düştü:** Olaylar sekmesinde satırın üstünde bekle; kaç milimetre kaçtığı yazar.

**100 deneme çalışmıyor:** bellek yetmiyor olabilir. Tarayıcı gibi programları kapatıp yeniden dene.

**CAD okunamıyor:** dosyayı STEP olarak yeniden dışa aktar.
"""),
        en=("Troubleshooting", """
**The picture is slow:** turn shadows off in Settings and close other programs. The real speed is shown at the top left of the field; a 2v2 match may stay below 1x.

**The first start takes long:** light copies of the robot graphics are prepared once, later starts are fast.

**The robot does not move:** the port numbers may not match the robot. The wiring of the built-in robots is in `otonom/PORTLAR.md`.

**A piece was not grabbed or fell:** hover over the line on the Events tab; it says how many millimetres it missed by.

**100 trials does not work:** there may not be enough memory. Close programs such as the browser and try again.

**The CAD cannot be read:** export the file again as STEP.
"""))),
)
