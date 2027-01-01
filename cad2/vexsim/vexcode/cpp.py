"""VEXcode V5 C++ programlarını simülasyonda çalıştırma: C++ -> Python çevirmeni.

Kod gerçek bir ayrıştırıcıyla (sözcük çözümleyici + özyinelemeli iniş) okunur. Derleme anında (çalıştırmadan önce)
denetlenenler:
  - sözdizimi: eksik ';', ')', '}', yanlış anahtar sözcük...
  - tanımsız adlar (yakın ad önerisiyle), aynı kapsamda iki kez tanımlama,
  - kullanıcı fonksiyonlarına verilen argüman sayısı,
  - cihazlarda olmayan komutlar (ör. Motor.spinFr -> spinFor önerisi).
Program Python'a çevrilir ve VEXcode Python yürütücüsünün (pyrun.PyProgram) kilit adımlı iş parçacığında çalışır:
çalışan satır, bekleyen komutlar, sonsuz döngü koruması ve hata iletileri ortaktır.

Dil desteği (otonom için gerekenler):
  değişkenler (int/double/float/bool/long/char/auto/std::string, const/static), diziler ({...} ilk değer, çok boyutlu),
  enum, #define sabitleri ve basit makrolar, fonksiyonlar (değer döndüren, parametreli, özyinelemeli),
  if/else, while, do-while, for, switch/case/default, break, continue, return, ?:, tür dönüşümleri ((int)x,
  static_cast<int>(x)), tüm aritmetik/karşılaştırma/mantık/bit işleçleri, ++/--, +=/-=/..., waitUntil, repeat,
  C++ tamsayı bölmesi ve kalanı (sıfıra doğru), int'e atamada kesme, math fonksiyonları, printf,
  struct / class (kurucu, başlatma listesi, tek üst sınıf, statik üye, gövdesi dışarıda yazılan yöntem), enum class,
  aynı adlı fonksiyonlar (argüman sayısı ve türüyle seçilir), lambda, std::vector / std::array, aralıklı for,
  nesne işaretçileri (Foo*, motor*, new, ->), thread / task / mutex, static yerel değişken.
Desteklenmeyenler açık hata verir: sayı işaretçisi (double*), şablon tanımı, operator, try/catch, cout, birden çok üst sınıf.
"""
import difflib
import builtins
import math
import random
import re

from . import api
from .api import Blocker, VexError
from .interp import CppError, strip_comments
from .guvenlik import GuvenlikHatasi, ad_uygun, derle
from .pyrun import Gorev, PyProgram, _hata_tr, _satir

DOSYA = "<robot>"
SATIR_DILIMI = 5000     # C++ hızlıdır: beklemeden bu kadar satır çalışınca sıra simülasyona geçer (bir 10 ms'lik tik)

INT_WORDS = {"int", "long", "short", "unsigned", "signed", "char", "size_t", "uint8_t", "uint16_t", "uint32_t", "uint64_t",
             "int8_t", "int16_t", "int32_t", "int64_t"}
BASE_WORDS = INT_WORDS | {"double", "float", "bool", "void", "auto", "string"}
QUALIFIERS = {"const", "static", "volatile", "constexpr", "inline", "extern"}
DEV_TYPES = {"motor": api.Motor, "motor_group": api.Motor, "inertial": api.Inertial, "gps": api.Gps, "smartdrive": api.SmartDrive,
             "drivetrain": api.SmartDrive, "digital_out": api.DigitalOut, "pneumatics": api.Pneumatics,
             "brain": None, "competition": None, "controller": None, "timer": api._Timer, "thread": Gorev, "task": Gorev, "mutex": api.Mutex,
             "rotation": api.Rotation, "distance": api.Distance, "optical": api.Optical, "limit": api.Limit, "bumper": api.Limit,
             "encoder": api.Encoder, "potV2": api.Potentiometer, "pot": api.Potentiometer, "line": api.Line}
BEN = "__v_ben"                                  # yöntemlerdeki 'this'
NAMESPACES = {"vex", "std", "directionType", "rotationUnits", "distanceUnits", "velocityUnits", "percentUnits", "timeUnits",
              "brakeType", "turnType", "gearSetting", "voltageUnits", "currentUnits", "torqueUnits", "temperatureUnits",
              "analogUnits", "fontType", "color", "ledState", "axisType", "orientationType", "controllerType", "powerUnits"}
VEX_ENUM_TYPES = NAMESPACES - {"vex", "std"}     # parametre/değişken türü olarak da yazılabilir (directionType yon)
UNSUPPORTED = {"template": "şablon (template)", "union": "union", "goto": "goto", "sizeof": "sizeof", "namespace": "namespace",
               "try": "try/catch", "throw": "throw", "operator": "operator", "cout": "std::cout (Brain.Screen.print kullanın)"}
PY_RESERVED = {"and", "as", "assert", "async", "await", "class", "def", "del", "elif", "except", "finally", "from", "global",
               "import", "in", "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "with", "yield", "None", "True",
               "False", "print", "math", "random"}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="}
BINPREC = {"||": 1, "&&": 2, "|": 3, "^": 4, "&": 5, "==": 6, "!=": 6, "<": 7, ">": 7, "<=": 7, ">=": 7,
           "<<": 8, ">>": 8, "+": 9, "-": 9, "*": 10, "/": 10, "%": 10}
OPS = sorted(["<<=", ">>=", "->", "::", "++", "--", "<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "+=", "-=", "*=", "/=",
              "%=", "&=", "|=", "^=", "+", "-", "*", "/", "%", "<", ">", "=", "!", "~", "&", "|", "^", "?", ":", ";", ",",
              ".", "(", ")", "[", "]", "{", "}"], key=len, reverse=True)
TOKRE = re.compile(r"""
    (?P<ws>[ \t\r\n]+)
  | (?P<num>0[xX][0-9a-fA-F]+[uUlL]*|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[fFlLuU]*)
  | (?P<str>"(?:\\.|[^"\\\n])*")
  | (?P<chr>'(?:\\.|[^'\\\n])')
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>""" + "|".join(re.escape(o) for o in OPS) + ")", re.X)


class Tok:
    __slots__ = ("k", "v", "line")

    def __init__(self, k, v, line):
        self.k, self.v, self.line = k, v, line

    def __repr__(self):
        return f"{self.k}:{self.v}@{self.line}"


# ============================================================================= sözcükler + önişlemci
def lex(text, first_line=1):
    out, i, line = [], 0, first_line
    while i < len(text):
        m = TOKRE.match(text, i)
        if not m:
            raise CppError(line, f"anlaşılmayan karakter '{text[i]}'")
        k = m.lastgroup
        v = m.group()
        if k != "ws":
            out.append(Tok(k, v, line))
        line += v.count("\n")
        i = m.end()
    return out


def preprocess(src):
    """Yorumları sil, #include/#pragma'yı atla, #define'ları topla, makroları aç. -> belirteç listesi"""
    text = strip_comments(src)
    lines = text.split("\n")
    macros = {}
    body = []
    k = 0
    while k < len(lines):
        s = lines[k].strip()
        n0 = k
        if s.startswith("#"):
            while s.endswith("\\") and k + 1 < len(lines):            # satır devamı
                k += 1
                s = s[:-1] + " " + lines[k].strip()
            m = re.match(r"#\s*define\s+([A-Za-z_]\w*)(\(([^)]*)\))?\s*(.*)", s)
            if m:
                params = [p.strip() for p in m[3].split(",")] if m[2] is not None and m[3].strip() else ([] if m[2] else None)
                macros[m[1]] = (params, lex(m[4], n0 + 1), n0 + 1)
            elif not re.match(r"#\s*(include|pragma|ifndef|ifdef|endif|if|else|elif|undef|error|warning)\b", s):
                raise CppError(n0 + 1, f"önişlemci komutu anlaşılmadı: {s[:40]}")
            body.extend([""] * (k - n0 + 1))
        else:
            body.append(lines[k])
        k += 1
    toks = lex("\n".join(body))
    return expand(toks, macros, set()), macros


def expand(toks, macros, active):
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t.k == "id" and t.v in macros and t.v not in active:
            params, rep, _ = macros[t.v]
            if params is None:
                out.extend(Tok(r.k, r.v, t.line) for r in expand(rep, macros, active | {t.v}))
                i += 1
                continue
            if i + 1 < len(toks) and toks[i + 1].v == "(":
                args, cur, depth, j = [], [], 0, i + 2
                while j < len(toks):
                    v = toks[j].v
                    if v in "([{" and toks[j].k == "op":
                        depth += 1
                    elif v in ")]}" and toks[j].k == "op":
                        if depth == 0 and v == ")":
                            break
                        depth -= 1
                    if v == "," and depth == 0 and toks[j].k == "op":
                        args.append(cur)
                        cur = []
                    else:
                        cur.append(toks[j])
                    j += 1
                else:
                    raise CppError(t.line, f"{t.v}( kapanmamış")
                if cur or args:
                    args.append(cur)
                if len(args) != len(params):
                    raise CppError(t.line, f"{t.v} makrosu {len(params)} argüman bekliyor, {len(args)} verildi")
                sub = []
                for r in rep:
                    if r.k == "id" and r.v in params:
                        sub.extend(Tok(a.k, a.v, t.line) for a in args[params.index(r.v)])
                    else:
                        sub.append(Tok(r.k, r.v, t.line))
                out.extend(expand(sub, macros, active | {t.v}))
                i = j + 1
                continue
        out.append(t)
        i += 1
    return out


# ============================================================================= sözdizimi ağacı
class N:
    def __init__(self, kind, line, **kw):
        self.kind, self.line = kind, line
        self.__dict__.update(kw)


