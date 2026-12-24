/*----------------------------------------------------------------------------*/
/*  SENARYO AWP (kirmizi ittifak, 15 s otonom, Override v2.1 kurallari)     */
/*  Robot     : Assembly 2  -  SAG = ALT duvar (alt ceyrek), on yuklemeli
/*  Gorev     : ALT toggle -> on yukleme pin'i kirmizi ALT goal'e -> SOL toggle.
/*  Baslangic : x=-0.050 y=-1.631 yon 90 derece
/*              Arka yuz duvara deger, toggle'a ve goal'lere degmez (SG1).     */
/*  Rota      : alt toggle; kirmizi alt goal (doguya geri cekilip batiya bakarak yanasir);
/*              geri, kuzeye (y=-300), iki yiginin arasindan batiya: sol toggle.
/*  Portlar   : otonom/PORTLAR.md                                              */
/*----------------------------------------------------------------------------*/
#include "vex.h"

using namespace vex;

// ============================ robot-config ==================================
brain Brain;
competition Competition;
controller Controller1 = controller(primary);

motor SolOn   = motor(PORT1, ratio18_1, false);   // sol on surus 11W
motor SolArka = motor(PORT2, ratio18_1, false);   // sol arka surus 11W
motor SagOn   = motor(PORT3, ratio18_1, true);    // sag on surus 11W (ayna montaj)
motor SagArka = motor(PORT4, ratio18_1, true);    // sag arka surus 11W (ayna montaj)
motor_group SolSurus = motor_group(SolOn, SolArka);
motor_group SagSurus = motor_group(SagOn, SagArka);
inertial Imu = inertial(PORT10);
// 2.75" teker: 219.44 mm/tur, iz 374 mm, dingil 152 mm, 36T-36T (1:1)
smartdrive Surus = smartdrive(SolSurus, SagSurus, Imu, 219.44, 374, 152, mm, 1);

motor KaldirSolAlt = motor(PORT5, ratio18_1, false);  // 5.5W, 12T->60T
motor KaldirSolUst = motor(PORT6, ratio18_1, false);
motor KaldirSagAlt = motor(PORT7, ratio18_1, true);   // ayna montaj
motor KaldirSagUst = motor(PORT8, ratio18_1, true);
motor_group Kaldirma = motor_group(KaldirSolAlt, KaldirSolUst, KaldirSagAlt, KaldirSagUst);

digital_out Kiskac = digital_out(Brain.ThreeWirePort.A);   // true = ACIK, false = kapali

// ============================ ayarlar =======================================
// Yonler: baslangicta robot kuzeye (sahaya) bakar = 0; 90 dogu, 180 guney (alt duvar), 270 bati (sol duvar).
const double ILERI_MM   = 150;   // duvardan ayril
const double DUVAR_MM   = 185;   // alt duvara: on ust kenar toggle'a carpar
const double GOAL_Y_MM  = 472;   // toggle'dan geri: goal ekseni hizasina
const double GOAL_X_MM  = 463;   // batiya: kiskac goal ekseninde
const double YAVAS_MM   = 80;    // son kisim yavas
const double DOGU_MM    = 200;   // goal'den geri (doguya), AXON'un yolundan cekil
const double KUZEY_MM   = 896;   // kuzeye: dort yiginin/goal'un arasindaki boslugun ortasina (y = -300)
const double BATI_YON   = 274;   // derece: iki yiginin arasindan sol toggle'a (hafif kuzeye)
const double BATI_MM    = 1400;  // batiya, sol duvara: on ust kenar toggle'a carpar
const double AYRIL_MM   = 100;   // toggle'a ve duvara degmeden bitir (SC4, AWP)

void pre_auton(void) {
  Imu.calibrate();
  while (Imu.isCalibrating()) {
    wait(50, msec);
  }
  Kiskac.set(false);                 // kiskac kapali: on yukleme pin'i tutuluyor
}

void autonomous(void) {
  Brain.Timer.clear();
  Surus.setStopping(brake);
  Surus.setTurnVelocity(100, percent);
  Surus.setTurnConstant(6.0);
  Surus.setTurnThreshold(1);
  Surus.setTimeout(2, seconds);

  // 1) alt toggle: duvardan ayril, duvara don, on ust kenarla toggle'a carp
  Surus.driveFor(forward, ILERI_MM, mm, 100, velocityUnits::pct);
  Surus.turnToHeading(180, degrees);
  Surus.setTimeout(1000, msec);
  Surus.driveFor(forward, DUVAR_MM, mm, 70, velocityUnits::pct);

  // 2) kirmizi alt goal: geri geri goal hizasina, batiya don, yanas
  Surus.setTimeout(2, seconds);
  Surus.driveFor(reverse, GOAL_Y_MM, mm, 100, velocityUnits::pct);
  Surus.turnToHeading(270, degrees);
  Surus.driveFor(forward, GOAL_X_MM - YAVAS_MM, mm, 100, velocityUnits::pct);
  Surus.driveFor(forward, YAVAS_MM, mm, 30, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(true);                  // pin goal'e oturur
  wait(150, msec);

  // 3) sol toggle: geri cekil, kuzeye, sonra batiya duvara
  Surus.driveFor(reverse, DOGU_MM, mm, 100, velocityUnits::pct);
  Surus.turnToHeading(0, degrees);
  Surus.setTimeout(3, seconds);
  Surus.driveFor(forward, KUZEY_MM, mm, 100, velocityUnits::pct);
  Surus.turnToHeading(BATI_YON, degrees);
  Surus.setTimeout(2100, msec);      // toggle'a carpinca yaslanip bekleme, hemen cekil
  Surus.driveFor(forward, BATI_MM, mm, 100, velocityUnits::pct);
  wait(100, msec);
  Surus.setTimeout(1, seconds);
  Surus.driveFor(reverse, AYRIL_MM, mm, 50, velocityUnits::pct);
  Brain.Screen.print("A2 bitti %.1f s", Brain.Timer.time(seconds));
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
