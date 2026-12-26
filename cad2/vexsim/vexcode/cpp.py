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
  C++ tamsayı bölmesi ve kalanı (sıfıra doğru), int'e atamada kesme, math fonksiyonları, printf.
Desteklenmeyenler açık hata verir: işaretçi, struct/class, şablon, lambda, thread/task (henüz), std::vector, cout.
"""
import math
import random
import re

from . import api
from .api import Blocker, VexError
from .interp import CppError, strip_comments
from .pyrun import PyProgram, _Dur, _hata_tr, _satir

DOSYA = "<robot>"
SATIR_DILIMI = 5000     # C++ hızlıdır: beklemeden bu kadar satır çalışınca sıra simülasyona geçer (bir 10 ms'lik tik)

INT_WORDS = {"int", "long", "short", "unsigned", "signed", "char", "size_t", "uint8_t", "uint16_t", "uint32_t", "uint64_t",
             "int8_t", "int16_t", "int32_t", "int64_t"}
BASE_WORDS = INT_WORDS | {"double", "float", "bool", "void", "auto", "string"}
QUALIFIERS = {"const", "static", "volatile", "constexpr", "inline", "extern"}
DEV_TYPES = {"motor": api.Motor, "motor_group": api.Motor, "inertial": api.Inertial, "gps": api.Gps, "smartdrive": api.SmartDrive,
             "drivetrain": api.SmartDrive, "digital_out": api.DigitalOut, "pneumatics": api.Pneumatics,
             "brain": None, "competition": None, "controller": None, "timer": api._Timer}
NAMESPACES = {"vex", "std", "directionType", "rotationUnits", "distanceUnits", "velocityUnits", "percentUnits", "timeUnits",
              "brakeType", "turnType", "gearSetting", "voltageUnits", "currentUnits", "torqueUnits", "temperatureUnits",
              "analogUnits", "fontType", "color", "axisType", "orientationType", "controllerType", "powerUnits"}
VEX_ENUM_TYPES = NAMESPACES - {"vex", "std"}     # parametre/değişken türü olarak da yazılabilir (directionType yon)
UNSUPPORTED = {"struct": "struct", "class": "class", "template": "şablon (template)", "typedef": "typedef",
               "union": "union", "goto": "goto", "new": "new", "delete": "delete", "sizeof": "sizeof",
               "thread": "thread (çoklu görev, henüz)", "task": "task (çoklu görev, henüz)", "namespace": "namespace",
               "try": "try/catch", "throw": "throw", "operator": "operator", "cout": "std::cout (Brain.Screen.print kullanın)",
               "vector": "std::vector (dizi kullanın)"}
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

    # --- türler
    def is_type_at(self, k=0):
        t = self.peek(k)
        if t.k != "id":
            return False
        if t.v in QUALIFIERS or t.v in BASE_WORDS or t.v in DEV_TYPES or t.v in self.enum_types:
            return True
        if t.v in VEX_ENUM_TYPES and self.peek(k + 1).v != "::":
            return self.peek(k + 1).k == "id" or self.peek(k + 1).v in ("&",)
        if t.v in ("vex", "std") and self.peek(k + 1).v == "::":
            n = self.peek(k + 2).v
            return n in DEV_TYPES or n == "string" or n in INT_WORDS
        return False

    def parse_type(self):
        line, words = self.peek().line, []
        const = False
        while self.peek().k == "id":
            v = self.peek().v
            if v in QUALIFIERS:
                const |= v in ("const", "constexpr")
                self.nxt()
                continue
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
        if not words:
            raise CppError(line, f"tür bekleniyordu, '{self.peek().v}' bulundu")
        ref = False
        while self.at("&", "*", "&&"):
            t = self.nxt()
            if t.v == "*":
                raise CppError(t.line, "işaretçiler (*) bu simülasyonda desteklenmiyor")
            ref = True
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
        return dict(t=ty, const=const, ref=ref)

    # --- en üst düzey
    def program(self):
        items = []
        while self.peek().k != "eof":
            t = self.peek()
            if self.accept(";"):
                continue
            if t.v == "using":
                while not self.at(";"):
                    self.nxt()
                self.nxt()
                continue
            if t.v == "enum":
                items.append(self.enum())
                continue
            if t.v == "extern":
                while not self.at(";") and self.peek().k != "eof":
                    self.nxt()
                self.accept(";")
                continue
            self.unsupported(t)
            if not self.is_type_at():
                raise CppError(t.line, f"beklenmeyen '{t.v}' (fonksiyonların dışında yalnız tanımlama olabilir)")
            ty = self.parse_type()
            name_t = self.peek()
            name = self.ident("ad")
            if self.at("("):
                items.append(self.function(ty, name, name_t.line))
            else:
                items.append(self.decl_rest(ty, name, name_t.line))
                self.expect(";")
        return items

    def enum(self):
        line = self.nxt().line
        self.accept("class")
        name = self.ident("enum adı") if self.peek().k == "id" else None
        if name:
            self.enum_types.add(name)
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
        return N("enum", line, name=name, vals=vals)

    def function(self, ty, name, line):
        self.expect("(")
        params = []
        if self.at("void") and self.peek(1).v == ")":
            self.nxt()
        while not self.at(")"):
            pt = self.parse_type()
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
        if self.accept(";"):
            return N("proto", line, name=name, ret=ty, params=params)
        if not self.at("{"):
            raise CppError(self.peek().line, f"{name}() gövdesi '{{' ile başlamalı")
        body = self.block()
        return N("func", line, name=name, ret=ty, params=params, body=body)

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
            elif self.at("(") and ty["t"] in DEV_TYPES:
                self.nxt()
                ctor = self.args_until(")")
            elif self.at("{") and not dims:
                init = self.init_list()
            items.append(dict(name=name, dims=dims, init=init, ctor=ctor, line=line))
            if not self.accept(","):
                break
            line = self.peek().line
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
            args.append(self.expr_assign())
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
                    init = self.decl_rest(ty, self.ident(), nm.line)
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
            e = None if self.at(";") else self.expr()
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
            rhs = self.expr_assign()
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
            raise CppError(t.line, f"işaretçi / adres işleci '{t.v}' bu simülasyonda desteklenmiyor")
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
        self.ns_names = ns_names                    # API adları (forward, PORT1, wait, fabs ...)
        self.lines = []                             # (girinti, metin, c++ satırı)
        self.globals = {}                           # ad -> tür
        self.funcs = {}                             # ad -> düğüm
        self.scopes = []
        self.loops = []                             # ("for", adım ifadeleri) | ("while",) | ("do", koşul) | ("switch", bayrak)
        self.uniq = 0
        self.assigned_globals = None
        self.cur_func = None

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
        return name + "_" if name in PY_RESERVED or name.startswith("__v") else name

    # --- adlar
    def lookup(self, name):
        for sc in reversed(self.scopes):
            if name in sc:
                return sc[name], "local"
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

    def undefined(self, name, line):
        import difflib
        names = set(self.globals) | set(self.funcs) | set(self.ns_names) | set(getattr(self, "pre_globals", {}))
        for sc in self.scopes:
            names |= set(sc)
        oneri = difflib.get_close_matches(name, names, 1)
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
            raise CppError(n.line, "atama bir ifadenin içinde kullanılmış (ayrı bir satırda yapın; karşılaştırma için '==')")
        if k == "incdec":
            raise CppError(n.line, f"'{n.op}' bir ifadenin içinde kullanılmış (ayrı bir satırda yapın: i++; )")
        if k == "init":
            raise CppError(n.line, "{ ... } yalnız dizi tanımlarken kullanılabilir")
        raise CppError(n.line, f"desteklenmeyen ifade ({k})")

    def name(self, n):
        parts = n.parts
        while len(parts) > 1 and parts[0] in NAMESPACES:
            parts = parts[1:]
        if len(n.parts) >= 2 and n.parts[-2] == "rotationUnits" and n.parts[-1] == "rev":
            return "turns", "obj"
        if parts == ["task", "sleep"] or parts == ["this_thread", "sleep_for"]:
            return "__v_sleep_ms", "func"
        if len(parts) > 1:
            if parts[0] in ("this_thread", "task", "thread"):
                raise CppError(n.line, f"{'::'.join(parts)}: çoklu görev (thread/task) bu simülasyonda henüz desteklenmiyor")
            raise CppError(n.line, f"'{'::'.join(n.parts)}' anlaşılmadı")
        name = parts[0]
        ty, where = self.lookup(name)
        if where is None:
            if name in UNSUPPORTED:
                raise CppError(n.line, f"{UNSUPPORTED[name]} bu simülasyonda desteklenmiyor")
            self.undefined(name, n.line)
        if where == "api":
            return f"__v_api_{name}" if name in PY_RESERVED else name, ty
        return self.safe(name), ty

    def member_type(self, ot, name):
        if ot == "brain":
            return {"Screen": "screen", "Timer": "timer", "ThreeWirePort": "ports", "Battery": "obj"}.get(name, "obj")
        return "obj"

    def check_member(self, n, ot):
        import difflib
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
        if f.kind == "name" and len(f.parts) == 1 and f.parts[0] in self.funcs and self.lookup(f.parts[0])[1] == "func":
            fn = self.funcs[f.parts[0]]
            need = [p for p in fn.params if p["default"] is None]
            if not len(need) <= len(n.args) <= len(fn.params):
                raise CppError(n.line, f"{f.parts[0]}() {len(need)}{'-' + str(len(fn.params)) if len(need) != len(fn.params) else ''} argüman bekliyor, {len(n.args)} verildi")
            args = []
            for p, a in zip(fn.params, n.args):
                s, t = self.ex(a)
                if p["ref"] and not p["const"] and p["t"] in ("int", "double", "bool") and a.kind != "name":
                    raise CppError(n.line, f"{f.parts[0]}(): '{p['name']}' referans parametresine değişken verilmeli")
                args.append(self.conv(s, t, p["t"]) if not p["arr"] else s)
            return f"{self.safe(f.parts[0])}({', '.join(args)})", fn.ret["t"]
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
        if f.kind == "name" and ft in DEV_TYPES:            # motor(PORT1, ...) kurucu
            return f"{fs}({', '.join(args)})", f.parts[-1]
        return f"__v_c({fs}({', '.join(args)}))", "obj"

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
            ty, where = self.lookup(n.parts[-1])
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
                rs, rt = self.ex(n.r)
            ls, lt = self.target(n.l)
            self.check_const(n.l)
            if n.op == "=":
                self.emit(ind, f"{ls} = {self.conv(rs, rt, lt)}", n.line)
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
            c, _ = self.ex(s.c)
            self.emit(ind, f"if {c}:", s.line)
            self.body(ind + 1, s.a)
            if s.b is not None:
                self.emit(ind, "else:", s.b.line)
                self.body(ind + 1, s.b)
        elif k == "while":
            c, _ = self.ex(s.c)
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
                e, t = self.ex(s.e)
                self.emit(ind, f"return {self.conv(e, t, ret)}", s.line)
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
        zero = "False" if ty == "bool" else ("0" if ty == "int" else "0.0")
        if not dims:
            if init is None:
                return zero
            if init.kind == "init":
                raise CppError(line, "fazla iç içe { }")
            s, t = self.ex(init)
            return self.conv(s, t, ty)
        size = dims[0]
        vals = [] if init is None else (init.vals if init.kind == "init" else None)
        if vals is None:
            raise CppError(line, "dizi { ... } ile başlatılmalı")
        if size is None:
            n = len(vals)
        else:
            ns, nt = self.ex(size)
            try:
                n = int(eval(ns, {"__builtins__": {}}, dict(self.const_vals)))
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
            if ty in DEV_TYPES:
                ctor = self.ns_names.get(ty)
                args = it["ctor"]
                if it["init"] is not None:
                    s, t = self.ex(it["init"])
                    val = s
                else:
                    val = f"{ty}({', '.join(self.ex(a)[0] for a in (args or []))})"
                self.declare(name, ty, line)
                self.emit(ind, f"{self.safe(name)} = {val}", line)
                continue
            if it["dims"]:
                val = self.array_value(it["init"], it["dims"], "double" if ty == "auto" else ty, line)
                vt = ("arr", ty)
                for _ in it["dims"][1:]:
                    vt = ("arr", vt)
                self.declare(name, vt, line)
                self.emit(ind, f"{self.safe(name)} = {val}", line)
                continue
            if it["init"] is not None:
                if it["init"].kind == "init":
                    vals = it["init"].vals
                    if len(vals) > 1:
                        raise CppError(line, f"'{name}' dizi değil, tek değer alır")
                    s, t = self.ex(vals[0]) if vals else ("0", "int")
                else:
                    s, t = self.ex(it["init"])
                if ty == "auto":
                    ty_ = t if t in ("int", "double", "bool", "string") else "obj"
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
                    self.const_vals[self.safe(name)] = eval(val, {"__builtins__": {}, "__v_int": int, "__v_float": float,
                                                                  "__v_bool": bool, "__v_idiv": _idiv, "__v_div": _div,
                                                                  "__v_imod": _imod}, dict(self.const_vals))
                except Exception:
                    pass
            self.emit(ind, f"{self.safe(name)} = {val}", line)

    def prescan_globals(self, items, fn):
        """Fonksiyon gövdeleri çevrilirken globaller bilinmeli: tüm global tanımları (türüyle) önceden kaydet."""
        if getattr(self, "_pre", False):
            return
        self._pre = True
        g = Gen(self.ns_names)
        g.funcs, g.consts, g.const_vals = self.funcs, set(), dict(self.const_vals)
        g.globals = dict(self.globals)
        for it in items:
            if it.kind == "decl":
                g.decl(0, it, local=False)
        self.pre_globals = g.globals
        self.consts |= g.consts
        self.const_vals.update(g.const_vals)

    def function(self, fn):
        self.cur_func = fn
        self.scopes = [{}]
        params = []
        for p in fn.params:
            t = ("arr", p["t"]) if p["arr"] else p["t"]
            self.declare(p["name"], t, fn.line)
            params.append(self.safe(p["name"]) + (f"={self.ex(p['default'])[0]}" if p["default"] is not None else ""))
        head = len(self.lines)
        self.emit(0, f"def {self.safe(fn.name)}({', '.join(params)}):", fn.line)
        self.assigned_globals = set()
        mark = len(self.lines)
        self.stmts(1, fn.body.body)
        if self.assigned_globals:
            self.lines.insert(mark, (1, "global " + ", ".join(sorted(self.assigned_globals)), fn.line))
        for p in fn.params:                                     # değiştirilen skaler referans parametre
            if p["ref"] and not p["const"] and p["t"] in ("int", "double", "bool"):
                nm = self.safe(p["name"])
                if any(re.match(rf"\s*{re.escape(nm)}\s*[-+*/%&|^<>]?=(?!=)", t) for _, t, _ in self.lines[mark:]):
                    raise CppError(fn.line, f"{fn.name}(): referans parametre '{p['name']}' değiştiriliyor; "
                                            "bu simülasyonda desteklenmiyor (değeri return ile döndürün)")
        self.assigned_globals = None
        self.scopes = []
        self.cur_func = None
        return head

    def program(self, items):
        self.consts, self.const_vals = set(), {}
        # önce fonksiyon imzaları (bildirimden önce çağrılabilsinler)
        for it in items:
            if it.kind in ("func", "proto"):
                old = self.funcs.get(it.name)
                if old is not None and old.kind == "func" and it.kind == "func":
                    raise CppError(it.line, f"{it.name}() iki kez tanımlanmış (aşırı yükleme desteklenmiyor)")
                if old is None or it.kind == "func":
                    self.funcs[it.name] = it
        for name, it in self.funcs.items():
            if it.kind == "proto":
                raise CppError(it.line, f"{name}() bildirilmiş ama gövdesi yok")
        for it in (x for x in items if x.kind == "enum"):
            if it.kind == "enum":
                v = 0
                for n, e in it.vals:
                    if e is not None:
                        s, _ = self.ex(e)
                        try:
                            v = int(eval(s, {"__builtins__": {}}, dict(self.const_vals)))
                        except Exception:
                            raise CppError(it.line, "enum değeri sabit tamsayı olmalı") from None
                    self.declare(n, "int", it.line)
                    self.consts.add(n)
                    self.const_vals[self.safe(n)] = v
                    self.emit(0, f"{self.safe(n)} = {v}", it.line)
                    v += 1
        # fonksiyonlar global değişkenlerden önce tanımlanır: globallerin ilk değeri fonksiyon çağırabilir
        for it in items:
            if it.kind == "func":
                self.prescan_globals(items, it)
        for it in items:
            if it.kind == "func":
                self.function(it)
        for it in items:
            if it.kind == "decl":
                self.decl(0, it, local=False)


# ============================================================================= çalışma zamanı yardımcıları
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

    def __init__(self, path, ctx, source=None):
        self.path, self.ctx = path, ctx
        self.source = source if source is not None else open(path, encoding="utf8").read()
        self.current_line, self.status, self.done, self.error = None, "", False, None
        self.oto_fonk = None
        self._anlik = True
        self._dur = False
        import threading
        self._sira, self._dondu = threading.Event(), threading.Event()
        self._sayac, self._th, self._bekleyen = 0, None, None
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
            self.kod = compile(self.py_src, DOSYA, "exec")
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

        self.g.update(__name__="__main__", __builtins__={"str": str, "len": len, "True": True, "False": False, "None": None},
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

    def _calis(self):
        import sys
        sys.settrace(self._iz)
        try:
            self._sira.wait()
            self._sira.clear()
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
        except _Dur:
            pass
        except CppError as e:
            self.error, self.status = str(e), f"HATA {e}"
        except BaseException as e:                       # noqa: BLE001
            pl = _satir(e)
            line = self.lmap.get(pl) if pl else None
            line = line or self.current_line or 1
            msg = _hata_tr(e, self.source, line, self.g) if not isinstance(e, VexError) else str(e)
            if isinstance(e, RecursionError):
                msg = "fonksiyon kendini bitmeden çağırıyor (özyineleme sınırı)"
            self.error, self.status = f"satır {line}: {msg}", f"HATA satır {line}: {msg}"
        finally:
            sys.settrace(None)
            self.done = True
            self.current_line = None
            self._dondu.set()

    def _iz(self, frame, event, arg):
        if frame.f_code.co_filename != DOSYA:
            return None
        if event == "line":
            ln = self.lmap.get(frame.f_lineno)
            if ln:
                self.current_line = ln
            self._sayac += 1
            if self._sayac >= SATIR_DILIMI:
                if self._anlik:
                    if self._sayac >= 200000:
                        raise CppError(self.current_line or 1, "maç öncesi kod bitmiyor (sonsuz döngü?); bekleyen döngüleri autonomous() içine alın")
                else:
                    self._birak()
        return self._iz
