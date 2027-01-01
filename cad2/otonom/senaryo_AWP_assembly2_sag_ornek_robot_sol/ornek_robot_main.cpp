/*----------------------------------------------------------------------------*/
/*  Senaryo uretici: Örnek robot - SOL = sol duvar
/*  Gorev     : pin -> kirmizi sol goal, yigin -> kirmizi sol goal, yigin -> kirmizi alt goal
/*  Son is    : ~13.0 s (iki robot birlikte)
/*  Yer hesabi: donus jiroskopla, mesafe tekerden; kod sahadaki yerini bilmez
/*----------------------------------------------------------------------------*/
#include "vex.h"

using namespace vex;

// ============================ robot-config ==================================
brain Brain;
competition Competition;
controller Controller1 = controller(primary);

motor Sol1 = motor(PORT1, ratio18_1, false);
motor Sol2 = motor(PORT2, ratio18_1, false);
motor_group SolSurus = motor_group(Sol1, Sol2);
motor Sag1 = motor(PORT3, ratio18_1, true);
motor Sag2 = motor(PORT4, ratio18_1, true);
motor_group SagSurus = motor_group(Sag1, Sag2);
inertial Imu = inertial(PORT10);
smartdrive Surus = smartdrive(SolSurus, SagSurus, Imu, 259.34, 220, 169, mm, 1.0000);

motor KaldirSol1 = motor(PORT5, ratio18_1, false);
motor KaldirSag1 = motor(PORT6, ratio18_1, true);
motor_group Kaldirma = motor_group(KaldirSol1, KaldirSag1);   // baslangic 0, en alcak 0, en yuksek 1440 derece
digital_out Kiskac = digital_out(Brain.ThreeWirePort.A);   // true = ACIK, false = kapali

// ============================ ayarlar =======================================
// Bu sayilari simulasyon hesapladi; gercek robotta once buradan duzeltin.
const double JIRO     = 1.0000;   // yon sensoru ayari: robotu elle tam 10 tur cevirin; JIRO = ekranda okunan derece / 3600
const double MM_1     =    752;   // 1. surus
const double MM_2     =     28;   // 2. surus
const double YON_1    = -135.5;   // derece (baslangica gore, saga +): 1. donus
const double MM_3     =    205;   // kiskac goal ekseninde
const double MM_4     =    185;   // geri cekil
const double YON_2    =  -47.0;   // derece (baslangica gore, saga +): 2. donus
const double MM_5     =    185;   // kiskac yigin ekseninde
const double MM_6     =    190;   // geri cekil
const double YON_3    = -136.9;   // derece (baslangica gore, saga +): 3. donus
const double MM_7     =    212;   // kiskac goal ekseninde
const double MM_8     =    185;   // geri cekil
const double YON_4    = -225.7;   // derece (baslangica gore, saga +): 4. donus
const double MM_9     =    203;   // kiskac yigin ekseninde
const double MM_10    =    182;   // geri cekil
const double YON_5    = -317.8;   // derece (baslangica gore, saga +): 5. donus
const double MM_11    =    202;   // kiskac goal ekseninde
const double MM_12    =    185;   // geri cekil

// Yonu sensorle tutarak duz git: sol ve sag motorlar esit guclu degilse bile robot yana kaymaz.
// mesafe: mm (eksi = geri), hiz: yuzde, yon: tutulacak yon (derece), sinir: en cok sure (ms)
void duzGit(double mesafe, double hiz, double yon, double sinir) {
  double bas = Brain.Timer.time(msec);
  double hedef = mesafe * 1.38814;   // mm -> motor derecesi
  double sol0 = SolSurus.position(degrees), sag0 = SagSurus.position(degrees);
  while (Brain.Timer.time(msec) - bas < sinir) {
    double kalan = hedef - (SolSurus.position(degrees) - sol0 + SagSurus.position(degrees) - sag0) / 2;
    if (fabs(kalan) < 4) break;
    double v = fmin(6.94 * sqrt(fabs(kalan)), 0.667 * fabs(kalan) + 1.7);   // hedefe yaklasinca yavasla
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
  Surus.setTurnConstant(2.5);
  Surus.setTurnThreshold(1);

  // on yukleme pin'i -> kirmizi sol goal
  duzGit(MM_1, 80, 0, 3000);
  duzGit(MM_2, 80, 0, 3000);
  Surus.setTimeout(2000, msec);
  Surus.setTurnThreshold(0.4);
  Surus.turnToRotation(YON_1 * JIRO, degrees, 80, velocityUnits::pct);
  waitUntil(Kaldirma.isDone());
  duzGit(MM_3, 80, YON_1 * JIRO, 1010);
  wait(130, msec);
  Kiskac.set(true);
  wait(170, msec);
  duzGit(-MM_4, 80, YON_1 * JIRO, 3000);

  // yigin 1126: al
  Surus.turnToRotation(YON_2 * JIRO, degrees, 80, velocityUnits::pct);
  waitUntil(Kaldirma.isDone());
  duzGit(MM_5, 80, YON_2 * JIRO, 1020);
  wait(130, msec);
  Kiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(716, degrees, 100, velocityUnits::pct, false);
  duzGit(-MM_6, 50, YON_2 * JIRO, 3000);

  // yigin -> kirmizi sol goal
  Surus.turnToRotation(YON_3 * JIRO, degrees, 80, velocityUnits::pct);
  waitUntil(Kaldirma.isDone());
  duzGit(MM_7, 50, YON_3 * JIRO, 1180);
  wait(130, msec);
  Kiskac.set(true);
  wait(170, msec);
  duzGit(-MM_8, 50, YON_3 * JIRO, 3000);

  // yigin 712: al
  Kaldirma.spinToPosition(0, degrees, 100, velocityUnits::pct, false);
  Surus.turnToRotation(YON_4 * JIRO, degrees, 80, velocityUnits::pct);
  waitUntil(Kaldirma.isDone());
  duzGit(MM_9, 80, YON_4 * JIRO, 1000);
  wait(130, msec);
  Kiskac.set(false);
  wait(170, msec);
  Kaldirma.spinToPosition(716, degrees, 100, velocityUnits::pct, false);
  duzGit(-MM_10, 50, YON_4 * JIRO, 3000);

  // yigin -> kirmizi alt goal
  Surus.turnToRotation(YON_5 * JIRO, degrees, 80, velocityUnits::pct);
  waitUntil(Kaldirma.isDone());
  duzGit(MM_11, 50, YON_5 * JIRO, 1180);
  wait(130, msec);
  Kiskac.set(true);
  wait(170, msec);
  duzGit(-MM_12, 50, YON_5 * JIRO, 3000);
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
