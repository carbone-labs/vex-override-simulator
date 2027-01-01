"""Maç katmanı: Arena (yalnız fizik) + otonom kuralları. Eşikler pkg/vex3d/env3d.py ile aynı.

Fiziksel olanlar  : sürüş, çarpışma (robot-robot, robot-saha, robot-parça), kaldırma, kıskaç, devrilme, düşen pin.
Kılavuz (V5 Override v2.1) kararları, oyun/KURAL_KARSILASTIRMA.md:
  - toggle : duvar üstünde menteşeli üçgen prizma (fiziksel cisim, robotlarla çarpışır). Üç yüzü sarı/kırmızı/mavi;
    sahaya bakan yüzün rengi toggle'ın rengidir. Robotun herhangi bir parçası 25 mm'ye yaklaşınca (çarpınca) toggle
    o robotun ittifak rengine döner. Otonom sonunda toggle bir konuma oturmuş değilse ya da ona bir robot
    değiyorsa nötr sayılır (SC4).
  - puan : yalnız GÖRÜNEN pin yarımları sayılır (SC3). Goal'e giren alt yarım görünmez; goal başına en fazla 1 pin yarımı.
  - ceza : çizgi ihlali, devrilme ve başlangıç kuralı (SG1) ihlali cezadır; AWP alınamaz.
  - çizgi (SG7): karşı taraftaki karoya, parçaya ya da saha öğesine DEĞMEK ihlaldir; havadan geçmek değildir. Bantlar,
    orta saha ve maça çizgide başlayan parçalar iki tarafa da açıktır (SG8).
  - otonom bonusu (SC7, GG13; yalnız mavi ittifak varsa): çok puan alana 12, eşitlikte 6 + 6; ihlal yapan kaybeder, ikisi de yaparsa yok.
Kurallı olanlar:
  - AXON kavrama : ön yükleme pin'i kafaya kaynaklı (AXON'un kıskaç mekanizması pkg'de de kurallı).
  - goal'e oturma : kıskaç açıldığında pin goal ekseninde 14 mm içinde, robot 38 mm/s'den yavaşsa,
    kafa dikse ve pin goal'in üstündeyse pin goal'e oturur; yoksa sahaya fiziksel olarak düşer.
  - AXON arka rulo (yalnız Skills): yatan pin'i alma kuralı pkg/vex3d/env3d.py _intake ile aynı eşiklerdedir (kafa yatık, kaldırma
    aşağıda, pin robot ekseninde). Pin kıskaca varınca kod kıskacı kapatmalıdır. Bardaktaki pin tek başına alınamaz: rulo yalnız yerde
    yatan pini alır, kıskaç bardaklı pini bardağıyla birlikte alır (kullanıcı kararı, 2026-12-25).
  - Skills (RSC1-RSC5, skills=True): 60 s, tek robot, sahanın tamamı açık (çizgi kuralı ve AWP yok), goal'ler boş başlar.
    Kırmızı/mavi yarım kendi renginin çeyreğinde ya da ortada 5; sarı yarım çeyreğin toggle'ı çeyreğin rengindeyse (orta goal'de
    robot maçı orta alanda bitirirse) 10; orta alanda bitirmek 8. Çarpılan toggle bulunduğu çeyreğin rengine döner.
  - Yükleyiciler (yalnız Skills): vexsim/yukleyici.py. Katıdır; parçalar kırmızı yükleyicinin altına dik konur.
  - AWP : kendi taraftaki 4 çeyrek goal'ünde >= 6 görünen yarım ve >= 2 goal'de >= 2'şer yarım; ceza yok; bitişte duvara temas yok.
"""
import math

import mujoco
import numpy as np

from vex3d.model import CLAW, GOAL_NAMES, HINGE, RGBA, TOGGLES, Config3D, _halves, fmt
from . import sartlar
from .arena import Arena

RED, NEUTRAL, BLUE = 1, 0, -1
KARARSIZ = tuple(int(w) for w in (mujoco.mjtWarning.mjWARN_BADQPOS, mujoco.mjtWarning.mjWARN_BADQVEL, mujoco.mjtWarning.mjWARN_BADQACC))
WALL_FACE = 1.788            # duvarın iç yüzü (m)
WEDGE = {"neu_left": "left", "red_left": "left", "neu_bottom": "bottom", "red_bottom": "bottom",
         "neu_top": "top", "blue_top": "top", "neu_right": "right", "blue_right": "right"}
COLOR = {RED: "R", NEUTRAL: "Y", BLUE: "B"}
ITTIFAK = {RED: "kırmızı", BLUE: "mavi"}
CIZGI = .045                   # otonom çizgisi: |x+y| <= 45 mm bant (saha CAD'indeki iki beyaz bandın dış kenarları)
ORTA_SAHA = .612               # orta saha: |x|+|y| <= 612 mm (bantların dış kenarı)
BONUS = 12
ORTA_IC = .584                 # Skills'te "orta alanda bitirmek" bantların iç kenarından ölçülür (Midfield tanımı): |x|+|y| <= 584 mm
ORTA_PUAN = 8                  # RSC3: maçı orta alanda bitiren robot
SKILLS_S = 60.0
DUVARSIZ = "saha duvarına değmiyor"
TG_AXLE = (1.806, .336)        # toggle ekseni: duvar merkezinden uzaklık ve yükseklik (m), pkg çubuğuyla aynı yer
TG_FACE = .0596                # üçgen kenarı (Ek A: kesit yüksekliği 51,6 mm -> eşkenar kenar 59,6 mm), uzunluk 660,2 mm
TG_LEN = .6602
TG_SIDE = {"left": RED, "bottom": RED, "right": BLUE, "top": BLUE}   # toggle'ın bulunduğu ittifak tarafı
# Ek A başlangıç yönü: tepe yukarıda; sarı yüz "yukarı ve sahaya", taraf rengi "sahanın dışına", öbür renk aşağıya bakar.
# Toggle yalnız arkaya (duvara doğru, açı +) döner; her 120°'de sahaya bakan yüz: sarı -> alttaki renk -> dıştaki renk.
TG_TOL = math.radians(10)      # oturmuş sayılma toleransı
TG_REACH = .002                # "çarpma": robot parçası toggle'a değince (2 mm, başlangıç kuralıyla aynı eşik)
HOLD_REL = list(CLAW - HINGE) + [.70711, -.70711, 0, 0]       # pin, kafaya göre (env3d ile aynı)
# Robotun kıskaç noktası: gövde, gövdeye göre konum ve tutulan pinin eksenini veren dönüş.
#   AXON     : kafadaki pin kıskacı (pkg ile aynı nokta).
#   Assembly 2: taşıyıcıdaki iki çenenin arası (CAD çene sınırlarından: çeneler kapalıyken ortası). Kullanıcı kararı:
#               kıskaç gövdenin içinde olduğundan ön alt çapraz parça goal'e çarpar; bu çarpışma yok sayılır (goal'ler A2 ile çarpışmaz).
HOLDERS = {
    "axon": dict(body="head", pos=list(CLAW - HINGE), quat=HOLD_REL[3:], pitch=True, held_geom="heldpin"),
    "assembly2": dict(body="tasiyici", pos=[0.0, .024, .040], quat=[1.0, 0, 0, 0], pitch=False, held_geom=None),
}
PIN_TOP = .0905                # pin merkezinden (flanş) üst ucuna (Ek A: 165 mm boy, alt yarım 74,5 mm)
PIN_BOT = .0745                # pin merkezinden alt ucuna
STACKBIT = 1 << 15             # tutulabilen parçaların (ön yükleme pin'i, yığın) birbirleriyle çarpışma biti
# Tutulabilen parçalar robotlara iki ayrı bitle çarpar: gövde (her zaman) ve kıskaç bölgesi (yalnız kavrama/bırakma anında kapanır).
# AXON'da kıskaç bölgesi = kafa. Assembly 2'nin kıskacı gövdenin içinde olduğundan bölge = bütün robot (kullanıcı kararı).
BODYB = [1 << (16 + i) for i in range(6)]
GRIPB = [1 << (22 + i) for i in range(6)]
YAKIN, UZAK = .16, .20         # kıskaç bölgesi muafiyeti: bu yataya yaklaşınca başlar, bu kadar uzaklaşınca biter (m)
CUP_HALF = .0823               # bardak yarı boyu (Ek A: 164,5 mm)
GOALBIT = 1 << 14              # goal silindirlerinin çarpışma biti (A2 bu bite kapalı)
ROBOTBITS = sum(8 << k for k in range(6))


