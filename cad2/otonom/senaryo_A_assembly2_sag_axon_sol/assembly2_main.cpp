/*----------------------------------------------------------------------------*/
/*  SENARYO A  (kirmizi ittifak, 15 s otonom, Override v2.1 kurallari)      */
/*  Robot     : Assembly 2  -  SAG = ALT duvar (alt ceyrek)
/*  Gorev     : ALT toggle'i kirmiziya cevir.
/*  Baslangic : x=-0.050 y=-1.631 yon 90 derece
/*              Arka yuz duvara deger, toggle'a ve goal'lere degmez (SG1).     */
/*  Rota      : toggle'in onunde baslar; ayril, geri don, on ust kenarla toggle'a carp, ayril.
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
const double ILERI_MM = 150;    // duvardan ayril (donerken duvara surtmesin)
const double DUVAR_MM = 220;    // duvara don ve ilerle: on ust kenar toggle'a carpar
const double AYRIL_MM = 100;    // toggle'a ve duvara degmeden bitir (SC4, AWP)

void pre_auton(void) {
  Imu.calibrate();
  while (Imu.isCalibrating()) {
    wait(50, msec);
  }
  Kiskac.set(false);                 // kiskac kapali: dar govde
}

void autonomous(void) {
  Brain.Timer.clear();
  Surus.setStopping(brake);
  Surus.setTurnVelocity(60, percent);
  Surus.setTurnConstant(1.5);
  Surus.setTurnThreshold(1);
  Surus.setTimeout(2, seconds);

  // 1) duvardan ayril, duvara don (arkadaki yuksek parcalar toggle'a yetismez, on taraf yetisir)
  Surus.driveFor(forward, ILERI_MM, mm, 50, velocityUnits::pct);
  Surus.turnToHeading(180, degrees);

  // 2) duvara: on ust kenar toggle'a carpar
  Surus.setTimeout(1500, msec);
  Surus.driveFor(forward, DUVAR_MM, mm, 40, velocityUnits::pct);
  wait(200, msec);

  // 3) toggle'dan ve duvardan ayril
  Surus.setTimeout(1, seconds);
  Surus.driveFor(reverse, AYRIL_MM, mm, 40, velocityUnits::pct);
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
