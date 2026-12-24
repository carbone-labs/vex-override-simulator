"""İngilizce sözlük: EN arayüz metinleri; olay() maç olayları; ileti() derleyici ve simülasyon iletileri.
Yeni bir arayüz metni eklenince karşılığı buraya yazılır; karşılığı olmayan metin Türkçe görünür."""
import re

EN = {
    " dakika": " minutes", " diş": " teeth", " kg": " kg",
    "'{ad}' adlı robot zaten kayıtlı. Üzerine yazılsın mı?": "A robot named '{ad}' is already saved. Overwrite it?",
    "'{ad}' projesindeki değişiklikler kaydedilsin mi?": "Save the changes in the project '{ad}'?",
    "'{ad}' yuvarlak bir disk değil; tekerin göbeği ya da dış parçası olan diski seçin.": "'{ad}' is not a round disc; select the disc that is the hub or outer part of the wheel.",
    "(Düz tek kolda kolu elle seçin.)": "(For a plain single arm, select the arm by hand.)",
    "(robot yok)": "(no robot)", "(seçilmedi)": "(not selected)", "(takım seçin)": "(choose a team)",
    "/ {n} saniye": "/ {n} seconds", "100 deneme": "100 trials",
    "100 deneme bitti ({s} s): AWP %{n}": "100 trials finished ({s} s): AWP {n}%", "100 deneme testi - {ad}": "100 trials - {ad}",
    "6 yarım, 2 goal": "6 halves, 2 goals", "6 yarım, 2 goal (normal etkinlik)": "6 halves, 2 goals (regular event)",
    "7 yarım, 3 goal": "7 halves, 3 goals", "7 yarım, 3 goal (Dünya Şampiyonası'na doğrudan eleme)": "7 halves, 3 goals (direct Worlds qualifier)",
    "AWP başarısı: %{n}": "AWP success: {n}%", "AWP eşiği": "AWP threshold",
    "AWP ilerlemesi: görünen pin yarımı, dolu goal, toggle'lar": "AWP progress: visible pin halves, filled goals, toggles",
    "AWP için {y} yarım ve {g} dolu goal gerekir": "AWP needs {y} halves and {g} filled goals",
    "AWP kazanıldı": "AWP earned", "AWP koşulları tamam, süre bitince kesinleşir": "AWP conditions met, confirmed when time runs out",
    "AWP yok": "No AWP", "AWP yok: {neden}": "No AWP: {neden}", "AWP üretici": "AWP generator",
    "Alt toggle": "Bottom toggle", "Ana sayfa": "Home", "Anlık oynat": "Live play", "Arka plan işi başarısız": "Background job failed",
    "Ayarlar": "Settings", "Açık": "Light", "Açıldı: {yol}": "Opened: {yol}", "Bardak": "Cup",
    "Başarısızlık nedenleri (bir denemede birden çok olabilir):": "Reasons for failure (a trial can have more than one):",
    "Başka proje açık": "Another project is open", "Başlangıç x": "Start x",
    "Bellek yetmedi. Öbür programları kapatıp yeniden deneyin.": "Out of memory. Close other programs and try again.",
    "Berabere {a}, iki taraf da ihlalli {b}.": "Tie {a}, violations on both sides {b}.", "Berabere: bonus 6 + 6": "Tie: bonus 6 + 6",
    "Bir arka plan işi sürüyor. Bitince ya da durdurunca yeniden deneyin.": "A background job is running. Try again when it finishes or after stopping it.",
    "Bir arka plan işi zaten sürüyor.": "A background job is already running.",
    "Bir denemeyi izlemek için satırına çift tıklayın.": "Double-click a row to watch that trial.",
    "Bir satıra çift tıklayın: o denemeyi aynı başlangıç hatasıyla sahada izleyin.": "Double-click a row to watch that trial on the field with the same starting error.",
    "Bir takım aynı maçta yalnız bir yerde oynayabilir.": "A team can play in only one position in the same match.",
    "Bitir": "Finish", "Bitti": "Finished", "Brain.Screen.print çıktısı (robot ekranı)": "Brain.Screen.print output (robot screen)",
    "Bu denemeler '{ad}' projesinin. İzlemek için önce o projeyi açıp testi yeniden çalıştırın.": "These trials belong to the project '{ad}'. Open that project and run the test again to watch them.",
    "Bu işlem geri alınamaz. Bağlı projeler ve robotlar silinmez.": "This cannot be undone. Linked projects and robots are not deleted.",
    "Bu kelime kılavuzda geçmiyor.": "This word does not appear in the guide.", "Bu klasörde proje.json yok.": "There is no proje.json in this folder.",
    "Bu klasördeki proje açılamadı:": "The project in this folder could not be opened:", "Bu robotun kıskacı yok": "This robot has no claw",
    "Bu takım henüz uygulamada maç oynamadı.": "This team has not played a match in the app yet.",
    "Bu yere yazılamıyor:\n{yol}\n\nKlasör korumalı olabilir ya da dosya başka bir programda açıktır. Başka bir yer ya da ad seçin.":
        "Cannot write here:\n{yol}\n\nThe folder may be protected or the file may be open in another program. Choose another place or name.",
    "CAD'den kaydedildi.": "Registered from CAD.", "CAD'den robot ekle": "Add robot from CAD", "Canlı": "Live",
    "Ceza var, AWP alınamaz": "Penalty: AWP not possible", "DERLEME HATASI": "COMPILE ERROR", "Deneme #{n}": "Trial #{n}",
    "Deneme testi yapılamadı": "The trials could not be run", "Denemeler başarısız": "Trials failed", "Denemeyi durdur": "Stop trials",
    "Denenen {n} planın hiçbiri simülasyonda tutmadı.": "None of the {n} plans tried worked in simulation.", "Devam": "Resume", "Dil": "Language",
    "Dosya okunamadı: {ad} ({x})": "Could not read file: {ad} ({x})", "Duraklat": "Pause", "Duraklatıldı": "Paused", "Durdur": "Stop",
    "Durdurursan o ana kadar bulunan planlar kalır.": "If you stop, the plans found so far are kept.",
    "Dört robota da başlangıç hatası (±1 cm, ±1°) verip seçili maçı 100 kez oynatır.": "Plays the selected match 100 times with starting error (±1 cm, ±1°) on all four robots.",
    "Dört yer için de takım seçin. Takım yoksa Takımlar sayfasından ekleyin.": "Choose a team for all four positions. If there are none, add them on the Teams page.",
    "En yüksek hız": "Top speed", "En çok kullanılan kısayollar": "Most used shortcuts", "Geri": "Back", "Gölgeler": "Shadows", "Görev": "Task",
    "Göreve tıkla: kodu işaretlenir. Zamana tıkla: maç o ana sarılır.": "Click a task to mark its code. Click the timeline to rewind.",
    "Görmek için sahada dene.": "Try it on the field to see it.", "Gösterilemedi:": "Could not be shown:", "HATA": "ERROR", "HAYIR": "NO", "Hakkında": "About",
    "Hatasız çalışma: {awp}, {p} puan": "Run without error: {awp}, {p} points", "Hazır": "Ready",
    "Hazır robot. Değerlerin bir kısmı tahmindir.": "Built-in robot. Some values are estimates.", "Her satırda dur": "Stop at every line",
    "Kaldırma": "Lift", "Kaldırma yok": "No lift", "Kamera": "Camera", "Kaydedildi": "Saved", "Kaydedildi: {yol}": "Saved: {yol}", "Kaydedilemedi": "Could not be saved",
    "Kaydedilmemiş değişiklik": "Unsaved changes", "Kaydet": "Save", "Kayıt okunamadı:": "Record could not be read:", "Kayıttan": "Recorded", "Kazandı": "Won",
    "Klasör dolu": "Folder is not empty", "Klasör seç...": "Choose folder...", "Klasörden aç": "Open from folder",
    "Kod derlendi, maç yeni kodla baştan oynuyor": "Code compiled, the match restarts with the new code",
    "Kod değişince (yazma durunca) kendiliğinden derle ve maçı baştan oynat.\nKod derlenmiyorsa hatalı satır işaretlenir, son çalışan kod oynamaya devam eder.":
        "Compile automatically when the code changes (after you stop typing) and restart the match.\nIf the code does not compile, the faulty line is marked and the last working code keeps playing.",
    "Kod dosyası okunamadı:": "Code file could not be read:", "Kod hatası": "Code error",
    "Kod henüz derlenmiyor, son çalışan kod oynuyor": "The code does not compile yet, the last working code is playing",
    "Kod sayfasında bir arka plan işi sürüyor.": "A background job is running on the Code page.", "Kolları öner": "Suggest arms", "Koyu": "Dark",
    "Kurallar VEX V5 Override oyun kılavuzu v2.1'e göredir. Fizik motoru MuJoCo'dur. Program VEX Robotics'in ürünü değildir.\n\nProjeler, robotlar ve takım kayıtları yalnız bu bilgisayarda durur.":
        "The rules follow the VEX V5 Override game manual v2.1. The physics engine is MuJoCo. This program is not a VEX Robotics product.\n\nProjects, robots and team records stay on this computer only.",
    "Kütle": "Mass", "Kılavuz": "Guide", "Kılavuzda ara": "Search the guide", "Kırmızı": "Red", "Kırmızı kazandı: bonus 12": "Red wins: bonus 12",
    "Kırmızı satır derleme hatasıdır; üstünde nedeni ve önerisi yazar. AWP alınamadıysa skorun yanında hangi koşulun eksik kaldığı görünür.":
        "A red line is a compile error; the reason and a suggestion are shown above it. If the AWP was not earned, the missing condition is shown next to the score.",
    "Kısa tanıtım turu": "Short tour", "Kıskaç": "Claw", "Kıskaç yok": "No claw",
    "Lütfen boş bir klasör seçin (ya da bir proje klasörü).": "Please choose an empty folder (or a project folder).", "Lütfen boş bir klasör seçin.": "Please choose an empty folder.",
    "Mavi": "Blue", "Mavi kazandı: bonus 12": "Blue wins: bonus 12", "Maç başlayınca seçilen robotun kodu burada izlenir.": "Once the match starts you can follow the selected robot's code here.",
    "Maç geçmişe yazılamadı:": "The match could not be written to the history:", "Maç geçmişi": "Match history", "Maç kurulamadı": "The match could not be set up",
    "Maçı başlat": "Start match", "Meşgul": "Busy", "Mil": "Shaft", "Motorlu": "Motorised", "Ne yapmak istiyorsun?": "What do you want to do?",
    "Okunamadı:": "Could not be read:", "Okunamayan kayıt:": "Unreadable record:", "Ortalama puan": "Average points",
    "Otonom, seçilen projeye bağlıdır: projede kodu değiştirip kaydedince takımın otonomu da değişir. Kayıtlar yalnız bu bilgisayarda durur.":
        "The autonomous is linked to the chosen project: when you change and save the code there, the team's autonomous changes too. Records stay on this computer only.",
    "Otonomunu sahaya çıkmadan dene": "Try your autonomous before you reach the field", "Override kılavuzu v2.1": "Override manual v2.1", "Oynatma hızı (0,1x - 4x)": "Playback speed (0.1x - 4x)",
    "Pnömatik": "Pneumatic",
    "Program sahayı ve robotların ölçülerini kullanarak plan arar, planları simülasyonda ayarlar ve sapmalı denemelerle sıralar.":
        "The program searches for plans using the field and the robots' dimensions, tunes them in simulation and ranks them with trials that include starting error.",
    "Program önerir, sen onaylarsın.": "The program suggests, you confirm.", "Proje adı": "Project name", "Proje açılamadı": "The project could not be opened", "Proje değil": "Not a project",
    "Proje klasörü (içinde proje.json olan)": "Project folder (containing proje.json)", "proje klasörü (içinde proje.json)": "project folder (containing proje.json)",
    "Projedeki bir dosya UTF-8 metin değil.": "A file in the project is not UTF-8 text.", "Projenin bir dosyası eksik: {ad}": "A file of the project is missing: {ad}",
    "Projeye aç": "Open as project", "Projeyi kaydetmek için boş bir klasör seçin": "Choose an empty folder to save the project", "Projeyle": "By project",
    "Puan": "Points", "Puan: ortalama {o}, en az {a}, en çok {b}": "Points: average {o}, lowest {a}, highest {b}", "Robot kaydedildi. Bilginize:": "Robot saved. Please note:",
    "Robot var": "Robot exists", "Robotlar": "Robots", "Robotları": "Robots", "Robotun CAD dosyası": "CAD file of the robot", "STEP, STP ya da STL": "STEP, STP or STL",
    "Saha ve dört robot kuruluyor...": "Building the field and four robots...", "Saha ve robotlar kuruluyor...": "Building the field and robots...", "Sahada dene": "Try on the field", "Sağ": "Right",
    "Sağdan rakipleri seçip maçı başlatın": "Choose the opponents on the right and start the match", "Seçilen maçı baştan başlat": "Start the selected match again", "Seçili": "Selected",
    "Seçili planın akışı": "Timeline of the selected plan", "Simülatörü": "Simulator", "Skor": "Score", "Sol": "Left", "Sol toggle": "Left toggle", "Son hareketler": "Final moves",
    "Son proje": "Last project", "Son projeler": "Recent projects", "Sonuç: {awp}, {p} puan": "Result: {awp}, {p} points",
    "Süreler tahmindir. Göreve tıkla: kodu işaretlenir.": "Times are estimates. Click a task to mark its code.", "Sürüyor": "In progress", "Sürüş": "Drive",
    "Sıralama: önce AWP oranı, sonra puan, sonra hız. Sonuçlar simülasyon içindir; gerçek robotta mesafeleri yeniden deneyin.":
        "Ranking: first AWP rate, then points, then speed. Results are for the simulation; re-check the distances on the real robot.",
    "Takıldın mı?": "Stuck?", "Takım adını yazın.": "Enter the team name.", "Takım açılamadı": "The team could not be opened", "Takım kaydedilmedi": "The team was not saved",
    "Takım silinemedi": "The team could not be deleted", "Takımla": "By team", "Takımlar": "Teams", "Takımı sil": "Delete team", "Tanıtım turunu başlat": "Start the tour",
    "Taraf: sağ = alt duvar, sol = sol duvar (kırmızı ittifak). Kılavuz (SG1): her çeyrekte bir robot.\nKod şablonu robotun port yapılandırmasıyla gelir (otonom/PORTLAR.md).\nBaşlangıç konumları kurala uygun varsayılan yere konur; sahada sürükleyerek ayarlayın.":
        "Side: right = bottom wall, left = left wall (red alliance). Manual (SG1): one robot per quadrant.\nThe code template comes with the robot's port configuration (otonom/PORTLAR.md).\nStart positions are placed at a legal default; adjust them by dragging on the field.",
    "Tek bir STEP dosyası ya da birden çok STL seçin.": "Choose a single STEP file or several STL files.", "Teker": "Wheel",
    "Test denemesi #{n} izleniyor (başlangıç hatasıyla; proje değişmedi). Çalıştır ya da Baştan projenin kendi başlangıcına döner.":
        "Watching trial #{n} (with starting error; the project is unchanged). Run or Restart returns to the project's own start.",
    "Toggle'lar": "Toggles", "Turu geç": "Skip tour", "Tüm dosyalar": "All files", "VEX Otonom Simülatörü": "VEX Autonomous Simulator",
    "VEXcode kodunu yaz, robotun gerçek fizikle 15 saniyeyi oynasın. Puan, AWP ve cezalar Override kılavuzu v2.1'e göre hesaplanır.":
        "Write your VEXcode, let your robot play the 15 seconds with real physics. Points, AWP and penalties follow the Override manual v2.1.",
    "Video hazır": "Video ready", "Video kaydedilemedi": "The video could not be saved", "Video kaydedilemiyor": "Cannot save the video", "Video kaydet": "Save video",
    "Yazılamadı": "Could not write", "Yeni otonom": "New autonomous", "Yeni proje": "New project", "Yeni proje için boş bir klasör seçin (ya da oluşturun)": "Choose (or create) an empty folder for the new project",
    "Yeni robot kaydı": "New robot", "Yeni takım": "New team",
    "Yerleşim: robotu sürükle = taşı, üstünde tekerlek = döndür (Shift: 1°)": "Placement: drag the robot = move, wheel over it = turn (Shift: 1°)", "Yığın": "Stack", "Yığın {n}": "Stack {n}",
    "Zaman (s)": "Time (s)", "artık kayıtlı değil": "no longer registered", "beklenmeyen hata": "unexpected error", "berabere": "tie", "bitince": "at the end", "bitti": "finished",
    "deneme #{n} izleniyor": "watching trial #{n}", "devrilme": "tipped over", "durduruldu": "stopped", "dördü de nötr": "all four neutral", "düz": "traction", "evet": "yes", "görev yok": "no task",
    "hatasız": "no error", "hayır": "no", "hazır robot": "built-in robot", "henüz çalıştırılmadı": "not run yet", "ihlal (yok)": "violation (none)", "kaydedildi": "saved", "kaydedilmedi": "not saved",
    "kayıtlı robot": "registered robot", "kazanıldı": "earned", "kopuk bağlantı": "broken link", "kırmızı": "red", "mavi": "blue", "nötr": "neutral", "orta": "center",
    "otonom bitti": "auton over", "proje.json bozuk (satır {n}).": "proje.json is damaged (line {n}).", "proje.json içindeki bilgi eksik ya da geçersiz: {x}": "Information in proje.json is missing or invalid: {x}",
    "saniye": "seconds", "saniye kaldı": "seconds left", "satır {a}": "line {a}", "satır {a}-{b}": "lines {a}-{b}", "seçilmedi": "not selected", "sırada": "queued",
    "teker {r} rpm, {h} m/s (yüksüz)": "wheel {r} rpm, {h} m/s (no load)", "tıklanan nokta": "clicked point", "yok": "none", "yön": "heading",
    "{ad} al": "Pick up {ad}", "{ad} alınamadı": "{ad} not grabbed", "{ad} düştü": "{ad} dropped", "{ad} portları sayı olmalı (örn. 1, 2)": "{ad} ports must be numbers (e.g. 1, 2)",
    "{ad}: değişiklikler kaydedilsin mi?": "{ad}: save the changes?", "{ad}: kod derlenmiyor, maç başlamadı.": "{ad}: the code does not compile, the match did not start.",
    "{ad}: {n} parça. Öneri: {neden}. Yanlışsa parçaya tıklayıp düzeltin; ön yönü ve düz tekerleri kontrol edin.": "{ad}: {n} parts. Suggestion: {neden}. If wrong, click the part and correct it; check the front and the traction wheels.",
    "{m} maç, {g} galibiyet, {b} beraberlik, {k} mağlubiyet, {a} AWP, ortalama {p} puan": "{m} matches, {g} wins, {b} ties, {k} losses, {a} AWP, average {p} points",
    "{neden}: {k} deneme": "{neden}: {k} trials", "{no} numaralı takım silinsin mi?": "Delete team {no}?", "{n} bonus yok": "{n} without bonus", "{n} deneme": "{n} trials",
    "{n} deneme, başlangıç hatası ±{cm} cm, ±{a}°": "{n} trials, starting error ±{cm} cm, ±{a}°", "{n} deneme, {s} saniye sürdü.": "{n} trials, took {s} seconds.",
    "{n} kol parçası önerildi; renklerine bakıp yanlışları 'Gövdeye geri al' ile düzeltin.": "{n} arm parts suggested; check their colours and fix wrong ones with 'Back to chassis'.",
    "{n} maçlık geçmişi de silinir.": "Its history of {n} matches is deleted too.", "{n} plan hazır; en iyisi en üstte.": "{n} plans ready; the best is at the top.", "{p} puan": "{p} points",
    "{taraf} otonomu yok": "no {taraf} autonomous", "{t} teker, taraf başına {m} motor, tekerde {r} rpm": "{t} wheels, {m} motors per side, {r} rpm at the wheel", "{y} yarım, {p} puan": "{y} halves, {p} points",
    "Ön yükleme pin'i var": "Has a preload pin", "Önce derleme hatasını düzeltin:": "Fix the compile error first:", "Önce dört milin hepsini seçin.": "Select all four shafts first.",
    "Önce iki ittifak için de proje seçin.": "Choose a project for both alliances first.", "Önce iki milin hepsini seçin.": "Select both shafts first.",
    "Önce milin geçtiği tek bir parçayı tıklayın (mil, dişli ya da vida).": "First click a single part the shaft passes through (shaft, gear or screw).", "Örnek otonomu izle": "Watch the sample autonomous",
    "Örnek proje": "Sample project", "Örnek projeler": "Sample projects", "Örnek projeler değiştirilmez. Değişiklikleri yeni bir klasöre kaydedin.": "Sample projects are not changed. Save your changes to a new folder.",
    "Örnekler": "Samples", "Üretmeye başla": "Start generating", "çene mili": "jaw shaft", "ön yükleme pin'i": "preload pin", "örnek": "sample", "örnek proje": "sample project",
    "İki ittifak da ihlal yaptı: bonus yok": "Both alliances committed a violation: no bonus", "İleri": "Next", "Şimdi": "Now",
    # menü, düğmeler, sütunlar
    "Kod": "Code", "Maç": "Match", "Olaylar": "Events", "Goal'ler": "Goals", "Zaman akışı": "Timeline", "Kadro": "Lineup", "Aç": "Open", "Farklı kaydet": "Save as", "Yerleşim": "Placement", "Çalıştır": "Run",
    "Baştan": "Restart", "Bir satır": "One line", "AWP kodu üret...": "Generate AWP code...", "2'ye 2 maç...": "2v2 match...", "Takımlar...": "Teams...", "Robot ekle (CAD'den)...": "Add robot (from CAD)...",
    "0. saniyeye dön (duraklatılmış)": "Back to second 0 (paused)", "Bir sonraki kod satırına kadar ilerle": "Advance to the next line of code", "Kodu derle, baştan başlat": "Compile the code, start from the beginning",
    "Duraklat / devam": "Pause / resume", "Duraklat / devam (F6)": "Pause / resume (F6)", "Duraklat, devam": "Pause, resume", "Proje klasörü aç": "Open a project folder",
    "Robotları sahada sürükleyerek yerleştir": "Place the robots by dragging them on the field", "Başlangıç hatasıyla 100 kez çalıştır, AWP yüzdesini ver": "Run 100 times with starting error and give the AWP percentage",
    "Saha + kod videosu (mp4)": "Video of field + code (mp4)", "Deneme": "Trial", "Neden": "Reason", "Yarım / goal": "Halves / goals", "Kazanan": "Winner",
    "Aynı maçı 0. saniyeden başlat": "Start the same match from second 0", "Bir olay geri": "Previous event", "Bir olay ileri": "Next event",
    "Önceki toggle, kavrama, goal ya da ceza anına sar": "Rewind to the previous toggle, grab, goal or penalty", "Sonraki olaya kadar ilerle": "Advance to the next event",
    "Genel": "Overview", "Üstten": "Top", "Kırmızı taraf": "Red side", "Mavi taraf": "Blue side", "Kırmızı ittifak": "Red alliance", "Mavi ittifak": "Blue alliance",
    "Sağ, alt duvar": "Right, bottom wall", "Sol, sol duvar": "Left, left wall", "Sağ, üst duvar": "Right, top wall", "Sol, sağ duvar": "Left, right wall",
    "Goal puanı": "Goal points", "Otonom bonusu": "Autonomous bonus", "Ceza": "Penalty", "Sağ robot": "Right robot", "Sol robot": "Left robot", "Sağ robot, alt duvar": "Right robot, bottom wall",
    "Sol robot, sol duvar": "Left robot, left wall", "En çok süre": "Maximum time", "Son iş": "Last task", "{yer} toggle": "{yer} toggle", "{ad} goal": "{ad} goal",
    "Tarih": "Date", "İttifak": "Alliance", "Taraf": "Side", "Ortak": "Partner", "Rakipler": "Opponents", "Sonuç": "Result", "Takım numarası": "Team number", "Takım adı": "Team name", "Okul": "School", "Şehir": "City",
    "Sağ otonom (alt duvar)": "Right autonomous (bottom wall)", "Sol otonom (sol duvar)": "Left autonomous (left wall)", "kazandı": "won", "kaybetti": "lost", "bonus yok": "no bonus",
    "sol": "left", "sağ": "right", "üst": "top", "alt": "bottom",
    # sayfalar
    "Proje": "Project", "Son sonuç": "Last result", "Kendi robotumu eklemek": "Add my own robot", "STEP ya da STL dosyasından": "From a STEP or STL file", "Otonomu programa yazdırmak": "Let the program write the autonomous",
    "İki robot için plan ve kod": "Plan and code for two robots", "Rakibe karşı denemek": "Test against an opponent", "2'ye 2 maç, canlı": "2v2 match, live", "Takımları kaydetmek": "Register teams",
    "Robotlar, otonomlar, maç geçmişi": "Robots, autonomous code, match history", "Nasıl kullanıldığını öğrenmek": "Learn how it works", "Kılavuz ve kısayollar": "Guide and shortcuts",
    "6 teker, taraf başına 2 motor, tekerde 200 rpm": "6 wheels, 2 motors per side, 200 rpm at the wheel", "4 teker, taraf başına 2 motor, tekerde 150 rpm": "4 wheels, 2 motors per side, 150 rpm at the wheel",
    "0,73 m/s": "0.73 m/s", "0,55 m/s": "0.55 m/s", "4,6 kg": "4.6 kg", "6,1 kg": "6.1 kg", "DR4B, 4 motor": "DR4B, 4 motors", "Dikey, 2 motor; dönen kafa": "Vertical, 2 motors; rotating head", "Pnömatik, 155 ile 694 mm arası": "Pneumatic, from 155 to 694 mm",
    "CAD dosyasını aç": "Open the CAD file", "Büyük montajda birkaç dakika sürebilir": "A large assembly can take a few minutes", "Yön ve tekerler": "Direction and wheels", "Robotun önünü ve tekerleri seç": "Choose the front and the wheels",
    "Motor, kartuş, dişli oranı, portlar": "Motor, cartridge, gear ratio, ports", "Tek kol, 4 bar, DR4B ya da asansör": "Single arm, 4-bar, DR4B or elevator", "Pnömatik ya da motorlu, açık ve kapalı duruş": "Pneumatic or motorised, open and closed position",
    "Kaydet ve sahada dene": "Save and try on the field", "Hazır kod şablonuyla açılır": "Opens with a ready code template",
    "1. Örneği aç": "1. Open the sample", "Ana sayfada Örnek otonomu izle düğmesine bas ya da bir örnek proje seç.": "On the home page press Watch the sample autonomous, or pick a sample project.",
    "2. Çalıştır": "2. Run it", "F5'e bas. İki robot 15 saniyede 60 puan ve AWP alır.": "Press F5. The two robots score 60 points and the AWP in 15 seconds.", "3. Bir sayıyı değiştir": "3. Change a number",
    "Kodun başındaki bir mesafeyi değiştir. Maç kendiliğinden baştan oynar, akışta hangi görevin bozulduğunu gör.": "Change a distance at the top of the code. The match restarts by itself; see in the timeline which task broke.",
    "Görünüm": "Appearance", "Türkçe / English": "Türkçe / English", "Tema": "Theme", "Koyu ya da açık renkler": "Dark or light colours", "Kod yazı boyutu": "Code font size", "Açılış": "Startup", "Uygulama açılınca": "When the app opens",
    "Ana sayfa ya da son proje": "Home page or last project", "Oynatma": "Playback", "Başlangıç hızı": "Initial speed", "Kod ve Maç ekranlarında kullanılır": "Used on the Code and Match pages",
    "Kod değişince maç baştan oynar": "The match restarts when the code changes", "Adım adım izlemek için": "For following step by step", "Saha görüntüsü": "Field view", "Açılış kamerası": "Initial camera",
    "Güzel görünür, tümleşik ekran kartını yavaşlatır": "Looks better, slows down integrated graphics", "Robot adları": "Robot names", "Sahada robotun üstünde yazar": "Shown above the robot on the field", "Dosyalar ve bilgi": "Files and information",
    "Proje klasörü": "Project folder", "Klasörü göster": "Show folder", "Sürüm ve kurallar": "Version and rules",
    # hazır projeler
    "VEX Otonom": "VEX Autonomous", "Senaryo AWP: Assembly 2 SAĞDA, AXON SOLDA (6 yarım, 2 goal)": "AWP scenario: Assembly 2 RIGHT, AXON LEFT (6 halves, 2 goals)",
    "Senaryo A: Assembly 2 SAĞDA, AXON SOLDA": "Scenario A: Assembly 2 RIGHT, AXON LEFT", "Senaryo A (Python): Assembly 2 SAĞDA, AXON SOLDA": "Scenario A (Python): Assembly 2 RIGHT, AXON LEFT",
    "Senaryo B: Assembly 2 SOLDA, AXON SAĞDA": "Scenario B: Assembly 2 LEFT, AXON RIGHT",
    # tur
    "Her şey bu menüde": "Everything is in this menu", "Altı bölüm var: ana sayfa, kod, maç, AWP üretici, robotlar ve takımlar. Kılavuz ve ayarlar altta.": "There are six sections: home, code, match, AWP generator, robots and teams. The guide and settings are at the bottom.",
    "Saha": "Field", "Robotlar kodunu burada gerçek fizikle oynar. Sol sürükle döndürür, tekerlek yakınlaştırır.": "The robots play your code here with real physics. Left drag rotates, the wheel zooms.",
    "Her robotun kodu ayrı panelde. Çalışan satır sarı yanar. Bir sayıyı değiştirip durursan maç baştan oynar.": "Each robot's code has its own panel. The running line lights up yellow. Change a number and stop typing: the match restarts.",
    "Her blok bir görev. Koddaki etiket aynı numarayı taşır: bloğa tıkla, o görevin satırları işaretlensin. Zamana tıklarsan maç o ana sarılır.": "Every block is a task. The label in the code has the same number: click a block to mark its lines. Click the timeline to rewind the match.",
    "Skor ve AWP": "Score and AWP", "Puan, süre ve AWP için eksik kalanlar. AWP alınamazsa nedeni burada yazar.": "Points, time and what is still missing for the AWP. If the AWP is not earned, the reason is shown here.",
    "Rakibe karşı": "Against an opponent", "Maç bölümünde dört robot aynı sahada oynar. AWP üretici ise otonomu senin yerine arayıp kodunu yazar.": "In the Match section four robots play on the same field. The AWP generator searches for an autonomous and writes the code for you.",
    "Takılırsan": "If you get stuck", "Kılavuzda kısayollar, desteklenen komutlar ve sorun giderme var. Bu turu oradan yeniden açabilirsin.": "The guide has shortcuts, supported commands and troubleshooting. You can restart this tour from there.",
    # robot kaydı
    "Robot kaydı": "Robot registration", "CAD aç (STEP / STL)...": "Open CAD (STEP / STL)...", "STEP önerilir. STL'de tekerler ayrı dosya olmalı (birden çok dosya seçilebilir, birim mm).": "STEP is recommended. With STL the wheels must be separate files (several files can be selected, unit mm).",
    "Eğik": "Angled", "Yandan": "Side", "Önden": "Front", "Aynı parçaları da seç": "Select identical parts too", "Seçili parçanın montajdaki bütün kopyalarını seçer": "Selects all copies of the selected part in the assembly",
    "CAD dosyası açın (STEP ya da STL)": "Open a CAD file (STEP or STL)",
    "Tıkla = seç, Ctrl + tıkla = ekle/çıkar, Shift + sürükle = kutuyla seç. Sol sürükle = döndür, sağ sürükle = kaydır. Yeşil omni, mavi düz teker, gri gövde, soluk kırmızı dahil değil, sarı seçili, kırmızı ok robotun önü.":
        "Click = select, Ctrl + click = add/remove, Shift + drag = box select. Left drag = rotate, right drag = pan. Green omni, blue traction wheel, grey chassis, faint red not included, yellow selected, red arrow front of the robot.",
    "1. Yön + teker": "1. Direction + wheels", "2. Sürüş": "2. Drive", "3. Kaldırma": "3. Lift", "4. Kıskaç": "4. Claw", "Yukarı (CAD ekseni)": "Up (CAD axis)", "Robotun önü": "Front of the robot", "Yan": "Side", "Yer (sağ, ileri) mm": "Position mm",
    "Çap mm": "Diameter mm", "Tür": "Type", "Teker çapı": "Wheel diameter", "CAD'den ölçülür. Makaraları CAD'de eksik tekerlerde gerçek çapı yazın.": "Measured from CAD. If the rollers are missing in CAD, enter the real diameter.",
    "Omni teker": "Omni wheel", "Düz teker": "Traction wheel", "Gövde": "Chassis", "Dahil değil": "Not included", "Seçili parçaları omni teker yap": "Make the selected parts omni wheels", "Seçili parçaları omni olmayan teker yap": "Make the selected parts non-omni wheels",
    "Seçili parçaları gövdeye kat": "Add the selected parts to the chassis", "Montajda unutulmuş ya da robota ait olmayan parçalar": "Parts left in the assembly or not belonging to the robot", "Motor": "Motor", "Kartuş": "Cartridge",
    "100 rpm (kırmızı)": "100 rpm (red)", "200 rpm (yeşil)": "200 rpm (green)", "600 rpm (mavi)": "600 rpm (blue)", "Yan başına motor": "Motors per side", "Motor dişlisi → teker dişlisi": "Motor gear → wheel gear", "Tam hız": "Full speed",
    "Sol motor portları": "Left motor ports", "Sağ motor portları": "Right motor ports", "Inertial portu": "Inertial port", "Robot adı": "Robot name", "örn. 1234A Şampiyon": "e.g. 1234A Champion", "tartıp yazın": "weigh and enter",
    "Bataryayla birlikte tartılan toplam kütle": "Total mass weighed with the battery", "Vazgeç": "Cancel", "Seçili parça": "Selected part", "Tıklanan nokta": "Clicked point",
    "Milin CAD'de parçası yoksa: deliğin kenarına tıklayın, sonra buna basın": "If the shaft has no part in CAD: click the edge of the hole, then press this", "CAD duruşu": "CAD position", "En alçak": "Lowest", "En yüksek": "Highest", "Kapalı": "Closed",
    "En alçak = burası": "Lowest = here", "En yüksek = burası": "Highest = here", "Kapalı = burası": "Closed = here", "Açık = burası": "Open = here",
    "Kıskaç düz kalır (4 bar)": "Claw stays level (4-bar)", "Gövdeye geri al": "Back to chassis", "Seçili parçalar hareket etmesin": "The selected parts do not move", "Seçtiğiniz miller arasında uzanan kolları bulur": "Finds the arms between the shafts you selected",
    "Bu milin geçtiği parçayı seçin: mil, dişli ya da vida": "Select the part this shaft passes through: shaft, gear or screw", "Parçalar": "Parts", "Oynat": "Move", "Motor → kol dişlisi": "Motor → arm gear", "Motor → çene dişlisi": "Motor → jaw gear",
    "Motor 1 turda yükselme": "Rise per motor turn", "Motor 1 tur dönünce kıskaç kaç mm yükseliyor (kademeler dahil)": "How many mm the claw rises per motor turn (including stages)", "Sağ çene": "Right jaw", "Sol çene": "Left jaw",
    "Seçili parçaları sağ çene yap": "Make the selected parts the right jaw", "Seçili parçaları sol çene yap": "Make the selected parts the left jaw", "Sağ çene mili": "Right jaw shaft", "Sol çene mili": "Left jaw shaft",
    "Sağ çenenin etrafında döndüğü mil. Yalnız bir çene hareketliyse öbürünü seçmeyin.": "The shaft the right jaw turns around. If only one jaw moves, do not select the other.",
    "Sol çenenin etrafında döndüğü mil. Yalnız bir çene hareketliyse öbürünü seçmeyin.": "The shaft the left jaw turns around. If only one jaw moves, do not select the other.",
    "ileri ": "forward ", "yükseklik ": "height ", "Pin'in tutulduğu yer (sarı hayalet pin'in ortası). Çenelerin ortası önerilir; gerekirse düzeltin.": "Where the pin is held (centre of the yellow ghost pin). The middle of the jaws is suggested; correct it if needed.",
    "Pin'in ortası": "Centre of the pin", "Tutma toleransı": "Grip tolerance", "Kıskaç bu kadar kaçık olsa bile parçayı tutar / goal'e oturtur. Robotunuzda denediğiniz değeri yazın.": "The claw still grabs / seats the piece when it is off by this much. Enter the value you tested on your robot.",
    "3 telli port": "3-wire port", "Kodda set(true)": "set(true) in code", "true = açık": "true = open", "true = kapalı": "true = closed", "Motor portu": "Motor port", "Kaldırma sol": "Lift left", "Kaldırma sağ": "Lift right",
    "Tek kol / 4 bar": "Single arm / 4-bar", "Asansör": "Elevator", "Kol (alt)": "Arm (lower)", "Ara kule / kademe": "Middle tower / stage", "Üst kol": "Upper arm", "Taşıyıcı": "Carriage", "Gövde mili": "Chassis shaft", "Taşıyıcı mili": "Carriage shaft",
    "Kol – ara kule mili": "Arm – middle tower shaft", "Ara kule – üst kol mili": "Middle tower – upper arm shaft", "Üst kol – taşıyıcı mili": "Upper arm – carriage shaft",
    "Seçili parçaları 'Kol (alt)' yap": "Make the selected parts 'Arm (lower)'", "Seçili parçaları 'Ara kule / kademe' yap": "Make the selected parts 'Middle tower / stage'",
    "Seçili parçaları 'Üst kol' yap": "Make the selected parts 'Upper arm'", "Seçili parçaları 'Taşıyıcı' yap": "Make the selected parts 'Carriage'",
}

