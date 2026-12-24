"""Robotların FİZİKSEL kablolaması: hangi porta ne takılı, motor hangi yöne monte.

C++ kodundaki robot-config bu tabloyla uyuşmalı (gerçek robottaki gibi): yanlış port ya da yanlış "reversed"
yazılırsa simülasyonda da yanlış şey döner. Numaralandırma bu projede önerilen düzendir (otonom/PORTLAR.md).

sign: motor "ileri" (reversed=false) döndüğünde mekanizmanın + yönüne gidiyorsa +1, ters monteyse -1.
"""
import math

ASSEMBLY2 = dict(
    motors={
        1: dict(kind="drive", side="L", sign=+1, cart="ratio18_1", ad="Sol ön sürüş (11W, 200 rpm, 36T-36T)"),
        2: dict(kind="drive", side="L", sign=+1, cart="ratio18_1", ad="Sol arka sürüş (11W, 200 rpm, 36T-36T)"),
        3: dict(kind="drive", side="R", sign=-1, cart="ratio18_1", ad="Sağ ön sürüş (11W, ayna montaj)"),
        4: dict(kind="drive", side="R", sign=-1, cart="ratio18_1", ad="Sağ arka sürüş (11W, ayna montaj)"),
        5: dict(kind="mech", mech="kaldirma", sign=+1, cart="ratio18_1", per_deg=math.radians(1) / 5.0,
                ad="Kaldırma sol alt (5.5W, 12T->60T)"),
        6: dict(kind="mech", mech="kaldirma", sign=+1, cart="ratio18_1", per_deg=math.radians(1) / 5.0,
                ad="Kaldırma sol üst (5.5W, 12T->60T)"),
        7: dict(kind="mech", mech="kaldirma", sign=-1, cart="ratio18_1", per_deg=math.radians(1) / 5.0,
                ad="Kaldırma sağ alt (5.5W, ayna montaj)"),
        8: dict(kind="mech", mech="kaldirma", sign=-1, cart="ratio18_1", per_deg=math.radians(1) / 5.0,
                ad="Kaldırma sağ üst (5.5W, ayna montaj)"),
    },
    imu={10: "Inertial (gövde ortası)"},
    three_wire={"A": dict(kind="pneu", mech="kiskac", open_when=True, ad="Kıskaç pistonu (çift etkili, tek valf). true = AÇIK")},
    gear=1.0,                     # motor turu / teker turu
)

AXON = dict(
    motors={
        1: dict(kind="drive", side="L", sign=+1, cart="ratio18_1", ad="Sol ön sürüş (11W, 200 rpm, 36T->48T)"),
        2: dict(kind="drive", side="L", sign=+1, cart="ratio18_1", ad="Sol arka sürüş (11W, 36T->48T)"),
        3: dict(kind="drive", side="R", sign=-1, cart="ratio18_1", ad="Sağ ön sürüş (11W, ayna montaj)"),
        4: dict(kind="drive", side="R", sign=-1, cart="ratio18_1", ad="Sağ arka sürüş (11W, ayna montaj)"),
        5: dict(kind="mech", mech="lift", sign=+1, cart="ratio18_1", per_deg=0.35 / 1200, ad="Kaldırma sol (tam hız 0.35 m/s)"),
        6: dict(kind="mech", mech="lift", sign=-1, cart="ratio18_1", per_deg=0.35 / 1200, ad="Kaldırma sağ (ayna montaj)"),
        7: dict(kind="mech", mech="pitch", sign=+1, cart="ratio18_1", per_deg=1.36 / 1200, ad="Kafa dikleştirme (tam hız 1.36 rad/s)"),
        8: dict(kind="rulo", sign=+1, cart="ratio18_1", ad="Arka rulo: yerde yatan pini kıskaca çeker (yalnız Skills)"),
    },
    imu={10: "Inertial"},
    three_wire={"A": dict(kind="pinclaw", open_when=True, ad="Pin kıskacı pistonu. true = AÇIK (bırak), false = kapalı (tutar)")},
    gear=48 / 36,
)

HARDWARE = dict(assembly2=ASSEMBLY2, axon=AXON)

def donanim(ad):
    """Robotun port tablosu: yerleşik ya da kayıtlı robot."""
    if ad in HARDWARE:
        return HARDWARE[ad]
    from vexsim.robots.kayitli import donanim as kayitli_donanim
    return kayitli_donanim(ad)


CART_RPM = dict(ratio36_1=100.0, ratio18_1=200.0, ratio6_1=600.0)
