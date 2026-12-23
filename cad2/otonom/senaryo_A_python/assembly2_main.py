# ---------------------------------------------------------------------------
#  SENARYO A (Python) - kirmizi ittifak, 15 s, Override v2.1 kurallari
#  Robot     : Assembly 2  -  SAG = ALT duvar (alt ceyrek)
#  Gorev     : ALT toggle'i kirmiziya cevir.
#  Baslangic : x=-0.050 y=-1.631 yon 90 derece
#  C++ surumuyle (senaryo_A_assembly2_sag_axon_sol) ayni rota.
# ---------------------------------------------------------------------------
from vex import *

# ============================ robot-config ================================
brain = Brain()

sol_on = Motor(Ports.PORT1, GearSetting.RATIO_18_1, False)     # sol on surus 11W
sol_arka = Motor(Ports.PORT2, GearSetting.RATIO_18_1, False)
sag_on = Motor(Ports.PORT3, GearSetting.RATIO_18_1, True)      # ayna montaj
sag_arka = Motor(Ports.PORT4, GearSetting.RATIO_18_1, True)
sol_surus = MotorGroup(sol_on, sol_arka)
sag_surus = MotorGroup(sag_on, sag_arka)
imu = Inertial(Ports.PORT10)
# 2.75" teker: 219.44 mm/tur, iz 374 mm, dingil 152 mm, 1:1
surus = SmartDrive(sol_surus, sag_surus, imu, 219.44, 374, 152, MM, 1)

kaldir_sol_alt = Motor(Ports.PORT5, GearSetting.RATIO_18_1, False)   # 5.5W, 12T->60T
kaldir_sol_ust = Motor(Ports.PORT6, GearSetting.RATIO_18_1, False)
kaldir_sag_alt = Motor(Ports.PORT7, GearSetting.RATIO_18_1, True)
kaldir_sag_ust = Motor(Ports.PORT8, GearSetting.RATIO_18_1, True)
kaldirma = MotorGroup(kaldir_sol_alt, kaldir_sol_ust, kaldir_sag_alt, kaldir_sag_ust)

kiskac = DigitalOut(brain.three_wire_port.a)     # True = ACIK, False = kapali

# ============================ ayarlar =====================================
ILERI_MM = 150     # duvardan ayril (donerken duvara surtmesin)
DUVAR_MM = 220     # duvara don ve ilerle: on ust kenar toggle'a carpar
AYRIL_MM = 100     # toggle'a ve duvara degmeden bitir


def autonomous():
    brain.timer.clear()
    surus.set_stopping(BRAKE)
    surus.set_turn_velocity(60, PERCENT)
    surus.set_turn_constant(1.5)
    surus.set_turn_threshold(1)
    surus.set_timeout(2, SECONDS)

    # 1) duvardan ayril, duvara don (on taraf toggle'a yetisir)
    surus.drive_for(FORWARD, ILERI_MM, MM, 50, PERCENT)
    surus.turn_to_heading(180, DEGREES)

    # 2) duvara: on ust kenar toggle'a carpar
    surus.set_timeout(1500, MSEC)
    surus.drive_for(FORWARD, DUVAR_MM, MM, 40, PERCENT)
    wait(200, MSEC)

    # 3) toggle'dan ve duvardan ayril
    surus.set_timeout(1, SECONDS)
    surus.drive_for(REVERSE, AYRIL_MM, MM, 40, PERCENT)
    brain.screen.print("A2 bitti", round(brain.timer.time(SECONDS), 1), "s")


def driver_control():
    while True:
        wait(20, MSEC)


# ============================ mac oncesi (pre_auton) ======================
imu.calibrate()
while imu.is_calibrating():
    wait(50, MSEC)
kiskac.set(False)                 # kiskac kapali: dar govde

competition = Competition(driver_control, autonomous)
