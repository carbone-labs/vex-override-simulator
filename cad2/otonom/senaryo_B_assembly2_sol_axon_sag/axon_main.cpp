/*----------------------------------------------------------------------------*/
/*  SENARYO B  (kirmizi ittifak, 15 s otonom, Override v2.1 kurallari)      */
/*  Robot     : AXON  -  SAG = ALT duvar (alt ceyrek)
/*  Gorev     : ALT toggle'i cevir + on yukleme pin'ini kirmizi ALT goal'e koy.
/*  Baslangic : x=+0.910 y=-1.590 yon 90 derece
/*              Arka yuz duvara deger, toggle'a ve goal'lere degmez (SG1).     */
/*  Rota      : duvar boyunca bardak kumesinin otesinde baslar; ayril, batiya goal ile duvar arasindaki gecitten toggle'in onune, geri geri toggle'a (duvara kare), goal eksenine, goal'e yaklas, birak.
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
const double KAFA_DIK     = 1386;  // motor derecesi: kafa 90 derece (pin dik)
const double KALDIR_PIN   = 171;   // motor derecesi: kaldirma 50 mm
const double ILERI_MM     = 90;   // duvardan ayril
const double YAN_YON      = 270;    // derece: duvar boyunca / goal'e bakis
const double YAN_MM       = 780;   // duvar boyunca toggle'in onune
const double GOAL_HIZA_MM = 351;   // duvardan goal eksenine
const double YAKLAS_MM    = 405;   // goal'e hizli kisim
const double SON_MM       = 102;   // goal'e yavas kisim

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
  Surus.setTurnVelocity(70, percent);
  Surus.setTurnConstant(2.0);
  Surus.setTurnThreshold(0.5);
  Surus.setTimeout(2, seconds);

  // 1) kafayi dikle, kaldirmayi biraz kaldir (beklemeden)
  Kafa.spinToPosition(KAFA_DIK, degrees, 100, velocityUnits::pct, false);
  Kaldirma.spinToPosition(KALDIR_PIN, degrees, 100, velocityUnits::pct, false);

  // 2) duvardan ayril, duvar boyunca toggle'in onune
  Surus.driveFor(forward, ILERI_MM, mm, 50, velocityUnits::pct);
  Surus.turnToHeading(YAN_YON, degrees);
  Surus.setTimeout(3, seconds);
  Surus.driveFor(forward, YAN_MM, mm, 85, velocityUnits::pct);

  // 3) sahaya don, geri geri duvara: govde toggle'a carpar, robot duvara kare olur
  Surus.turnToHeading(0, degrees);
  Surus.setTimeout(900, msec);
  Surus.driveFor(reverse, 150, mm, 40, velocityUnits::pct);
  Imu.setHeading(0, degrees);

  // 4) goal eksenine, goal'e don
  Surus.setTimeout(2, seconds);
  Surus.driveFor(forward, GOAL_HIZA_MM, mm, 70, velocityUnits::pct);
  Surus.turnToHeading(YAN_YON, degrees);
  waitUntil(Kafa.isDone());

  // 5) yaklas: once hizli, sonra yavas; dur ve sakinles
  Surus.driveFor(forward, YAKLAS_MM, mm, 50, velocityUnits::pct);
  Surus.driveFor(forward, SON_MM, mm, 15, velocityUnits::pct);
  wait(250, msec);

  // 6) kiskaci ac: pin goal'e oturur (hizali ve durgunsa)
  PinKiskac.set(true);
  wait(300, msec);

  // 7) geri cekil
  Surus.driveFor(reverse, 150, mm, 40, velocityUnits::pct);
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
