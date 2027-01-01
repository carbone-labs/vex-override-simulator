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
import difflib
import enum
import math
import re
import sys
import threading
import types

from . import api
from .api import Blocker, VexError
from .guvenlik import MODULLER, GuvenlikHatasi, derle, koru, modul, sade, yerlesikler
from .interp import CppError, _anlasilir

DOSYA = "<robot>"
SATIR_DILIMI = 400          # beklemeden bu kadar satır çalışınca sıra simülasyona geçer (bir tik)


class _Dur(BaseException):
    """Program durduruldu (iş parçacığını bitirir; kullanıcı kodunun except Exception'ı yakalamaz)."""


# ----------------------------------------------------------------------------- VEX Python adları
def _camel(name):
    parts = name.split("_")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


class _Sar:
    """C++ API nesnesini Python adlarıyla sarar: drive_for -> driveFor; bekleten komutlarda programı bekletir."""

    def __init__(self, prog, obj, ad):
        for k, v in (("__p", prog), ("__o", obj), ("__ad", ad)):        # çift alt çizgili ada robot kodundan ulaşılamaz (guvenlik.py)
            object.__setattr__(self, k, v)

    def __getattr__(self, name):
        o, prog = _ic(self), _ic(self, "__p")
        hedef = _OZEL.get(name) or _camel(name)
        if hedef.startswith("_") or not hasattr(o, hedef) or not (callable(getattr(o, hedef)) or isinstance(getattr(o, hedef), (bool, int, float, str))):
            raise AttributeError(f"'{_ic(self, '__ad')}' object has no attribute '{name}'")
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
                prog._engelle(r)
                return None
            return sade(r)
        return cagir


_OZEL = {"is_done": "isDone", "is_spinning": "isSpinning", "is_moving": "isMoving", "is_calibrating": "isCalibrating",
         "set_turn_constant": "setTurnConstant", "set_turn_threshold": "setTurnThreshold", "set_max_torque": "setMaxTorque"}


def _ic(s, ad="__o"):
    return object.__getattribute__(s, ad)