class Parser:
    def __init__(self, toks, enum_types=()):
        self.t = toks + [Tok("eof", "<dosya sonu>", toks[-1].line if toks else 1)]
        self.i = 0
        self.enum_types = set(enum_types)
        self.takma = {}                                       # typedef / using ile verilen tür adları
        self.siniflar = {b.v for a, b, c in zip(self.t, self.t[1:], self.t[2:]) if a.v in ("struct", "class") and a.k == "id" and b.k == "id"
                         and c.v in ("{", ":", ";", "final")} - DEV_TYPES.keys()
        for a, b, c in zip(self.t, self.t[1:], self.t[2:]):   # enum class X: tür adı sayılır, sınıf değil
            if a.v == "enum" and b.v in ("class", "struct") and c.k == "id":
                self.siniflar.discard(c.v)
                self.enum_types.add(c.v)
        self.dis_bildirim = set()
        self.ek = []                                          # sınıf içinde tanımlanan enum ve struct'lar en üste taşınır

    # --- yardımcılar
    def peek(self, k=0):
        return self.t[min(self.i + k, len(self.t) - 1)]

    def nxt(self):
        t = self.t[self.i]
        self.i = min(self.i + 1, len(self.t) - 1)
        return t

    def at(self, *v):
        t = self.peek()
        return t.k != "str" and t.k != "chr" and t.v in v

    def accept(self, v):
        if self.at(v):
            return self.nxt()
        return None

    def expect(self, v, ne=""):
        if self.at(v):
            return self.nxt()
        t = self.peek()
        if v == ";":
            if any(x.k == "id" and x.v in ("pros", "lemlib") for x in self.t):
                self.kutuphane(t)
            prev = self.t[self.i - 1] if self.i else t
            raise CppError(prev.line, "satır sonunda ';' eksik")
        raise CppError(t.line, f"'{v}' bekleniyordu{(' (' + ne + ')') if ne else ''}, '{t.v}' bulundu")

    def ident(self, ne="ad"):
        t = self.peek()
        if t.k != "id":
            raise CppError(t.line, f"{ne} bekleniyordu, '{t.v}' bulundu")
        return self.nxt().v

    def unsupported(self, t):
        if t.k == "id" and t.v in UNSUPPORTED:
            raise CppError(t.line, f"{UNSUPPORTED[t.v]} bu simülasyonda desteklenmiyor")

    def kutuphane(self, t):
        """Tanınmayan tür: hangi kütüphaneden geldiği belliyse onu söyle."""
        for ad, iz in (("PROS / LemLib", ("pros", "lemlib", "okapi", "ASSET", "opcontrol")), ("JAR-Template", ("ZERO_TRACKER_NO_ODOM", "drive_distance", "TANK_ONE_ENCODER"))):
            if any(x.k == "id" and x.v in iz for x in self.t):
                raise CppError(t.line, f"bu kod {ad} kütüphanesiyle yazılmış; simülasyon yalnız VEXcode komutlarını çalıştırır (Drivetrain.driveFor, motor.spin ...)")
        if t.k == "id" and self.peek(1).k == "id":
            raise CppError(t.line, f"'{t.v}' diye bir tür yok (başka bir dosyada tanımlıysa o dosyayı da bu kodun başına yapıştırın)")

    # --- türler
    def is_type_at(self, k=0):
        t = self.peek(k)
        if t.k != "id":
            return False
        s = self.peek(k + 1).v
        if t.v in ("struct", "class", "enum"):
            return self.peek(k + 1).k == "id" and self.peek(k + 2).v not in ("{", ":", ";")
        if t.v in self.siniflar or t.v in self.enum_types or t.v in DEV_TYPES:
            if s == "::":
                return t.v in self.siniflar and self.peek(k + 2).v in self.enum_types | self.siniflar and self.peek(k + 3).v != "::"
            n2 = self.peek(k + 2)                             # 'distance', 'line' gibi adlar değişken adı da olabilir
            return self.peek(k + 1).k == "id" or s in ("*", "&", "&&") and (n2.k == "id" and self.peek(k + 3).v in (",", ")", "=", ";", ":", "(", "{") or n2.v in (",", ")")) \
                or t.v in self.siniflar and s in (")", ",") and k > 0
        if t.v in QUALIFIERS or t.v in BASE_WORDS or t.v in self.takma:
            return True
        if t.v in ("vector", "array", "function"):
            return s == "<"
        if t.v in VEX_ENUM_TYPES and self.peek(k + 1).v != "::":
            return self.peek(k + 1).k == "id" or self.peek(k + 1).v in ("&",)
        if t.v in ("vex", "std") and self.peek(k + 1).v == "::":
            n = self.peek(k + 2).v
            return (n in DEV_TYPES and self.peek(k + 3).v != "::") or n == "string" or n in INT_WORDS or n in ("vector", "array", "function") and self.peek(k + 3).v == "<"
        return False

    def parse_type(self):
        line, words = self.peek().line, []
        const = statik = False
        hazir = None                                          # sınıf, vector, takma ad
        while self.peek().k == "id":
            v = self.peek().v
            if v in QUALIFIERS:
                const |= v in ("const", "constexpr")
                statik |= v == "static"
                self.nxt()
                continue
            if words or hazir:
                pass
            elif v in ("struct", "class", "enum"):
                self.nxt()
                continue
            elif v in ("vector", "array", "function") and self.peek(1).v == "<":
                hazir = self.kap_turu()
                continue
            elif v in self.siniflar:
                self.nxt()
                if self.at("::") and self.peek(1).v in self.enum_types | self.siniflar:
                    self.nxt()
                    continue
                hazir = dict(t=("cls", v))
                continue
            elif v in self.takma:
                self.nxt()
                hazir = dict(self.takma[v])
                continue
            if hazir:
                break
            if v in ("vex", "std") and self.peek(1).v == "::":
                self.nxt()
                self.nxt()
                continue
            if not words and v in VEX_ENUM_TYPES and self.peek(1).v != "::":
                words.append(self.nxt().v)
                break
            if v in BASE_WORDS or v in DEV_TYPES or v in self.enum_types:
                if words and (v in DEV_TYPES or words[-1] in DEV_TYPES):
                    break
                words.append(self.nxt().v)
                if v in DEV_TYPES or v in self.enum_types or v in ("void", "auto", "bool", "double", "float", "string"):
                    if not (v == "double" and words[:-1] == ["long"]):
                        break
                continue
            break
        if not words and not hazir:
            raise CppError(line, f"tür bekleniyordu, '{self.peek().v}' bulundu")
        ref = ptr = False
        while self.at("&", "*", "&&") or self.at("const"):
            t = self.nxt()
            if t.v == "*":
                if not hazir and words[-1] == "char":
                    words = ["string"]
                    continue
                if not hazir and words[-1] not in DEV_TYPES and words[-1] not in ("void", "auto"):
                    raise CppError(t.line, f"sayı işaretçisi ({words[-1]}*) desteklenmiyor; dizi, referans olmayan parametre ya da dönüş değeri kullanın")
                if not hazir and words[-1] == "void":
                    words = ["auto"]
                ptr = True
            elif t.v != "const":
                ref = True
        if hazir:
            return dict(hazir, const=const, ref=ref, ptr=ptr or hazir.get("ptr", False), statik=statik)
        w = words[-1]
        if w in ("double", "float"):
            ty = "double"
        elif w == "bool":
            ty = "bool"
        elif w in ("void", "auto", "string"):
            ty = w
        elif w in VEX_ENUM_TYPES:
            ty = "auto"
        elif w in DEV_TYPES:
            ty = w
        elif w in self.enum_types:
            ty = "int"
        else:
            ty = "int"
        return dict(t=ty, const=const, ref=ref, ptr=ptr, statik=statik)

    def kap_turu(self):
        """vector<T>, array<T, N>, function<...>"""
        v = self.nxt().v
        self.expect("<")
        if v == "function":                                   # imza okunup geçilir
            d = 1
            while d and self.peek().k != "eof":
                x = self.nxt().v
                d += (x == "<") - (x == ">") - 2 * (x == ">>")
            return dict(t="auto", islev=True)
        ic, n = self.parse_type(), None
        if v == "array":
            self.expect(",")
            n = self.expr_bin(BINPREC["+"])
        if self.at(">>"):
            self.peek().v = ">"                               # vector<vector<int>>
        else:
            self.expect(">")
        return dict(t=("arr", ic["t"]), n=n, kap=True, ic=ic)

    # --- en üst düzey
    def program(self):
        items = []
        while self.peek().k != "eof":
            t = self.peek()
            if self.accept(";"):
                continue
            if t.v == "using" and self.peek(2).v != "=":
                while not self.at(";"):
                    self.nxt()
                self.nxt()
                continue
            if t.v == "enum":
                items.append(self.enum())
                continue
            if t.v == "extern" and self.peek(1).v in ("brain", "competition", "controller") and self.peek(2).k == "id":
                self.dis_bildirim.add((self.peek(1).v, self.peek(2).v, t.line))
            if t.v == "extern":
                while not self.at(";") and self.peek().k != "eof":
                    self.nxt()
                self.accept(";")
                continue
            if t.v == "typedef" or t.v == "using" and self.peek(2).v == "=":
                self.takma_ad(items)
                continue
            if t.v in ("struct", "class") and self.peek(2).v in ("{", ":", ";", "final"):
                self.sinif(items)
                continue
            if t.v in self.siniflar and self.peek(1).v == "::" and (self.peek(2).v in (t.v, "~")):       # Foo::Foo(...) : ... { }
                self.nxt()
                self.nxt()
                yok = self.accept("~")
                line = self.peek().line
                self.nxt()
                f = self.function(dict(t="void", const=False, ref=False), t.v, line, kurucu=True)
                if not yok:
                    items.append(N("disari", line, sinif=t.v, f=f))
                continue
            self.unsupported(t)
            if not self.is_type_at():
                self.kutuphane(t)
                raise CppError(t.line, f"beklenmeyen '{t.v}' (fonksiyonların dışında yalnız tanımlama olabilir)")
            ty = self.parse_type()
            name_t = self.peek()
            name = self.ident("ad")
            if self.at("::") and name in self.siniflar:                # double Foo::hesapla(...) { } ya da int Foo::sayi = 0;
                self.nxt()
                self.unsupported(self.peek())
                uye = self.ident("üye adı")
                if self.at("("):
                    items.append(N("disari", name_t.line, sinif=name, f=self.function(ty, uye, name_t.line)))
                else:
                    items.append(N("statik", name_t.line, sinif=name, d=self.decl_rest(ty, uye, name_t.line)))
                    self.expect(";")
                continue
            nesne = isinstance(ty["t"], tuple) or ty["t"] in DEV_TYPES                      # Foo f(3); motor M(PORT1);
            if self.at("(") and (not nesne or self.peek(1).v == ")" or self.is_type_at(1)):
                items.append(self.function(ty, name, name_t.line))
            else:
                items.append(self.decl_rest(ty, name, name_t.line))
                self.expect(";")
        var = {x["name"] for it in items if it.kind == "decl" for x in it.items}
        kul = {t.v for t in self.t if t.k == "id"}
        # robot-config.cpp'de duran ve her projede aynı olan nesneler: dosyada yoksa kendimiz tanımlarız
        for tur, ad, line in {(a, b): (a, b, c) for a, b, c in self.dis_bildirim | {("brain", "Brain", 1), ("competition", "Competition", 1), ("controller", "Controller1", 1)}}.values():
            if ad not in var and ad in kul:
                self.ek.append(N("decl", line, ty=dict(t=tur, const=False, ref=False), items=[dict(name=ad, dims=[], init=None, ctor=None, line=line)]))
        return self.ek + items

    def takma_ad(self, items):
        t = self.nxt()
        if t.v == "using":
            ad = self.ident("tür adı")
            self.expect("=")
            self.takma[ad] = self.parse_type()
        elif self.at("struct") and (self.peek(1).v == "{" or self.peek(2).v == "{"):
            self.sinif(items, typedef=True)
            return
        elif self.at("enum"):
            raise CppError(t.line, "typedef enum yerine enum Ad { ... }; yazın")
        else:
            ty = self.parse_type()
            self.takma[self.ident("tür adı")] = ty
        self.expect(";")

    def sinif(self, items, typedef=False):
        """struct / class tanımı -> N("sinif")"""
        line = self.nxt().line
        ad = self.ident("sınıf adı") if self.peek().k == "id" else None
        if self.accept(";"):                                  # ileri bildirim
            return
        if ad is None:                                        # typedef struct { ... } Ad;  adı sondadır
            d, k = 0, self.i
            while self.t[k].k != "eof":
                d += (self.t[k].v == "{") - (self.t[k].v == "}")
                k += 1
                if d == 0:
                    break
            ad = self.t[k].v
            self.siniflar.add(ad)
        self.accept("final")
        ust = None
        if self.accept(":"):
            while self.at("public", "private", "protected", "virtual"):
                self.nxt()
            ust = self.ident("üst sınıf adı")
            if self.at(","):
                raise CppError(line, "birden çok üst sınıf desteklenmiyor")
            if ust not in self.siniflar:
                raise CppError(line, f"üst sınıf '{ust}' bu dosyada tanımlı değil")
        ac = self.expect("{").line
        c = N("sinif", line, name=ad, ust=ust, alan=[], yontem=[], kurucu=[])
        while not self.at("}"):
            t = self.peek()
            if t.k == "eof":
                raise CppError(ac, f"{ad} sınıfının '{{' işareti kapanmamış")
            if t.v in ("public", "private", "protected") and self.peek(1).v == ":":
                self.nxt()
                self.nxt()
                continue
            if self.accept(";"):
                continue
            if t.v == "enum":
                self.ek.append(self.enum())
                continue
            if t.v in ("struct", "class") and self.peek(2).v in ("{", ":"):
                self.sinif(self.ek)
                continue
            if t.v in ("friend", "operator", "template", "typedef", "using"):
                raise CppError(t.line, f"sınıf içinde '{t.v}' desteklenmiyor")
            while self.at("virtual", "explicit"):
                self.nxt()
            t = self.peek()
            if t.v == "~":
                self.nxt()
                self.nxt()
                self.function(dict(t="void", const=False, ref=False), ad, t.line, kurucu=True)
                continue
            if t.v == ad and self.peek(1).v == "(":
                self.nxt()
                f = self.function(dict(t="void", const=False, ref=False), ad, t.line, kurucu=True)
                if f is not None:
                    c.kurucu.append(f)
                continue
            if not self.is_type_at():
                raise CppError(t.line, f"sınıf içinde beklenmeyen '{t.v}'")
            ty = self.parse_type()
            nt = self.peek()
            if nt.v == "operator":
                raise CppError(nt.line, "operator tanımı desteklenmiyor; adı olan bir yöntem yazın")
            nm = self.ident("üye adı")
            if self.at("("):
                c.yontem.append(self.function(ty, nm, nt.line))
            else:
                c.alan.append(self.decl_rest(ty, nm, nt.line))
                self.expect(";")
        self.nxt()
        items.append(c)
        if typedef:
            ad2 = self.ident("tür adı")
            if ad2 != ad:
                self.takma[ad2] = dict(t=("cls", ad))
        elif self.peek().k == "id":                           # struct {...} nesne;
            nt = self.peek()
            items.append(self.decl_rest(dict(t=("cls", ad), const=False, ref=False), self.ident(), nt.line))
        self.expect(";")

    def enum(self):
        line = self.nxt().line
        sinifli = bool(self.accept("class") or self.accept("struct"))
        name = self.ident("enum adı") if self.peek().k == "id" else None
        if name:
            self.enum_types.add(name)
        if self.accept(":"):
            self.parse_type()
        self.expect("{")
        vals, v = [], 0
        while not self.at("}"):
            n = self.ident("enum değeri")
            if self.accept("="):
                e = self.expr_ternary()
                vals.append((n, e))
            else:
                vals.append((n, None))
            if not self.accept(","):
                break
        self.expect("}")
        self.expect(";")
        return N("enum", line, name=name, vals=vals, sinifli=sinifli)

    def parametreler(self):
        self.expect("(")
        params = []
        if self.at("void") and self.peek(1).v == ")":
            self.nxt()
        while not self.at(")"):
            pt = self.parse_type()
            if self.at("(") and self.peek(1).v == "*":            # void (*geri)(int): fonksiyon parametresi
                self.nxt()
                self.nxt()
                pn = self.ident("parametre adı")
                self.expect(")")
                self.expect("(")
                while not self.at(")"):
                    self.nxt()
                self.nxt()
                pt = dict(pt, t="auto")
            else:
                pn = self.ident("parametre adı") if self.peek().k == "id" else f"_p{len(params)}"
            arr = False
            while self.accept("["):
                arr = True
                while not self.at("]"):
                    self.nxt()
                self.expect("]")
            default = None
            if self.accept("="):
                default = self.expr_assign()
            params.append(dict(pt, name=pn, arr=arr, default=default))
            if not self.accept(","):
                break
        self.expect(")")
        return params

    def function(self, ty, name, line, kurucu=False):
        params = self.parametreler()
        while self.at("const", "override", "noexcept", "final"):
            self.nxt()
        ilk = []
        if kurucu and self.accept(":"):                           # başlatma listesi: kP(p), kI{i}, Ust(x)
            while True:
                t = self.peek()
                ad = self.ident("üye adı")
                ayrac = ")" if self.accept("(") else "}"
                if ayrac == "}":
                    self.expect("{")
                ilk.append((ad, self.args_until(ayrac), t.line))
                if not self.accept(","):
                    break
        if self.accept("="):                                      # = 0, = default, = delete
            v = self.nxt().v
            self.expect(";")
            return N("func", line, name=name, ret=ty, params=params, ilk=ilk, body=N("block", line, body=[])) if v in ("default", "0") else N("proto", line, name=name, ret=ty, params=params, ilk=[])
        if self.accept(";"):
            return N("proto", line, name=name, ret=ty, params=params, ilk=ilk)
        if not self.at("{"):
            raise CppError(self.peek().line, f"{name}() gövdesi '{{' ile başlamalı")
        body = self.block()
        return N("func", line, name=name, ret=ty, params=params, ilk=ilk, body=body)

    def decl_rest(self, ty, name, line):
        """ad'dan sonrası: [boyut] [= ilk] [(args)] {, ad ...}"""
        items = []
        while True:
            dims = []
            while self.accept("["):
                dims.append(None if self.at("]") else self.expr())
                self.expect("]")
            init, ctor = None, None
            if self.accept("="):
                init = self.init_list() if self.at("{") else self.expr_assign()
            elif self.at("("):
                self.nxt()
                ctor = self.args_until(")")
            elif self.at("{") and not dims:
                init = self.init_list()
            items.append(dict(name=name, dims=dims, init=init, ctor=ctor, line=line))
            if not self.accept(","):
                break
            line = self.peek().line
            while self.at("*", "&"):
                self.nxt()
            name = self.ident("ad")
        return N("decl", line, ty=ty, items=items)

    def init_list(self):
        line = self.expect("{").line
        vals = []
        while not self.at("}"):
            vals.append(self.init_list() if self.at("{") else self.expr_assign())
            if not self.accept(","):
                break
        self.expect("}")
        return N("init", line, vals=vals)

    def args_until(self, close):
        args = []
        while not self.at(close):
            args.append(self.init_list() if self.at("{") else self.expr_assign())
            if not self.accept(","):
                break
        self.expect(close)
        return args

    # --- deyimler
    def looks_like_function(self):
        """Burada bir fonksiyon tanımı mı başlıyor? (blok içinde görülürse önceki bir '{' kapanmamıştır)"""
        if not self.is_type_at():
            return False
        k = self.i
        try:
            self.parse_type()
            if self.peek().k != "id" or self.peek(1).v != "(":
                return False
            self.nxt()
            depth = 0
            while self.peek().k != "eof":
                v = self.nxt().v
                if v == "(":
                    depth += 1
                elif v == ")":
                    depth -= 1
                    if depth == 0:
                        return self.at("{")
            return False
        except CppError:
            return False
        finally:
            self.i = k

    def block(self):
        line = self.expect("{").line
        body = []
        while not self.at("}"):
            if self.peek().k == "eof" or self.looks_like_function():
                raise CppError(line, "bu satırdaki '{' kapanmamış ('}' eksik)")
            s = self.stmt()
            if s is not None:
                body.append(s)
        self.nxt()
        return N("block", line, body=body)

    def stmt(self):
        t = self.peek()
        v = t.v if t.k == "id" or t.k == "op" else None
        if v == "{":
            return self.block()
        if v == ";":
            self.nxt()
            return None
        if v == "if":
            self.nxt()
            self.expect("(")
            c = self.expr()
            self.expect(")")
            a = self.stmt_body()
            b = None
            if self.accept("else"):
                b = self.stmt_body()
            return N("if", t.line, c=c, a=a, b=b)
        if v == "while":
            self.nxt()
            self.expect("(")
            c = self.expr()
            self.expect(")")
            return N("while", t.line, c=c, body=self.stmt_body())
        if v == "do":
            self.nxt()
            body = self.stmt_body()
            w = self.expect("while", "do { ... } while (koşul);")
            self.expect("(")
            c = self.expr()
            self.expect(")")
            self.expect(";")
            return N("do", t.line, c=c, body=body, cline=w.line)
        if v == "for":
            self.nxt()
            self.expect("(")
            init = None
            if not self.at(";"):
                if self.is_type_at():
                    ty = self.parse_type()
                    nm = self.peek()
                    ad = self.ident()
                    if self.accept(":"):                          # for (double x : liste)
                        e = self.init_list() if self.at("{") else self.expr()
                        self.expect(")")
                        return N("foreach", t.line, ty=ty, name=ad, e=e, body=self.stmt_body())
                    init = self.decl_rest(ty, ad, nm.line)
                else:
                    init = N("exprs", t.line, es=self.expr_list())
            self.expect(";")
            c = None if self.at(";") else self.expr()
            self.expect(";")
            step = [] if self.at(")") else self.expr_list()
            self.expect(")")
            return N("for", t.line, init=init, c=c, step=step, body=self.stmt_body())
        if v == "repeat" and self.peek(1).v == "(":
            self.nxt()
            self.expect("(")
            n = self.expr()
            self.expect(")")
            return N("repeat", t.line, n=n, body=self.stmt_body())
        if v == "switch":
            return self.switch()
        if v in ("case", "default"):
            raise CppError(t.line, f"'{v}' yalnız switch içinde kullanılabilir")
        if v in ("break", "continue"):
            self.nxt()
            self.expect(";")
            return N(v, t.line)
        if v == "return":
            self.nxt()
            e = None if self.at(";") else self.init_list() if self.at("{") else self.expr()
            self.expect(";")
            return N("return", t.line, e=e)
        if v == "waitUntil" and self.peek(1).v == "(":
            self.nxt()
            self.expect("(")
            c = self.expr()
            self.expect(")")
            self.expect(";")
            return N("waituntil", t.line, c=c)
        if v == "else":
            raise CppError(t.line, "'else' eşi olan bir 'if' olmadan kullanılmış")
        self.unsupported(t)
        if v == "delete":                                         # bellek yönetimi simülasyonda gerekmez
            self.nxt()
            if self.accept("["):
                self.expect("]")
            self.expr()
            self.expect(";")
            return None
        if self.is_type_at():
            ty = self.parse_type()
            nm = self.peek()
            d = self.decl_rest(ty, self.ident("değişken adı"), nm.line)
            self.expect(";")
            return d
        es = self.expr_list()
        self.expect(";")
        return N("exprs", t.line, es=es)

    def stmt_body(self):
        s = self.stmt()
        return s if s is not None else N("block", self.peek().line, body=[])

    def switch(self):
        t = self.nxt()
        self.expect("(")
        e = self.expr()
        self.expect(")")
        self.expect("{")
        groups = []                     # [(etiketler: [ifade] | None=default, deyimler)]
        while not self.at("}"):
            if self.peek().k == "eof":
                raise CppError(t.line, "switch '{' kapanmamış")
            if self.at("case", "default"):
                labels = []
                while self.at("case", "default"):
                    kw = self.nxt()
                    if kw.v == "case":
                        labels.append(self.expr_ternary())
                    else:
                        labels.append(None)
                    self.expect(":")
                groups.append((labels, []))
                continue
            if not groups:
                raise CppError(self.peek().line, "switch içinde 'case' bekleniyordu")
            s = self.stmt()
            if s is not None:
                groups[-1][1].append(s)
        self.nxt()
        return N("switch", t.line, e=e, groups=groups)

    # --- ifadeler
    def expr_list(self):
        es = [self.expr()]
        while self.accept(","):
            es.append(self.expr())
        return es

    def expr(self):
        return self.expr_assign()

    def expr_assign(self):
        lhs = self.expr_ternary()
        if self.peek().k == "op" and self.peek().v in ASSIGN_OPS:
            op = self.nxt()
            rhs = self.init_list() if self.at("{") else self.expr_assign()
            return N("assign", op.line, op=op.v, l=lhs, r=rhs)
        return lhs

    def expr_ternary(self):
        c = self.expr_bin(1)
        if self.at("?"):
            q = self.nxt()
            a = self.expr_assign()
            self.expect(":", "?: ifadesi")
            b = self.expr_assign()
            return N("cond", q.line, c=c, a=a, b=b)
        return c

    def expr_bin(self, minp):
        lhs = self.expr_unary()
        while True:
            t = self.peek()
            p = BINPREC.get(t.v) if t.k == "op" else None
            if p is None or p < minp:
                return lhs
            self.nxt()
            rhs = self.expr_bin(p + 1)
            lhs = N("bin", t.line, op=t.v, l=lhs, r=rhs)

    def expr_unary(self):
        t = self.peek()
        if t.k == "op" and t.v in ("-", "+", "!", "~"):
            self.nxt()
            return N("un", t.line, op=t.v, e=self.expr_unary())
        if t.k == "op" and t.v in ("++", "--"):
            self.nxt()
            return N("incdec", t.line, op=t.v, e=self.expr_unary(), prefix=True)
        if t.k == "op" and t.v in ("*", "&"):
            self.nxt()
            return N("adres", t.line, op=t.v, e=self.expr_unary())
        if t.k == "id" and t.v == "new":
            self.nxt()
            ty = self.parse_type()
            a = self.args_until(")") if self.accept("(") else self.init_list().vals if self.at("{") else []
            return N("yeni", t.line, ty=ty, args=a)
        if t.k == "op" and t.v == "(" and self.is_type_at(1):
            k = 1
            while self.peek(k).k == "id" or self.peek(k).v == "::":
                k += 1
            if self.peek(k).v == ")":
                self.nxt()
                ty = self.parse_type()
                self.expect(")")
                return N("cast", t.line, ty=ty["t"], e=self.expr_unary())
        if t.k == "id" and t.v in ("static_cast", "int", "double", "float", "bool") and self.peek(1).v in ("<", "("):
            if t.v == "static_cast":
                self.nxt()
                self.expect("<")
                ty = self.parse_type()
                self.expect(">")
                self.expect("(")
                e = self.expr()
                self.expect(")")
                return N("cast", t.line, ty=ty["t"], e=e)
            if self.peek(1).v == "(":                          # int(x) işlevsel dönüşüm
                self.nxt()
                self.expect("(")
                e = self.expr()
                self.expect(")")
                return N("cast", t.line, ty="double" if t.v in ("double", "float") else t.v, e=e)
        if t.k == "id" and t.v in UNSUPPORTED:
            self.unsupported(t)
        return self.expr_postfix()

    def expr_postfix(self):
        e = self.primary()
        while True:
            t = self.peek()
            if t.k != "op":
                return e
            if t.v == "(":
                self.nxt()
                e = N("call", t.line, f=e, args=self.args_until(")"))
            elif t.v == "[":
                self.nxt()
                i = self.expr()
                self.expect("]")
                e = N("index", t.line, o=e, i=i)
            elif t.v in (".", "->"):
                self.nxt()
                e = N("member", t.line, o=e, name=self.ident("üye adı"))
            elif t.v in ("++", "--"):
                self.nxt()
                e = N("incdec", t.line, op=t.v, e=e, prefix=False)
            else:
                return e

    def primary(self):
        t = self.nxt()
        if t.v == "[" and t.k == "op":                            # [&](double x) { ... }
            while not self.at("]") and self.peek().k != "eof":
                self.nxt()
            self.expect("]")
            params = self.parametreler() if self.at("(") else []
            self.accept("mutable")
            ret = dict(t="auto", const=False, ref=False)
            if self.accept("->"):
                ret = self.parse_type()
            return N("lambda", t.line, ret=ret, params=params, body=self.block())
        if t.k == "num":
            v = t.v.rstrip("uUlL")
            if v.lower().startswith("0x"):
                return N("num", t.line, v=int(v, 16), isint=True)
            if re.fullmatch(r"\d+", v):
                return N("num", t.line, v=int(v), isint=True)
            return N("num", t.line, v=float(v.rstrip("fF")), isint=False)
        if t.k == "str":
            s = t.v
            while self.peek().k == "str":               # "a" "b" -> "ab"
                s = s[:-1] + self.nxt().v[1:]
            return N("str", t.line, v=s)
        if t.k == "chr":
            return N("num", t.line, v=ord(eval(t.v)), isint=True)
        if t.k == "id":
            if t.v in ("true", "false"):
                return N("bool", t.line, v=t.v == "true")
            if t.v in ("nullptr", "NULL"):
                return N("num", t.line, v=0, isint=True)
            if t.v in self.siniflar and self.at("{"):                 # Poz{1, 2}
                return N("yeni", t.line, ty=dict(t=("cls", t.v)), args=self.init_list().vals)
            parts = [t.v]
            while self.at("::"):
                self.nxt()
                parts.append(self.ident("ad"))
            return N("name", t.line, parts=parts)
        if t.v == "(":
            e = self.expr()
            self.expect(")")
            return e
        if t.k == "eof":
            raise CppError(t.line, "dosya beklenmedik biçimde bitti ('}' ya da ';' eksik)")
        raise CppError(t.line, f"ifade bekleniyordu, '{t.v}' bulundu")


