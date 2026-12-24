/*----------------------------------------------------------------------------*/
/*  SENARYO AWP (kirmizi ittifak, 15 s otonom, Override v2.1 kurallari)     */
/*  Robot     : AXON  -  SOL = SOL duvar (sol ceyrek), on yuklemeli
/*  Gorev     : on yukleme pin'i -> kirmizi SOL goal; yigin 712 -> kirmizi ALT goal;
/*              yigin 1126 -> kirmizi SOL goal (bardagin koyu yarisi alttaki pin'i ortur,
/*              yigindaki pin'in iki yarimi gorunur: her goal'de 2 yarim).
/*  Baslangic : x=-1.590 y=-0.915 yon 0 derece (duvar dibindeki bardak kumesinin guneyi)
/*              Arka yuz duvara deger, toggle'a ve goal'lere degmez (SG1).     */
/*  Kural     : kiskac goal/pin ekseninde 14 mm icinde ve robot durgunken acilip
/*              kapanmali; yigini pinli goal'un ustune kaldirmadan birakma.
/*  Portlar   : otonom/PORTLAR.md                                              */
/*----------------------------------------------------------------------------*/
#include "vex.h"

using namespace vex;

// ============================ robot-config ==================================
brain Brain;
competition Competition;
controller Controller1 = controller(primary);

motor SolOn   = motor(PORT1, ratio18_1, false);   // sol on surus 11W, 36T->48T
motor SolArka = motor(PORT2, ratio18_1, false);
motor SagOn   = motor(PORT3, ratio18_1, true);    // ayna montaj
motor SagArka = motor(PORT4, ratio18_1, true);
motor_group SolSurus = motor_group(SolOn, SolArka);
motor_group SagSurus = motor_group(SagOn, SagArka);
inertial Imu = inertial(PORT10);
// 2.75" omni: 219.44 mm/tur, iz 298 mm, dingil 241 mm, motor 36T -> teker 48T (motor turu / teker turu = 1.333)
smartdrive Surus = smartdrive(SolSurus, SagSurus, Imu, 219.44, 298, 241, mm, 1.3333);

motor KaldirSol = motor(PORT5, ratio18_1, false);
motor KaldirSag = motor(PORT6, ratio18_1, true);     // ayna montaj
motor_group Kaldirma = motor_group(KaldirSol, KaldirSag);
motor Kafa = motor(PORT7, ratio18_1, false);         // kafayi dikler (0 = yatik)
motor Rulo = motor(PORT8, ratio18_1, false);         // arka rulo intake (bu otonomda kullanilmiyor)

digital_out PinKiskac = digital_out(Brain.ThreeWirePort.A);   // true = ACIK (birak), false = kapali (tutar)

// ============================ ayarlar =======================================
const double KAFA_DIK   = 1386;  // motor derecesi: kafa 90 derece (pin dik)
const double KALDIR_UST = 700;   // motor derecesi: yigini pinli goal'un ustune kaldir (~205 mm)
const double MERKEZ_MM  = 662;   // duvardan karenin ortasina (iki yigin + iki kirmizi goal'un tam ortasi)
const double UZAN_712   = 184;   // merkezden kosegen boyunca: kiskac yigin 712 ekseninde
const double UZAN_1126  = 182;   // ayni, yigin 1126
const double DON_YIGIN  = 196;   // yigindan merkeze geri (donusun kaydirmasi dahil)
const double UZAN_GOAL  = 230;   // goal'e: on yuz goal tabanina dayanir, konum hatasi sifirlanir
const double DON_GOAL   = 196;   // dayanmadan sonra merkeze geri
const double UZAN_HIZ   = 100;   // kosegen hizi (yuzde)
const double SUR_HIZ    = 90;    // surus hizi (yuzde)
// Karenin koseleri (baslangicta robot doguya bakar = 0; saat yonu artar)
const double SOL_GOAL   = 225;   // kuzeybati: kirmizi sol goal
const double YIGIN_712  = 135;   // guneybati
const double ALT_GOAL   = 45;    // guneydogu: kirmizi alt goal
const double YIGIN_1126 = 315;   // kuzeydogu

// merkezden bir koseye don ve uzan; robot durulsun (kiskac icin yavas olmali)
void uzan(double yon, double mesafe) {
  Surus.turnToHeading(yon, degrees);
  waitUntil(Kafa.isDone() && Kaldirma.isDone());
  Surus.setTimeout(450, msec);       // goal tabanina dayaninca komut zaman asimiyla biter
  Surus.driveFor(forward, mesafe, mm, UZAN_HIZ, velocityUnits::pct);
  Surus.setTimeout(2, seconds);
  wait(120, msec);
}

// merkeze geri cekil
void merkeze(double mesafe) {
  Surus.driveFor(reverse, mesafe, mm, UZAN_HIZ, velocityUnits::pct);
}

// kosedeki yigini al: kavra, kaldirmaya basla, merkeze cekil
void yigin_al(double yon, double mesafe) {
  uzan(yon, mesafe);
  PinKiskac.set(false);
  wait(160, msec);
  Kaldirma.spinToPosition(KALDIR_UST, degrees, 100, velocityUnits::pct, false);
  merkeze(DON_YIGIN);
}

// kosedeki goal'e birak: kiskaci ac, merkeze don, kaldirmayi indir
void goale_koy(double yon) {
  uzan(yon, UZAN_GOAL);
  PinKiskac.set(true);
  wait(160, msec);
  merkeze(DON_GOAL);
  Kaldirma.spinToPosition(0, degrees, 100, velocityUnits::pct, false);
}

void pre_auton(void) {
  Imu.calibrate();
  while (Imu.isCalibrating()) {
    wait(50, msec);
  }
  PinKiskac.set(false);              // on yukleme pin'i kiskacta
}

void autonomous(void) {
  Brain.Timer.clear();
  Surus.setStopping(brake);
  Surus.setTurnVelocity(100, percent);
  Surus.setTurnConstant(6.0);
  Surus.setTurnThreshold(1);
  Surus.setTimeout(2, seconds);
  // Yonler: baslangicta robot doguya (sahaya) bakar = 0; 90 guney, 180 bati, 270 kuzey.

  // 1) kafayi dikle (beklemeden), karenin ortasina git
  Kafa.spinToPosition(KAFA_DIK, degrees, 100, velocityUnits::pct, false);
  Surus.driveFor(forward, MERKEZ_MM, mm, SUR_HIZ, velocityUnits::pct);

  // 2) dort kose: on yukleme pin'i, sonra iki yigin
  goale_koy(SOL_GOAL);
  yigin_al(YIGIN_712, UZAN_712);
  goale_koy(ALT_GOAL);
  yigin_al(YIGIN_1126, UZAN_1126);
  goale_koy(SOL_GOAL);
  Brain.Screen.print("AXON bitti %.1f s", Brain.Timer.time(seconds));
}

void usercontrol(void) {
  while (true) {
    wait(20, msec);
  }
}

int main() {
  Competition.autonomous(autonomous);
  Competition.drivercontrol(usercontrol);
  pre_auton();
  while (true) {
    wait(100, msec);
  }
}
