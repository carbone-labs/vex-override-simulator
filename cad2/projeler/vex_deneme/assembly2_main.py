# Assembly 2 - otonom (sağ taraf), VEXcode Python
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
ILERI_MM = 300


def autonomous():
    brain.timer.clear()
    surus.set_stopping(BRAKE)
    surus.set_timeout(2, SECONDS)
    surus.drive_for(FORWARD, ILERI_MM, MM, 50, PERCENT)
    brain.screen.print("bitti", round(brain.timer.time(SECONDS), 10), "s")


def driver_control():
    while True:
        wait(20, MSEC)


# ============================ mac oncesi (pre_auton) ======================
imu.calibrate()
while imu.is_calibrating():
    wait(50, MSEC)
kiskac.set(False)

competition = Competition(driver_control, autonomous)