# ============================================================================= Python'a çeviri
def _num_type(t):
    return t in ("int", "bool")


class Gen:
    """Sözdizimi ağacı -> Python kaynak metni + satır eşlemesi. Ad ve tür denetimleri burada (derleme anı)."""

    def __init__(self, ns_names):
        self.tut = []                               # kapsam sözlükleri yaşasın (id() yeniden kullanılmasın)
        self.ns_names = ns_names                    # API adları (forward, PORT1, wait, fabs ...)
        self.lines = []                             # (girinti, metin, c++ satırı)
        self.globals = {}                           # ad -> tür
        self.funcs = {}                             # ad -> düğüm
        self.scopes = []
        self.loops = []                             # ("for", adım ifadeleri) | ("while",) | ("do", koşul) | ("switch", bayrak)
        self.uniq = 0
        self.assigned_globals = None
        self.assigned_nonlocal = set()
        self.cur_func = None
        self.siniflar = {}                          # ad -> dict(ust, alan {ad: tür sözlüğü}, statik {ad}, yontem {ad: [düğüm]}, kurucu [düğüm])
        self.enumlar = {}                           # enum adı -> {değer adı: python adı}
        self.asiri = {}                             # aynı adlı fonksiyonlar: ad -> [düğüm]
        self.sinif = None                           # gövdesi çevrilen sınıf
        self.sinir = 0                              # lambda gövdesinin ilk kapsamı (dışarıdakiler nonlocal)
        self.adlar = {}                             # (kapsam kimliği, ad) -> python adı (iç kapsamda aynı ad, static)
        self.statik_ad = set()
        self.statikler = []                         # static yerel değişkenlerin ilk değerleri
        self.ind = 0

    # --- çıktı
    def emit(self, ind, text, line):
        self.lines.append((ind, text, line))

    def source(self):
        src, lmap = [], {}
        for k, (ind, text, line) in enumerate(self.lines, 1):
            src.append("    " * ind + text)
            lmap[k] = line
        return "\n".join(src) + "\n", lmap

    @staticmethod
    def safe(name):
        return name + "_" if name in PY_RESERVED or name.startswith("__v") else name if ad_uygun(name) else f"__v_u_{name}"

    # --- sınıflar
    def soy(self, ad):
        while ad:
            c = self.siniflar[ad]
            yield ad, c
            ad = c["ust"]

    def alan(self, cls, ad):
        """(tür sözlüğü, statikse sınıf adı)"""
        for k, c in self.soy(cls):
            if ad in c["alan"]:
                return c["alan"][ad], k if ad in c["statik"] else None
        return None, None

    def yontem(self, cls, ad):
        for _, c in self.soy(cls):
            if ad in c["yontem"]:
                return c["yontem"][ad]
        return None

    def uye_yok(self, cls, ad, line):
        L = [a for _, c in self.soy(cls) for a in (*c["alan"], *c["yontem"])]
        o = difflib.get_close_matches(ad, L, 1)
        raise CppError(line, f"'{cls}' sınıfında '{ad}' yok" + (f" (bunu mu demek istediniz: {o[0]}?)" if o else ""))

    def coz(self, aday, args, line, ad):
        """Aynı adlı fonksiyonlardan argüman sayısına ve türüne uyanı seç."""
        uy = [f for f in aday if len([p for p in f.params if p["default"] is None]) <= len(args) <= len(f.params)]
        if not uy:
            f = aday[0]
            n0, n1 = len([p for p in f.params if p["default"] is None]), len(f.params)
            raise CppError(line, f"{ad}() {n0}{'-' + str(n1) if n0 != n1 else ''} argüman bekliyor, {len(args)} verildi")
        if len(uy) == 1:
            return uy[0]
        T = [None if a.kind in ("init", "lambda") else self.ex(a)[1] for a in args]

        def ceza(f):
            c = 0
            for p, t in zip(f.params, T):
                c += 0 if t in (None, "obj") or p["t"] in (t, "auto") else 1 if t in ("int", "double", "bool") and p["t"] in ("int", "double", "bool") else 50
            return c
        return min(uy, key=ceza)

    def arglar(self, fn, args, ad):
        out = []
        for p, a in zip(fn.params, args):
            if p["ref"] and not p["const"] and p["t"] in ("int", "double", "bool") and a.kind not in ("name", "member", "index"):
                raise CppError(a.line, f"{ad}(): '{p['name']}' referans parametresine değişken verilmeli")
            out.append(self.ex(a)[0] if p["arr"] else self.deger(a, p))
        return ", ".join(out)

    def deger(self, n, ty):
        """n ifadesi ty türünde bir yere konuyor: dönüşüm, { ... } ve değer kopyası."""
        t = ty["t"]
        if n.kind == "init":
            return self.listeden(n.vals, ty, n.line)
        e, et = self.ex(n)
        if isinstance(t, tuple) or t == "auto" and isinstance(et, tuple):
            if ty.get("ptr") or ty.get("ref") or n.kind not in ("name", "member", "index") or et == ("cls_ptr",):
                return e
            return f"__v_kopya({e})"
        return self.conv(e, et, t)

    def listeden(self, vals, ty, line):
        t = ty["t"]
        if isinstance(t, tuple) and t[0] == "cls":
            return self.kur(t[1], vals, line)
        if isinstance(t, tuple) and t[0] == "arr":
            ic = ty.get("ic") or dict(t=t[1])
            L = [self.deger(v, ic) for v in vals]
            if ty.get("n") is not None:
                n = self.sabit(ty["n"], line)
                L += [self.varsayilan(ic, line) for _ in range(n - len(L))]
            return "[" + ", ".join(L) + "]"
        if t in DEV_TYPES:
            return f"{t}({', '.join(self.ex(v)[0] for v in vals)})"
        if len(vals) > 1:
            raise CppError(line, "tek değer alan bir değişkene birden çok değer verilmiş")
        return self.deger(vals[0], ty) if vals else self.varsayilan(ty, line)

    def sabit(self, n, line):
        try:
            return int(eval(_derle(self.ex(n)[0]), {"__builtins__": {}}, dict(self.const_vals)))
        except CppError:
            raise
        except Exception:
            raise CppError(line, "dizi boyutu sabit bir tamsayı olmalı") from None

    def varsayilan(self, ty, line):
        t = ty["t"]
        if ty.get("ptr") or ty.get("islev"):
            return "None"
        if isinstance(t, tuple):
            if t[0] == "cls":
                return self.kur(t[1], [], line)
            return self.listeden([], ty, line)
        if t in DEV_TYPES:
            return f"{t}()"
        return {"int": "0", "double": "0.0", "bool": "False", "string": "''"}.get(t, "None")

    def kur(self, cls, args, line):
        """Nesne oluştur."""
        c = self.siniflar.get(cls)
        if c is None:
            raise CppError(line, f"'{cls}' sınıfı tanımlı değil")
        ad = self.safe(cls)
        if len(args) == 1 and args[0].kind != "init" and self.ex(args[0])[1] == ("cls", cls):
            return f"__v_kopya({self.ex(args[0])[0]})"
        if c["kurucu"]:
            f = self.coz(c["kurucu"], args, line, cls)
            return f"{ad}().{f.py}({self.arglar(f, args, cls)})"
        if not args:
            return f"{ad}()"
        A = [(k, t) for _, x in reversed(list(self.soy(cls))) for k, t in x["alan"].items() if k not in x["statik"]]
        if len(args) > len(A):
            raise CppError(line, f"{cls} {len(A)} alanlı ama {len(args)} değer verilmiş")
        return f"__v_doldur({ad}(), ({''.join(repr(self.safe(k)) + ', ' for k, _ in A[:len(args)])}), ({''.join(self.deger(v, t) + ', ' for v, (_, t) in zip(args, A))}))"

    def sinif_yaz(self, s):
        """Sınıfın Python karşılığı: alanlar __init__'te varsayılan değerini alır, kurucular ayrı yöntemdir."""
        c = self.siniflar[s.name]
        self.sinif = s.name
        # sınıf "_" adıyla yazılır: Python, adı yalnız "_" olan sınıfta __v_ ile başlayan adları değiştirmez
        self.emit(0, f"class _{'(' + self.safe(s.ust) + ')' if s.ust else ''}:", s.line)
        self.emit(1, "__v_sinif = True", s.line)
        self.emit(1, f"__v_ptr = ({''.join(repr(self.safe(k)) + ', ' for _, x in self.soy(s.name) for k, t in x['alan'].items() if t.get('ptr') or t.get('ref'))})", s.line)
        self.emit(1, f"def __init__({BEN}):", s.line)
        self.scopes, self.cur_func, self.assigned_globals = [{}], N("func", s.line, name=s.name, ret=dict(t="void")), set()
        if s.ust:
            self.emit(2, f"{self.safe(s.ust)}.__init__({BEN})", s.line)
        for d in s.alan:
            for it in d.items:
                if it["name"] not in c["statik"]:
                    self.emit(2, f"{BEN}.{self.safe(it['name'])} = {'None' if d.ty.get('ref') and it['init'] is None else self.ilk_deger(d.ty, it)}", it["line"])
        self.emit(2, "pass", s.line)
        self.scopes, self.cur_func, self.assigned_globals = [], None, None
        for f in c["kurucu"] + [f for L in c["yontem"].values() for f in L]:
            self.function(f, 1)
        self.emit(0, f"{self.safe(s.name)} = _", s.line)
        self.sinif = None

    def ilk_deger(self, ty, it):
        line = it["line"]
        if it["dims"]:
            return self.array_value(it["init"], it["dims"], ty, line)
        if it["init"] is not None:
            return self.deger(it["init"], ty)
        if it["ctor"] is not None:
            t = ty["t"]
            if isinstance(t, tuple) and t[0] == "arr":                    # vector<double> v(10, 0.0)
                a = it["ctor"]
                if len(a) == 1 and self.ex(a[0])[1] == t:
                    return f"__v_kopya({self.ex(a[0])[0]})"
                ic = ty.get("ic") or dict(t=t[1])
                v = self.deger(a[1], ic) if len(a) > 1 else self.varsayilan(ic, line)
                return f"__v_dizi({self.ex(a[0])[0]}, {v})" if a else "[]"
            return self.listeden(it["ctor"], ty, line)
        if ty.get("ref"):
            raise CppError(line, f"referans '{it['name']}' tanımlanırken bir değişkene bağlanmalı")
        return self.varsayilan(ty, line)

    # --- adlar
    def lookup(self, name):
        for sc in reversed(self.scopes):
            if name in sc:
                return sc[name], "local"
        if self.sinif:
            t, _ = self.alan(self.sinif, name)
            if t is not None:
                return t["t"], "uye"
            if self.yontem(self.sinif, name):
                return "func", "uye"
        if name in self.globals:
            return self.globals[name], "global"
        if name in getattr(self, "pre_globals", {}) and self.cur_func is not None:
            return self.pre_globals[name], "global"
        if name in self.funcs:
            return "func", "func"
        if name in self.ns_names:
            return self.ns_names[name], "api"
        return None, None

    def declare(self, name, ty, line):
        sc = self.scopes[-1] if self.scopes else self.globals
        if name in sc:
            raise CppError(line, f"'{name}' bu kapsamda zaten tanımlı")
        if not self.scopes and name in self.funcs:
            raise CppError(line, f"'{name}' bir fonksiyonun adı")
        sc[name] = ty
        if self.scopes and any(name in x for x in self.scopes[:-1]):      # iç kapsamda aynı ad: dıştaki değişken ezilmesin
            self.uniq += 1
            self.adlar[id(sc), name] = f"__v_{name}_{self.uniq}"
            self.tut.append(sc)

    def py_ad(self, name):
        for sc in reversed(self.scopes):
            if name in sc:
                return self.adlar.get((id(sc), name)) or self.safe(name)
        return self.safe(name)

    def undefined(self, name, line):
        names = set(self.globals) | set(self.funcs) | set(self.ns_names) | set(getattr(self, "pre_globals", {}))
        for sc in self.scopes:
            names |= set(sc)
        oneri = difflib.get_close_matches(name, names, 1)
        if name in ("Drivetrain", "Competition", "Brain", "Controller1", "DrivetrainInertial", "chassis"):
            raise CppError(line, f"'{name}' bu dosyada tanımlı değil. Tanımı başka bir dosyadaysa (ör. robot-config.cpp) o satırları bu kodun başına yapıştırın")
        raise CppError(line, f"'{name}' tanımlı değil" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else ""))

    # --- ifadeler: (python metni, tür)
    def ex(self, n):
        k = n.kind
        if k == "num":
            return repr(n.v), "int" if n.isint else "double"
        if k == "bool":
            return ("True" if n.v else "False"), "bool"
        if k == "str":
            return n.v, "string"
        if k == "name":
            return self.name(n)
        if k == "member":
            o, ot = self.ex(n.o)
            if isinstance(ot, tuple) and ot[0] == "cls":
                t, st = self.alan(ot[1], n.name)
                if t is not None:
                    return (f"{self.safe(st)}" if st else o) + f".{self.safe(n.name)}", t["t"]
                y = self.yontem(ot[1], n.name)
                if y:
                    return f"{o}.{y[0].py}", "func"
                self.uye_yok(ot[1], n.name, n.line)
            self.check_member(n, ot)
            return f"{o}.{n.name}", self.member_type(ot, n.name)
        if k == "index":
            o, ot = self.ex(n.o)
            i, it = self.ex(n.i)
            if not (isinstance(ot, tuple) and ot[0] == "arr"):
                if ot in ("int", "double", "bool"):
                    raise CppError(n.line, "dizi olmayan bir değişkene [ ] uygulanmış")
                return f"{o}[{i}]", "obj"
            if it == "double":
                raise CppError(n.line, "dizi indisi tamsayı olmalı")
            return f"{o}[{i}]", ot[1]
        if k == "call":
            return self.call(n)
        if k == "un":
            e, t = self.ex(n.e)
            if n.op == "!":
                return f"(not {e})", "bool"
            if n.op == "~":
                return f"(~{e})", "int"
            return (f"(-{e})" if n.op == "-" else f"(+{e})"), ("int" if _num_type(t) else "double")
        if k == "bin":
            return self.binop(n)
        if k == "cond":
            c, _ = self.ex(n.c)
            a, at = self.ex(n.a)
            b, bt = self.ex(n.b)
            return f"({a} if {c} else {b})", at if at == bt else ("double" if {at, bt} <= {"int", "double", "bool"} else "obj")
        if k == "cast":
            e, t = self.ex(n.e)
            if n.ty == "int":
                return f"__v_int({e})", "int"
            if n.ty == "bool":
                return f"__v_bool({e})", "bool"
            if n.ty == "double":
                return f"__v_float({e})", "double"
            return e, n.ty
        if k == "assign":
            return self.ic_atama(n)
        if k == "incdec":
            ls, lt = self.target(n.e)
            self.check_const(n.e)
            op, ters = ("+", "-") if n.op == "++" else ("-", "+")
            e = self.ata(n.e, ls, f"{ls} {op} 1")
            return (e if n.prefix else f"({e} {ters} 1)"), lt
        if k == "lambda":
            return self.lambda_(n), "func"
        if k == "yeni":
            if n.ty["t"] in DEV_TYPES:
                return f"{n.ty['t']}({', '.join(self.ex(a)[0] for a in n.args)})", n.ty["t"]
            return self.listeden(n.args, n.ty, n.line), n.ty["t"]
        if k == "adres":
            e, t = self.ex(n.e)
            if t in ("int", "double", "bool", "string"):
                raise CppError(n.line, f"sayı işaretçisi ('{n.op}') desteklenmiyor; değeri return ile döndürün")
            return e, t
        if k == "init":
            raise CppError(n.line, "{ ... } yalnız dizi tanımlarken kullanılabilir")
        raise CppError(n.line, f"desteklenmeyen ifade ({k})")

    def ata(self, hedef, ls, deger):
        """İfade içinde atama: değeri de verir."""
        if hedef.kind == "index":
            return f"__v_ata({self.ex(hedef.o)[0]}, {self.ex(hedef.i)[0]}, {deger})"
        if "." in ls:
            o, _, ad = ls.rpartition(".")
            return f"__v_uye_ata({o}, {ad!r}, {deger})"
        return f"({ls} := {deger})"

    def ic_atama(self, n):
        ls, lt = self.target(n.l)
        self.check_const(n.l)
        if n.op == "=":
            v = self.deger(n.r, dict(t=lt))
        else:
            vs, vt = self.binop(N("bin", n.line, op=n.op[:-1], l=n.l, r=n.r))
            v = self.conv(vs, vt, lt)
        return self.ata(n.l, ls, v), lt

    def kosul(self, n):
        if n.kind == "assign" and n.op == "=":
            raise CppError(n.line, "koşulda '=' kullanılmış; karşılaştırma için '==' yazın")
        return self.ex(n)[0]

    def lambda_(self, n):
        """Lambda, kullanıldığı deyimden önce adlı bir iç fonksiyon olarak yazılır."""
        self.uniq += 1
        ad = f"__v_l{self.uniq}"
        eski = self.cur_func, self.loops, self.assigned_globals, self.assigned_nonlocal, self.sinir, self.ind
        ind = self.ind
        self.cur_func, self.loops, self.assigned_globals, self.assigned_nonlocal = N("func", n.line, name="lambda", ret=n.ret), [], set(), set()
        self.sinir = len(self.scopes)
        self.scopes.append({})
        P = []
        for p in n.params:
            self.declare(p["name"], ("arr", p["t"]) if p["arr"] else p["t"], n.line)
            P.append(self.py_ad(p["name"]))
        self.emit(ind, f"def {ad}({', '.join(P)}):", n.line)
        mark = len(self.lines)
        self.stmts(ind + 1, n.body.body)
        for kelime, ks in (("global", self.assigned_globals), ("nonlocal", self.assigned_nonlocal)):
            if ks:
                self.lines.insert(mark, (ind + 1, f"{kelime} " + ", ".join(sorted(ks)), n.line))
        self.scopes.pop()
        dis = {a for a in self.assigned_nonlocal if a not in self.yerel_adlar(eski[4])} if eski[4] else set()
        g = self.assigned_globals
        self.cur_func, self.loops, self.assigned_globals, self.assigned_nonlocal, self.sinir, self.ind = eski
        self.assigned_nonlocal |= dis
        if self.assigned_globals is not None:
            del g
        return ad

    def yerel_adlar(self, bas):
        return {self.adlar.get((id(sc), a)) or self.safe(a) for sc in self.scopes[bas:] for a in sc}

    def name(self, n):
        parts = n.parts
        if n.parts[-2:-1] == ["ledState"] and n.parts[-1] in ("on", "off"):
            return str(n.parts[-1] == "on"), "bool"
        while len(parts) > 1 and parts[0] in NAMESPACES:
            parts = parts[1:]
        if len(n.parts) >= 2 and n.parts[-2] == "rotationUnits" and n.parts[-1] == "rev":
            return "turns", "obj"
        if parts == ["task", "sleep"] or parts == ["this_thread", "sleep_for"]:
            return "__v_sleep_ms", "func"
        if parts in (["this_thread", "yield"], ["task", "yield"]):
            return "__v_tick", "func"
        if parts == ["task", "stop"]:
            return "__v_gorev_dur", "func"
        if len(parts) > 1:
            if parts[-2] in self.enumlar and parts[-1] in self.enumlar[parts[-2]]:
                return self.enumlar[parts[-2]][parts[-1]], "int"
            if parts[0] in self.siniflar and len(parts) == 2:
                t, st = self.alan(parts[0], parts[1])
                if t is not None and st:
                    return f"{self.safe(st)}.{self.safe(parts[1])}", t["t"]
                y = self.yontem(parts[0], parts[1])
                if y:
                    return f"{self.safe(parts[0])}.{y[0].py}", "func"
                if self.lookup(parts[1])[1] == "global" and parts[1] in self.consts:          # sınıf içinde tanımlı enum: K::DEGER
                    return self.safe(parts[1]), "int"
                self.uye_yok(parts[0], parts[1], n.line)
            raise CppError(n.line, f"'{'::'.join(n.parts)}' anlaşılmadı")
        name = parts[0]
        if name == "this" and self.sinif:
            return BEN, ("cls", self.sinif)
        ty, where = self.lookup(name)
        if where == "uye":
            if ty == "func":
                return f"{BEN}.{self.yontem(self.sinif, name)[0].py}", "func"
            st = self.alan(self.sinif, name)[1]
            return f"{self.safe(st) if st else BEN}.{self.safe(name)}", ty
        if where is None:
            if name in self.siniflar:
                return self.safe(name), "sinif"
            if name in UNSUPPORTED:
                raise CppError(n.line, f"{UNSUPPORTED[name]} bu simülasyonda desteklenmiyor")
            self.undefined(name, n.line)
        if where == "api":
            return f"__v_api_{name}" if name in PY_RESERVED else name, ty
        if where == "func":
            return self.funcs[name].py, ty
        return self.py_ad(name), ty

    def member_type(self, ot, name):
        if ot == "brain":
            return {"Screen": "screen", "Timer": "timer", "ThreeWirePort": "ports", "Battery": "obj"}.get(name, "obj")
        return "obj"

    def check_member(self, n, ot):
        if ot == "string":
            return
        cls = None
        if ot in DEV_TYPES and DEV_TYPES[ot] is not None:
            cls = DEV_TYPES[ot]
        elif ot == "screen":
            cls = api._Screen
        elif ot == "timer":
            cls = api._Timer
        elif ot == "brain":
            ok = ["Screen", "Timer", "ThreeWirePort", "timer", "Battery"]
            if n.name not in ok:
                oneri = difflib.get_close_matches(n.name, ok, 1)
                raise CppError(n.line, f"Brain için '{n.name}' diye bir şey yok" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else ""))
            return
        if cls is None:
            return
        names = [a for a in dir(cls) if not a.startswith("_")]
        if n.name not in names:
            oneri = difflib.get_close_matches(n.name, names, 1)
            obj = n.o.parts[-1] if n.o.kind == "name" else ot
            raise CppError(n.line, f"'{obj}' için '{n.name}' diye bir komut yok" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else ""))

    def call(self, n):
        f = n.f
        if f.kind == "name":
            p = f.parts
            while len(p) > 1 and p[0] in NAMESPACES:
                p = p[1:]
            if len(p) == 1:
                w = self.lookup(p[0])
                if w == ("func", "func"):
                    fn = self.coz(self.asiri[p[0]], n.args, n.line, p[0])
                    return f"{fn.py}({self.arglar(fn, n.args, p[0])})", fn.ret["t"]
                if w == ("func", "uye"):
                    fn = self.coz(self.yontem(self.sinif, p[0]), n.args, n.line, p[0])
                    return f"{BEN}.{fn.py}({self.arglar(fn, n.args, p[0])})", fn.ret["t"]
                if w[1] is None and p[0] in self.siniflar:
                    return self.kur(p[0], n.args, n.line), ("cls", p[0])
            elif len(p) == 2 and p[0] in self.siniflar:                       # Foo::yontem(...)
                y = self.yontem(p[0], p[1])
                if y:
                    fn = self.coz(y, n.args, n.line, p[1])
                    a = self.arglar(fn, n.args, p[1])
                    ben = [] if fn.ret.get("statik") else [BEN]
                    return f"{self.safe(p[0])}.{fn.py}({', '.join(ben + ([a] if a else []))})", fn.ret["t"]
        if f.kind == "member":
            o, ot = self.ex(f.o)
            if isinstance(ot, tuple) and ot[0] == "cls" and self.alan(ot[1], f.name)[0] is None:
                y = self.yontem(ot[1], f.name)
                if y is None:
                    self.uye_yok(ot[1], f.name, n.line)
                fn = self.coz(y, n.args, n.line, f.name)
                return f"{o}.{fn.py}({self.arglar(fn, n.args, f.name)})", fn.ret["t"]
            if isinstance(ot, tuple) and ot[0] == "arr":
                return self.kap_yontemi(n, o, ot)
        fs, ft = self.ex(f)
        args = [self.ex(a)[0] for a in n.args]
        if f.kind == "member" and self.ex(f.o)[1] == "string":     # std::string yöntemleri
            o = self.ex(f.o)[0]
            if f.name == "c_str":
                return o, "string"
            if f.name in ("length", "size"):
                return f"len({o})", "int"
            if f.name == "empty":
                return f"(len({o}) == 0)", "bool"
            raise CppError(n.line, f"std::string için '{f.name}' desteklenmiyor")
        if ft in ("int", "double", "bool", "string"):
            raise CppError(n.line, "fonksiyon olmayan bir şey ( ) ile çağrılmış")
        if f.kind == "name" and ft in DEV_TYPES and self.lookup(f.parts[-1])[1] == "api":            # motor(PORT1, ...) kurucu
            return f"{fs}({', '.join(args)})", f.parts[-1]
        return f"__v_c({fs}({', '.join(args)}))", "obj"

    def kap_yontemi(self, n, o, ot):
        """std::vector / std::array yöntemleri."""
        ad, ic = n.f.name, dict(t=ot[1])
        a = [self.deger(x, ic) if ad in ("push_back", "emplace_back", "insert") or k == 1 else self.ex(x)[0] for k, x in enumerate(n.args)]
        if ad in ("push_back", "emplace_back") and len(a) == 1:
            return f"{o}.append({a[0]})", "void"
        if ad == "size":
            return f"len({o})", "int"
        if ad == "empty":
            return f"(len({o}) == 0)", "bool"
        if ad in ("front", "back"):
            return f"{o}[{0 if ad == 'front' else -1}]", ot[1]
        if ad == "at" and len(a) == 1:
            return f"{o}[{a[0]}]", ot[1]
        if ad == "pop_back":
            return f"{o}.pop()", "void"
        if ad == "clear":
            return f"{o}.clear()", "void"
        if ad == "resize" and a:
            return f"__v_boyutla({o}, {a[0]}, {a[1] if len(a) > 1 else self.varsayilan(ic, n.line)})", "void"
        if ad == "reserve":
            return "None", "void"
        raise CppError(n.line, f"std::vector için '{ad}' desteklenmiyor")

    def conv(self, s, t, target):
        """t türündeki değeri target türüne (C++ örtük dönüşümü)."""
        if target == "int" and t not in ("int", "bool"):
            return f"__v_int({s})"
        if target == "bool" and t != "bool":
            return f"__v_bool({s})"
        if target == "double" and t in ("int", "bool"):
            return s
        return s

    def binop(self, n):
        a, at = self.ex(n.l)
        b, bt = self.ex(n.r)
        op = n.op
        ints = _num_type(at) and _num_type(bt)
        if op == "&&":
            return f"(__v_bool({a}) and __v_bool({b}))", "bool"
        if op == "||":
            return f"(__v_bool({a}) or __v_bool({b}))", "bool"
        if op in ("==", "!=", "<", ">", "<=", ">="):
            return f"({a} {op} {b})", "bool"
        if op == "/":
            return (f"__v_idiv({a}, {b})", "int") if ints else (f"__v_div({a}, {b})", "double")
        if op == "%":
            if not ints and "double" in (at, bt):
                raise CppError(n.line, "'%' ondalıklı sayıda kullanılamaz (fmod(a, b) kullanın)")
            return f"__v_imod({a}, {b})", "int"
        if op in ("&", "|", "^", "<<", ">>"):
            return f"({a} {op} {b})", "int"
        if op == "+" and "string" in (at, bt):
            return f"(str({a}) + str({b}))", "string"
        return f"({a} {op} {b})", "int" if ints else "double"

    # --- deyimler
    def target(self, n):
        """Atanabilir hedef: (python metni, tür, global ad?)"""
        if n.kind == "name":
            s, t = self.name(n)
            if len(n.parts) > 1 and "." in s or n.parts == ["this"]:
                return s, t
            ty, where = self.lookup(n.parts[-1])
            if s in self.statik_ad:
                if self.assigned_globals is not None:
                    self.assigned_globals.add(s)
                return s, t
            if where == "local" and self.sinir:
                if not any(n.parts[-1] in sc for sc in self.scopes[self.sinir:]):
                    self.assigned_nonlocal.add(s)
                return s, t
            if where == "uye":
                return s, t
            if where == "func" or where == "api":
                raise CppError(n.line, f"'{n.parts[-1]}' değiştirilemez")
            if where == "global" and self.assigned_globals is not None:
                self.assigned_globals.add(s)
            return s, t
        if n.kind == "index":
            root = n
            while root.kind == "index":
                root = root.o
            s, t = self.ex(n)
            return s, t
        if n.kind == "member":
            return self.ex(n)
        raise CppError(n.line, "atamanın sol tarafı bir değişken olmalı")

    def assign_stmt(self, ind, n):
        if n.kind == "assign":
            if n.r.kind == "assign":                  # a = b = 0
                self.assign_stmt(ind, n.r)
                rs, rt = self.target(n.r.l)
            else:
                rs, rt = ("", "") if n.op == "=" else self.ex(n.r)
            ls, lt = self.target(n.l)
            self.check_const(n.l)
            if n.op == "=":
                self.emit(ind, f"{ls} = {self.conv(rs, rt, lt) if n.r.kind == 'assign' else self.deger(n.r, dict(t=lt, ptr=self.ptr_mi(n.l)))}", n.line)
            else:
                b = n.op[:-1]
                fake = N("bin", n.line, op=b, l=n.l, r=n.r if n.r.kind != "assign" else n.r.l)
                vs, vt = self.binop(fake)
                self.emit(ind, f"{ls} = {self.conv(vs, vt, lt)}", n.line)
            return
        if n.kind == "incdec":
            ls, lt = self.target(n.e)
            self.check_const(n.e)
            self.emit(ind, f"{ls} {'+' if n.op == '++' else '-'}= 1", n.line)
            return
        s, _ = self.ex(n)
        self.emit(ind, s, n.line)

    def ptr_mi(self, n):
        """Hedef bir işaretçi mi (kopyalanmaz)?"""
        ad = n.parts[-1] if n.kind == "name" else n.name if n.kind == "member" else None
        cls = self.sinif if n.kind == "name" else (self.ex(n.o)[1][1] if n.kind == "member" and isinstance(self.ex(n.o)[1], tuple) else None)
        if n.kind == "name" and self.lookup(ad)[1] in ("local", "global"):
            return ad in self.ptrler
        t = self.alan(cls, ad)[0] if cls in self.siniflar else None
        return bool(t and t.get("ptr"))

    ptrler = frozenset()

    def check_const(self, n):
        if n.kind == "name":
            for sc in reversed(self.scopes):
                if n.parts[-1] in sc:
                    return
            if n.parts[-1] in self.consts:
                raise CppError(n.line, f"'{n.parts[-1]}' const tanımlı, değiştirilemez")

    def stmts(self, ind, body):
        before = len(self.lines)
        for s in body:
            self.stmt(ind, s)
        if len(self.lines) == before:
            self.emit(ind, "pass", body[0].line if body else (self.lines[-1][2] if self.lines else 1))

    def body(self, ind, s):
        self.scopes.append({})
        if s.kind == "block":
            self.stmts(ind, s.body)
        else:
            self.stmts(ind, [s])
        self.scopes.pop()

    def stmt(self, ind, s):
        k = s.kind
        self.ind = ind
        if k == "block":
            self.scopes.append({})
            for x in s.body:
                self.stmt(ind, x)
            self.scopes.pop()
        elif k == "decl":
            self.decl(ind, s, local=True)
        elif k == "exprs":
            for e in s.es:
                self.assign_stmt(ind, e)
        elif k == "if":
            c = self.kosul(s.c)
            self.emit(ind, f"if {c}:", s.line)
            self.body(ind + 1, s.a)
            if s.b is not None:
                self.emit(ind, "else:", s.b.line)
                self.body(ind + 1, s.b)
        elif k == "while":
            c = self.kosul(s.c)
            self.emit(ind, f"while {c}:", s.line)
            self.loops.append(("while",))
            self.body(ind + 1, s.body)
            self.loops.pop()
        elif k == "do":
            c, _ = self.ex(s.c)
            self.emit(ind, "while True:", s.line)
            self.loops.append(("do", c, s.cline))
            self.body(ind + 1, s.body)
            self.loops.pop()
            self.emit(ind + 1, f"if not {c}:", s.cline)
            self.emit(ind + 2, "break", s.cline)
        elif k == "foreach":
            e, et = self.ex(s.e) if s.e.kind != "init" else (self.listeden(s.e.vals, dict(t=("arr", s.ty["t"])), s.line), ("arr", s.ty["t"]))
            if not (isinstance(et, tuple) and et[0] == "arr"):
                raise CppError(s.line, "aralıklı for bir dizi ya da std::vector ister")
            t = et[1] if s.ty["t"] == "auto" else s.ty["t"]
            self.scopes.append({})
            self.declare(s.name, t, s.line)
            v = self.py_ad(s.name)
            kopya = isinstance(t, tuple) and not s.ty["ref"] and not s.ty.get("ptr")
            mark = len(self.lines)
            self.emit(ind, f"for {v} in list({'__v_kopya(' + e + ')' if kopya else e}):", s.line)
            self.loops.append(("while",))
            self.body(ind + 1, s.body)
            self.loops.pop()
            if s.ty["ref"] and not s.ty["const"] and not isinstance(t, tuple) and any(re.match(rf"\s*{re.escape(v)}\s*[-+*/%&|^<>]?=(?!=)", x) for _, x, _ in self.lines[mark + 1:]):
                raise CppError(s.line, f"for (... &{s.name}) ile sayı değiştirmek desteklenmiyor; indisle yazın: v[i] = ...")
            self.scopes.pop()
        elif k in ("for", "repeat"):
            self.scopes.append({})
            if k == "repeat":
                self.uniq += 1
                v = f"__v_r{self.uniq}"
                n_s, _ = self.ex(s.n)
                self.emit(ind, f"{v} = 0", s.line)
                c, step = f"{v} < {n_s}", [(f"{v} += 1", s.line)]
            else:
                if s.init is not None:
                    if s.init.kind == "decl":
                        self.decl(ind, s.init, local=True)
                    else:
                        for e in s.init.es:
                            self.assign_stmt(ind, e)
                c = self.ex(s.c)[0] if s.c is not None else "True"
                mark = len(self.lines)
                for e in s.step:
                    self.assign_stmt(ind, e)
                step = [(t, ln) for _, t, ln in self.lines[mark:]]
                del self.lines[mark:]
            self.emit(ind, f"while {c}:", s.line)
            self.loops.append(("for", step))
            self.body(ind + 1, s.body)
            self.loops.pop()
            for t, ln in step:
                self.emit(ind + 1, t, ln)
            self.scopes.pop()
        elif k == "switch":
            self.switch(ind, s)
        elif k == "break":
            if not self.loops:
                raise CppError(s.line, "'break' bir döngü ya da switch dışında")
            self.emit(ind, "break", s.line)
        elif k == "continue":
            self.cont(ind, s.line, len(self.loops) - 1)
        elif k == "return":
            ret = self.cur_func.ret["t"] if self.cur_func else "void"
            if s.e is None:
                self.emit(ind, "return", s.line)
            else:
                if ret == "void":
                    raise CppError(s.line, f"{self.cur_func.name}() void: değer döndüremez")
                self.emit(ind, f"return {self.deger(s.e, self.cur_func.ret)}", s.line)
        elif k == "waituntil":
            c, _ = self.ex(s.c)
            self.emit(ind, f"while not {c}:", s.line)
            self.emit(ind + 1, "__v_tick()", s.line)
        else:
            raise CppError(s.line, f"desteklenmeyen deyim ({k})")

    def cont(self, ind, line, li):
        """continue: en içteki döngüye göre adımı/koşulu çalıştırıp devam et (switch'lerin içinden de)."""
        while li >= 0 and self.loops[li][0] == "switch":
            li -= 1
        if li < 0:
            raise CppError(line, "'continue' bir döngü dışında")
        sw = [lp for lp in self.loops[li + 1:] if lp[0] == "switch"]
        if sw:                                       # önce switch'ten çık, sonra devam et
            self.emit(ind, f"{sw[-1][1]} = True", line)
            self.emit(ind, "break", line)
            return
        lp = self.loops[li]
        if lp[0] == "for":
            for t, ln in lp[1]:
                self.emit(ind, t, ln)
        elif lp[0] == "do":
            self.emit(ind, f"if not {lp[1]}:", lp[2])
            self.emit(ind + 1, "break", lp[2])
        self.emit(ind, "continue", line)

    def switch(self, ind, s):
        self.uniq += 1
        u = self.uniq
        v, m, f, kf = f"__v_s{u}", f"__v_m{u}", f"__v_f{u}", f"__v_k{u}"
        e, _ = self.ex(s.e)
        labels = [self.ex(lb)[0] for g in s.groups for lb in g[0] if lb is not None]
        self.emit(ind, f"{v} = {e}", s.line)
        self.emit(ind, f"{m} = {v} in ({', '.join(labels)}{',' if len(labels) == 1 else ''})", s.line)
        self.emit(ind, f"{f} = False", s.line)
        self.emit(ind, f"{kf} = False", s.line)
        self.emit(ind, "while True:", s.line)
        self.loops.append(("switch", kf))
        self.scopes.append({})
        for labs, body in s.groups:
            conds = [f"{v} == {self.ex(lb)[0]}" if lb is not None else f"not {m}" for lb in labs]
            self.emit(ind + 1, f"if {f} or {' or '.join(conds)}:", (labs[0].line if labs[0] is not None else s.line))
            self.emit(ind + 2, f"{f} = True", s.line)
            for x in body:
                self.stmt(ind + 2, x)
        self.scopes.pop()
        self.loops.pop()
        self.emit(ind + 1, "break", s.line)
        if any(lp[0] != "switch" for lp in self.loops):
            self.emit(ind, f"if {kf}:", s.line)
            self.cont(ind + 1, s.line, len(self.loops) - 1)

    def array_value(self, init, dims, ty, line):
        """İlk değer listesi -> python liste metni (eksikler sıfırla dolar)."""
        if not dims:
            if init is None:
                return self.varsayilan(ty, line) if ty["t"] != "auto" else "0.0"
            if init.kind == "init" and not isinstance(ty["t"], tuple) and ty["t"] not in DEV_TYPES:
                raise CppError(line, "fazla iç içe { }")
            return self.deger(init, ty)
        size = dims[0]
        vals = [] if init is None else (init.vals if init.kind == "init" else None)
        if vals is None:
            raise CppError(line, "dizi { ... } ile başlatılmalı")
        if size is None:
            n = len(vals)
        else:
            ns, nt = self.ex(size)
            try:
                n = int(eval(_derle(ns), {"__builtins__": {}}, dict(self.const_vals)))
            except Exception:
                raise CppError(line, "dizi boyutu sabit bir tamsayı olmalı") from None
            if len(vals) > n:
                raise CppError(line, f"dizi {n} elemanlı ama {len(vals)} değer verilmiş")
        items = [self.array_value(vals[k] if k < len(vals) else None, dims[1:], ty, line) for k in range(n)]
        return "[" + ", ".join(items) + "]"

    def decl(self, ind, d, local):
        ty = d.ty["t"]
        for it in d.items:
            name, line = it["name"], it["line"]
            if ty == "void":
                raise CppError(line, f"'{name}' void türünde olamaz")
            if d.ty.get("ptr"):
                self.ptrler = self.ptrler | {name}
            if d.ty.get("statik") and local and not it["dims"] and self.sinif is None:                      # static yerel: çağrılar arasında değerini korur
                self.uniq += 1
                py = f"__v_st{self.uniq}_{name}"
                m = len(self.lines)
                val = self.ilk_deger(d.ty, it)
                t = d.ty["t"] if ty != "auto" else self.ex(it["init"])[1]
                del self.lines[m:]
                self.statikler.append((f"{py} = {val}", line))
                self.declare(name, t, line)
                self.adlar[id(self.scopes[-1]), name] = py
                self.tut.append(self.scopes[-1])
                self.statik_ad.add(py)
                continue
            if it["dims"]:
                val = self.array_value(it["init"], it["dims"], d.ty, line)
                vt = ("arr", ty)
                for _ in it["dims"][1:]:
                    vt = ("arr", vt)
                self.declare(name, vt, line)
                self.emit(ind, f"{self.py_ad(name)} = {val}", line)
                continue
            if isinstance(ty, tuple) or ty in DEV_TYPES or d.ty.get("ptr") or d.ty.get("islev"):
                val = self.ilk_deger(d.ty, it)
                self.declare(name, "obj" if ty == "auto" else ty, line)
                self.emit(ind, f"{self.py_ad(name)} = {val}", line)
                continue
            if it["ctor"] is not None:                                            # double x(3);
                it["init"] = N("init", line, vals=it["ctor"])
            if it["init"] is not None:
                if it["init"].kind == "init":
                    vals = it["init"].vals
                    if len(vals) > 1:
                        raise CppError(line, f"'{name}' dizi değil, tek değer alır")
                    s, t = self.ex(vals[0]) if vals else ("0", "int")
                else:
                    s, t = self.ex(it["init"])
                if ty == "auto":
                    ty_ = "obj" if t in (None, "func", "void") else t
                    if isinstance(t, tuple) and it["init"].kind in ("name", "member", "index") and not d.ty["ref"]:
                        s = f"__v_kopya({s})"
                else:
                    ty_ = ty
                val = self.conv(s, t, ty_)
            else:
                if ty == "auto":
                    raise CppError(line, f"auto '{name}' bir ilk değer almalı")
                ty_ = ty
                val = {"int": "0", "double": "0.0", "bool": "False", "string": "''"}.get(ty, "None")
            self.declare(name, ty_, line)
            if d.ty["const"] and not local:
                self.consts.add(name)
                try:
                    self.const_vals[self.safe(name)] = eval(_derle(val), {"__builtins__": {}, "__v_int": int, "__v_float": float,
                                                                  "__v_bool": bool, "__v_idiv": _idiv, "__v_div": _div,
                                                                  "__v_imod": _imod}, dict(self.const_vals))
                except Exception:
                    pass
            self.emit(ind, f"{self.py_ad(name)} = {val}", line)

    def prescan_globals(self, items, fn):
        """Fonksiyon gövdeleri çevrilirken globaller bilinmeli: tüm global tanımları (türüyle) önceden kaydet."""
        if getattr(self, "_pre", False):
            return
        self._pre = True
        g = Gen(self.ns_names)
        g.funcs, g.consts, g.const_vals = self.funcs, set(), dict(self.const_vals)
        g.siniflar, g.enumlar, g.asiri = self.siniflar, self.enumlar, self.asiri
        g.globals = dict(self.globals)
        for it in items:
            if it.kind == "decl":
                g.decl(0, it, local=False)
        self.pre_globals = g.globals
        self.ptrler = g.ptrler
        self.consts |= g.consts
        self.const_vals.update(g.const_vals)

    def function(self, fn, ind=0):
        self.cur_func = fn
        self.scopes = [{}]
        self.sinir, self.assigned_nonlocal = 0, set()
        yontem = self.sinif is not None and not fn.ret.get("statik")
        params = [BEN] if yontem else []
        eski_ptr = self.ptrler
        self.ptrler = self.ptrler - {p["name"] for p in fn.params} | {p["name"] for p in fn.params if p.get("ptr")}
        for p in fn.params:
            t = ("arr", p["t"]) if p["arr"] else p["t"]
            self.declare(p["name"], t, fn.line)
            params.append(self.safe(p["name"]) + (f"={self.deger(p['default'], p)}" if p["default"] is not None else ""))
        head = len(self.lines)
        if self.sinif is not None and not yontem:
            self.emit(ind, "@staticmethod", fn.line)
        self.emit(ind, f"def {fn.py}({', '.join(params)}):", fn.line)
        self.assigned_globals = set()
        mark = len(self.lines)
        if yontem and fn in self.siniflar[self.sinif]["kurucu"]:
            c = self.siniflar[self.sinif]
            ilk = getattr(fn, "ilk", [])
            if c["ust"] and self.siniflar[c["ust"]]["kurucu"]:
                a = next((x[1] for x in ilk if x[0] == c["ust"]), [])
                f = self.coz(self.siniflar[c["ust"]]["kurucu"], a, fn.line, c["ust"])
                q = self.arglar(f, a, c["ust"])
                self.emit(ind + 1, f"{self.safe(c['ust'])}.{f.py}({BEN}{', ' + q if q else ''})", fn.line)
            for ad, a, line in ilk:
                if ad == c["ust"]:
                    continue
                t = self.alan(self.sinif, ad)[0]
                if t is None:
                    self.uye_yok(self.sinif, ad, line)
                self.emit(ind + 1, f"{BEN}.{self.safe(ad)} = {self.deger(a[0], t) if len(a) == 1 and not (isinstance(t['t'], tuple) or t['t'] in DEV_TYPES) or len(a) == 1 and (t.get('ptr') or t.get('ref')) else self.listeden(a, t, line)}", line)
            for x in fn.body.body:
                self.stmt(ind + 1, x)
            self.emit(ind + 1, f"return {BEN}", fn.line)
        else:
            self.stmts(ind + 1, fn.body.body)
        if self.assigned_globals:
            self.lines.insert(mark, (ind + 1, "global " + ", ".join(sorted(self.assigned_globals)), fn.line))
        for p in fn.params:                                     # değiştirilen skaler referans parametre
            if p["ref"] and not p["const"] and p["t"] in ("int", "double", "bool"):
                nm = self.safe(p["name"])
                if any(re.match(rf"\s*{re.escape(nm)}\s*[-+*/%&|^<>]?=(?!=)", t) for _, t, _ in self.lines[mark:]):
                    raise CppError(fn.line, f"{fn.name}(): sayı türündeki referans parametre '{p['name']}' değiştiriliyor; "
                                            "bu simülasyonda desteklenmiyor (değeri return ile döndürün)")
        self.assigned_globals = None
        self.scopes = []
        self.cur_func = None
        self.ptrler = eski_ptr
        return head

    def topla(self, items):
        """Fonksiyon ve sınıf imzaları: bildirimden önce kullanılabilsinler."""
        def ayni(a, b):
            return len(a.params) == len(b.params) and all(p["t"] == q["t"] for p, q in zip(a.params, b.params))

        def ekle(L, f, ad, once):
            f.py = once
            for k, x in enumerate(L):
                if ayni(x, f):
                    if x.kind == "func" and f.kind == "func":
                        raise CppError(f.line, f"{ad}() aynı parametrelerle iki kez tanımlanmış")
                    if f.kind == "func":
                        f.py, f.ret = x.py, dict(f.ret, statik=f.ret.get("statik") or x.ret.get("statik"))
                        for p, q in zip(f.params, x.params):
                            p["default"] = p["default"] if p["default"] is not None else q["default"]
                        L[k] = f
                    return
            if L:
                f.py = f"__v_{ad}_{len(L)}"
            L.append(f)
        for it in items:
            if it.kind == "sinif":
                if it.name in self.siniflar:
                    raise CppError(it.line, f"'{it.name}' sınıfı iki kez tanımlanmış")
                c = self.siniflar[it.name] = dict(ust=it.ust, alan={}, statik=set(), yontem={}, kurucu=[])
                for d in it.alan:
                    for x in d.items:
                        t = d.ty
                        for _ in x["dims"]:
                            t = dict(t, t=("arr", t["t"]))
                        c["alan"][x["name"]] = t
                        if d.ty.get("statik"):
                            c["statik"].add(x["name"])
                for f in it.kurucu:
                    ekle(c["kurucu"], f, it.name, "__v_kur")
                for f in it.yontem:
                    ekle(c["yontem"].setdefault(f.name, []), f, f.name, self.safe(f.name))
            elif it.kind == "disari":
                c = self.siniflar.get(it.sinif)
                kur = it.f.name == it.sinif
                L = c and (c["kurucu"] if kur else c["yontem"].get(it.f.name))
                if not L or not any(ayni(x, it.f) for x in L):
                    raise CppError(it.line, f"{it.sinif}::{it.f.name}() sınıfın içinde bu parametrelerle bildirilmemiş")
                ekle(L, it.f, it.f.name, "")
            elif it.kind in ("func", "proto"):
                ekle(self.asiri.setdefault(it.name, []), it, it.name, self.safe(it.name))
        for ad, L in self.asiri.items():
            self.funcs[ad] = L[0]
        for ad, L in [*self.asiri.items(), *((f"{k}::{a}", L) for k, c in self.siniflar.items() for a, L in [(k, c["kurucu"]), *c["yontem"].items()])]:
            for f in L:
                if f.kind == "proto" and not f.ret.get("sanal"):
                    raise CppError(f.line, f"{ad}() bildirilmiş ama gövdesi yok")

    def program(self, items):
        self.consts, self.const_vals = set(), {}
        self.topla(items)
        for it in (x for x in items if x.kind == "enum"):
            if it.kind == "enum":
                v = 0
                for n, e in it.vals:
                    if e is not None:
                        s, _ = self.ex(e)
                        try:
                            v = int(eval(_derle(s), {"__builtins__": {}}, dict(self.const_vals)))
                        except Exception:
                            raise CppError(it.line, "enum değeri sabit tamsayı olmalı") from None
                    py = f"__v_e_{it.name}_{n}" if it.sinifli else self.safe(n)
                    if not it.sinifli:                                       # enum class değerleri yalnız Ad::Deger ile yazılır
                        self.declare(n, "int", it.line)
                        self.consts.add(n)
                    self.enumlar.setdefault(it.name, {})[n] = py
                    self.const_vals[py] = v
                    self.emit(0, f"{py} = {v}", it.line)
                    v += 1
        # fonksiyonlar global değişkenlerden önce tanımlanır: globallerin ilk değeri fonksiyon çağırabilir
        self.prescan_globals(items, None)
        for it in items:
            if it.kind == "sinif":
                self.sinif_yaz(it)
        for it in items:
            if it.kind == "func":
                self.function(it)
        dis = {(x.sinif, d["name"]): d for x in items if x.kind == "statik" for d in x.d.items}
        for it in items:                                                     # statik üyeler
            for d in it.alan if it.kind == "sinif" else ():
                for x in d.items:
                    if x["name"] in self.siniflar[it.name]["statik"]:
                        x = dis.get((it.name, x["name"]), x)
                        self.emit(0, f"{self.safe(it.name)}.{self.safe(x['name'])} = {self.ilk_deger(d.ty, x)}", x["line"])
        for t, line in self.statikler:
            self.emit(0, t, line)
        for it in items:
            if it.kind == "decl":
                self.decl(0, it, local=False)


