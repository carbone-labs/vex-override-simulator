/*----------------------------------------------------------------------------*/
/*  SKILLS OTONOMU (60 s, tek robot, Override v2.1 RSC1-RSC5)                 */
/*  Robot     : AXON, sol ceyrek (kirmizi istasyonun yani), on yuklemeli      */
/*  Gorev     : uc goal'e birer pin ve ustune birer sari/sari yigin:          */
/*                kirmizi sol : on yukleme pin'i + yigin 712                  */
/*                kirmizi alt : yatan pin 982    + yigin 1126                 */
/*                notr alt    : yatan pin 1003   + yigin 1138                 */
/*              Yatan pinleri arka rulo alir. Sol ve alt toggle kirmizi.      */
/*  Puan      : 68 = 6 gorunen sari yarim (60) + orta alan (8)                */
/*  Baslangic : x=-1.590 y=-0.915 yon 0 derece                                */
/*  Portlar   : otonom/PORTLAR.md                                             */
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
motor Rulo = motor(PORT8, ratio18_1, false);         // arka rulo intake (+ = pini iceri ceker)

digital_out PinKiskac = digital_out(Brain.ThreeWirePort.A);   // true = ACIK (birak), false = kapali (tutar)

// ============================ ayarlar =======================================
// Bu sayilari simulasyon hesapladi; gercek robotta once buradan duzeltin.
const double MM_1     =    646;   // 1. surus
const double YON_1    =  227.0;   // derece: 1. donus
const double MM_2     =    189;   // kiskac goal ekseninde
const double MM_3     =    188;   // geri cekil
const double YON_2    =  134.4;   // derece: 2. donus
const double MM_4     =    161;   // kiskac yigin ekseninde
const double MM_5     =    161;   // geri cekil
const double YON_3    =  228.2;   // derece: 3. donus
const double MM_6     =    188;   // kiskac goal ekseninde
const double MM_7     =    189;   // geri cekil
const double YON_4    =  269.1;   // derece: 4. donus
const double MM_8     =    914;   // 8. surus
const double YON_5    =  360.0;   // derece: 5. donus
const double MM_9     =    686;   // 9. surus
const double SURE_1   =   1450;   // ms: toggle'a carpinca yaslanip bekleme
const double MM_10    =   1108;   // 10. surus
const double MM_11    =    149;   // 11. surus
const double YON_6    =   90.0;   // derece: 6. donus
const double MM_12    =    220;   // 12. surus
const double YON_7    =  135.4;   // derece: 7. donus
const double MM_13    =    426;   // 13. surus
const double YON_8    =   89.9;   // derece: 8. donus
const double MM_14    =    801;   // 14. surus
const double YON_9    =   41.5;   // derece: 9. donus
const double MM_15    =    200;   // kiskac goal ekseninde
const double MM_16    =    192;   // geri cekil
const double YON_10   =  314.4;   // derece: 10. donus
const double MM_17    =    204;   // kiskac yigin ekseninde
const double MM_18    =    197;   // geri cekil
const double YON_11   =   44.1;   // derece: 11. donus
const double MM_19    =    191;   // kiskac goal ekseninde
const double MM_20    =    192;   // geri cekil
const double YON_12   =    0.7;   // derece: 12. donus
const double MM_21    =    914;   // 21. surus
const double YON_13   =  270.0;   // derece: 13. donus
const double MM_22    =    680;   // 22. surus
const double SURE_2   =   1440;   // ms: toggle'a carpinca yaslanip bekleme
const double MM_23    =   1108;   // 23. surus
const double MM_24    =    149;   // 24. surus
const double YON_14   =  180.0;   // derece: 14. donus
const double MM_25    =    208;   // 25. surus
const double YON_15   =   85.0;   // derece: 15. donus
const double MM_26    =    300;   // 26. surus
const double YON_16   =   36.8;   // derece: 16. donus
const double MM_27    =    245;   // kiskac goal ekseninde
const double MM_28    =    241;   // geri cekil
const double YON_17   =  272.9;   // derece: 17. donus
const double MM_29    =   1206;   // 29. surus
const double YON_18   =  314.0;   // derece: 18. donus
const double MM_30    =    173;   // kiskac yigin ekseninde
const double MM_31    =    181;   // geri cekil
const double YON_19   =   94.2;   // derece: 19. donus
const double MM_32    =   1177;   // 32. surus
const double YON_20   =   38.5;   // derece: 20. donus
const double MM_33    =    259;   // kiskac goal ekseninde
const double MM_34    =    238;   // geri cekil
const double YON_21   =  265.0;   // derece: 21. donus
const double MM_35    =    445;   // 35. surus

void pre_auton(void) {
  Imu.calibrate();
  while (Imu.isCalibrating()) {
    wait(50, msec);
  }
  PinKiskac.set(false);
}

