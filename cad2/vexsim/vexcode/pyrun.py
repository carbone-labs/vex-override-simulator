"""VEXcode V5 Python programlarını simülasyonda çalıştırma.

Kod gerçek Python olarak çalışır (tam dil: for, listeler, fonksiyonlar, sınıflar...). VEX kütüphanesi (`from vex import *`)
simüle V5 aygıtlarına bağlıdır: Motor, MotorGroup, SmartDrive, Inertial, DigitalOut, Pneumatics, Brain, Competition...

Zamanlama: program ayrı bir iş parçacığında, simülasyonla adım adım (kilit adımı) çalışır. Bekleten komutlar
(wait, drive_for, spin_for... wait=True) komut bitene dek her 10 ms'lik tikte sırayı simülasyona bırakır.
Beklemeden dönen döngüler de belirli sayıda satırda bir sırayı bırakır (V5'teki görev zamanlayıcısı gibi), böylece
sonsuz döngü simülasyonu kilitlemez. Çalışan satır sys.settrace ile izlenir.

Kodun en üst düzeyi (aygıt tanımları, kalibrasyon) maç öncesi anında çalışır; sonra autonomous() çağrılır
(Competition(driver, autonomous) ile verilen ya da 'autonomous' adlı fonksiyon).
"""
import builtins
import math
import re
import sys
import threading
import types

from . import api
from .api import Blocker, VexError
from .interp import CppError

DOSYA = "<robot>"
SATIR_DILIMI = 400          # beklemeden bu kadar satır çalışınca sıra simülasyona geçer (bir tik)
IZINLI_MODUL = {"math", "random"}


class _Dur(BaseException):
    """Program durduruldu (iş parçacığını bitirir; kullanıcı kodunun except Exception'ı yakalamaz)."""


# ----------------------------------------------------------------------------- VEX Python adları
def _camel(name):
    parts = name.split("_")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


class _Sar:
    """C++ API nesnesini Python adlarıyla sarar: drive_for -> driveFor; bekleten komutlarda programı bekletir."""

    def __init__(self, prog, obj, ad):
        object.__setattr__(self, "_p", prog)
        object.__setattr__(self, "_o", obj)
        object.__setattr__(self, "_ad", ad)

    def __getattr__(self, name):
        o = self._o
        hedef = _OZEL.get(name) or _camel(name)
        if not hasattr(o, hedef):
            raise AttributeError(f"'{self._ad}' object has no attribute '{name}'")
        f = getattr(o, hedef)
        if not callable(f):
            return f

        def cagir(*a, **k):
            a = list(a)
            if "units" in k:                      # VEX Python sırası: (..., units, velocity, units_v, wait)
                a.append(k.pop("units"))
            if "velocity" in k:
                a += [k.pop("velocity"), k.pop("units_v", api.percent)]
            bekle = k.pop("wait", True)
            if k:
                raise TypeError(f"{name}(): bilinmeyen argüman(lar): {', '.join(k)}")
            if bekle is False:
                a.append(False)
            r = f(*[_ac(x) for x in a])
            if isinstance(r, Blocker):
                self._p._engelle(r)
                return None
            return r
        return cagir


_OZEL = {"is_done": "isDone", "is_spinning": "isSpinning", "is_moving": "isMoving", "is_calibrating": "isCalibrating",
         "set_turn_constant": "setTurnConstant", "set_turn_threshold": "setTurnThreshold", "set_max_torque": "setMaxTorque"}


def _ac(x):
    return x._o if isinstance(x, _Sar) else x


