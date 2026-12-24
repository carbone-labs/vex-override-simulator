/*----------------------------------------------------------------------------*/
/*  SKILLS OTONOMU (60 s, tek robot, Override v2.1 RSC1-RSC5)                 */
/*  Robot     : Assembly 2, sol ceyrek (kirmizi istasyonun yani), pinli       */
/*  Gorev     : on yukleme pin'i -> kirmizi sol goal; yigin 712, 1126 ve 1138 */
/*              ust uste onun ustune; sol toggle kirmizi; orta alanda bitir.  */
/*  Puan      : 48 = 4 gorunen sari yarim (40) + orta alan (8)                */
/*  Neden tek goal: bos goal'e yalniz pin konur, robot yatan pini alamaz;     */
/*              elindeki tek pin on yuklemedir. Kaldirma uc yigina yeter.     */
/*  Baslangic : x=-1.631 y=-0.050 yon 0 derece                                */
/*  Portlar   : otonom/PORTLAR.md                                             */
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
// Bu sayilari simulasyon hesapladi; gercek robotta once buradan duzeltin.
const double MM_1     =    750;   // 1. surus
const double YON_1    =   90.9;   // derece: 1. donus
const double MM_2     =    852;   // 2. surus
const double YON_2    =  225.1;   // derece: 2. donus
const double MM_3     =    341;   // kiskac goal ekseninde
const double MM_4     =    341;   // geri cekil
const double YON_3    =  136.4;   // derece: 3. donus
const double MM_5     =    343;   // kiskac yigin ekseninde
const double MM_6     =    338;   // geri cekil
const double YON_4    =  224.7;   // derece: 4. donus
const double MM_7     =    345;   // kiskac goal ekseninde
const double MM_8     =    338;   // geri cekil
const double YON_5    =  313.5;   // derece: 5. donus
const double MM_9     =    329;   // kiskac yigin ekseninde
const double MM_10    =    329;   // geri cekil
const double YON_6    =  224.1;   // derece: 6. donus
const double MM_11    =    366;   // kiskac goal ekseninde
const double MM_12    =    354;   // geri cekil
const double YON_7    =  314.9;   // derece: 7. donus
const double MM_13    =    847;   // 13. surus
const double YON_8    =  269.2;   // derece: 8. donus
const double MM_14    =    606;   // 14. surus
const double YON_9    =    0.9;   // derece: 9. donus
const double MM_15    =    604;   // 15. surus
const double YON_10   =  313.9;   // derece: 10. donus
const double MM_16    =    336;   // kiskac yigin ekseninde
const double MM_17    =    331;   // geri cekil
const double YON_11   =  179.6;   // derece: 11. donus
const double MM_18    =    606;   // 18. surus
const double YON_12   =   89.5;   // derece: 12. donus
const double MM_19    =    608;   // 19. surus
const double YON_13   =  135.9;   // derece: 13. donus
const double MM_20    =    853;   // 20. surus
const double YON_14   =  226.6;   // derece: 14. donus
const double MM_21    =    393;   // kiskac goal ekseninde
const double MM_22    =    390;   // geri cekil
const double YON_15   =  269.6;   // derece: 15. donus
const double MM_23    =    905;   // 23. surus
const double YON_16   =  180.0;   // derece: 16. donus
const double MM_24    =    774;   // 24. surus
const double SURE_1   =   1320;   // ms: toggle'a carpinca yaslanip bekleme
const double MM_25    =    331;   // 25. surus
const double YON_17   =   36.7;   // derece: 17. donus
const double MM_26    =    517;   // 26. surus
const double YON_18   =    1.3;   // derece: 18. donus
const double MM_27    =    527;   // 27. surus

void pre_auton(void) {
  Imu.calibrate();
  while (Imu.isCalibrating()) {
    wait(50, msec);
  }
  Kiskac.set(false);
}

void autonomous(void) {
  Brain.Timer.clear();
  Surus.setStopping(brake);
  Surus.setTurnVelocity(100, percent);
  Surus.setTurnConstant(6.0);
  Surus.setTurnThreshold(1);

  // 1) on yukleme pin'i -> kirmizi sol goal
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_1, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_1, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_2, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_2, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1090, msec);
  Surus.driveFor(forward, MM_3, mm, 100, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_4, mm, 100, velocityUnits::pct);
  Kaldirma.spinToPosition(-36, degrees, 100, velocityUnits::pct, false);

  // 2) yigin 712 -> kirmizi sol goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_3, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1090, msec);
  Surus.driveFor(forward, MM_5, mm, 100, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(149, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_6, mm, 50, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_4, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(2730, msec);
  Surus.driveFor(forward, MM_7, mm, 30, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_8, mm, 30, velocityUnits::pct);
  Kaldirma.spinToPosition(-36, degrees, 100, velocityUnits::pct, false);

  // 3) yigin 1126 -> kirmizi sol goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_5, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1080, msec);
  Surus.driveFor(forward, MM_9, mm, 100, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(293, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_10, mm, 50, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_6, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(2810, msec);
  Surus.driveFor(forward, MM_11, mm, 30, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_12, mm, 30, velocityUnits::pct);
  Kaldirma.spinToPosition(-36, degrees, 100, velocityUnits::pct, false);

  // 4) yigin 1138 -> kirmizi sol goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_7, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_13, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_8, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_14, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_9, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_15, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_10, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1080, msec);
  Surus.driveFor(forward, MM_16, mm, 100, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(false);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_17, mm, 50, velocityUnits::pct);
  Kaldirma.spinToPosition(-11, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_11, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_18, mm, 80, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_12, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_19, mm, 80, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_13, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_20, mm, 80, velocityUnits::pct);
  Kaldirma.spinToPosition(484, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_14, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(2970, msec);
  Surus.driveFor(forward, MM_21, mm, 30, velocityUnits::pct);
  wait(150, msec);
  Kiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_22, mm, 30, velocityUnits::pct);
  Kaldirma.spinToPosition(-36, degrees, 100, velocityUnits::pct, false);

  // 5) sol toggle: on yuzle carp
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_15, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_23, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_16, degrees);
  Surus.setTimeout(SURE_1, msec);
  Surus.driveFor(forward, MM_24, mm, 100, velocityUnits::pct);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_25, mm, 100, velocityUnits::pct);

  // 6) orta alanda bitir
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_17, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_26, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_18, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_27, mm, 100, velocityUnits::pct);
  Brain.Screen.print("bitti %.1f s", Brain.Timer.time(sec));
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