def _ac(x):
    return _ic(x) if type(x) is _Sar else x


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
            self.screen = sar(b.Screen, "Screen")
            self.timer = _Timer(b.Timer)
            self.three_wire_port = _Ports()
            self.battery = _Sabitler(capacity=lambda *a: 100, voltage=lambda *a: 12.8)

    class _Timer:
        def __init__(self, t):
            setattr(self, "__t", t)

        def time(self, units=api.msec):
            return sade(getattr(self, "__t").time(units))

        def value(self):
            return sade(getattr(self, "__t").time(api.seconds))

        def clear(self):
            getattr(self, "__t").clear()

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

    def Thread(f, args=()):
        return P.gorev_ac(f, args if isinstance(args, tuple) else (args,))

    def sensor(sinif):
        return lambda port=None, *a: sar(sinif(ctx, port, *a), sinif.__name__)

    def wait(t, units=api.msec):
        end = ctx.now() + api._ms(t, units)
        P._engelle(Blocker(lambda: ctx.now() >= end - 1e-9, f"wait {t} {units}"))

    a = api
    renk = _Sabitler(**{k.upper(): k for k in api.RENKLER})
    ns = dict(
        Rotation=sensor(a.Rotation), Distance=sensor(a.Distance), Optical=sensor(a.Optical), Limit=sensor(a.Limit), Bumper=sensor(a.Limit), Encoder=sensor(a.Encoder),
        Potentiometer=sensor(a.Potentiometer), PotentiometerV2=sensor(a.Potentiometer), Line=sensor(a.Line), Color=renk,
        LedStateType=_Sabitler(ON=True, OFF=False), FontType=_Sabitler(**{f.upper(): f for f in api.YAZI_TIPLERI}),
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
    DILIM = SATIR_DILIMI

    def __init__(self, path, ctx, source=None):
        self.path, self.ctx = path, ctx
        self.source = source if source is not None else open(path, encoding="utf8").read()
        self._kur()
        try:
            self.kod = derle(self.source, DOSYA)
        except SyntaxError as e:
            raise CppError(e.lineno or 1, _sozdizimi_tr(e)) from None
        except GuvenlikHatasi as e:
            raise CppError(e.satir, str(e)) from None
        vex = types.ModuleType("vex")
        vex.__dict__.update(ad_alani(ctx, self))
        self.g = {"__name__": "__main__", "__builtins__": _yerlesik(vex, ctx)}

    def _kur(self):
        """Yürütme durumu (Python ve C++ programlarında ortak)."""
        self.current_line, self.status, self.done, self.error = None, "", False, None
        self.oto_fonk = None
        self._anlik = True                  # en üst düzey: maç öncesi, beklemeler anında geçer
        self._dur = False
        self._sayac = 0
        self._ana = self._su = _Akis()      # _su: o an çalışan akış (hep tek akış çalışır)
        self._gorevler = []                 # Thread / task ile başlatılan akışlar

    # --- program iş parçacığı tarafı
    def _satir_no(self, frame):
        return frame.f_lineno

    def _iz(self, frame, event, arg):
        if frame.f_code.co_filename != DOSYA:
            return None
        if event == "line":
            ln = self._satir_no(frame)
            if ln:
                self._su.satir = ln
                if self._su is self._ana:
                    self.current_line = ln
            self._sayac += 1
            if self._sayac >= (self.DILIM if self._su.bos < 100 else 40):        # beklemesiz döngü simülasyonu yavaşlatmasın
                if self._anlik and self._su is self._ana:
                    if self._sayac >= 200000:
                        raise CppError(self.current_line or 1, "maç öncesi kod bitmiyor (sonsuz döngü?); bekleyen döngüleri autonomous() içine alın")
                else:
                    self._su.bos += 1
                    if self._su.bos == 100:           # 1 saniyedir hiç beklemeden dönüyor: gerçek beyinde de öbür işleri aç bırakır
                        self.ctx.warn(f"satır {ln or '?'}: döngüde bekleme yok; döngünün içine wait(10, msec) ekleyin")
                    self._birak()
        return self._iz

    def _birak(self):
        """Sırayı simülasyona bırak, bir sonraki tiki bekle."""
        self._sayac = 0
        a = self._su
        a.dondu.set()
        a.sira.wait()
        a.sira.clear()
        if self._dur or a.dur:
            raise _Dur()

    def _engelle(self, b):
        a = self._su
        if self._anlik and a is self._ana:
            return
        if a is self._ana:
            self.status = b.desc
        a.bos = 0
        while not b.done():
            a.bekleyen = b                # simülasyon tarafı bitişi kendisi denetler; bitene dek bu iş parçacığını uyandırmaz
            self._birak()

    def _basla_bekle(self, a):
        a.sira.wait()
        a.sira.clear()
        if self._dur or a.dur:
            raise _Dur()

    def _govde(self):
        exec(self.kod, self.g)
        self._anlik = False
        f = self.oto_fonk or self.g.get("autonomous")
        if not callable(f):
            raise CppError(1, "autonomous fonksiyonu yok (def autonomous(): ... ya da Competition(driver_control, autonomous))")
        self.status = "autonomous() başladı"
        self._birak()                     # maç öncesi bitti; ilk tikte otonom başlar
        f()
        self.status = "autonomous() bitti"

    def _hata(self, e, a):
        """Kullanıcı kodunun hatası -> error, status."""
        if isinstance(e, CppError):
            self.error = str(e)
        else:
            line = _satir(e) or a.satir or 1
            self.error = f"satır {line}: {_hata_tr(e, self.source, line, self.g)}"
        self.status = f"HATA {self.error}"

    def _calis(self, a, is_):
        e = None
        try:
            with koru():
                sys.settrace(self._iz)
                try:
                    self._basla_bekle(a)
                    is_()
                finally:
                    sys.settrace(None)
        except _Dur:
            pass
        except BaseException as x:                           # noqa: BLE001 - kullanıcı kodunun her hatası raporlanır
            e = x
        try:
            if e is not None:
                self._hata(e, a)
        except Exception:                                    # hata iletisi hazırlanamadı: yine de sessiz kalma
            self.error = f"satır {a.satir or 1}: {type(e).__name__}: {e}"
            self.status = f"HATA {self.error}"
        finally:
            a.bitti = True
            if a is self._ana:
                self.done = True
                self.current_line = None
            a.dondu.set()

    def gorev_ac(self, f, args=()):
        """Thread(f) / task(f): ana programla sırayla çalışan ikinci akış. İlk adımını bir sonraki tikte atar."""
        if not callable(f):
            raise VexError("Thread / task bir fonksiyon ister")
        if len(self._gorevler) >= 32:
            raise VexError("çok fazla görev (thread) açıldı; döngü içinde açılıyor olabilir")
        a = _Akis()
        a.th = threading.Thread(target=self._calis, args=(a, lambda: f(*args)), daemon=True, name="vex-gorev")
        a.th.start()
        self._gorevler.append(a)
        return Gorev(self, a)

    # --- simülasyon tarafı
    def _adim(self, a):
        b = a.bekleyen
        if b is not None:
            if not b.done():
                return                      # komut sürüyor: iş parçacığına geçmeye gerek yok (hız)
            a.bekleyen = None
        self._su, self._sayac = a, 0
        a.dondu.clear()
        a.sira.set()
        if not a.dondu.wait(10.0):
            self._dur = True
            self.done, self.error = True, "program yanıt vermiyor (10 s)"

    def start(self):
        a = self._ana
        a.th = threading.Thread(target=self._calis, args=(a, self._govde), daemon=True, name="vex-python")
        a.th.start()
        self._adim(a)                     # en üst düzey (anında) + otonom başında dur
        if self.error and "satır" in self.error:
            m = re.match(r"satır (\d+): (.*)", self.error)
            raise CppError(int(m[1]), m[2])
        self.current_line, self.status = None, "hazır (maç öncesi kod bitti)"

    def tick(self):
        if self.error:
            return
        if not self.done:
            self._adim(self._ana)
        for a in self._gorevler:             # otonom fonksiyonu bitse de görevler sürer (V5'teki gibi)
            if not a.bitti and not self.error:
                self._adim(a)
        if len(self._gorevler) > 8:
            self._gorevler = [a for a in self._gorevler if not a.bitti]
        if self.error:
            self.done = True
            self.ctx.match.log(f"r{self.ctx.idx} PROGRAM HATASI: {self.error}")

    def stop(self):
        self._dur = True
        L = [a for a in (self._ana, *self._gorevler) if a.th is not None and a.th.is_alive() and not a.bitti]
        for a in L:
            a.sira.set()
        for a in L:
            a.th.join(2.0)
        self.done = True


class _Akis:
    """Programın bir akışı: ana program ya da bir görev. Simülasyonla kilit adımlı çalışır."""

    def __init__(self):
        self.sira, self.dondu = threading.Event(), threading.Event()      # simülasyon -> program: devam et; program -> simülasyon: bıraktım
        self.bekleyen, self.bitti, self.dur, self.satir, self.th = None, False, False, None, None
        self.bos = 0                                                      # bekleme görmeden geçen tik sayısı


class Gorev:
    """Kodun elindeki thread / task nesnesi."""

    def __init__(self, prog, a):
        setattr(self, "__p", prog)
        setattr(self, "__a", a)

    def join(self, *_):
        a = getattr(self, "__a")
        getattr(self, "__p")._engelle(Blocker(lambda: a.bitti, "thread bekleniyor"))

    def stop(self):
        a, p = getattr(self, "__a"), getattr(self, "__p")
        a.dur = True
        if p._su is a:
            raise _Dur()
        a.bitti = True
        a.sira.set()

    interrupt = suspend = stop

    def joinable(self):
        return not getattr(self, "__a").bitti

    def detach(self):
        pass

    def setPriority(self, *_):
        pass

    set_priority = setPriority

    def resume(self):
        pass


# ----------------------------------------------------------------------------- yardımcılar
def _zaman(ctx, vex):
    """time modülü: saat simülasyonun saatidir."""
    bekle = lambda bolen: lambda t=0: vex.wait(t / bolen, "seconds")
    ms = lambda: int(ctx.now() * 1000)
    return _Sabitler(sleep=bekle(1), sleep_ms=bekle(1000), sleep_us=bekle(1e6), time=ctx.now, monotonic=ctx.now, perf_counter=ctx.now, ticks_ms=ms,
                     ticks_us=lambda: int(ctx.now() * 1e6), ticks_diff=lambda a, b: a - b, ticks_add=lambda a, b: a + b)


def _enum():
    return _Sabitler(Enum=enum.Enum, IntEnum=enum.IntEnum, auto=enum.auto)


def _yerlesik(vex, ctx):
    b = yerlesikler()
    M = dict({a: modul(a) for a in MODULLER}, vex=vex, time=_zaman(ctx, vex), sys=_Sabitler(version="3.8", implementation=_Sabitler(name="micropython")), enum=_enum())
    M["urandom"] = M["random"]

    def imp(name, globals=None, locals=None, fromlist=(), level=0):
        if name in M and not level:
            return M[name]
        raise ImportError(f"'{name}' modülü simülasyonda yok (izinli: vex, {', '.join(a for a in sorted(M) if a != 'vex')})")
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
            obj = ns.get(v[1])
            if isinstance(obj, _Sar):
                adlar = [re.sub(r"([A-Z])", r"_\1", a).lower() for a in dir(_ic(obj)) if not a.startswith("_")]
            else:
                adlar = [a for a in dir(obj) if not a.startswith("_")]
            oneri = difflib.get_close_matches(m[1], adlar, 1)
            return f"'{v[1]}' için '{m[1]}' diye bir komut yok" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else "")
    return _anlasilir(e, text, ns)
