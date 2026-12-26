"""VEXcode V5 C++ dosyasını satır satır yürüten küçük yorumlayıcı (otonom için yeterli alt küme).

Desteklenen: global cihaz tanımları (motor, motor_group, inertial, smartdrive, digital_out, brain...),
void fonksiyonlar (parametreli de olur), yerel değişken (int/double/bool/float/auto), atama (=, +=, -=, *=, /=),
if / else, while, waitUntil(...), wait(...), cihaz metot çağrıları, Brain.Screen.print.
Desteklenmeyen bir yapı görülürse satır numarasıyla hata verir (sessizce atlamaz).
"""
import re

from . import api
from .api import Blocker, VexError

PRIM = r"(?:const\s+)?(?:int|double|float|bool|auto|long|unsigned|char|std::string|string)"
DEVTYPES = ("motor", "motor_group", "inertial", "gps", "smartdrive", "digital_out", "pneumatics", "brain", "competition", "controller")


class CppError(Exception):
    """Programdaki hata (C++ ya da Python). robot: hangi robotun programı (Runner doldurur)."""

    def __init__(self, line, msg):
        super().__init__(f"satır {line}: {msg}")
        self.line = line
        self.robot = None


def strip_comments(src):
    """Yorumları boşlukla değiştir (satır numaraları korunur)."""
    out, i, n = [], 0, len(src)
    while i < n:
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " " for c in src[i:j]))
            i = j
        elif src[i] == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def py(expr):
    """C++ ifadesini Python'a çevir."""
    e = re.sub(r"\b(?:vex|std|this_thread|directionType|rotationUnits|distanceUnits|velocityUnits|percentUnits|timeUnits|brakeType|turnType|gearSetting)::", "", expr)
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    e = re.sub(r"\btrue\b", "True", e)
    e = re.sub(r"\bfalse\b", "False", e)
    e = re.sub(r"(?<![%\w.])(\d+\.\d*|\d+)f\b", r"\1", e)
    e = re.sub(r"\bsleep_for\s*\(", "wait(", e)
    return e.strip()


class Node:
    def __init__(self, kind, line, text="", **kw):
        self.kind, self.line, self.text = kind, line, text
        self.__dict__.update(kw)


def _sozdizimi(text, line, ifade=False):
    """Derleme anında sözdizimi denetimi (gerçek derleyici gibi: çalıştırmadan önce). Hatalıysa CppError."""
    t = text.strip()
    parcalar = [t]
    if not ifade:
        if re.match(r"(?:extern|class|struct|typedef|using)\b", t):
            return
        m = re.fullmatch(r"(?:const\s+)?(?:static\s+)?[A-Za-z_][\w:<>]*\s+([A-Za-z_]\w*)\s*(?:=\s*(.+))?", t, re.S)
        if m:
            parcalar = [m[2]] if m[2] else []
        else:
            m = re.fullmatch(r"(\w+)\s*([-+*/]?=)(?!=)\s*(.+)", t, re.S)
            if m and m[2] != "==":
                parcalar = [m[3]]
            elif re.fullmatch(r"\w+\s*(\+\+|--)", t):
                parcalar = []
    for e in parcalar:
        try:
            compile(py(e), "<cpp>", "eval")
        except SyntaxError:
            if "\n" in e.strip():
                raise CppError(line, "satır sonunda ';' eksik")
            raise CppError(line, f"sözdizimi hatası: {e.strip()[:60]}")