class _Sabitler:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def ad_alani(ctx, prog):
    """`from vex import *` ile gelen adlar."""
    P = prog

    def sar(o, ad):
        return _Sar(P, o, ad)

    class Brain:
        def __init__(self):
            b = api.Brain(ctx)
            self._b = b
            self.screen = sar(b.Screen, "Screen")
            self.timer = _Timer(b.Timer)
            self.three_wire_port = _Ports()
            self.battery = _Sabitler(capacity=lambda *a: 100, voltage=lambda *a: 12.8)

    class _Timer:
        def __init__(self, t):
            self._t = t

        def time(self, units=api.msec):
            return self._t.time(units)

        def value(self):
            return self._t.time(api.seconds)

        def clear(self):
            self._t.clear()

        reset = clear

    class _Ports:
        def __getattr__(self, n):
            if len(n) == 1 and n.upper() in "ABCDEFGH":
                return n.upper()
            raise AttributeError(n)

    def Motor(port, *a):
        return sar(api.Motor(ctx, port, *[_ac(x) for x in a]), "Motor")

    def MotorGroup(*m):
        return sar(api.MotorGroup(ctx, *[_ac(x) for x in m]), "MotorGroup")

    def Inertial(port=None, *a):
        return sar(api.Inertial(ctx, port), "Inertial")

    def Gps(port, *a):
        return sar(api.Gps(ctx, port, *a), "Gps")

    def SmartDrive(lg, rg, gyro=None, wheel_travel=319.19, track_width=320, wheel_base=40, units=api.mm, external_gear_ratio=1.0):
        return sar(api.SmartDrive(ctx, _ac(lg), _ac(rg), _ac(gyro), wheel_travel, track_width, wheel_base, units, external_gear_ratio),
                   "SmartDrive")

    def DriveTrain(lg, rg, *olculer):
        return SmartDrive(lg, rg, None, *olculer)

    def DigitalOut(port):
        return sar(api.DigitalOut(ctx, port), "DigitalOut")

    def Pneumatics(port):
        return sar(api.Pneumatics(ctx, port), "Pneumatics")

    class Competition:
        def __init__(self, driver=None, autonomous=None):
            P.oto_fonk = autonomous

        def is_autonomous(self):
            return True

        def is_enabled(self):
            return ctx.enabled

    class Controller:
        def __init__(self, *a):
            pass

        def __getattr__(self, n):
            return _Sabitler(position=lambda *a: 0, pressing=lambda *a: False, pressed=lambda *a: None,
                             released=lambda *a: None, changed=lambda *a: None, print=lambda *a: None)

    class Thread:
        def __init__(self, f, *a):
            raise VexError("Thread bu simülasyonda henüz desteklenmiyor")

    def wait(t, units=api.msec):
        end = ctx.now() + api._ms(t, units)
        P._engelle(Blocker(lambda: ctx.now() >= end - 1e-9, f"wait {t} {units}"))

    a = api
    ns = dict(
        Brain=Brain, Motor=Motor, MotorGroup=MotorGroup, Inertial=Inertial, Gps=Gps, SmartDrive=SmartDrive, DriveTrain=DriveTrain, DigitalOut=DigitalOut,
        Pneumatics=Pneumatics, Competition=Competition, Controller=Controller, Thread=Thread, wait=wait, sleep=wait,
        Ports=_Sabitler(**{f"PORT{i}": i for i in range(1, 22)}),
        GearSetting=_Sabitler(RATIO_36_1=a.ratio36_1, RATIO_18_1=a.ratio18_1, RATIO_6_1=a.ratio6_1),
        DirectionType=_Sabitler(FORWARD=a.forward, REVERSE=a.reverse), TurnType=_Sabitler(LEFT=a.left, RIGHT=a.right),
        VelocityUnits=_Sabitler(PERCENT=a.percent, RPM=a.rpm, DPS=a.dps), RotationUnits=_Sabitler(DEG=a.degrees, REV=a.turns),
        DistanceUnits=_Sabitler(MM=a.mm, IN=a.inches, CM=a.cm), TimeUnits=_Sabitler(MSEC=a.msec, SECONDS=a.seconds, SEC=a.seconds),
        BrakeType=_Sabitler(BRAKE=a.brake, COAST=a.coast, HOLD=a.hold), ControllerType=_Sabitler(PRIMARY="primary", PARTNER="partner"),
        FORWARD=a.forward, REVERSE=a.reverse, LEFT=a.left, RIGHT=a.right, PERCENT=a.percent, RPM=a.rpm, DPS=a.dps,
        AxisType=_Sabitler(XAXIS=a.xaxis, YAXIS=a.yaxis, ZAXIS=a.zaxis), OrientationType=_Sabitler(ROLL=a.roll, PITCH=a.pitch, YAW=a.yaw),
        VOLT="volt", DEGREES=a.degrees, TURNS=a.turns, MM=a.mm, INCHES=a.inches, CM=a.cm, MSEC=a.msec, SECONDS=a.seconds,
        BRAKE=a.brake, COAST=a.coast, HOLD=a.hold, PRIMARY="primary", PARTNER="partner",
    )
    return ns