YER = dict(left="left", right="right", top="top", bottom="bottom")
RENK = dict(red="red", blue="blue", neu="neutral")

# (kalıp, karşılık): sırayla uygulanır; uzun ve özel olanlar önce
KALIP = [(re.compile(a), b) for a, b in (
    # maç olayları ve ceza nedenleri
    (r"OTONOM BİTTİ", "AUTONOMOUS OVER"), (r"AWP KAZANILDI", "AWP EARNED"), (r"AWP YOK\b", "NO AWP"),
    (r"OTONOM ÇİZGİSİ İHLALİ", "AUTONOMOUS LINE VIOLATION"), (r"DEVRİLDİ", "TIPPED OVER"), (r"CEZA \(KIRMIZI\)", "PENALTY (RED)"), (r"CEZA \(MAVİ\)", "PENALTY (BLUE)"), (r"CEZA\b", "PENALTY"),
    (r"kıskaç kapandı, (.+?) KAVRANAMADI", r"claw closed, \1 NOT GRABBED"), (r"kıskaç açıldı, (.+?) OTURMADI -> sahaya düştü", r"claw opened, \1 NOT SEATED -> fell on the field"),
    (r"pin eksenine uzaklık ([\d.]+ mm), sınır (\d+ mm)", r"distance to pin axis \1, limit \2"), (r"goal eksenine uzaklık ([\d.]+ mm), sınır (\d+ mm)", r"distance to goal axis \1, limit \2"),
    (r"kıskaç pin boyunun dışında \(pin merkezine göre ([^)]*)\)", r"claw is outside the pin's length (\1 from its centre)"), (r"\bhız (\d+ mm/s)", r"speed \1"),
    (r"kafa dik değil", "head is not upright"), (r"kıskaç dik değil \((\d+)° eğik\)", r"claw is not upright (tilted \1°)"), (r"parça dik değil \((\d+)° eğik\)", r"piece is not upright (tilted \1°)"),
    (r"'de pin yok \(bardak bir pin'in üstüne konur\)", " has no pin (a cup goes on top of a pin)"), (r"\bdolu\b", "is full"), (r"pin goal'den alçak", "pin is lower than the goal"),
    (r"bardak alttaki pin'in üstüne çıkmıyor \(alçak\)", "cup does not clear the pin below (too low)"), (r"\(pin eksenine ([\d.]+ mm)\)", r"(\1 from pin axis)"), (r"\(hiza ([\d.]+ mm)", r"(alignment \1"),
    (r", alttaki pin'in üst yarımı bardağın koyu yarısında kaldı", ", the upper half of the pin below is covered by the dark half of the cup"),
    (r"karşı taraftaki bir oyun parçasına değdi", "touched a game piece on the opposing side"), (r"karşı taraftaki bir saha öğesine değdi", "touched a field element on the opposing side"),
    (r"karşı taraftaki karoya değdi", "touched a tile on the opposing side"), (r"karşı taraftaki (\w+) toggle'a değdi", r"touched the \1 toggle on the opposing side"),
    (r"rakip robota kendi tarafında değdi", "touched the opponent robot on its own side"), (r"\bçizgi ihlali\b", "line violation"), (r"\bdevrilme\b", "tipped over"), (r"\bbaşlangıç kuralı\b", "starting rule"),
    (r"bitişte duvara temas", "touching the wall at the end"), (r"\byarım (\d/\d)", r"halves \1"), (r"\bdolu goal (\d/\d)", r"filled goals \1"), (r"^goal (\d/\d)", r"filled goals \1"),
    (r"toggle otonom sonunda NÖTR sayıldı", "toggle counted as NEUTRAL at the end"), (r"robot değiyor", "robot touching"), (r"bir konuma oturmamış", "not seated in a position"),
    # başlangıç konumu
    (r"kutusuna sığmıyor", "box does not fit it"), (r"kendi çeyreğinde değil", "not in its own quadrant"), (r"ile aynı çeyrekte", "is in the same quadrant"), (r"otonom çizgisini geçiyor \(rakip yarı saha\)", "crosses the autonomous line (opponent's half)"),
    (r"otonom çizgisini geçiyor", "crosses the autonomous line"), (r"saha duvarına değmiyor", "not touching the field wall"), (r"(\w+) toggle'a değiyor", r"touching the \1 toggle"), (r"bir goal'e değiyor", "touching a goal"),
    (r"diğer robota değiyor", "touching the other robot"), (r"ön yükleme dışında bir oyun parçasına değiyor", "touching a game piece other than the preload"), (r"saha dışına / duvara taşıyor", "outside the field / into the wall"),
    (r"diğer robotun içine giriyor", "overlaps the other robot"), (r"sabit saha parçası", "fixed field element"), (r"duvar ile iç içe", "overlaps the wall"), (r"(\S+) ile iç içe", r"overlaps \1"),
    # derleyici
    (r"\(bunu mu demek istediniz: ([^)?]*)\??\)", r"(did you mean \1?)"), (r"\bsatır (\d+)\b", r"line \1"), (r"satır sonunda ';' eksik", "missing ';' at the end of the line"), (r"';' eksik", "missing ';'"),
    (r"anlaşılmayan karakter", "unexpected character"), (r"önişlemci komutu anlaşılmadı", "unknown preprocessor directive"), (r"makrosu (\d+) argüman bekliyor, (\d+) verildi", r"macro expects \1 arguments, got \2"),
    (r"([\d-]+) argüman bekliyor, (\d+) verildi", r"expects \1 arguments, got \2"), (r"(\d+) argüman bekliyor", r"expects \1 arguments"), (r"'([^']*)' bekleniyordu(.*?), '([^']*)' bulundu", r"expected '\1'\2, found '\3'"),
    (r"ifade bekleniyordu, '([^']*)' bulundu", r"expected an expression, found '\1'"), (r"tür bekleniyordu, '([^']*)' bulundu", r"expected a type, found '\1'"), (r"(\S+(?: \S+)?) bekleniyordu, '([^']*)' bulundu", r"expected \1, found '\2'"),
    (r"yön bekleniyordu \(([^)]*)\), (.+) verildi", r"expected a direction (\1), got \2"), (r"yön anlaşılmadı", "unknown direction"), (r"hız birimi anlaşılmadı", "unknown speed unit"),
    (r"işaretçiler \(\*\)", "pointers (*)"), (r"çoklu görev \(thread/task\) bu simülasyonda henüz desteklenmiyor", "threads/tasks are not supported in this simulation yet"), (r"bu simülasyonda henüz desteklenmiyor", "is not supported in this simulation yet"),
    (r"bu simülasyonda desteklenmiyor", "not supported in this simulation"), (r"beklenmeyen '([^']*)' \(fonksiyonların dışında yalnız tanımlama olabilir\)", r"unexpected '\1' (only definitions are allowed outside functions)"),
    (r"gövdesi '\{' ile başlamalı", "body must start with '{'"), (r"bu satırdaki '\{' kapanmamış \('\}' eksik\)", "the '{' on this line is not closed (missing '}')"), (r"yalnız switch içinde kullanılabilir", "can only be used inside a switch"),
    (r"'else' eşi olan bir 'if' olmadan kullanılmış", "'else' without a matching 'if'"), (r"\bkapanmamış", "is not closed"), (r"\bfazladan\b", "extra"), (r"switch içinde 'case' bekleniyordu", "expected 'case' inside switch"),
    (r"işaretçi / adres işleci", "pointer / address operator"), (r"dosya beklenmedik biçimde bitti \('\}' ya da ';' eksik\)", "the file ended unexpectedly (missing '}' or ';')"), (r"bu kapsamda zaten tanımlı", "is already defined in this scope"),
    (r"bir fonksiyonun adı", "is the name of a function"), (r"tanımlı değil", "is not defined"), (r"dizi olmayan bir değişkene \[ \] uygulanmış", "[ ] used on a variable that is not an array"), (r"dizi indisi tamsayı olmalı", "array index must be an integer"),
    (r"atama bir ifadenin içinde kullanılmış \(ayrı bir satırda yapın; karşılaştırma için '=='\)", "assignment used inside an expression (put it on its own line; use '==' to compare)"),
    (r"bir ifadenin içinde kullanılmış \(ayrı bir satırda yapın: i\+\+; \)", "used inside an expression (put it on its own line: i++;)"), (r"yalnız dizi tanımlarken kullanılabilir", "can only be used when defining an array"),
    (r"desteklenmeyen (ifade|deyim)", "unsupported statement"), (r"'([^']*)' için '([^']*)' diye bir komut yok", r"'\1' has no command '\2'"), (r"Brain için '([^']*)' diye bir şey yok", r"Brain has no '\1'"), (r"anlaşılmadı", "is not understood"),
    (r"'%' ondalıklı sayıda kullanılamaz \(fmod\(a, b\) kullanın\)", "'%' cannot be used with decimal numbers (use fmod(a, b))"), (r"const tanımlı, değiştirilemez", "is const and cannot be changed"), (r"değiştirilemez", "cannot be changed"),
    (r"atamanın sol tarafı bir değişken olmalı", "the left side of an assignment must be a variable"), (r"'break' bir döngü ya da switch dışında", "'break' outside a loop or switch"), (r"'continue' bir döngü dışında", "'continue' outside a loop"),
    (r"void: değer döndüremez", "is void: cannot return a value"), (r"dizi (\d+) elemanlı ama (\d+) değer verilmiş", r"the array has \1 elements but \2 values are given"), (r"dizi boyutu sabit bir tamsayı olmalı", "array size must be a constant integer"),
    (r"tamsayı sıfıra bölme", "integer division by zero"), (r"sıfıra bölme", "division by zero"), (r"autonomous\(\) fonksiyonu yok", "there is no autonomous() function"),
    (r"otonom fonksiyonu bulunamadı \((.*) ya da (.*)\)", r"no autonomous function found (\1 or \2)"), (r"iki kez tanımlanmış \(aşırı yükleme desteklenmiyor\)", "is defined twice (overloading is not supported)"), (r"bildirilmiş ama gövdesi yok", "is declared but has no body"),
    (r"maç öncesi kod bitmiyor \(sonsuz döngü\?\); bekleyen döngüleri autonomous\(\) içine alın", "the pre-match code does not finish (endless loop?); move waiting loops into autonomous()"), (r"sözdizimi hatası", "syntax error"),
    (r"modülü simülasyonda yok \(izinli: ", "module is not available in the simulation (allowed: "), (r"autonomous\(\) başladı", "autonomous() started"), (r"autonomous\(\) bitti", "autonomous() finished"), (r"hazır \((?:pre_auton|maç öncesi kod) bitti\)", "ready (pre-match code finished)"),
    (r"^HATA\b", "ERROR"), (r"dizi sınırı", "array bounds"), (r"eksik ':'|':' eksik", "missing ':'"), (r"girinti", "indentation"),
    # üretici
    (r"Robotlar ölçülüyor", "Measuring the robots"), (r"Yollar ve iş paylaşımları aranıyor", "Searching for routes and task sharing"), (r"Planlar başlangıç hatasıyla deneniyor", "Trying the plans with starting error"),
    (r"; (\d+)\. plan simülasyonda ayarlanıyor", r"; tuning plan \1 in simulation"), (r"(\d+) AWP planı bulundu", r"\1 AWP plans found"), (r"Süre doldu", "Time is up"), (r"Tamamlandı", "Completed"), (r"Durduruldu", "Stopped"), (r"Üretim başarısız", "Generation failed"),
    (r"Bu iki robotla (\S+) eşiğine ulaşan plan yok; en yüksek puanlı planlar deneniyor \(yaklaşık (\S+) yarım, (\S+) dolu goal\)\.", r"No plan reaches the \1 threshold with these two robots; trying the highest scoring plans (about \2 halves, \3 filled goals)."),
    (r"Puan getiren bir plan yok\.", "No plan scores points."), (r"15 saniyeye sığan bir plan bulunamadı", "No plan fits in 15 seconds"), (r"için (\w+) tarafta kurala uygun başlangıç yeri bulunamadı", r": no legal starting place found on the \1 side"),
    # takım ve robot kaydı
    (r"Takım numarası yalnız harf ve rakamdan oluşmalı, en çok 8 karakter \(örnek: 1234A\)\.", "The team number may contain only letters and digits, at most 8 characters (example: 1234A)."), (r"(\S+) numaralı takım zaten kayıtlı\.", r"Team \1 is already registered."),
    (r"(\S+) numaralı takım kayıtlı değil\.", r"Team \1 is not registered."), (r"(\w+) taraf için otonom seçilmemiş\. Takımlar penceresinden bir otonom seçin\.", r"no autonomous selected for the \1 side. Choose one on the Teams page."),
    (r"Robot adı boş", "Robot name is empty"), (r"yerleşik bir robotun adı; başka ad verin", "is the name of a built-in robot; choose another name"), (r"En az 3 teker işaretli olmalı ve iki yanda da teker bulunmalı", "At least 3 wheels must be marked, with wheels on both sides"),
    (r"Tekerlerin çapları farklı; bu sürümde hepsi aynı çapta olmalı", "The wheels have different diameters; in this version they must all be the same"), (r"5\.5W motor yalnız 200 rpm'dir", "a 5.5W motor is 200 rpm only"),
    (r"(\S+) yanda (\d+) motor var ama (\d+) port yazılı", r"\1 side has \2 motors but \3 ports are given"), (r"Aynı port iki kez kullanılmış", "The same port is used twice"), (r"Portlar 1 ile 21 arasında olmalı", "Ports must be between 1 and 21"),
    (r"Kütle 0,5 ile 15 kg arasında olmalı", "Mass must be between 0.5 and 15 kg"), (r"Gövde parçası kalmadı", "No chassis parts left"), (r"Gövdede çarpışma için yeterince büyük parça yok", "The chassis has no part large enough for collisions"),
    (r"Kaldırma: '([^']*)' parçaları seçilmedi", r"Lift: '\1' parts not selected"), (r"Kaldırma: '([^']*)' seçilmedi", r"Lift: '\1' not selected"), (r"en alçak ve en yüksek yer işaretlenmedi", "lowest and highest position not marked"),
    (r"en alçak ve en yüksek yer neredeyse aynı", "lowest and highest position are nearly the same"), (r"en az bir motor portu yazın", "enter at least one motor port"), (r"mili seçilen çenenin parçaları seçilmedi", "parts of the jaw whose shaft is selected are missing"),
    (r"çene parçaları seçilmedi", "jaw parts not selected"), (r"en az bir çenenin mili seçilmeli", "select the shaft of at least one jaw"), (r"kapalı ve açık duruş işaretlenmedi", "closed and open position not marked"),
    (r"kapalı ve açık duruş neredeyse aynı", "closed and open position are nearly the same"), (r"Kaldırma/kıskaç portu başka bir şeyle aynı", "Lift/claw port is the same as another"), (r"Kaldırma/kıskaç portları 1 ile 21 arasında olmalı", "Lift/claw ports must be between 1 and 21"),
    (r"^Kaldırma:", "Lift:"), (r"^Kıskaç:", "Claw:"), (r"teker biçiminde parça bulunamadı", "no wheel-shaped part found"), (r"(\d+) teker bulundu", r"\1 wheels found"), (r"\(parça adından ve biçimden\)", "(from part name and shape)"),
    (r"\(yalnız biçimden\)", "(from shape only)"), (r"STL okunamadı \(dosya bozuk olabilir\)", "STL could not be read (the file may be damaged)"), (r"STL içinde üçgen yok ya da dosya bozuk", "the STL has no triangles or is damaged"),
    (r"STEP dosyası okunamadı \(bozuk ya da STEP değil\)", "The STEP file could not be read (damaged or not STEP)"), (r"STEP içindeki montaj kurulamadı", "The assembly in the STEP could not be built"), (r"yalnız STEP \(\.step, \.stp\) ve STL desteklenir", "only STEP (.step, .stp) and STL are supported"),
    (r"Dosyada katı parça bulunamadı", "No solid part found in the file"), (r"Ön yön, yukarı yönle aynı eksende olamaz", "The front cannot be on the same axis as up"),
)]


