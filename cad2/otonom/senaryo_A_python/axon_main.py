# ---------------------------------------------------------------------------
#  SENARYO A (Python) - kirmizi ittifak, 15 s, Override v2.1 kurallari
#  Robot     : AXON  -  SOL = SOL duvar (sol ceyrek)
#  Gorev     : SOL toggle'i cevir + on yukleme pin'ini kirmizi SOL goal'e koy.
#  Baslangic : x=-1.590 y=+0.910 yon 0 derece
#  C++ surumuyle (senaryo_A_assembly2_sag_axon_sol) ayni rota.
# ---------------------------------------------------------------------------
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
KAFA_DIK = 1386       # motor derecesi: kafa 90 derece (pin dik)
KALDIR_PIN = 171      # motor derecesi: kaldirma 50 mm
ILERI_MM = 90        # duvardan ayril
YAN_YON = 90          # derece: duvar boyunca / goal'e bakis
YAN_MM = 780          # duvar boyunca toggle'in onune
GOAL_HIZA_MM = 351    # duvardan goal eksenine
YAKLAS_MM = 405       # goal'e hizli kisim
SON_MM = 102          # goal'e yavas kisim


def autonomous():
    brain.timer.clear()
    surus.set_stopping(BRAKE)
    surus.set_turn_velocity(70, PERCENT)
    surus.set_turn_constant(2.0)
    surus.set_turn_threshold(0.5)
    surus.set_timeout(2, SECONDS)

    # 1) kafayi dikle, kaldirmayi biraz kaldir (beklemeden)
    kafa.spin_to_position(KAFA_DIK, DEGREES, 100, PERCENT, wait=False)
    kaldirma.spin_to_position(KALDIR_PIN, DEGREES, 100, PERCENT, wait=False)

    # 2) duvardan ayril, duvar boyunca toggle'in onune
    surus.drive_for(FORWARD, ILERI_MM, MM, 50, PERCENT)
    surus.turn_to_heading(YAN_YON, DEGREES)
    surus.set_timeout(3, SECONDS)
    surus.drive_for(FORWARD, YAN_MM, MM, 85, PERCENT)

    # 3) sahaya don, geri geri duvara: govde toggle'a carpar, robot duvara kare olur
    surus.turn_to_heading(0, DEGREES)
    surus.set_timeout(900, MSEC)
    surus.drive_for(REVERSE, 150, MM, 40, PERCENT)
    imu.set_heading(0, DEGREES)

    # 4) goal eksenine, goal'e don
    surus.set_timeout(2, SECONDS)
    surus.drive_for(FORWARD, GOAL_HIZA_MM, MM, 70, PERCENT)
    surus.turn_to_heading(YAN_YON, DEGREES)
    while not kafa.is_done():
        wait(10, MSEC)

    # 5) yaklas: once hizli, sonra yavas; dur ve sakinles
    surus.drive_for(FORWARD, YAKLAS_MM, MM, 50, PERCENT)
    surus.drive_for(FORWARD, SON_MM, MM, 15, PERCENT)
    wait(250, MSEC)

    # 6) kiskaci ac: pin goal'e oturur (hizali ve durgunsa)
    pin_kiskac.set(True)
    wait(300, MSEC)

    # 7) geri cekil
    surus.drive_for(REVERSE, 150, MM, 40, PERCENT)
    brain.screen.print("AXON bitti", round(brain.timer.time(SECONDS), 1), "s")


def driver_control():
    while True:
        wait(20, MSEC)


# ============================ mac oncesi (pre_auton) ======================
imu.calibrate()
while imu.is_calibrating():
    wait(50, MSEC)
pin_kiskac.set(False)             # on yukleme pin'i kiskacta

competition = Competition(driver_control, autonomous)