class Parser:
    def __init__(self, src):
        self.src = strip_comments(src)
        self.lines = [0]
        for k, c in enumerate(self.src):
            if c == "\n":
                self.lines.append(k + 1)

    def line_of(self, pos):
        lo, hi = 0, len(self.lines) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.lines[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    def skip_ws(self, i, end):
        while i < end and self.src[i].isspace():
            i += 1
        return i

    def match_paren(self, i, open_="(", close=")"):
        depth, n = 0, len(self.src)
        while i < n:
            c = self.src[i]
            if c == '"':
                i += 1
                while i < n and self.src[i] != '"':
                    i += 2 if self.src[i] == "\\" else 1
            elif c == open_:
                depth += 1
            elif c == close:
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        raise CppError(self.line_of(i), f"'{open_}' kapanmamış")

    def until_semicolon(self, i, end):
        depth = 0
        while i < end:
            c = self.src[i]
            if c == '"':
                i += 1
                while i < end and self.src[i] != '"':
                    i += 2 if self.src[i] == "\\" else 1
            elif c in "([":
                depth += 1
            elif c in ")]":
                depth -= 1
                if depth < 0:
                    raise CppError(self.line_of(i), f"fazladan '{c}'")
            elif c == ";" and depth == 0:
                return i
            i += 1
        raise CppError(self.line_of(i), "';' eksik")

    # --------------------------------------------------------------- en üst düzey
    def top(self):
        """(global ifadeler, fonksiyonlar)"""
        i, end = 0, len(self.src)
        decls, funcs = [], {}
        while True:
            i = self.skip_ws(i, end)
            if i >= end:
                break
            if self.src[i] == "#":
                i = self.src.find("\n", i)
                i = end if i < 0 else i
                continue
            m = re.compile(r"(?:static\s+)?(?:void|int|double|bool|float)\s+(\w+)\s*\(([^)]*)\)\s*\{").match(self.src, i)
            if m:
                close = self.match_paren(m.end() - 1, "{", "}")
                params = [p.split()[-1].strip("&*") for p in m[2].split(",") if p.strip() and p.strip() != "void"]
                funcs[m[1]] = dict(params=params, body=self.block(m.end(), close), line=self.line_of(i))
                i = close + 1
                continue
            j = self.until_semicolon(i, end)
            text = self.src[i:j].strip()
            if not text.startswith("using namespace"):
                _sozdizimi(text, self.line_of(i))
                decls.append(Node("stmt", self.line_of(i), text))
            i = j + 1
        return decls, funcs

    # --------------------------------------------------------------- blok
    def block(self, i, end):
        nodes = []
        while True:
            i = self.skip_ws(i, end)
            if i >= end:
                return nodes
            node, i = self.statement(i, end)
            if node:
                nodes.append(node)

    def body_or_stmt(self, i, end):
        i = self.skip_ws(i, end)
        if self.src[i] == "{":
            close = self.match_paren(i, "{", "}")
            return self.block(i + 1, close), close + 1
        node, j = self.statement(i, end)
        return ([node] if node else []), j

    def statement(self, i, end):
        s, line = self.src, self.line_of(i)
        if s[i] == "{":
            close = self.match_paren(i, "{", "}")
            return Node("block", line, body=self.block(i + 1, close)), close + 1
        if s[i] == ";":
            return None, i + 1
        m = re.compile(r"(if|while)\s*\(").match(s, i)
        if m:
            close = self.match_paren(m.end() - 1)
            cond = s[m.end():close]
            _sozdizimi(cond, line, ifade=True)
            body, j = self.body_or_stmt(close + 1, end)
            if m[1] == "while":
                return Node("while", line, s[i:close + 1], cond=cond, body=body), j
            k = self.skip_ws(j, end)
            other = []
            if re.compile(r"else\b").match(s, k):
                other, j = self.body_or_stmt(k + 4, end)
            return Node("if", line, s[i:close + 1], cond=cond, body=body, other=other), j
        if re.compile(r"(for|do|switch)\b").match(s, i):
            raise CppError(line, "for/do/switch bu yorumlayıcıda desteklenmiyor (while kullanın)")
        j = self.until_semicolon(i, end)
        text = s[i:j].strip()
        if text.startswith("return"):
            return Node("return", line, text), j + 1
        if text == "break":
            return Node("break", line, text), j + 1
        m = re.fullmatch(r"waitUntil\s*\((.*)\)", text, re.S)
        if m:
            _sozdizimi(m[1], line, ifade=True)
            return Node("waituntil", line, text, cond=m[1]), j + 1
        _sozdizimi(text, line)
        return Node("stmt", line, text), j + 1


def _anlasilir(e, text, ns):
    """Python hatasını kullanıcının anlayacağı C++ diline çevir (yakın ad önerisiyle)."""
    import difflib
    if isinstance(e, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", str(e))
        if m:
            nesne = next((k for k, v in ns.items() if type(v).__name__ == m[1] and re.search(rf"\b{k}\s*\.", text)), m[1])
            obj = ns.get(nesne)
            adlar = [a for a in dir(obj) if not a.startswith("_")] if obj is not None else []
            oneri = difflib.get_close_matches(m[2], adlar, 1)
            return f"'{nesne}' için '{m[2]}' diye bir komut yok" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else "")
    if isinstance(e, NameError):
        m = re.search(r"name '(\w+)' is not defined", str(e))
        if m:
            oneri = difflib.get_close_matches(m[1], [k for k in ns if not k.startswith("_")], 1)
            return f"'{m[1]}' tanımlı değil" + (f" (bunu mu demek istediniz: {oneri[0]}?)" if oneri else "")
    if isinstance(e, TypeError):
        m = re.search(r"(\w+)\(\) takes (?:from )?(\d+)(?: to (\d+))? positional arguments? but (\d+) (?:were|was) given", str(e))
        if m:
            lo, hi, n = int(m[2]) - 1, int(m[3] or m[2]) - 1, int(m[4]) - 1
            return f"{m[1]}() {lo if lo == hi else f'{lo}-{hi}'} argüman alır, {n} verildi"
        m = re.search(r"(\w+)\(\) missing (\d+) required positional argument", str(e))
        if m:
            return f"{m[1]}(): {m[2]} argüman eksik"
        return f"{text.strip()[:60]}: argüman türü yanlış ({e})"
    if isinstance(e, IndexError):
        return "dizi sınırı aşıldı (indis dizinin boyutundan büyük ya da eşit)"
    if isinstance(e, KeyError):
        return f"{e.args[0]!r} burada geçerli değil (birim yerine başka bir şey verilmiş olabilir: ör. driveFor(forward, 300, mm))"
    if isinstance(e, ZeroDivisionError):
        return f"{text.strip()[:60]}: sıfıra bölme"
    return f"{text.strip()[:70]} -> {type(e).__name__}: {e}"


class _Return(Exception):
    pass


class _Break(Exception):
    pass


class Program:
    """Bir robotun C++ programı. tick() her 10 ms'de çağrılır; current_line o an çalışan satır."""

    def __init__(self, path, ctx, source=None):
        self.path, self.ctx = path, ctx
        self.source = source if source is not None else open(path, encoding="utf8").read()
        self.ns = api.namespace(ctx)
        p = Parser(self.source)
        decls, self.funcs = p.top()
        for d in decls:
            self._exec_global(d)
        if "autonomous" not in self.funcs:
            raise CppError(1, "autonomous() fonksiyonu yok")
        self.current_line, self.status, self.done, self.error = None, "", False, None
        self.gen = None

    def _exec_global(self, n):
        t = n.text
        try:
            m = re.fullmatch(r"(\w+)\s+(\w+)\s*(?:=\s*(.+))?", t, re.S)
            if m and m[1] in DEVTYPES:
                self.ns[m[2]] = eval(py(m[3]), self.ns) if m[3] else self.ns[m[1]]()
                return
            if re.match(r"(?:extern|class|struct|typedef)\b", t):
                return
            self._simple(n, self.ns)
        except CppError:
            raise
        except Exception as e:
            raise CppError(n.line, f"{t[:60]} -> {type(e).__name__}: {e}")

    def _simple(self, n, ns):
        """Bildirim / atama / ifade. Blocker dönerse döndürür."""
        t = n.text
        m = re.fullmatch(PRIM + r"\s+(\w+)\s*(?:=\s*(.+))?", t, re.S)
        if m:
            ns[m[1]] = eval(py(m[2]), ns) if m[2] else 0
            return None
        m = re.fullmatch(r"(\w+)\s*([-+*/]?=)(?!=)\s*(.+)", t, re.S)
        if m and m[2] != "==":
            v = eval(py(m[3]), ns)
            ns[m[1]] = v if m[2] == "=" else eval(f"ns[{m[1]!r}] {m[2][0]} v", {"ns": ns, "v": v})
            return None
        m = re.fullmatch(r"(\w+)\s*(\+\+|--)", t)
        if m:
            ns[m[1]] += 1 if m[2] == "++" else -1
            return None
        return eval(py(t), ns)

    # --------------------------------------------------------------- yürütme
    def start(self):
        if "pre_auton" in self.funcs:                 # maç öncesi: anında (bekleme yok)
            for _ in self._run(self.funcs["pre_auton"]["body"], self.ns, instant=True):
                pass
        self.gen = self._run(self.funcs["autonomous"]["body"], self.ns)
        self.current_line, self.status = None, "hazır (pre_auton bitti)"

    def tick(self):
        if self.done or self.gen is None:
            return
        try:
            next(self.gen)
        except StopIteration:
            self.done, self.current_line, self.status = True, None, "autonomous() bitti"
        except _Return:
            self.done, self.current_line, self.status = True, None, "autonomous() bitti"
        except CppError as e:
            self.done, self.error, self.status = True, str(e), f"HATA {e}"
            self.ctx.match.log(f"r{self.ctx.idx} PROGRAM HATASI: {e}")

    def stop(self):
        self.gen, self.done = None, True

    def _call_user(self, n, ns, instant):
        m = re.fullmatch(r"(\w+)\s*\((.*)\)", n.text, re.S)
        if not m or m[1] not in self.funcs:
            return None
        f = self.funcs[m[1]]
        args = eval(f"({py(m[2])},)", ns) if m[2].strip() else ()
        if len(args) != len(f["params"]):
            raise CppError(n.line, f"{m[1]}() {len(f['params'])} argüman bekliyor")
        local = dict(ns)
        local.update(zip(f["params"], args))
        return self._run(f["body"], local, instant, frame=True)

    def _run(self, nodes, ns, instant=False, frame=False):
        try:
            for n in nodes:
                yield from self._node(n, ns, instant)
        except _Return:
            if not frame:
                raise

    def _node(self, n, ns, instant):
        self.current_line = n.line
        try:
            if n.kind == "block":
                yield from self._run(n.body, ns, instant)
            elif n.kind == "return":
                raise _Return()
            elif n.kind == "break":
                raise _Break()
            elif n.kind == "if":
                yield from self._run(n.body if eval(py(n.cond), ns) else n.other, ns, instant)
            elif n.kind == "while":
                spins = 0
                while eval(py(n.cond), ns):
                    if instant:
                        spins += 1
                        if spins > 1000:
                            break
                    before = self.ctx.now()
                    try:
                        yield from self._run(n.body, ns, instant)
                    except _Break:
                        break
                    self.current_line = n.line
                    if self.ctx.now() == before and not instant:
                        yield                              # beklemesiz döngü de 10 ms'de bir döner
            elif n.kind == "waituntil":
                self.status = n.text
                while not instant and not eval(py(n.cond), ns):
                    yield
            else:
                sub = self._call_user(n, ns, instant)
                if sub is not None:
                    yield from sub
                    return
                self.status = n.text
                res = self._simple(n, ns)
                if isinstance(res, Blocker) and not instant:
                    while not res.done():
                        yield
        except (CppError, _Return, _Break, GeneratorExit):
            raise
        except VexError as e:
            raise CppError(n.line, str(e))
        except Exception as e:
            raise CppError(n.line, _anlasilir(e, n.text, ns))


def derle(path, match, i, src):
    """Kaynağı yalnız derle (çalıştırma, maça dokunma). Hata: CppError."""
    from .hardware import donanim
    ctx = api.Ctx(match, i, donanim(match.robots[i].name))
    if str(path).lower().endswith(".py"):
        from .pyrun import PyProgram as P
    else:
        from .cpp import CppProgram as P
    P(path, ctx, src)


class Runner:
    """Maç + robot programları: 10 ms'lik tikler, 15 s'de otonom biter."""

    def __init__(self, match, programs):
        from .hardware import donanim
        self.match = match
        self.ctx, self.progs = [], []
        for item in programs:                       # (robot, dosya) ya da (robot, dosya, kaynak metni)
            i, path = item[0], item[1]
            src = item[2] if len(item) > 2 else None
            ctx = api.Ctx(match, i, donanim(match.robots[i].name))
            self.ctx.append(ctx)
            if not (path or src is not None):
                self.progs.append(None)
                continue
            try:
                if str(path).lower().endswith(".py"):
                    from .pyrun import PyProgram
                    self.progs.append(PyProgram(path, ctx, src))
                else:
                    from .cpp import CppProgram
                    self.progs.append(CppProgram(path, ctx, src))
            except CppError as e:
                e.robot = i
                self.kapat()
                raise
        for i, p in enumerate(self.progs):
            if not p:
                continue
            try:
                p.start()
            except CppError as e:
                e.robot = i
                self.kapat()
                raise
        for c in self.ctx:
            c.update(0.0)
        self.over = False

    def tick(self):
        if self.over:
            self.match.step(api.TICK)
            return
        for p in self.progs:
            if p:
                p.tick()
        for c in self.ctx:
            c.update(api.TICK)
        self.match.step(api.TICK)
        if self.match.t >= self.match.seconds - 1e-9:
            self.over = True
            for p, c in zip(self.progs, self.ctx):
                if p:
                    p.stop()
                c.disable()
            self.match.finish()
            if self.match.ikili:
                r = self.match.result["ittifak"]
                self.match.log(f"OTONOM BİTTİ: kırmızı {r[1]['puan']} - mavi {r[-1]['puan']}")
                return
            if self.match.skills:
                r = self.match.result
                self.match.log(f"SKILLS BİTTİ: {r['puan']} puan (" + ("orta alanda bitti" if r["ortada"] else "orta alanda bitmedi") + ")")
                return
            self.match.log("OTONOM BİTTİ: " + ("AWP KAZANILDI" if self.match.result["awp"] else "AWP YOK (" + "; ".join(self.match.result["neden"]) + ")"))

    def kapat(self):
        """Programları durdur (Python iş parçacıkları biter). Koşucuyu bırakmadan önce çağırın."""
        for p in self.progs:
            if p:
                p.stop()

    def run(self, seconds=None):
        n = int(round((seconds or self.match.seconds) / api.TICK))
        for _ in range(n):
            self.tick()
        return self.match.result