# ============================================================================= çalışma zamanı yardımcıları
def _derle(ifade):
    """Derleme sırasında hesaplanan sabit ifade; aynı güvenlik denetiminden geçer."""
    return derle(ifade.strip(), "<sabit>", "__v_", "eval")


def _kopya(x):
    """C++ değer kopyası: struct ve vector kopyalanır; cihazlar ve işaretçi alanlar paylaşılır."""
    if type(x) is list:
        return [_kopya(y) for y in x]
    if getattr(type(x), "__v_sinif", False):
        y = object.__new__(type(x))
        y.__dict__.update({k: v if k in type(x).__v_ptr else _kopya(v) for k, v in x.__dict__.items()})
        return y
    return x


def _doldur(o, adlar, degerler):
    for a, v in zip(adlar, degerler):
        setattr(o, a, v)
    return o


def _dizi(n, v):
    if not 0 <= n <= 1_000_000:
        raise VexError(f"vector boyutu geçersiz: {n}")
    return [_kopya(v) for _ in range(n)]


def _boyutla(L, n, v):
    if n < len(L):
        del L[n:]
    else:
        L.extend(_dizi(n - len(L), v))


def _ata(o, i, v):
    o[i] = v
    return v


def _uye_ata(o, ad, v):
    if not ad_uygun(ad, "__v_"):
        raise VexError(f"'{ad}' değiştirilemez")
    setattr(o, ad, v)
    return v