def tutucu(ad):
    """Robotun kıskaç noktası: yerleşik (HOLDERS) ya da kayıtlı robotun tanımı; kıskacı yoksa None."""
    if ad in HOLDERS:
        return HOLDERS[ad]
    from .robots import kayitli
    return kayitli.tutucu(ad) if kayitli.var(ad) else None


AWP_ESIK = {"6/2": (6, 2), "7/3": (7, 3)}          # SC8: normal etkinlik / Dünya Şampiyonası'na doğrudan eleme


class Match:
    def __init__(self, robots, starts, preload=None, visual=True, seconds=15.0, dt=0.002, awp="6/2", ittifak=None, skills=False, yukleyici=None, gps=None, sensor=None):
        """ittifak: robot başına RED/BLUE; verilmezse hepsi kırmızı (tek ittifaklı proje).
        yukleyici: Skills'te kırmızı yükleyicilerin parça listeleri (proje.json "yukleyiciler", vexsim/yukleyici.py).
        gps: robot başına GPS ayarı ya da None. sensor: robot başına sensör listesi (vexsim/vexcode/sensorler.py) ya da None."""
        self.alliance = list(ittifak or [RED] * len(robots))
        self.ikili = BLUE in self.alliance              # karşılaşma: iki ittifak da sahada
        self.skills = skills
        self.duvar_serbest = set()     # kullanıcının bilerek duvardan boşluklu başlattığı robotlar: SG1'in duvar şartı uyarı olur, ceza sayılmaz
        from .vexcode.gps import oku as gps_oku
        self.gps = [gps_oku(g) for g in (gps or [None] * len(robots))]        # robot başına GPS ayarı (vexsim/vexcode/gps.py) ya da None
        from .vexcode.sensorler import oku as sensor_oku
        self.sensor = [sensor_oku(s) for s in (sensor or [None] * len(robots))]
        if skills and (len(robots) != 1 or self.ikili):
            raise ValueError("Skills'te sahada tek robot olur (kırmızı)")
        self.cfg = c = Config3D()
        c.awp_halves, c.awp_goals = AWP_ESIK[awp]
        tut = {rn: tutucu(rn) for rn in set(robots)}
        self.seconds = seconds
        preload = list(preload or [False] * len(robots))
        bodies, self.pre = [], {}
        for i, (name, p) in enumerate(zip(robots, preload)):
            if not p:
                continue
            if not tut[name]:
                raise ValueError(f"{name}: ön yükleme pin'i için kıskaç noktası tanımlı değil")
            n = f"pre{i}"
            it = dict(halves=["Y", COLOR[self.alliance[i]]], axis=[0, 0, 1])
            bodies.append(f'<body name="{n}" pos="{-3 - i} 0 .5"><freejoint name="{n}"/><geom name="{n}" type="cylinder" size=".037 .075" '
                          f'mass="{c.pin_mass}" rgba="0 0 0 0" class="obj"/>{_halves(it, visual)}</body>')
            self.pre[i] = dict(name=n, kind="pin", owner=i, halves=list(it["halves"]), grip=np.zeros(3))
        # tutulabilen parçalar: ön yüklemeler (yalnız sahibi) ve sahadaki serbest bardak + pin yığınları (her robot)
        self.items = [self.pre[i] for i in sorted(self.pre)] + _stacks(_layout(), self.ikili or skills)
        self.rulo = {i: 0.0 for i, rn in enumerate(robots) if skills and rn == "axon"}      # arka rulo komutu (-1..1); + içeri
        if self.rulo:
            self.items += _yatan_pinler(_layout())
        self.yuk = None
        if skills:
            from . import yukleyici as Y
            liste = Y.oku(yukleyici)
            yb, yi = Y.parcalar(liste, c, visual)
            bodies += yb
            self.items += yi
            if yi:
                self.yuk = Y.Yukleyiciler(self, liste, yi)

        def hook(spec, prefix):
            for i, rn in enumerate(robots):
                H = tut[rn]
                if H is None:
                    continue
                for it in self.items:
                    if it["owner"] is not None and it["owner"] != i:
                        continue
                    e = spec.add_equality()
                    e.type, e.objtype = mujoco.mjtEq.mjEQ_WELD, mujoco.mjtObj.mjOBJ_BODY
                    e.name, e.name1, e.name2 = f"w{i}_{it['name']}", prefix[i] + H["body"], it["name"]
                    e.data = np.array([0, 0, 0] + list(H["pos"]) + list(H["quat"]) + [1, 0], float)
                    e.solref = [0.01, 1]
                    e.active = False
            for it in self.items:                       # goal'e oturan parçayı yerinde tutan kaynak (robot itince içinden geçemesin)
                e = spec.add_equality()
                e.type, e.objtype = mujoco.mjtEq.mjEQ_WELD, mujoco.mjtObj.mjOBJ_BODY
                e.name, e.name1, e.name2 = f"otur_{it['name']}", "world", it["name"]
                e.data = np.array([0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0], float)
                e.solref = [0.004, 1]
                e.active = False

        bodies += [_toggle_xml(n, visual) for n in TOGGLES]
        self.arena = a = Arena(robots, pieces=True, visual=visual, dt=dt, starts=starts, extra_bodies=bodies, spec_hook=hook,
                               tum_saha=self.ikili or skills, bos_goal=skills,
                               yukleyici=tuple(self.yuk.sira) if self.yuk else () if skills else None)
        self.model, self.data, self.robots = a.model, a.data, a.robots
        m = self.model
        for n in TOGGLES:                               # pkg'nin sabit sarı çubuğu yerine menteşeli toggle
            m.geom_rgba[m.geom("toggle_" + n).id, 3] = 0
        self.tg = {}
        for n in TOGGLES:
            j = m.joint("tg_" + n).id
            gs = [g for g in range(m.ngeom) if m.geom_bodyid[g] == m.body("tg_" + n).id]
            self.tg[n] = dict(q=m.jnt_qposadr[j], v=m.jnt_dofadr[j], geoms=gs, pos=m.body("tg_" + n).pos.copy())
        self.goals = [dict(name=n, pos=np.array(g[:2]), h=g[2]) for n, g in zip(GOAL_NAMES, _layout()["goals"])]
        self.own = {al: [g for g in self.goals if al * g["pos"].sum() < -.1] for al in (RED, BLUE)}      # kendi taraftaki 4 goal
        for it in self.items:
            b = m.body(it["name"]).id
            gs = [g for g in range(m.ngeom) if m.geom_bodyid[g] == b and m.geom_contype[g] > 0]
            it.update(body=b, geoms=gs, otur=m.equality("otur_" + it["name"]).id,
                      q=m.jnt_qposadr[m.body_jntadr[b]], v=m.jnt_dofadr[m.body_jntadr[b]],
                      welds={i: m.equality(f"w{i}_{it['name']}").id for i, rn in enumerate(robots)
                             if tut[rn] and (it["owner"] is None or it["owner"] == i)})
        self.hold, self.claw = {}, {}
        for i, rn in enumerate(robots):
            H = tut[rn]
            if H is None:
                continue
            hg = m.geom(f"r{i}_{H['held_geom']}").id if H["held_geom"] else None
            self.hold[i] = dict(body=m.body(f"r{i}_{H['body']}").id, pos=np.array(H["pos"]), quat=np.array(H["quat"], float),
                                pitch=H["pitch"], held_geom=hg, tol=H.get("tol") or c.seat_tol, dik=H.get("dik", False),
                                motorlu=H.get("motorlu", False),
                                muaf={m.body(f"r{i}_{b}").id for b in H.get("muaf", (H["body"],))},
                                held_bits=(int(m.geom_contype[hg]), int(m.geom_conaffinity[hg])) if hg is not None else None)
            self.claw[i] = dict(open=False, open_t=None, close_t=None, held=None)
        # robot başına çarpışan geom'lar (teker küreleri hariç) ve kutu olanlar
        self.rgeoms = []
        for i in range(len(self.robots)):
            gs = [g for g in range(m.ngeom) if m.body(m.geom_bodyid[g]).name.startswith(f"r{i}_") and m.geom_contype[g] >= 8]
            self.rgeoms.append(np.array(gs))
        self.walls = [m.geom(f"wall{a}{b}").id for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        self.floor = m.geom("floor").id
        self.goal_geoms = [g for g in range(m.ngeom) if m.geom_bodyid[g] == 0 and m.geom_type[g] == mujoco.mjtGeom.mjGEOM_CYLINDER
                           and m.geom_contype[g] == 4 and min(np.hypot(*(gl["pos"] - m.geom_pos[g][:2])) for gl in self.goals) < .01]
        # Goal'ler katıdır. Tek istisna (kullanıcı kararı): Assembly 2'nin kıskacı gövde içinde olduğundan, kıskacıyla bir goal'e
        # pin koyarken yalnız o goal'le çarpışması yok sayılır (_carpisma).
        self.a2 = [i for i, rn in enumerate(robots) if rn == "assembly2"]
        for g in self.goal_geoms:
            m.geom_contype[g] = GOALBIT
            m.geom_conaffinity[g] = 2 | ROBOTBITS
        for gl in self.goals:
            gl["geoms"] = [g for g in self.goal_geoms if np.hypot(*(gl["pos"] - m.geom_pos[g][:2])) < .01]
        for i, gs in enumerate(self.rgeoms):
            for g in gs:
                kafa = i in self.hold and (i in self.a2 or m.geom_bodyid[g] in self.hold[i]["muaf"])
                m.geom_conaffinity[g] |= GRIPB[i] if kafa else BODYB[i]
        self.body_robot = np.full(m.nbody, -1)
        for b in range(m.nbody):
            nm = m.body(b).name
            if nm[:1] == "r" and nm[1:2].isdigit() and nm[2:3] == "_":
                self.body_robot[b] = int(nm[1])
        self.body_parca = np.zeros(m.nbody, bool)       # oyun parçaları
        for b in range(m.nbody):
            self.body_parca[b] = m.body(b).name.startswith(("pin", "cup", "stack", "pre"))
        self.body_toggle = {m.body("tg_" + n).id: n for n in TOGGLES}
        self.reset()
        # maça çizgide başlayan 28 parça iki tarafa da açıktır (SG7, Şekil SG-7): çizgideki 4 yıldız (bardak + 4 pin) ve orta
        # saha köşelerindeki 4 bardak + pin; pay = çizginin yanında yatan pinlerin yarı boyu
        self.cizgide = np.array([bool(self.body_parca[b]) and self.bolge(self.data.xpos[b], .085) == NEUTRAL for b in range(m.nbody)])

    # ------------------------------------------------------------------ durum
    def reset(self, starts=None, sart=None):
        """sart: gerçek şart farkları (vexsim/sartlar.py) ya da None."""
        a, m, d = self.arena, self.model, self.data
        a.reset(starts or a.starts)
        self.sart = sart
        sartlar.uygula(self, sart)
        for it in self.items:
            it.update(state="field", holder=None, muaf=set(), ters=False)
            d.eq_active[it["otur"]] = 0
        for gl in self.goals:
            gl["muaf"] = set()
        for i, c in self.claw.items():
            c.update(open=False, open_t=None, close_t=None, held=None)
            hg = self.hold[i]["held_geom"]
            if hg is not None:
                m.geom_contype[hg] = m.geom_conaffinity[hg] = 0
        mujoco.mj_forward(m, d)
        for i, p in self.pre.items():
            self._grab(i, p, snap=True)
        mujoco.mj_forward(m, d)
        for t in self.tg.values():
            d.qpos[t["q"]] = d.qvel[t["v"]] = 0
            t["target"], t["logged"], t["hedef"] = NEUTRAL, None, 0.0
        mujoco.mj_forward(m, d)
        self.toggles = {n: NEUTRAL for n in TOGGLES}
        self.stack = {g["name"]: [] for g in self.goals}
        self.goal_top = {g["name"]: None for g in self.goals}       # goal'deki en üst pin'in merkez yüksekliği
        for n in () if self.skills else ("neu_left", "center", "neu_bottom", "neu_top", "neu_right"):     # maç başında goal'lerde duran sarı pin'ler
            self.stack[n].append(["Y"])                 # görünen yarım: üstteki (alttaki goal'ün içinde)
            self.goal_top[n] = next(g["h"] for g in self.goals if g["name"] == n) + .0015
        self.seated = []                # (pin sözlüğü, hedef konum)
        self.events, self.violation, self.tipped = [], None, None      # ilk ihlal / devrilme (t, robot)
        self.ihlal = {}                 # ittifak -> (t, robot, neden): ilk çizgi ihlali
        self.devrik = {}                # robot -> devrilme anı
        self.start_issues = []          # başlangıç kuralı (SG1) ihlalleri: [(robot, metin)]
        self.touch_rr = 0.0             # iki robotun temas süresi (s)
        self._degdi = set()             # (robot, gövde, sabit geom): günlüğe yazılmış temaslar
        self.touched = {}               # (robot, nesne) -> ilk temas anı
        self.besle = {i: None for i in self.rulo}       # rulodaki pin: dict(it, y=robot eksenindeki yeri, z, ters)
        self.rulo = {i: 0.0 for i in self.rulo}
        self.t, self.ended = 0.0, False
        self.ortada = False             # Skills: robot şu an orta alanda mı
        self.result, self.kararsiz = None, False
        if self.yuk:
            self.yuk.reset()
            mujoco.mj_forward(m, d)
        self._carpisma()
        self.start_issues = self.start_rules()

    # ------------------------------------------------------------------ parça ve goal çarpışmaları
    def _carpisma(self):
        """Parçalar ve goal'ler robotlara katıdır. Kıskaç bölgesi yalnız iş üstündeyken muaftır:
        parça için kıskaç açık ve boşken, Assembly 2 + goal için kıskaç dolu ya da açıkken, eksene YAKIN mesafede."""
        m = self.model
        hep = sum(BODYB) + sum(GRIPB)
        nokta = {i: self.grip_point(i)[:2] for i in self.claw}
        def muafiyet(eski, xy, uygun):
            return {i for i, gp in nokta.items() if (dh := float(np.hypot(*(gp - xy)))) < UZAK
                    and (i in eski or (dh < YAKIN and uygun(i)))}
        for gl in self.goals:
            gl["muaf"] = muafiyet(gl["muaf"], gl["pos"],
                                  lambda i: i in self.a2 and (self.claw[i]["open"] or self.claw[i]["held"] is not None))
            for g in gl["geoms"]:
                m.geom_conaffinity[g] = 2 | (ROBOTBITS & ~sum(8 << i for i in gl["muaf"]))
        for it in self.items:
            if it["state"] == "held":
                i = it["holder"]
                it["muaf"] = {i}
                if it["kind"] == "pin" and (i in self.a2 or self.hold[i]["held_geom"] is not None):     # pin'in çarpışmasını AXON'da heldpin silindiri üstlenir; A2'de gövdenin içinde
                    c, f = 0, 0
                else:
                    c, f = STACKBIT | (hep & ~(BODYB[i] | GRIPB[i])), 2 | 4 | GOALBIT | STACKBIT
            elif it["state"] in ("rulo", "bekliyor"):
                c = f = 0
            else:
                it["muaf"] = muafiyet(it["muaf"], self.data.xpos[it["body"]][:2],
                                      lambda i: self.claw[i]["open"] and self.claw[i]["held"] is None)
                muaf = set(it["muaf"])
                if it["state"] == "seated":             # goal'e oturmuş parça goal'ün devamıdır: Assembly 2 o goal'e koyarken ona da çarpmaz
                    muaf |= next((gl["muaf"] for gl in self.goals if gl["name"] == it["goal"]), set())
                c = STACKBIT | (hep & ~sum(GRIPB[i] for i in muaf))
                f = 2 if it["state"] == "seated" else 2 | 4 | GOALBIT | STACKBIT
            for g in it["geoms"]:
                m.geom_contype[g], m.geom_conaffinity[g] = c, f

    def _grab(self, i, it, snap=False, center=False):
        """Parçayı robot i'nin kıskacına kaynakla. snap: parçayı kıskaç noktasına koy (ön yükleme).
        center: kapanan çeneler pini ortalar; pin ekseni yatayda kıskaç noktasına kayar (yükseklik ve yön aynı kalır)."""
        m, d, H = self.model, self.data, self.hold[i]
        mujoco.mj_kinematics(m, d)
        hb = H["body"]
        Rh = d.xmat[hb].reshape(3, 3)
        if snap:
            q, Rq = np.zeros(4), np.zeros(9)
            hq = np.array(H["quat"], float)
            if it["ters"]:                                       # pin'in halves[0] ucu aşağı bakacak
                mujoco.mju_mulQuat(hq, np.array(H["quat"], float), np.array([0, 1.0, 0, 0]))
            mujoco.mju_mulQuat(q, d.xquat[hb], hq)
            mujoco.mju_quat2Mat(Rq, q)
            d.qpos[it["q"]:it["q"] + 3] = d.xpos[hb] + Rh @ H["pos"] - Rq.reshape(3, 3) @ it["grip"]
            d.qpos[it["q"] + 3:it["q"] + 7] = q
            d.qvel[it["v"]:it["v"] + 6] = 0
            mujoco.mj_kinematics(m, d)
        elif center:
            pc, _ = self.item_center(it)
            d.qpos[it["q"]:it["q"] + 2] += (d.xpos[hb] + Rh @ H["pos"] - pc)[:2]
            d.qvel[it["v"]:it["v"] + 6] = 0
            mujoco.mj_kinematics(m, d)
        neg, rel = np.zeros(4), np.zeros(4)
        mujoco.mju_negQuat(neg, d.xquat[hb])
        mujoco.mju_mulQuat(rel, neg, d.xquat[it["body"]])
        eq = it["welds"][i]
        m.eq_data[eq, 3:6] = Rh.T @ (d.xpos[it["body"]] - d.xpos[hb])
        m.eq_data[eq, 6:10] = rel
        d.eq_active[eq] = 1
        if H["held_geom"] is not None and it["kind"] == "pin":
            m.geom_contype[H["held_geom"]], m.geom_conaffinity[H["held_geom"]] = H["held_bits"]
        it.update(state="held", holder=i)
        self.claw[i]["held"] = it
        for g in it["geoms"]:
            m.geom_contype[g] = m.geom_conaffinity[g] = 0       # doğru bitleri _carpisma verir

    def log(self, text):
        self.events.append((round(self.t, 2), text))

    def toggle_angle(self, n):
        return float(self.data.qpos[self.tg[n]["q"]])

    @staticmethod
    def tg_angles(n):
        """Sahaya bakan yüzün rengi -> menteşe açısı (bu toggle için)."""
        dis = TG_SIDE[n]
        alt = BLUE if dis == RED else RED
        return {NEUTRAL: 0.0, alt: 2 * math.pi / 3, dis: 4 * math.pi / 3}

    def toggle_state(self, n, contact_check=False):
        """Toggle rengi: bir konuma oturmuş (durgun) ise o renk; arada, dönerken ya da (contact_check) robot değiyorsa nötr."""
        a = self.toggle_angle(n)
        if abs(float(self.data.qvel[self.tg[n]["v"]])) > .5:
            return NEUTRAL
        for col, ang in self.tg_angles(n).items():
            if abs(math.remainder(a - ang, 2 * math.pi)) < TG_TOL:
                if contact_check and self._toggle_touch(n, .002):
                    return NEUTRAL
                return col
        return NEUTRAL

    def _toggle_touch(self, n, reach, atla=None):
        """reach mesafesinden yakın robot (indeksi) ya da None. atla: bu ittifakın robotlarına bakma."""
        m, d = self.model, self.data
        t, fromto = self.tg[n], np.zeros(6)
        c = d.xpos[m.geom_bodyid[t["geoms"][0]]]
        for i, gs in enumerate(self.rgeoms):
            if atla is not None and self.alliance[i] == atla:
                continue
            gs = gs[m.geom_contype[gs] > 0]
            near = np.linalg.norm(d.geom_xpos[gs] - c, axis=1) - m.geom_rbound[gs] < .36 + reach
            for g in gs[near]:
                for tg in t["geoms"]:
                    if mujoco.mj_geomDistance(m, d, int(tg), int(g), reach, fromto) < reach:
                        return i, int(g)
        return None

    # ------------------------------------------------------------------ kıskaç (pnömatik, kurallı kavrama ve oturma)
    def claw_command(self, i, is_open):
        """Robot i'nin kıskaç pistonu: True aç (bırak), False kapat (kavra)."""
        c = self.claw.get(i)
        if c is None:
            return
        if is_open and not c["open"]:
            c.update(open=True, open_t=self.t, close_t=None)
        elif not is_open and c["open"]:
            c.update(open=False, close_t=self.t, open_t=None)

    def grip_point(self, i):
        H, d = self.hold[i], self.data
        return d.xpos[H["body"]] + d.xmat[H["body"]].reshape(3, 3) @ H["pos"]

    def item_center(self, it):
        """Parçadaki pin'in merkezi (flanş) ve ekseni (dünya)."""
        R = self.data.xmat[it["body"]].reshape(3, 3)
        return self.data.xpos[it["body"]] + R @ it["grip"], R[:, 2]

    def pin_xyz(self, i):
        it = self.claw[i]["held"] or self.pre.get(i)
        return self.item_center(it)[0].copy()

    def _robot_state(self, i):
        r, d = self.robots[i], self.data
        v = d.qvel[r.vadr:r.vadr + 3]
        speed = float(np.hypot(v[0], v[1])) + abs(float(d.qvel[r.vadr + 5])) * self.cfg.track / 2
        pitch = float(d.qpos[r.mech["pitch"]["q"]]) if self.hold[i]["pitch"] else None
        return speed, pitch

    def _egim(self, i):
        """Kıskaç gövdesinin dikeyden sapması (derece); tek kolda kol kalkınca büyür."""
        return math.degrees(math.acos(min(1.0, float(self.data.xmat[self.hold[i]["body"]][8]))))

    def _motorlu_kiskac(self):
        """Motorlu kıskaçta piston komutu yok: açılış yolunun yarısı geçilince açılmış, altına inince kapanmış sayılır."""
        for i, H in self.hold.items():
            if H["motorlu"]:
                k = self.robots[i].mech["kiskac"]
                lo, hi = k["range"]
                x = (float(self.data.qpos[k["q"]]) - lo) / (hi - lo)
                acik = self.claw[i]["open"]
                if (x > .5) != acik and abs(x - .5) > .05:
                    self.claw_command(i, x > .5)

    def _rulo_adimi(self, i, dt):
        """AXON arka rulo: hizalı yatan pini içeri çeker, kıskaca kadar taşır (pkg/vex3d/env3d.py _intake ile aynı eşikler)."""
        c, d, cmd, f = self.cfg, self.data, self.rulo[i], self.besle[i]
        r = self.robots[i]
        pos, yaw = r.pose()
        pos = pos[:2]
        fwd, right = np.array([math.cos(yaw), math.sin(yaw)]), np.array([math.sin(yaw), -math.cos(yaw)])
        yatik = float(d.qpos[r.mech["lift"]["q"]]) <= .01 and float(d.qpos[r.mech["pitch"]["q"]]) <= .04
        if f is None:
            hiz = abs(float(d.qvel[r.vadr:r.vadr + 2] @ fwd))
            if cmd < .3 or self.claw[i]["held"] is not None or not yatik or hiz > .235:
                return
            for it in self.items:
                if it["state"] != "field" or it["kind"] != "pin" or it["owner"] is not None:
                    continue
                pc, ax = self.item_center(it)
                rel, along = pc[:2] - pos, float(ax[:2] @ fwd)
                if pc[2] <= .1 and -.33 < rel @ fwd < -.178 and abs(rel @ right) < c.intake_halfwidth and abs(along) > c.intake_angle:
                    it.update(state="rulo", holder=i, ters=along < 0)
                    self.besle[i] = dict(it=it, y=float(rel @ fwd), z=float(pc[2]), geldi=False)
                    self.log(f"r{i}: {it['name']} ruloya girdi")
                    return
            return
        it = f["it"]
        if not yatik or (cmd < 0 and f["y"] <= -.32):                          # kafa/kaldırma erken kalktı ya da rulo pini geri attı
            it.update(state="field", holder=None, ters=False)
            self.besle[i] = None
            self.log(f"r{i}: {it['name']} rulodan düştü" + ("" if yatik else " (kafa ya da kaldırma erken kalktı)"))
            return
        if abs(cmd) >= .3:
            f["y"] = min(CLAW[1], f["y"] + math.copysign(c.roller_speed * dt, cmd))
        if f["y"] >= CLAW[1] and not f["geldi"]:
            f["geldi"] = True
            self.log(f"r{i}: {it['name']} kıskaca ulaştı" + ("" if self.claw[i]["open"] else ", ama kıskaç kapalı (önce açılmalı)"))
        k = min(1.0, max(0.0, (f["y"] + .28) / (CLAW[1] + .28)))
        a = yaw + (math.pi if it["ters"] else 0.0)
        z1 = float(self.grip_point(i)[2])
        d.qpos[it["q"]:it["q"] + 7] = [*(pos + f["y"] * fwd), f["z"] + (z1 - f["z"]) * k,
                                      math.sqrt(.5), -math.sin(a) * math.sqrt(.5), math.cos(a) * math.sqrt(.5), 0]   # +z -> (cos a, sin a, 0)
        d.qvel[it["v"]:it["v"] + 6] = 0

    def _try_grab(self, i):
        """Kıskaç kapandı: kabul aralığındaki yığın/pin kavranır (SG6: elde başka parça yokken)."""
        f = self.besle.get(i)
        if f is not None:
            if f["geldi"]:
                self.besle[i] = None
                self._grab(i, f["it"], snap=True)
                self.log(f"r{i}: {f['it']['name']} kavrandı (arka rulodan)")
            else:
                self.log(f"r{i}: kıskaç kapandı, {f['it']['name']} henüz kıskaca ulaşmamıştı")
            return
        hp = self.grip_point(i)
        speed, pitch = self._robot_state(i)
        best = None
        for it in self.items:
            if it["state"] != "field" or i not in it["welds"]:
                continue
            pc, ax = self.item_center(it)
            if ax[2] < .95:
                continue
            dh = float(np.hypot(*(hp[:2] - pc[:2])))
            if dh < .15 and (best is None or dh < best[1]):
                best = (it, dh, float(hp[2] - pc[2]))
        if best is None:
            return
        it, dh, dz = best
        why = []
        if dh > self.hold[i]["tol"]:
            why.append(f"pin eksenine uzaklık {dh * 1000:.1f} mm, sınır {self.hold[i]["tol"] * 1000:.0f} mm")
        if not -PIN_BOT < dz < PIN_TOP - .003:
            why.append(f"kıskaç pin boyunun dışında (pin merkezine göre {dz * 1000:+.0f} mm)")
        if speed > self.cfg.seat_speed:
            why.append(f"hız {speed * 1000:.0f} mm/s > {self.cfg.seat_speed * 1000:.0f}")
        if pitch is not None and pitch < 1.535:
            why.append(f"kafa dik değil ({math.degrees(pitch):.0f}°)")
        if self.hold[i]["dik"] and (e := self._egim(i)) > 5:
            why.append(f"kıskaç dik değil ({e:.0f}° eğik)")
        if why:
            self.log(f"r{i}: kıskaç kapandı, {it['name']} KAVRANAMADI ({'; '.join(why)})")
            return
        self._grab(i, it, center=True)
        self.log(f"r{i}: {it['name']} kavrandı (pin eksenine {dh * 1000:.1f} mm)")

    def seat_check(self, i, it=None):
        """Şu an bırakılırsa oturacağı goal (yoksa None) ve neden."""
        it = it or self.claw[i]["held"]
        pc, _ = self.item_center(it)
        g = min(self.goals, key=lambda g: np.hypot(*(g["pos"] - pc[:2])))
        err = float(np.hypot(*(g["pos"] - pc[:2])))
        speed, pitch = self._robot_state(i)
        why = []
        if err > self.hold[i]["tol"]:
            why.append(f"goal eksenine uzaklık {err * 1000:.1f} mm, sınır {self.hold[i]["tol"] * 1000:.0f} mm")
        if speed > self.cfg.seat_speed:
            why.append(f"hız {speed * 1000:.0f} mm/s > {self.cfg.seat_speed * 1000:.0f}")
        if pitch is not None and pitch < 1.535:
            why.append(f"kafa dik değil ({math.degrees(pitch):.0f}°)")
        if self.hold[i]["dik"] and (e := math.degrees(math.acos(min(1.0, float(self.item_center(it)[1][2]))))) > 5:
            why.append(f"parça dik değil ({e:.0f}° eğik)")
        if it["kind"] == "pin":
            if self.stack[g["name"]]:
                why.append(f"{g['name']} dolu")
            if pc[2] - .082 < g["h"] - .01:
                why.append("pin goal'den alçak")
        else:
            top = self.goal_top[g["name"]]
            if top is None:
                why.append(f"{g['name']}'de pin yok (bardak bir pin'in üstüne konur)")
            elif self.data.xpos[it["body"]][2] - CUP_HALF < top + PIN_TOP - .01:
                why.append("bardak alttaki pin'in üstüne çıkmıyor (alçak)")
        return (None if why else g), g, err, why

    def _release(self, i):
        m, d, c = self.model, self.data, self.claw[i]
        it = c["held"]
        ok, g, err, why = self.seat_check(i, it)
        c["held"] = None
        d.eq_active[it["welds"][i]] = 0
        hg = self.hold[i]["held_geom"]
        if hg is not None:
            m.geom_contype[hg] = m.geom_conaffinity[hg] = 0
        it["holder"] = None
        what = "pin" if it["kind"] == "pin" else "yığın (bardak + pin)"
        if not ok:
            it.update(state="field", ters=False)
            self.log(f"r{i}: kıskaç açıldı, {what} OTURMADI -> sahaya düştü ({'; '.join(why)})")
            return
        it.update(state="seated", goal=g["name"])
        # goal'e oturan parça goal/saha ile çarpışmaz (yerini önce adım döngüsü, sonra "otur_" kaynağı tutar), robotlarla çarpışır
        n = g["name"]
        if it["kind"] == "pin":
            center = g["h"] + .002                                       # alt yarım goal'ün içinde, üst yarım görünür
            self.stack[n].append([it["halves"][1 if it["ters"] else 0]])
            msg = ""
        else:
            # bardak alttaki pin'in flanşına oturur; koyu yarısı aşağıdaysa o pin'in üst yarımını örter (SC3: opak içi sayılmaz)
            center = self.goal_top[n] + CUP_HALF + it["grip"][2]
            covered = it["cup_down"] == "dark" and self.stack[n] and self.stack[n][-1]
            if covered:
                self.stack[n][-1] = self.stack[n][-1][1:]           # yalnız üst yarım örtülür; alttaki bardağın saydam yarısındaki görünür kalır
            self.stack[n].append(list(it["halves"]) if it["cup_up"] == "clear" else [it["halves"][0]])
            msg = ", alttaki pin'in üst yarımı bardağın koyu yarısında kaldı" if covered else ""
        self.goal_top[n] = center
        self.seated.append((it, np.array([*g["pos"], center]) - it["grip"]))
        self.log(f"r{i}: {what} {n} goal'üne oturdu (hiza {err * 1000:.1f} mm{msg})")

    # ------------------------------------------------------------------ kurallar
    def _corners(self, i):
        """Robot i'nin çarpışan kutularının dünya köşeleri (N, 3)."""
        m, d = self.model, self.data
        gs = self.rgeoms[i]
        gs = gs[m.geom_contype[gs] > 0]
        s = m.geom_size[gs].copy()
        cyl = m.geom_type[gs] == mujoco.mjtGeom.mjGEOM_CYLINDER
        s[cyl] = np.stack([s[cyl, 0], s[cyl, 0], s[cyl, 1]], 1)
        signs = np.array(np.meshgrid([-1, 1], [-1, 1], [-1, 1])).T.reshape(-1, 3)
        R = d.geom_xmat[gs].reshape(-1, 3, 3)
        loc = signs[None] * s[:, None]                                        # (G, 8, 3)
        return (d.geom_xpos[gs][:, None] + np.einsum("gij,gkj->gki", R, loc)).reshape(-1, 3)

    def _check_toggles(self):
        """Çarpan robot toggle'ı kendi rengine döndürür; durum (renk) açıdan okunur."""
        m = self.model
        for n, t in self.tg.items():
            if self.skills:                                  # Skills: yalnız çeyreğin kendi rengi işe yarar
                bak, atla = t["target"] != TG_SIDE[n], None
            else:                                            # hepsi zaten bu rengi istiyorsa bakmaya gerek yok
                bak, atla = set(self.alliance) != {t["target"]}, t["target"]
            if bak:
                hit = self._toggle_touch(n, TG_REACH, atla=atla)      # rengi zaten bu yana dönen toggle'a o ittifak bir şey yapmaz
                if hit:
                    i, g = hit
                    t["target"] = TG_SIDE[n] if self.skills else self.alliance[i]
                    a = self.toggle_angle(n)            # yalnız arkaya: hedef, şimdiki açıdan ileride kalan ilk eşdeğer açı
                    fark = math.remainder(self.tg_angles(n)[t["target"]] - a, 2 * math.pi)
                    t["hedef"] = a + (fark if abs(fark) < TG_TOL else fark % (2 * math.pi))
                    self.log(f"r{i} ({self.robots[i].name}): {n} toggle'a çarptı ({(m.geom(g).name or m.body(m.geom_bodyid[g]).name)[len(f'r{i}_'):]}) -> "
                             f"arkaya dönüyor, {'KIRMIZI' if t['target'] == RED else 'MAVİ'} yüz sahaya gelecek")
            st = self.toggle_state(n)
            if st != self.toggles[n]:
                self.toggles[n] = st
                if st != NEUTRAL and t.get("logged") != st:
                    t["logged"] = st
                    self.log(f"{n} toggle {'KIRMIZI' if st == RED else 'MAVİ'} konuma oturdu")

    def _toggle_torque(self):
        """Toggle menteşesi: hedef konuma yaylı-sönümlü sürüş (yalnız arkaya), robot itişine karşı sınırlı tork."""
        d = self.data
        for t in self.tg.values():
            e = t["hedef"] - float(d.qpos[t["q"]])
            d.qfrc_applied[t["v"]] = min(.4, max(-.4, .6 * e - .03 * float(d.qvel[t["v"]])))

    @staticmethod
    def quadrant(x, y):
        if x < -abs(y):
            return "left"
        if y < -abs(x):
            return "bottom"
        return "right" if x > abs(y) else "top"

    def duvar_ekseni(self, i):
        """Robot (şu anki pozda) bir duvara yaslıysa o duvarın boyunca uzandığı eksen (0: x, 1: y), değilse None.
        Bilerek boşluklu duran robotta 2 + eksen: yerleştirme hatası duvara doğru değil, sahaya doğru olur (toggle'a değdirilmez)."""
        P = self._corners(i)
        if i in self.duvar_serbest:
            return 2 + int(np.abs(P[:, 0]).max() >= np.abs(P[:, 1]).max())
        low = P[P[:, 2] < .30]
        if not len(low):
            return None
        ax, ay = float(np.abs(low[:, 0]).max()), float(np.abs(low[:, 1]).max())
        if max(ax, ay) < WALL_FACE - .015:
            return None
        return 1 if ax >= ay else 0

    def start_rules(self):
        """Başlangıç kuralı SG1 (fizik adımı atılmadan). [(robot, metin)]"""
        m, d = self.model, self.data
        out, seen = [], {}
        side = {RED: ("left", "bottom"), BLUE: ("right", "top")}
        for i, r in enumerate(self.robots):
            P = self._corners(i)
            yaw = r.pose()[1]
            c, s_ = math.cos(yaw), math.sin(yaw)
            loc = P[:, :2] @ np.array([[c, -s_], [s_, c]])
            ext = np.r_[loc.max(0) - loc.min(0), P[:, 2].max() - min(P[:, 2].min(), 0)]
            if ext.max() > .4572 + .003:
                out.append((i, "18\" (457 mm) kutusuna sığmıyor: " + " x ".join(f"{e * 1000:.0f}" for e in ext) + " mm"))
            ctr = (P[:, :2].min(0) + P[:, :2].max(0)) / 2
            qd = self.quadrant(*ctr)
            if self.skills and qd != "left":          # RSC2.1: kırmızı istasyonun yanındaki çeyrek
                out.append((i, f"Skills'te sol çeyrekte (kırmızı istasyonun yanında) başlamalı ({qd})"))
            elif qd not in side[self.alliance[i]]:
                out.append((i, f"kendi çeyreğinde değil ({qd})"))
            if qd in seen:
                out.append((i, f"r{seen[qd]} ile aynı çeyrekte ({qd})"))
            seen.setdefault(qd, i)
            if float((self.alliance[i] * (P[:, 0] + P[:, 1])).max()) > self.cfg.line_tolerance:
                out.append((i, "otonom çizgisini geçiyor"))
            low = P[P[:, 2] < .30]
            if not len(low) or float(np.abs(low[:, :2]).max()) < WALL_FACE - .015:
                out.append((i, DUVARSIZ))
            for n in self.tg:
                hit = self._toggle_touch(n, .002)
                if hit and hit[0] == i:
                    out.append((i, f"{n} toggle'a değiyor"))
            fromto = np.zeros(6)
            gs = self.rgeoms[i]
            gs = gs[m.geom_contype[gs] > 0]
            for gg in self.goal_geoms:
                near = np.linalg.norm(d.geom_xpos[gs] - d.geom_xpos[gg], axis=1) - m.geom_rbound[gs] < .3
                if any(mujoco.mj_geomDistance(m, d, int(gg), int(g), .002, fromto) < .002 for g in gs[near]):
                    out.append((i, "bir goal'e değiyor"))
                    break
            if self.skills:
                for ad in ("alt", "ust"):
                    yg = m.geom(f"yukleyici_kırmızı_{ad}").id
                    if any(mujoco.mj_geomDistance(m, d, yg, int(g), .002, fromto) < .002 for g in gs):
                        out.append((i, "bir yükleyiciye değiyor"))
        for k in range(d.ncon):
            c = d.contact[k]
            if c.dist > .0005:
                continue
            r1, r2 = self.body_robot[m.geom_bodyid[c.geom1]], self.body_robot[m.geom_bodyid[c.geom2]]
            if r1 >= 0 and r2 >= 0 and r1 != r2:
                t = (int(max(r1, r2)), "diğer robota değiyor")
            elif (r1 >= 0) ^ (r2 >= 0):
                i, other = (int(r1), c.geom2) if r1 >= 0 else (int(r2), c.geom1)
                nm = m.body(m.geom_bodyid[other]).name
                if not nm.startswith(("pin", "stack", "cup")):
                    continue
                t = (i, "ön yükleme dışında bir oyun parçasına değiyor")
            else:
                continue
            if t not in out:
                out.append(t)
        return out

    def _check_rules(self):
        for i, r in enumerate(self.robots):
            if r.up() < .8 and i not in self.devrik:
                self.devrik[i] = round(self.t, 2)
                self.tipped = self.tipped or (round(self.t, 2), i)
                self.log(f"r{i} ({r.name}): DEVRİLDİ")
        # temaslar: robot-robot süresi ve robotun değdiği saha nesneleri (ilk değme anı)
        m, d = self.model, self.data
        n = d.ncon
        if not n:
            return
        g1, g2 = d.contact.geom1[:n], d.contact.geom2[:n]
        r1, r2 = self.body_robot[m.geom_bodyid[g1]], self.body_robot[m.geom_bodyid[g2]]
        if np.any((r1 >= 0) & (r2 >= 0) & (r1 != r2)):
            self.touch_rr += .01
        self._cizgi_kurali(g1, g2, r1, r2)
        for k in np.nonzero((r1 >= 0) ^ (r2 >= 0))[0]:
            i, other = (int(r1[k]), int(g2[k])) if r1[k] >= 0 else (int(r2[k]), int(g1[k]))
            if other == self.floor:
                continue
            b = int(m.geom_bodyid[other])
            if (i, b, other if b == 0 else 0) in self._degdi:
                continue
            self._degdi.add((i, b, other if b == 0 else 0))
            name = m.body(b).name if b else (m.geom(other).name or "sabit saha parçası (goal tabanı/duvar küpası)")
            if name.startswith("wall"):
                name = "duvar"
            if (i, name) not in self.touched:
                self.touched[(i, name)] = round(self.t, 2)
                self.log(f"r{i} ({self.robots[i].name}) temas: {name}")

    @staticmethod
    def bolge(p, pay=0.0):
        """Nokta hangi ittifakın tarafında: RED, BLUE ya da NEUTRAL (çizgi bantları ve orta saha). pay: parçanın yarıçapı."""
        s = float(p[0] + p[1])
        if abs(s) <= CIZGI + pay or abs(p[0]) + abs(p[1]) <= ORTA_SAHA + pay:
            return NEUTRAL
        return RED if s < 0 else BLUE

    def _cizgi_kurali(self, g1, g2, r1, r2):
        """SG7: karşı taraftaki karoya, parçaya, saha öğesine ya da (temas onun tarafındaysa) rakip robota değmek ihlaldir."""
        if self.skills or len(self.ihlal) == len(set(self.alliance)):      # Skills'te robot bütün sahada serbesttir (RSC2)
            return
        m, d = self.model, self.data
        P = d.contact.pos[:len(g1)]
        # çoğu temas kendi tarafındadır: önce toplu ele
        s = P[:, 0] + P[:, 1]
        for k in np.nonzero((r1 >= 0) | (r2 >= 0))[0]:
            a, b = int(r1[k]), int(r2[k])
            if a >= 0 and b >= 0:
                if a == b or self.alliance[a] == self.alliance[b]:
                    continue
                y = self.bolge(P[k])
                if y != NEUTRAL:                       # temas kimin tarafındaysa öbürü oraya girmiştir
                    i = a if self.alliance[a] != y else b
                    self._ihlal(i, f"rakip robota kendi tarafında değdi ({self.robots[b if i == a else a].name})")
                continue
            i, other = (a, int(g2[k])) if a >= 0 else (b, int(g1[k]))
            al = self.alliance[i]
            if al in self.ihlal:
                continue
            govde = int(m.geom_bodyid[other])
            if govde in self.body_toggle:
                if TG_SIDE[self.body_toggle[govde]] != al:
                    self._ihlal(i, f"karşı taraftaki {self.body_toggle[govde]} toggle'a değdi")
            elif self.body_parca[govde]:
                if not self.cizgide[govde] and self.bolge(d.xpos[govde], .04) == -al:
                    self._ihlal(i, "karşı taraftaki bir oyun parçasına değdi")
            elif al * s[k] > CIZGI and self.bolge(P[k]) == -al:
                self._ihlal(i, "karşı taraftaki karoya değdi" if other == self.floor else "karşı taraftaki bir saha öğesine değdi")

    def _ihlal(self, i, neden):
        al = self.alliance[i]
        if al not in self.ihlal:
            self.ihlal[al] = (round(self.t, 2), i, neden)
            self.violation = self.violation or (round(self.t, 2), i)
            self.log(f"r{i} ({self.robots[i].name}): OTONOM ÇİZGİSİ İHLALİ ({neden})")

    def wall_touch(self, i, gap=.01):
        P = self._corners(i)
        P = P[P[:, 2] < .30]
        return bool(len(P)) and float(np.abs(P[:, :2]).max()) > WALL_FACE - gap

    def owner(self, g):
        return NEUTRAL if g["name"] == "center" else self.toggles[WEDGE[g["name"]]]

    def goal_score(self, g, alliance=RED):
        """Goal'deki GÖRÜNEN yarımlardan bu ittifakın puanı ve yarım sayısı (SC3, SC5)."""
        if self.skills:
            return self._skills_goal(g)
        pts = halves = 0
        own = "R" if alliance == RED else "B"
        for h in (h for pin in self.stack[g["name"]] for h in pin):
            if h == own:
                pts, halves = pts + 5, halves + 1
            elif h == "Y" and self.owner(g) == alliance:
                pts, halves = pts + 10, halves + 1
        return pts, halves

    def _skills_goal(self, g):
        """RSC3: goal'deki görünen yarımların puanı ve sayan yarım sayısı."""
        if g["name"] == "center":
            ana, sari = ("R", "B"), self.ortada
        else:
            taraf = TG_SIDE[WEDGE[g["name"]]]
            ana, sari = (COLOR[taraf],), self.toggles[WEDGE[g["name"]]] == taraf
        p = [5 if h in ana else 10 for pin in self.stack[g["name"]] for h in pin if h in ana or (h == "Y" and sari)]
        return sum(p), len(p)

    def orta_alanda(self, i=0):
        """SC6: robotun bir parçası orta alanın içinde mi (çarpışma kutularının köşelerinden)."""
        P = self._corners(i)
        return bool((np.abs(P[:, 0]) + np.abs(P[:, 1]) <= ORTA_IC).any())

    def awp_counts(self, alliance=RED):
        hs = [self.goal_score(g, alliance)[1] for g in self.own[alliance]]
        return sum(hs), sum(h >= 2 for h in hs)

    def points(self, alliance=RED):
        return sum(self.goal_score(g, alliance)[0] for g in self.goals) + (ORTA_PUAN if self.skills and self.ortada else 0)

    # ------------------------------------------------------------------ adım
    def step(self, seconds=0.01):
        """seconds kadar fizik (2 ms adımlarla) + kurallar."""
        a, d = self.arena, self.data
        n = max(1, int(round(seconds / a.dt)))
        for _ in range(n):
            for r in self.robots:
                r.apply(a.dt)
            self._toggle_torque()
            mujoco.mj_step(self.model, d)
            a.t += a.dt
            for p, target in self.seated:              # goal'e oturan parça: en fazla 1 m/s ile iner, sonra kaynakla sabit
                if d.eq_active[p["otur"]]:
                    continue
                q = d.qpos[p["q"]:p["q"] + 3]
                d.qpos[p["q"]:p["q"] + 3] = q + np.clip(target - q, -a.dt, a.dt)
                d.qpos[p["q"] + 3:p["q"] + 7] = [0, 1, 0, 0] if p["ters"] else [1, 0, 0, 0]
                d.qvel[p["v"]:p["v"] + 6] = 0
                if np.abs(d.qpos[p["q"]:p["q"] + 3] - target).max() < 1e-6:
                    self.model.eq_data[p["otur"], 3:6] = target
                    self.model.eq_data[p["otur"], 6:10] = [0, 1, 0, 0] if p["ters"] else [1, 0, 0, 0]
                    d.eq_active[p["otur"]] = 1
        self.t = a.t
        if not self.kararsiz and any(d.warning[w].number for w in KARARSIZ):       # MuJoCo sahayı sıfırladı: bu koşunun sonucu geçersiz
            self.kararsiz = True
            self.log("HATA: fizik hesabı dağıldı, bu koşunun sonucu geçersiz")
        self._motorlu_kiskac()
        rt = self.cfg.release_time - 1e-9
        for i, c in self.claw.items():
            if c["open_t"] is not None and self.t - c["open_t"] >= rt:
                c["open_t"] = None
                if c["held"] is not None:
                    self._release(i)
            if c["close_t"] is not None and self.t - c["close_t"] >= rt:
                c["close_t"] = None
                if c["held"] is None:
                    self._try_grab(i)
        for i in self.rulo:
            self._rulo_adimi(i, seconds)
        if self.yuk:
            self.yuk.adim()
        mujoco.mj_kinematics(self.model, d)
        self._carpisma()
        self._check_toggles()
        self._check_rules()
        if self.skills:
            self.ortada = self.orta_alanda()

    def finish(self):
        """Otonom bitişi: toggle'lar SC4'e göre, AWP ve puan."""
        if self.skills:
            self.ortada = self.orta_alanda()
        for n in self.tg:
            st = self.toggle_state(n, contact_check=True)
            if st != self.toggles[n]:
                self.log(f"{n} toggle otonom sonunda NÖTR sayıldı (" + ("robot değiyor" if self.toggle_state(n) != NEUTRAL else "bir konuma oturmamış") + ")")
            self.toggles[n] = st
        sonuc = {al: self._ittifak_sonucu(al) for al in (RED, BLUE) if al in self.alliance}
        ana = sonuc.get(RED) or sonuc[BLUE]
        self.result = dict(ana, toggle={n: v for n, v in self.toggles.items() if v == RED},
                           robot_robot_temas_s=round(self.touch_rr, 2),
                           pin={self.robots[i].name: p["state"] for i, p in self.pre.items()},
                           yigin={it["name"]: it["state"] for it in self.items if it["kind"] == "stack" and it["state"] not in ("field", "bekliyor")},
                           temas={f"{self.robots[i].name}: {n}": t for (i, n), t in sorted(self.touched.items(), key=lambda z: z[1])})
        if self.skills:
            self.result.update(skills=True, ortada=self.ortada, toggle={n: v for n, v in self.toggles.items() if v == TG_SIDE[n]})
        if self.ikili:
            self.result.update(ittifak=sonuc, **self._bonus(sonuc))
        self.ended = True
        return self.result

    def _ittifak_sonucu(self, al):
        """Bir ittifakın AWP'si, puanı ve cezaları."""
        h, g = self.awp_counts(al)
        ben = [i for i in range(len(self.robots)) if self.alliance[i] == al]
        walls = [i for i in ben if self.wall_touch(i)]
        ceza = []
        if al in self.ihlal:
            t, i, neden = self.ihlal[al]
            ceza.append(f"çizgi ihlali ({self.robots[i].name}, t={t}: {neden})")
        ceza += [f"devrilme ({self.robots[i].name}, t={t})" for i, t in self.devrik.items() if i in ben]
        sg1 = [f"başlangıç kuralı ({self.robots[i].name}: {t})" for i, t in self.start_issues if i in ben and not (t == DUVARSIZ and i in self.duvar_serbest)]
        ceza += sg1
        for c in ceza:
            self.log(("CEZA: " if not self.ikili else f"CEZA ({ITTIFAK[al]}): ") + c)
        if self.skills:                                 # AWP yok; ceza varsa neden olarak yazılır
            return dict(awp=False, yarim=sum(self.goal_score(q)[1] for q in self.goals), goal=sum(self.goal_score(q)[1] > 0 for q in self.goals),
                        puan=self.points(al), ceza=ceza, neden=["CEZA: " + c for c in ceza], ihlal=bool(sg1))
        why = []
        if h < self.cfg.awp_halves:
            why.append(f"yarım {h}/{self.cfg.awp_halves}")
        if g < self.cfg.awp_goals:
            why.append(f"goal {g}/{self.cfg.awp_goals}")
        if walls:
            why.append("bitişte duvara temas: " + ", ".join(self.robots[i].name for i in walls))
        why += ["CEZA: " + c for c in ceza]
        if self.kararsiz:
            why = why + ["HATA: fizik hesabı dağıldı, sonuç geçersiz"]
        return dict(awp=not why, yarim=h, goal=g, puan=self.points(al), ceza=ceza, neden=why, ihlal=al in self.ihlal or bool(sg1))

    @staticmethod
    def _bonus(sonuc):
        """Otonom bonusu (SC7, GG13): dict(bonus={ittifak: puan}, kazanan=ittifak | NEUTRAL (berabere) | None (iki taraf da ihlal yaptı))."""
        k, m = sonuc[RED], sonuc[BLUE]
        if k["ihlal"] and m["ihlal"]:
            return dict(bonus={RED: 0, BLUE: 0}, kazanan=None)
        if k["ihlal"] or m["ihlal"]:
            w = BLUE if k["ihlal"] else RED
        elif k["puan"] == m["puan"]:
            return dict(bonus={RED: BONUS // 2, BLUE: BONUS // 2}, kazanan=NEUTRAL)
        else:
            w = RED if k["puan"] > m["puan"] else BLUE
        return dict(bonus={w: BONUS, -w: 0}, kazanan=w)


def _toggle_xml(n, visual):
    """Menteşeli üçgen toggle: gövde çerçevesi x = duvar boyunca (menteşe ekseni), y = sahaya doğru, z = yukarı."""
    wx, wy = TOGGLES[n]
    inward = np.array([-wx, -wy, 0.0])
    up = np.array([0.0, 0.0, 1.0])
    R = np.stack([np.cross(inward, up), inward, up], 1)
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, R.flatten())
    ri = TG_FACE / (2 * math.sqrt(3))                       # iç teğet çember yarıçapı (eksen üçgenin ağırlık merkezinde)
    dis = COLOR[TG_SIDE[n]]
    alt = "B" if dis == "R" else "R"
    faces = ""
    # yüz normalinin açısı (sahaya doğru 0, yukarı 90°): sarı 30° (yukarı ve sahaya), taraf rengi 150° (dışarı), öbürü 270° (aşağı)
    for col, phi in (("Y", math.pi / 6), (dis, 5 * math.pi / 6), (alt, 3 * math.pi / 2)):
        faces += (f'<geom name="tg_{n}_{col}" type="box" size="{TG_LEN / 2:.4f} .002 {TG_FACE / 2:.4f}" '
                  f'pos="0 {ri * math.cos(phi):.5f} {ri * math.sin(phi):.5f}" euler="{phi:.5f} 0 0" '
                  f'mass=".12" rgba="{RGBA[col]}" contype="0" conaffinity="{sum(8 << k for k in range(6))}" friction=".3"/>')
    return (f'<body name="tg_{n}" pos="{fmt([wx * TG_AXLE[0], wy * TG_AXLE[0], TG_AXLE[1]])}" quat="{fmt(q)}">'
            f'<joint name="tg_{n}" type="hinge" axis="1 0 0" damping=".01" armature=".0005"/>{faces}</body>')


def _stacks(lay, tum_saha=False):
    """Sahadaki serbest bardak + pin yığınları (vex3d/model.py _pieces ile aynı seçim: kırmızının erişebildiği yığınlar serbest)."""
    items = lay["items"]
    cups = [c for c in items if c["kind"] == "cup"]
    out = []
    for p in (x for x in items if x["kind"] == "pin"):
        pp = np.array(p["pos"])
        if any(np.hypot(gx - pp[0], gy - pp[1]) < .02 for gx, gy, _ in lay["goals"]):
            continue
        cup = next((c for c in cups if np.hypot(*(np.array(c["pos"][:2]) - pp[:2])) < .012), None)
        if cup is None:
            continue
        cp = np.array(cup["pos"])
        if not (max(abs(cp[0]), abs(cp[1])) < 1.6 and (tum_saha or cp[0] + cp[1] < 0.3)):
            continue
        up = 0 if p["axis"][2] > 0 else 1
        cu = 0 if cup["axis"][2] > 0 else 1
        out.append(dict(name=f"stack{p['id']}", kind="stack", owner=None, halves=[p["halves"][up], p["halves"][1 - up]],
                        grip=np.array([0.0, 0.0, pp[2] - cp[2] - .001]), cup_up=cup["halves"][cu], cup_down=cup["halves"][1 - cu]))
    return out


def _yatan_pinler(lay):
    """Yerde yan yatan tek pinler (dört yıldız kümesi): AXON'un arka rulosuyla alınabilir."""
    return [dict(name=f"pin{p['id']}", kind="pin", owner=None, halves=list(p["halves"]), grip=np.zeros(3))
            for p in lay["items"] if p["kind"] == "pin" and abs(p["axis"][2]) < .5]


def _layout():
    import json
    import os
    from vex3d.model import ASSETS
    return json.load(open(os.path.join(ASSETS, "layout.json")))