void autonomous(void) {
  Brain.Timer.clear();
  Surus.setStopping(brake);
  Surus.setTurnVelocity(100, percent);
  Surus.setTurnConstant(6.0);
  Surus.setTurnThreshold(1);

  // 1) on yukleme pin'i -> kirmizi sol goal
  Kafa.spinToPosition(1386, degrees, 100, velocityUnits::pct, false);   // kafayi dikle
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_1, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_1, degrees);
  waitUntil(Kafa.isDone());
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(990, msec);
  Surus.driveFor(forward, MM_2, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_3, mm, 100, velocityUnits::pct);

  // 2) yigin 712 -> kirmizi sol goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_2, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(930, msec);
  Surus.driveFor(forward, MM_4, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(720, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_5, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_3, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(990, msec);
  Surus.driveFor(forward, MM_6, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_7, mm, 100, velocityUnits::pct);
  Kaldirma.spinToPosition(0, degrees, 100, velocityUnits::pct, false);

  // 3) sol toggle: arkayla carp
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_4, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_8, mm, 100, velocityUnits::pct);
  Kafa.spinToPosition(0, degrees, 100, velocityUnits::pct, false);   // kafa yatik: rulo pini alabilir
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_5, degrees);
  Surus.setTimeout(SURE_1, msec);
  Surus.driveFor(reverse, MM_9, mm, 100, velocityUnits::pct);

  // 4) yolu ac (yigin 682'yi it), yatan pin 982'yi ruloyla al
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_10, mm, 80, velocityUnits::pct);
  Surus.driveFor(reverse, MM_11, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_6, degrees);
  Rulo.spin(forward, 100, velocityUnits::pct);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_12, mm, 40, velocityUnits::pct);
  wait(50, msec);

  // 5) pin 982 -> kirmizi alt goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_7, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_13, mm, 100, velocityUnits::pct);
  PinKiskac.set(false);
  wait(150, msec);
  Rulo.stop();
  Kafa.spinToPosition(1386, degrees, 100, velocityUnits::pct, false);   // kafayi dikle
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_8, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_14, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_9, degrees);
  waitUntil(Kafa.isDone());
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1000, msec);
  Surus.driveFor(forward, MM_15, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_16, mm, 100, velocityUnits::pct);

  // 6) yigin 1126 -> kirmizi alt goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_10, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1010, msec);
  Surus.driveFor(forward, MM_17, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(720, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_18, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_11, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1000, msec);
  Surus.driveFor(forward, MM_19, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_20, mm, 100, velocityUnits::pct);
  Kaldirma.spinToPosition(0, degrees, 100, velocityUnits::pct, false);

  // 7) alt toggle
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_12, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_21, mm, 100, velocityUnits::pct);
  Kafa.spinToPosition(0, degrees, 100, velocityUnits::pct, false);   // kafa yatik: rulo pini alabilir
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_13, degrees);
  Surus.setTimeout(SURE_2, msec);
  Surus.driveFor(reverse, MM_22, mm, 100, velocityUnits::pct);

  // 8) yigin 691'i it, yatan pin 1003'u al
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_23, mm, 80, velocityUnits::pct);
  Surus.driveFor(reverse, MM_24, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_14, degrees);
  Rulo.spin(forward, 100, velocityUnits::pct);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_25, mm, 40, velocityUnits::pct);
  wait(50, msec);

  // 9) pin 1003 -> alt notr goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_15, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_26, mm, 100, velocityUnits::pct);
  PinKiskac.set(false);
  wait(150, msec);
  Rulo.stop();
  Kafa.spinToPosition(1386, degrees, 100, velocityUnits::pct, false);   // kafayi dikle
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_16, degrees);
  waitUntil(Kafa.isDone());
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1100, msec);
  Surus.driveFor(forward, MM_27, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_28, mm, 100, velocityUnits::pct);

  // 10) yigin 1138 -> alt notr goal
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_17, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_29, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_18, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(970, msec);
  Surus.driveFor(forward, MM_30, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(934, degrees, 100, velocityUnits::pct, false);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_31, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_19, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_32, mm, 100, velocityUnits::pct);
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_20, degrees);
  waitUntil(Kaldirma.isDone());
  Surus.setTimeout(1090, msec);
  Surus.driveFor(forward, MM_33, mm, 100, velocityUnits::pct);
  wait(150, msec);
  PinKiskac.set(true);
  wait(170, msec);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(reverse, MM_34, mm, 100, velocityUnits::pct);
  Kaldirma.spinToPosition(0, degrees, 100, velocityUnits::pct, false);

  // 11) orta alanda bitir
  Surus.setTimeout(2000, msec);
  Surus.turnToHeading(YON_21, degrees);
  Surus.setTimeout(3500, msec);
  Surus.driveFor(forward, MM_35, mm, 100, velocityUnits::pct);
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