def _idiv(a, b):
    a, b = int(a), int(b)
    if b == 0:
        raise ZeroDivisionError("tamsayı sıfıra bölme")
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _imod(a, b):
    a, b = int(a), int(b)
    return a - b * _idiv(a, b)


def _div(a, b):
    if b == 0:
        return math.copysign(math.inf, a) if a else math.nan
    return a / b


def _cround(x):
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def _printf(ctx, fmt, *args):
    fmt = re.sub(r"%([-+ #0]*\d*(?:\.\d+)?)(?:hh|h|ll|l|z|j|t|L)?([diouxXeEfgGcs%])", r"%\1\2", str(fmt))
    try:
        text = fmt % args if args else fmt.replace("%%", "%")
    except Exception:
        text = " ".join(map(str, (fmt,) + args))
    for part in text.replace("\r", "").split("\n"):
        if part:
            ctx.screen.append(part)


class _Kumanda:
    """Otonomda kumanda girdisi yok: tüm eksenler 0, düğmeler basılı değil."""

    def __init__(self, *a):
        pass

    def __getattr__(self, n):
        return _Kumanda()

    def __call__(self, *a, **k):
        return 0


def cpp_names(ctx, prog):
    """C++ kodunun gördüğü API adları -> (ad alanı, {ad: tür})."""
    ns = api.namespace(ctx)
    ekran = None

    class Competition:
        def __init__(self, *a):
            pass

        def autonomous(self, f):
            prog.oto_fonk = f

        def drivercontrol(self, f):
            pass

        def isAutonomous(self):
            return True

        def isDriverControl(self):
            return False

        def isEnabled(self):
            return ctx.enabled

        def isCompetitionSwitch(self):
            return False

        def isFieldControl(self):
            return False

    def brain():
        b = api.Brain(ctx)
        b.Battery = _Kumanda()
        return b

    def timer():
        t = api._Timer(ctx)
        t.clear()
        return t

    ns.update(
        thread=lambda f=None, *a: prog.gorev_ac(f, a) if f is not None else None, task=lambda f=None, *a: prog.gorev_ac(f, ()) if f is not None else None,
        color=lambda *a: "black",
        competition=Competition, controller=_Kumanda, brain=brain, timer=timer,
        drivetrain=lambda lg, rg, *a: api.SmartDrive(ctx, lg, rg, None, *a),
        printf=lambda fmt="", *a: _printf(ctx, fmt, *a),
        fabs=abs, abs=abs, sqrt=math.sqrt, pow=lambda a, b: float(a) ** b, sin=math.sin, cos=math.cos, tan=math.tan,
        asin=math.asin, acos=math.acos, atan=math.atan, atan2=math.atan2, exp=math.exp, log=math.log, log10=math.log10,
        log2=math.log2, floor=lambda x: float(math.floor(x)), ceil=lambda x: float(math.ceil(x)), round=lambda x: float(_cround(x)),
        trunc=lambda x: float(math.trunc(x)), fmod=math.fmod, hypot=math.hypot, copysign=math.copysign,
        fmin=min, fmax=max, min=min, max=max, clamp=lambda v, lo, hi: max(lo, min(hi, v)),
        rand=lambda: random.randint(0, 32767), srand=lambda s=0: random.seed(s), RAND_MAX=32767,
        M_PI=math.pi, M_E=math.e, INFINITY=math.inf, NAN=math.nan,
        to_string=lambda x: (f"{x:.6f}" if isinstance(x, float) else str(x)),
    )
    ns.pop("_Stub", None)
    types_ = {k: "func" if callable(v) else "obj" for k, v in ns.items()}
    for t in DEV_TYPES:
        types_[t] = t
    for k in ("M_PI", "M_E", "INFINITY", "NAN"):
        types_[k] = "double"
    types_["RAND_MAX"] = "int"
    for k in api.PORTS:
        types_[k] = "int"
    del ekran
    return ns, types_


