/*----------------------------------------------------------------------------*/
/*  Senaryo uretici: Assembly 2 - SAG = alt duvar
/*  Gorev     : pin -> kirmizi alt goal, alt toggle, sol toggle
/*  Son is    : ~13.0 s (iki robot birlikte)
/*  Yer hesabi: donus jiroskopla, mesafe tekerden; kod sahadaki yerini bilmez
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
const double JIRO     = 1.0000;   // yon sensoru ayari: robotu elle tam 10 tur cevirin; JIRO = ekranda okunan derece / 3600
const double MM_1     =    152;   // 1. surus
const double YON_1    =  -14.4;   // derece (baslangica gore, saga +): 1. donus
const double MM_2     =    105;   // 2. surus
const double YON_2    =  -60.2;   // derece (baslangica gore, saga +): 2. donus
const double MM_3     =    283;   // kiskac goal ekseninde
const double MM_4     =    283;   // geri cekil
const double YON_3    =  -54.4;   // derece (baslangica gore, saga +): 3. donus
const double MM_5     =    186;   // 5. surus
const double YON_4    = -180.0;   // derece (baslangica gore, saga +): 4. donus
const double MM_6     =    202;   // 6. surus
const double SURE_1   =    680;   // ms: toggle'a carpinca yaslanip bekleme
const double MM_7     =    172;   // 7. surus
const double YON_5    = -192.2;   // derece (baslangica gore, saga +): 5. donus
const double MM_8     =   1159;   // 8. surus
const double YON_6    =  -80.3;   // derece (baslangica gore, saga +): 6. donus
const double MM_9     =   1138;   // 9. surus
const double YON_7    =  -90.0;   // derece (baslangica gore, saga +): 7. donus
const double MM_10    =    203;   // 10. surus
const double SURE_2   =    680;   // ms: toggle'a carpinca yaslanip bekleme
const double MM_11    =    132;   // toggle'dan ve duvardan ayril

// Yonu sensorle tutarak duz git: sol ve sag motorlar esit guclu degilse bile robot yana kaymaz.
// mesafe: mm (eksi = geri), hiz: yuzde, yon: tutulacak yon (derece), sinir: en cok sure (ms)
void duzGit(double mesafe, double hiz, double yon, double sinir) {
  double bas = Brain.Timer.time(msec);
  double hedef = mesafe * 1.64054;   // mm -> motor derecesi
  double sol0 = SolSurus.position(degrees), sag0 = SagSurus.position(degrees);
  while (Brain.Timer.time(msec) - bas < sinir) {
    double kalan = hedef - (SolSurus.position(degrees) - sol0 + SagSurus.position(degrees) - sag0) / 2;
    if (fabs(kalan) < 4) break;
    double v = fmin(7.55 * sqrt(fabs(kalan)), 0.667 * fabs(kalan) + 1.7);   // hedefe yaklasinca yavasla
    if (v > hiz) v = hiz;
    if (kalan < 0) v = -v;
    double duzelt = (yon - Imu.rotation(degrees)) * 4;
    SolSurus.spin(forward, v + duzelt, percent);
    SagSurus.spin(forward, v - duzelt, percent);
    wait(10, msec);
  }
  Surus.stop(brake);
}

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

  // on yukleme pin'i -> kirmizi alt goal
  duzGit(MM_1, 80, 0, 3000);
  Surus.setTimeout(2000, msec);
  Surus.turnToRotation(YON_1 * JIRO, degrees, 80, velocityUnits::pct);
  duzGit(MM_2, 80, YON_1 * JIRO, 3000);
  Surus.setTurnThreshold(0.4);
  Surus.turnToRotation(YON_2 * JIRO, degrees, 80, velocityUnits::pct);
  waitUntil(Kaldirma.isDone());
  duzGit(MM_3, 80, YON_2 * JIRO, 1250);
  wait(130, msec);
  Kiskac.set(true);
  wait(170, msec);
  duzGit(-MM_4, 80, YON_2 * JIRO, 3000);

  // alt toggle
  Surus.setTurnThreshold(1);
  Surus.turnToRotation(YON_3 * JIRO, degrees, 80, velocityUnits::pct);
  duzGit(-MM_5, 80, YON_3 * JIRO, 3000);
  Surus.turnToRotation(YON_4 * JIRO, degrees, 80, velocityUnits::pct);
  Surus.setTimeout(SURE_1, msec);
  Surus.driveFor(forward, MM_6, mm, 80, velocityUnits::pct);
  duzGit(-MM_7, 80, YON_4 * JIRO, 3000);

  // sol toggle
  Surus.setTimeout(2000, msec);
  Surus.turnToRotation(YON_5 * JIRO, degrees, 80, velocityUnits::pct);
  duzGit(-MM_8, 80, YON_5 * JIRO, 3000);
  Surus.turnToRotation(YON_6 * JIRO, degrees, 80, velocityUnits::pct);
  duzGit(MM_9, 80, YON_6 * JIRO, 3000);
  Surus.turnToRotation(YON_7 * JIRO, degrees, 80, velocityUnits::pct);
  Surus.setTimeout(SURE_2, msec);
  Surus.driveFor(forward, MM_10, mm, 80, velocityUnits::pct);
  duzGit(-MM_11, 80, YON_7 * JIRO, 3000);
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