# ----------------------------------------------------------------------------- program
class PyProgram:
    """Bir robotun Python programı. Program (C++) ile aynı arayüz: start(), tick(), stop(), current_line, status, done, error."""

    def __init__(self, path, ctx, source=None):
        self.path, self.ctx = path, ctx
        self.source = source if source is not None else open(path, encoding="utf8").read()
        self.current_line, self.status, self.done, self.error = None, "", False, None
        self.oto_fonk = None
        self._anlik = True                  # en üst düzey: maç öncesi, beklemeler anında geçer
        self._dur = False
        self._sira = threading.Event()      # simülasyon -> program: devam et
        self._dondu = threading.Event()     # program -> simülasyon: sırayı bıraktım
        self._sayac = 0
        self._th = None
        self._bekleyen = None
        try:
            self.kod = compile(self.source, DOSYA, "exec")
        except SyntaxError as e:
            raise CppError(e.lineno or 1, _sozdizimi_tr(e)) from None
        vex = types.ModuleType("vex")
        vex.__dict__.update(ad_alani(ctx, self))
        self.g = {"__name__": "__main__", "__builtins__": _yerlesik(vex, ctx)}

    # --- program iş parçacığı tarafı
    def _iz(self, frame, event, arg):
        if frame.f_code.co_filename != DOSYA:
            return None
        if event == "line":
            self.current_line = frame.f_lineno
            self._sayac += 1
            if self._sayac >= SATIR_DILIMI:
                if self._anlik:
                    if self._sayac >= 200000:
                        raise CppError(frame.f_lineno, "maç öncesi kod bitmiyor (sonsuz döngü?); bekleyen döngüleri autonomous() içine alın")
                else:
                    self._birak()
        return self._iz

    def _birak(self):
        """Sırayı simülasyona bırak, bir sonraki tiki bekle."""
        self._sayac = 0
        self._dondu.set()
        self._sira.wait()
        self._sira.clear()
        if self._dur:
            raise _Dur()

    def _engelle(self, b):
        if self._anlik:
            return
        self.status = b.desc
        while not b.done():
            self._bekleyen = b            # simülasyon tarafı bitişi kendisi denetler; bitene dek bu iş parçacığını uyandırmaz
            self._birak()

    def _calis(self):
        sys.settrace(self._iz)
        try:
            self._sira.wait()
            self._sira.clear()
            exec(self.kod, self.g)
            self._anlik = False
            f = self.oto_fonk or self.g.get("autonomous")
            if not callable(f):
                raise CppError(1, "autonomous fonksiyonu yok (def autonomous(): ... ya da Competition(driver_control, autonomous))")
            self.status = "autonomous() başladı"
            self._birak()                     # maç öncesi bitti; ilk tikte otonom başlar
            f()
            self.status = "autonomous() bitti"
        except _Dur:
            pass
        except CppError as e:
            self.error, self.status = str(e), f"HATA {e}"
        except BaseException as e:                       # noqa: BLE001 - kullanıcı kodunun her hatası raporlanır
            line = _satir(e) or self.current_line or 1
            msg = _hata_tr(e, self.source, line, self.g)
            self.error, self.status = f"satır {line}: {msg}", f"HATA satır {line}: {msg}"
        finally:
            sys.settrace(None)
            self.done = True
            self.current_line = None
            self._dondu.set()

    # --- simülasyon tarafı
    def _adim(self):
        b = self._bekleyen
        if b is not None:
            if not b.done():
                return                      # komut sürüyor: iş parçacığına geçmeye gerek yok (hız)
            self._bekleyen = None
        self._dondu.clear()
        self._sira.set()
        if not self._dondu.wait(10.0):
            self._dur = True
            self.done, self.error = True, "program yanıt vermiyor (10 s)"

    def start(self):
        self._th = threading.Thread(target=self._calis, daemon=True, name="vex-python")
        self._th.start()
        self._adim()                     # en üst düzey (anında) + otonom başında dur
        if self.error and "satır" in self.error:
            m = re.match(r"satır (\d+): (.*)", self.error)
            raise CppError(int(m[1]), m[2])
        self.current_line, self.status = None, "hazır (maç öncesi kod bitti)"

    def tick(self):
        if self.done:
            return
        self._adim()
        if self.error:
            self.ctx.match.log(f"r{self.ctx.idx} PROGRAM HATASI: {self.error}")

    def stop(self):
        if self._th is not None and self._th.is_alive() and not self.done:
            self._dur = True
            self._sira.set()
            self._th.join(2.0)
        self.done = True