def ileti(x):
    for a, b in KALIP:
        x = a.sub(b, x)
    return x


def olay(x, robot, kimlikler):
    """adlar.okunur'un İngilizcesi."""
    def goal(n):
        return "center" if n == "center" else f"{RENK[n.split('_')[0]]} {n.split('_')[1]}"
    x = re.sub(r"temas: r(\d)_\w+", lambda m: f"touched: {robot(int(m[1]))}", x)
    x = re.sub(r"\br(\d) \(\w+\)", lambda m: robot(int(m[1])), x)
    x = re.sub(r"\br(\d)\b", lambda m: robot(int(m[1])), x)
    x = re.sub(r": (left|right|top|bottom) toggle'a çarptı \([^)]*\) -> arkaya dönüyor, (\S+) yüz sahaya gelecek",
               lambda m: f" hit the {m[1]} toggle, turning {dict(KIRMIZI='red', MAVİ='blue').get(m[2], m[2])}", x)
    x = re.sub(r"\b(left|right|top|bottom) toggle (KIRMIZI|MAVİ) konuma oturdu", lambda m: f"{m[1]} toggle is now {'red' if m[2] == 'KIRMIZI' else 'blue'}", x)
    x = re.sub(r"\btg_(left|right|top|bottom)\b", r"\1 toggle", x)
    x = re.sub(r": (pin|yığın \(bardak \+ pin\)) ((?:red|blue|neu)_(?:left|right|top|bottom)|center) goal'üne oturdu",
               lambda m: f" placed a {'pin' if m[1] == 'pin' else 'stack'} on the {goal(m[2])} goal", x)
    x = x.replace("yığın (bardak + pin)", "stack")
    x = re.sub(r": (\w+) kavrandı", r" grabbed \1", x)
    x = ileti(x)
    x = re.sub(r"\b(?:red|blue|neu)_(?:left|right|top|bottom)\b(?: goal\b)?", lambda m: f"{goal(m[0].split()[0])} goal", x)
    x = x.replace("(goal tabanı/duvar küpası)", "(goal base or wall cup)").replace(" temas: ", " touched: ")
    x = x.replace(", the upper half of the pin below is covered by the dark half of the cup", "")
    x = re.sub(r"\b(stack|pin|cup)(\d+)\b", r"\1 \2", x)
    for k, ad in (kimlikler or {}).items():
        x = re.sub(rf"\b{re.escape(k)}\b", lambda m, ad=ad: ad, x)
    return x
