# AXON - otonom (sol taraf), VEXcode Python
from vex import *

# ============================ robot-config ================================
brain = Brain()

sol_on = Motor(Ports.PORT1, GearSetting.RATIO_18_1, False)     # 36T -> 48T
sol_arka = Motor(Ports.PORT2, GearSetting.RATIO_18_1, False)
sag_on = Motor(Ports.PORT3, GearSetting.RATIO_18_1, True)
sag_arka = Motor(Ports.PORT4, GearSetting.RATIO_18_1, True)
sol_surus = MotorGroup(sol_on, sol_arka)
sag_surus = MotorGroup(sag_on, sag_arka)
imu = Inertial(Ports.PORT10)
# 2.75" omni: 219.44 mm/tur, iz 298 mm, dingil 241 mm, motor turu / teker turu = 1.333
surus = SmartDrive(sol_surus, sag_surus, imu, 219.44, 298, 241, MM, 1.3333)

kaldir_sol = Motor(Ports.PORT5, GearSetting.RATIO_18_1, False)
kaldir_sag = Motor(Ports.PORT6, GearSetting.RATIO_18_1, True)
kaldirma = MotorGroup(kaldir_sol, kaldir_sag)
kafa = Motor(Ports.PORT7, GearSetting.RATIO_18_1, False)      # kafayi dikler (0 = yatik)
rulo = Motor(Ports.PORT8, GearSetting.RATIO_18_1, False)      # bu otonomda kullanilmiyor

pin_kiskac = DigitalOut(brain.three_wire_port.a)   # True = ACIK (birak), False = kapali (tutar)

# ============================ ayarlar =====================================
ILERI_MM = 300


def autonomous():
    brain.timer.clear()
    surus.set_stopping(BRAKE)
    surus.set_timeout(2, SECONDS)
    surus.drive_for(FORWARD, ILERI_MM, MM, 50, PERCENT)
    brain.screen.print("bitti", round(brain.timer.time(SECONDS), 1), "s")


def driver_control():
    while True:
        wait(20, MSEC)


# ============================ mac oncesi (pre_auton) ======================
imu.calibrate()
while imu.is_calibrating():
    wait(50, MSEC)
pin_kiskac.set(False)             # on yukleme pin'i kiskacta

competition = Competition(driver_control, autonomous)