# ----------------------------------------------------------------------------- yardımcılar
def _yerlesik(vex, ctx):
    b = dict(builtins.__dict__)
    gercek_import = builtins.__import__

    def imp(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "vex":
            return vex
        if name.split(".")[0] in IZINLI_MODUL:
            return gercek_import(name, globals, locals, fromlist, level)
        raise ImportError(f"'{name}' modülü simülasyonda yok (izinli: vex, {', '.join(sorted(IZINLI_MODUL))})")
    b["__import__"] = imp
    b["print"] = lambda *a, sep=" ", **k: ctx.screen.append(sep.join(map(str, a)))      # konsol çıktısı robot ekranı listesine
    b["input"] = None
    b["open"] = None
    return b


def _satir(e):
    tb, line = e.__traceback__, None
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == DOSYA:
            line = tb.tb_lineno
        tb = tb.tb_next
    return line


def _sozdizimi_tr(e):
    msg = e.msg or "sözdizimi hatası"
    tr = [("invalid syntax", "sözdizimi hatası"), ("expected ':'", "':' eksik"), ("unexpected indent", "beklenmeyen girinti"),
          ("expected an indented block", "girintili blok bekleniyordu"), ("unindent does not match", "girinti uyuşmuyor"),
          ("was never closed", "kapatılmamış parantez"), ("unmatched", "eşi olmayan parantez"), ("Perhaps you forgot a comma", "virgül eksik olabilir"),
          ("unterminated string", "kapatılmamış metin (tırnak)"), ("inconsistent use of tabs", "sekme ve boşluk karışık")]
    for en, t in tr:
        if en in msg:
            return t
    return f"sözdizimi hatası ({msg})"


def _hata_tr(e, source, line, ns):
    from .interp import _anlasilir
    lines = source.splitlines()
    text = lines[line - 1] if 0 < line <= len(lines) else ""
    if isinstance(e, VexError):
        return str(e)
    if isinstance(e, RecursionError):
        return "fonksiyon kendini bitmeden çağırıyor (özyineleme sınırı)"
    if isinstance(e, ImportError):
        return str(e)
    if isinstance(e, AttributeError):
        m = re.search(r"has no attribute '(\w+)'", str(e))
        v = m and re.search(rf"(\w+)\s*\.\s*{m[1]}\b", text)
        if v:
            import difflib
            obj = ns.get(v[1])
            if isinstance(obj, _Sar):
                adlar = [re.sub(r"([A-Z])", r"_\1", a).lower() for a in dir(obj._o) if not a.startswith("_")]
            else:
                adlar = [a for a in dir(obj) if not a.startswith("_")]
            oneri = difflib.get_close_matches(m[1], adlar, 1)
            return f"'{v[1]}' için '{m[1]}' diye bir komut yok" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else "")
    return _anlasilir(e, text, ns)