# ============================================================================= program
class CppProgram(PyProgram):
    """Bir robotun VEXcode C++ programı (Python'a çevrilip PyProgram altyapısında çalışır)."""
    DILIM = SATIR_DILIMI

    def __init__(self, path, ctx, source=None):
        self.path, self.ctx = path, ctx
        self.source = source if source is not None else open(path, encoding="utf8").read()
        self._kur()
        ns, types_ = cpp_names(ctx, self)
        toks, macros = preprocess(self.source)
        items = Parser(toks).program()
        g = Gen(types_)
        g.program(items)
        if "autonomous" not in g.funcs and not self._oto_adi(items):
            raise CppError(1, "autonomous() fonksiyonu yok (void autonomous(void) { ... })")
        self.items, self.gen = items, g
        # main: ilk sonsuz döngüye kadarki kısım maç öncesi çalışır (Competition kaydı, pre_auton(), kalibrasyon)
        hazirlik = self._hazirlik(items, g)
        py_src, self.lmap = g.source()
        self.py_src = py_src + hazirlik
        try:
            self.kod = derle(self.py_src, DOSYA, "__v_")
        except GuvenlikHatasi as e:
            raise CppError(self.lmap.get(e.satir, 1), str(e)) from None
        except SyntaxError as e:                     # çevirmen hatası: kullanıcıya C++ satırıyla bildir
            raise CppError(self.lmap.get(e.lineno, 1), f"çeviri hatası ({e.msg}); bu yapı desteklenmiyor olabilir") from None
        self.g = dict(ns)
        prog = self

        def c(x):
            if isinstance(x, Blocker):
                prog._engelle(x)
                return True
            return x

        def tick():
            prog._engelle(Blocker((lambda end: lambda: ctx.now() >= end - 1e-9)(ctx.now() + api.TICK), "waitUntil"))

        def sleep_ms(t):
            return c(ns["wait"](t, api.msec))

        self.g.update(__name__="__main__", __builtins__={"str": str, "len": len, "list": list, "staticmethod": staticmethod, "__build_class__": builtins.__build_class__,
                                                              "True": True, "False": False, "None": None},
                      __v_kopya=_kopya, __v_doldur=_doldur, __v_dizi=_dizi, __v_boyutla=_boyutla, __v_ata=_ata, __v_uye_ata=_uye_ata,
                      __v_gorev_dur=lambda g: g.stop(),
                      __v_c=c, __v_tick=tick, __v_sleep_ms=sleep_ms, __v_int=int, __v_float=float, __v_bool=bool,
                      __v_idiv=_idiv, __v_imod=_imod, __v_div=_div)
        for k in PY_RESERVED:
            if k in ns:
                self.g[f"__v_api_{k}"] = ns[k]

    @staticmethod
    def _oto_adi(items):
        for it in items:
            if it.kind == "func" and it.name == "main":
                for s in it.body.body:
                    if s.kind == "exprs":
                        for e in s.es:
                            if (e.kind == "call" and e.f.kind == "member" and e.f.name == "autonomous" and e.args
                                    and e.args[0].kind == "name"):
                                return e.args[0].parts[-1]
        return None

    def _hazirlik(self, items, g):
        """__v_hazirlik(): main'in ilk döngüye kadarki deyimleri ya da pre_auton()."""
        main = g.funcs.get("main")
        n0 = len(g.lines)
        if main is not None:
            pre = []
            for s in main.body.body:
                if s.kind in ("while", "for", "do", "repeat"):
                    break
                pre.append(s)
            g.cur_func, g.scopes = main, [{}]
            g.assigned_globals = set()
            g.emit(0, "def __v_hazirlik():", main.line)
            mark = len(g.lines)
            g.stmts(1, pre)
            if g.assigned_globals:
                g.lines.insert(mark, (1, "global " + ", ".join(sorted(g.assigned_globals)), main.line))
            g.cur_func, g.scopes, g.assigned_globals = None, [], None
        else:
            line = g.funcs["pre_auton"].line if "pre_auton" in g.funcs else 1
            g.emit(0, "def __v_hazirlik():", line)
            g.emit(1, "pre_auton()" if "pre_auton" in g.funcs else "pass", line)
        del n0
        return ""

    def _govde(self):
        exec(self.kod, self.g)
        self.g["__v_hazirlik"]()
        f = self.oto_fonk or self.g.get("autonomous")
        if not callable(f):
            raise CppError(1, "otonom fonksiyonu bulunamadı (Competition.autonomous(autonomous); ya da void autonomous())")
        self._anlik = False
        self.status = "autonomous() başladı"
        self._birak()
        f()
        self.status = "autonomous() bitti"

    def _hata(self, e, a):
        if isinstance(e, CppError):
            self.error = str(e)
        else:
            pl = _satir(e)
            line = (self.lmap.get(pl) if pl else None) or a.satir or 1
            msg = "fonksiyon kendini bitmeden çağırıyor (özyineleme sınırı)" if isinstance(e, RecursionError) else str(e) if isinstance(e, VexError) else _hata_tr(e, self.source, line, self.g)
            self.error = f"satır {line}: {msg}"
        self.status = f"HATA {self.error}"

    def _satir_no(self, frame):
        return self.lmap.get(frame.f_lineno)
