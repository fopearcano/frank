"""
FRANK - Phase 4: minimal interpreter for the subset of Siemens SCL (IEC 61131-3 Structured Text)
used in 04_plc_automation/src.

Purpose: run the delivered PLC source code in Python test benches (plant models) so the program that
goes into TIA Portal is the program that was verified. S7-1200 REAL is 32-bit: REAL results are
rounded to float32. This is NOT a TIA Portal compiler: syntax accepted here must still be compiled
in TIA Portal ("External source files" -> "Generate blocks from source").

Supported: TYPE (STRUCT), FUNCTION_BLOCK, FUNCTION (Void), DATA_BLOCK (global and instance),
ORGANIZATION_BLOCK; VAR_INPUT/VAR_OUTPUT/VAR_IN_OUT/VAR/VAR_TEMP/VAR CONSTANT; Bool, Int, DInt,
Word, DWord, Real, LReal, Array[lo..hi] of <type>, Struct, UDT, multi-instance FBs; statements :=,
IF/ELSIF/ELSE, CASE, FOR, RETURN, EXIT, REGION, FB/FC calls; expressions with OR XOR AND & NOT,
comparisons, + - * / MOD **, slice access .%Xn, built-in MIN MAX LIMIT ABS SQRT EXP LN TRUNC ROUND
and *_TO_* conversions. Global tags (I/O) are plain names in Program.tags.
"""
from __future__ import annotations

import copy
import math
import pathlib
import re
import struct

TOKEN_RE = re.compile(r"""
 (?P<ws>\s+)
|(?P<lc>//[^\n]*)
|(?P<bc>\(\*.*?\*\))
|(?P<attr>\{[^}]*\})
|(?P<num>\d+\#[0-9A-Fa-f_]+|\d[\d_]*\.\d[\d_]*(?:[eE][+-]?\d+)?|\d[\d_]*[eE][+-]?\d+|\d[\d_]*)
|(?P<qid>"[^"]+")
|(?P<str>'[^']*')
|(?P<slice>%X\d+)
|(?P<id>\#?[A-Za-z_][A-Za-z0-9_]*)
|(?P<op>:=|=>|<=|>=|<>|\*\*|\.\.|[-+*/=<>()\[\],;:.&])
""", re.S | re.X)

ELEM = {"BOOL", "INT", "DINT", "SINT", "USINT", "UINT", "UDINT", "WORD", "DWORD", "BYTE", "REAL",
        "LREAL", "TIME"}
INT_BITS = {"INT": (16, True), "DINT": (32, True), "SINT": (8, True), "USINT": (8, False),
            "UINT": (16, False), "UDINT": (32, False), "WORD": (16, False), "DWORD": (32, False),
            "BYTE": (8, False), "TIME": (32, True)}


def f32(x: float) -> float:
    return struct.unpack("f", struct.pack("f", float(x)))[0]


class SCLError(Exception):
    pass


class _Return(Exception):
    pass


class _Exit(Exception):
    pass


# ============================================================================ lexer / parser
class Tok:
    __slots__ = ("kind", "val", "up", "local", "line")

    def __init__(self, kind, val, line):
        self.kind, self.line = kind, line
        self.local = kind == "id" and val.startswith("#")
        self.val = val[1:] if self.local else val
        self.up = self.val.upper() if kind in ("id", "op", "slice") else self.val

    def __repr__(self):
        return f"{self.kind}:{self.val}@{self.line}"


def tokenize(text: str) -> list[Tok]:
    out, pos, line = [], 0, 1
    while pos < len(text):
        m = TOKEN_RE.match(text, pos)
        if not m:
            raise SCLError(f"line {line}: cannot tokenize {text[pos:pos + 20]!r}")
        kind, val = m.lastgroup, m.group()
        if kind not in ("ws", "lc", "bc", "attr"):
            out.append(Tok(kind, val, line))
        line += val.count("\n")
        pos = m.end()
    out.append(Tok("eof", "", line))
    return out


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    # helpers ---------------------------------------------------------------------
    @property
    def cur(self):
        return self.t[self.i]

    def peek(self, k=1):
        return self.t[min(self.i + k, len(self.t) - 1)]

    def at(self, *ups):
        return self.cur.kind in ("id", "op") and self.cur.up in ups

    def take(self, up=None):
        tk = self.cur
        if up is not None and not (tk.kind in ("id", "op") and tk.up == up):
            raise SCLError(f"line {tk.line}: expected {up}, got {tk.val!r}")
        self.i += 1
        return tk

    def opt(self, up):
        if self.at(up):
            self.i += 1
            return True
        return False

    # program ---------------------------------------------------------------------
    def program(self, prog):
        while self.cur.kind != "eof":
            kw = self.take().up
            if kw == "TYPE":
                name = self.take().val.strip('"')
                self._skip_header(("STRUCT",))
                prog.types[name] = self.type_()
                self.opt(";")
                self.take("END_TYPE")
            elif kw in ("FUNCTION_BLOCK", "FUNCTION", "ORGANIZATION_BLOCK"):
                name = self.take().val.strip('"')
                if kw == "FUNCTION" and self.opt(":"):
                    self.take()
                self._skip_header(("VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT", "VAR", "VAR_TEMP", "BEGIN"))
                sections = self.var_sections()
                self.take("BEGIN")
                body = self.stmts(("END_" + kw,))
                self.take("END_" + kw)
                target = prog.fbs if kw == "FUNCTION_BLOCK" else prog.fcs if kw == "FUNCTION" else prog.obs
                target[name] = dict(name=name, sections=sections, body=body, kind=kw)
            elif kw == "DATA_BLOCK":
                name = self.take().val.strip('"')
                self._skip_header(("VAR", "STRUCT", "BEGIN"), qid_stops=True)
                if self.cur.kind == "qid":
                    prog.dbs_decl[name] = ("instance", self.take().val.strip('"'))
                elif self.at("STRUCT"):
                    prog.dbs_decl[name] = ("struct", self.type_())
                    self.opt(";")
                else:
                    prog.dbs_decl[name] = ("struct", ("struct", self.var_sections()[0][1]))
                self.take("BEGIN")
                while not self.at("END_DATA_BLOCK"):
                    self.i += 1
                self.take("END_DATA_BLOCK")
            else:
                raise SCLError(f"line {self.cur.line}: unexpected block keyword {kw}")

    def _skip_header(self, stops, qid_stops=False):
        while not (self.at(*stops) or (qid_stops and self.cur.kind == "qid")):
            if self.cur.kind == "eof":
                raise SCLError("unexpected end of file in block header")
            self.i += 1

    def var_sections(self):
        secs = []
        while self.at("VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT", "VAR", "VAR_TEMP"):
            kind = self.take().up
            if kind == "VAR" and self.opt("CONSTANT"):
                kind = "VAR_CONSTANT"
            self.opt("RETAIN") or self.opt("NON_RETAIN")
            secs.append((kind, self.decls(("END_VAR",))))
            self.take("END_VAR")
        return secs

    def decls(self, ends):
        out = []
        while not self.at(*ends):
            name = self.take().val
            self.take(":")
            typ = self.type_()
            init = None
            if self.opt(":="):
                init = self.init_value()
            self.take(";")
            out.append((name, typ, init))
        return out

    def type_(self):
        tk = self.take()
        if tk.kind == "qid":
            return ("named", tk.val.strip('"'))
        if tk.up in ELEM:
            return ("elem", tk.up)
        if tk.up == "ARRAY":
            self.take("[")
            lo = self.int_const()
            self.take("..")
            hi = self.int_const()
            self.take("]")
            self.take("OF")
            return ("array", lo, hi, self.type_())
        if tk.up == "STRUCT":
            d = self.decls(("END_STRUCT",))
            self.take("END_STRUCT")
            return ("struct", d)
        raise SCLError(f"line {tk.line}: unknown type {tk.val}")

    def int_const(self):
        neg = self.opt("-")
        v = _num(self.take().val)
        return -v if neg else v

    def init_value(self):
        if self.opt("["):
            vals = []
            while not self.opt("]"):
                vals.append(self.init_value())
                self.opt(",")
            return ("list", vals)
        neg = self.opt("-")
        tk = self.take()
        if tk.up in ("TRUE", "FALSE"):
            return tk.up == "TRUE"
        v = _num(tk.val)
        return -v if neg else v

    # statements ------------------------------------------------------------------
    def stmts(self, ends):
        out = []
        while not self.at(*ends):
            if self.cur.kind == "eof":
                raise SCLError(f"unexpected end of file, expected one of {ends}")
            s = self.stmt()
            if s is not None:
                out.append(s)
        return out

    def stmt(self):
        tk = self.cur
        if self.opt(";"):
            return None
        if self.opt("IF"):
            branches = [(self.expr(), None)]
            self.take("THEN")
            branches[0] = (branches[0][0], self.stmts(("ELSIF", "ELSE", "END_IF")))
            other = []
            while self.opt("ELSIF"):
                c = self.expr()
                self.take("THEN")
                branches.append((c, self.stmts(("ELSIF", "ELSE", "END_IF"))))
            if self.opt("ELSE"):
                other = self.stmts(("END_IF",))
            self.take("END_IF")
            self.opt(";")
            return ("if", branches, other, tk.line)
        if self.opt("CASE"):
            sel = self.expr()
            self.take("OF")
            cases, other = [], []
            while not self.at("ELSE", "END_CASE"):
                labels = []
                while True:
                    a = self.int_const()
                    b = self.int_const() if self.opt("..") else a
                    labels.append((a, b))
                    if not self.opt(","):
                        break
                self.take(":")
                body = []
                while not (self.at("ELSE", "END_CASE") or self._label_ahead()):
                    s = self.stmt()
                    if s is not None:
                        body.append(s)
                cases.append((labels, body))
            if self.opt("ELSE"):
                other = self.stmts(("END_CASE",))
            self.take("END_CASE")
            self.opt(";")
            return ("case", sel, cases, other, tk.line)
        if self.opt("FOR"):
            var = self.lvalue()
            self.take(":=")
            a = self.expr()
            self.take("TO")
            b = self.expr()
            step = self.expr() if self.opt("BY") else ("lit", 1)
            self.take("DO")
            body = self.stmts(("END_FOR",))
            self.take("END_FOR")
            self.opt(";")
            return ("for", var, a, b, step, body, tk.line)
        if self.opt("RETURN"):
            self.opt(";")
            return ("return",)
        if self.opt("EXIT"):
            self.opt(";")
            return ("exit",)
        if self.opt("REGION"):
            self.take()                     # single-word region name
            body = self.stmts(("END_REGION",))
            self.take("END_REGION")
            self.opt(";")
            return ("block", body)
        lv = self.lvalue()
        if self.opt(":="):
            e = self.expr()
            self.take(";")
            return ("assign", lv, e, tk.line)
        if self.opt("("):
            args = self.args()
            self.take(";")
            return ("callstmt", lv, args, tk.line)
        raise SCLError(f"line {tk.line}: cannot parse statement at {tk.val!r}")

    def _label_ahead(self):
        k = 1 if self.cur.kind == "op" and self.cur.up == "-" else 0
        tk, nx = self.peek(k), self.peek(k + 1)
        return tk.kind == "num" and nx.kind == "op" and nx.up in (":", ",", "..")

    def args(self):
        named, pos = {}, []
        while not self.opt(")"):
            if self.cur.kind == "id" and self.peek().kind == "op" and self.peek().up in (":=", "=>"):
                name = self.take().up
                if self.take().up == "=>":
                    named["=>" + name] = self.lvalue()
                else:
                    named[name] = self.expr()
            else:
                pos.append(self.expr())
            self.opt(",")
        return named, pos

    # expressions -----------------------------------------------------------------
    def expr(self):
        return self._bin(0)

    LEVELS = [("OR",), ("XOR",), ("AND", "&"), ("=", "<>"), ("<", ">", "<=", ">="), ("+", "-"),
              ("*", "/", "MOD")]

    def _bin(self, lvl):
        if lvl == len(self.LEVELS):
            return self.unary()
        a = self._bin(lvl + 1)
        while self.cur.kind in ("op", "id") and self.cur.up in self.LEVELS[lvl]:
            op = self.take().up
            op = "AND" if op == "&" else op
            a = ("bin", op, a, self._bin(lvl + 1))
        return a

    def unary(self):
        if self.opt("-"):
            return ("un", "-", self.unary())
        if self.opt("+"):
            return self.unary()
        if self.opt("NOT"):
            return ("un", "NOT", self.unary())
        a = self.primary()
        if self.opt("**"):
            return ("bin", "**", a, self.unary())
        return a

    def primary(self):
        tk = self.cur
        if self.opt("("):
            e = self.expr()
            self.take(")")
            return e
        if tk.kind == "num":
            self.i += 1
            return ("lit", _num(tk.val))
        if tk.kind == "id" and tk.up in ("TRUE", "FALSE"):
            self.i += 1
            return ("lit", tk.up == "TRUE")
        if tk.kind == "id" and not tk.local and self.peek().kind == "op" and self.peek().up == "(":
            self.i += 2
            named, pos = self.args()
            return ("fn", tk.up, named, pos, tk.line)
        return ("lv", self.lvalue())

    def lvalue(self):
        tk = self.take()
        if tk.kind == "qid":
            node = ("g", tk.val.strip('"'))
        elif tk.kind == "id":
            node = ("n", tk.val)
        else:
            raise SCLError(f"line {tk.line}: expected a variable, got {tk.val!r}")
        while True:
            if self.opt("."):
                nx = self.take()
                node = ("bit", node, int(nx.val[2:])) if nx.kind == "slice" else ("m", node, nx.val)
            elif self.opt("["):
                idx = [self.expr()]
                while self.opt(","):
                    idx.append(self.expr())
                self.take("]")
                node = ("i", node, idx)
            else:
                return node


def _num(s: str):
    s = s.replace("_", "")
    if "#" in s:
        base, digits = s.split("#")
        return int(digits, int(base))
    if any(c in s for c in ".eE"):
        return float(s)
    return int(s)


# ============================================================================ runtime values
class Arr:
    __slots__ = ("lo", "data", "etype")

    def __init__(self, lo, data, etype):
        self.lo, self.data, self.etype = lo, data, etype

    def __repr__(self):
        return f"Arr[{self.lo}]{self.data}"


class Struct:
    __slots__ = ("vals", "types")

    def __init__(self, vals, types):
        self.vals, self.types = vals, types

    def __getitem__(self, k):
        return self.vals[k]

    def __repr__(self):
        return f"Struct{self.vals}"


class Inst:
    """FB instance: its interface + static variables."""
    __slots__ = ("fb", "vars")

    def __init__(self, fb, vars_):
        self.fb, self.vars = fb, vars_

    def __getitem__(self, k):
        return self.vars.vals[k]


class Program:
    def __init__(self, paths, tags=None):
        self.types, self.fbs, self.fcs, self.obs, self.dbs_decl = {}, {}, {}, {}, {}
        for p in paths:
            Parser(tokenize(pathlib.Path(p).read_text(encoding="utf-8"))).program(self)
        self.tags = dict(tags or {})
        self.dbs = {}
        for name, (kind, t) in self.dbs_decl.items():
            if kind == "instance":
                self.dbs[name] = self.new_instance(t)
            else:
                self.dbs[name] = self.default(t)

    # construction ----------------------------------------------------------------
    def resolve(self, t):
        while t[0] == "named" and t[1] in self.types:
            t = self.types[t[1]]
        return t

    def default(self, t, init=None):
        t = self.resolve(t)
        if t[0] == "elem":
            n = t[1]
            if init is not None:
                return coerce(t, init)
            return False if n == "BOOL" else 0.0 if n in ("REAL", "LREAL") else 0
        if t[0] == "array":
            _, lo, hi, et = t
            n = hi - lo + 1
            if isinstance(init, tuple) and init[0] == "list":
                vals = list(init[1]) + [None] * (n - len(init[1]))
            else:
                vals = [None] * n
            return Arr(lo, [self.default(et, v) for v in vals[:n]], et)
        if t[0] == "struct":
            vals, types = {}, {}
            for name, ty, ini in t[1]:
                types[name] = self.resolve(ty)
                vals[name] = self.default(ty, ini)
            return Struct(vals, types)
        if t[0] == "named" and t[1] in self.fbs:
            return self.new_instance(t[1])
        raise SCLError(f"unknown type {t}")

    def new_instance(self, fb_name):
        fb = self.fbs[fb_name]
        decls = [d for kind, ds in fb["sections"] if kind not in ("VAR_TEMP", "VAR_CONSTANT") for d in ds]
        return Inst(fb, self.default(("struct", decls)))

    # execution -------------------------------------------------------------------
    def call(self, inst_or_name, **inputs):
        """Call an FB instance (Inst or instance-DB name) from Python with input values."""
        inst = self.dbs[inst_or_name] if isinstance(inst_or_name, str) else inst_or_name
        for k, v in inputs.items():
            _assign_field(inst.vars, k, v)
        self._run(inst.fb, inst.vars)
        return inst

    def run_ob(self, name):
        self._run(self.obs[name], None)

    def _run(self, blk, inst_vars, fc_inputs=None):
        temps = self.default(("struct", [d for k, ds in blk["sections"] if k == "VAR_TEMP" for d in ds]))
        consts = self.default(("struct", [d for k, ds in blk["sections"] if k == "VAR_CONSTANT" for d in ds]))
        scopes = [s for s in (temps, fc_inputs, inst_vars, consts) if s is not None]
        try:
            self._exec(blk["body"], scopes)
        except _Return:
            pass

    def _exec(self, stmts, sc):
        for s in stmts:
            k = s[0]
            if k == "assign":
                self._set(s[1], sc, self._eval(s[2], sc), s[3])
            elif k == "if":
                for cond, body in s[1]:
                    c = self._eval(cond, sc)
                    if not isinstance(c, bool):
                        raise SCLError(f"line {s[3]}: IF condition is not Bool")
                    if c:
                        self._exec(body, sc)
                        break
                else:
                    self._exec(s[2], sc)
            elif k == "case":
                v = self._eval(s[1], sc)
                for labels, body in s[2]:
                    if any(a <= v <= b for a, b in labels):
                        self._exec(body, sc)
                        break
                else:
                    self._exec(s[3], sc)
            elif k == "for":
                a, b, st = (self._eval(x, sc) for x in s[2:5])
                i = a
                try:
                    while (i <= b) if st > 0 else (i >= b):
                        self._set(s[1], sc, i, s[6])
                        self._exec(s[5], sc)
                        i = self._eval(("lv", s[1]), sc) + st
                except _Exit:
                    pass
            elif k == "block":
                self._exec(s[1], sc)
            elif k == "callstmt":
                self._callstmt(s, sc)
            elif k == "return":
                raise _Return()
            elif k == "exit":
                raise _Exit()

    def _callstmt(self, s, sc):
        _, lv, (named, pos), line = s
        if lv[0] == "g" and lv[1] in self.fcs:
            fc = self.fcs[lv[1]]
            ins = self.default(("struct", [d for k, ds in fc["sections"] if k == "VAR_INPUT" for d in ds]))
            for k, e in named.items():
                _assign_field(ins, _field_name(ins, k), self._eval(e, sc))
            self._run(fc, None, ins)
            return
        inst = self._ref(lv, sc).get()
        if not isinstance(inst, Inst):
            raise SCLError(f"line {line}: call of a non-FB {lv}")
        outs = {}
        for k, e in named.items():
            if k.startswith("=>"):
                outs[k[2:]] = e
            else:
                _assign_field(inst.vars, _field_name(inst.vars, k), self._eval(e, sc))
        self._run(inst.fb, inst.vars)
        for k, target in outs.items():
            self._set(target, sc, copy.deepcopy(inst.vars.vals[_field_name(inst.vars, k)]), line)

    # references ------------------------------------------------------------------
    def _ref(self, lv, sc):
        k = lv[0]
        if k == "n":
            for scope in sc:
                if lv[1] in scope.vals:
                    return _FieldRef(scope, lv[1])
            up = {n.upper(): n for scope in sc for n in scope.vals}
            for scope in sc:
                for n in scope.vals:
                    if n.upper() == lv[1].upper():
                        return _FieldRef(scope, n)
            raise SCLError(f"unknown variable #{lv[1]}")
        if k == "g":
            if lv[1] in self.dbs:
                return _DictRef(self.dbs, lv[1])
            if lv[1] not in self.tags:
                raise SCLError(f"unknown global tag \"{lv[1]}\"")
            return _DictRef(self.tags, lv[1])
        if k == "m":
            base = self._ref(lv[1], sc).get()
            st = base.vars if isinstance(base, Inst) else base
            if not isinstance(st, Struct):
                raise SCLError(f"member access .{lv[2]} on a non-struct")
            return _FieldRef(st, _field_name(st, lv[2]))
        if k == "i":
            arr = self._ref(lv[1], sc).get()
            idx = self._eval(lv[2][0], sc)
            if not isinstance(arr, Arr) or not isinstance(idx, int):
                raise SCLError(f"bad array access {lv}")
            if not 0 <= idx - arr.lo < len(arr.data):
                raise SCLError(f"array index {idx} out of range")
            return _ArrRef(arr, idx - arr.lo)
        if k == "bit":
            return _BitRef(self._ref(lv[1], sc), lv[2])
        raise SCLError(f"bad lvalue {lv}")

    def _set(self, lv, sc, v, line):
        try:
            self._ref(lv, sc).set(v)
        except SCLError as e:
            raise SCLError(f"line {line}: {e}") from None

    # expressions -----------------------------------------------------------------
    def _eval(self, e, sc):
        k = e[0]
        if k == "lit":
            return e[1]
        if k == "lv":
            return self._ref(e[1], sc).get()
        if k == "bin":
            return _binop(e[1], self._eval(e[2], sc), self._eval(e[3], sc))
        if k == "un":
            v = self._eval(e[2], sc)
            if e[1] == "-":
                return f32(-v) if isinstance(v, float) else -v
            if isinstance(v, bool):
                return not v
            raise SCLError("NOT on a non-Bool value")
        if k == "fn":
            return self._fn(e, sc)
        raise SCLError(f"bad expression {e}")

    def _fn(self, e, sc):
        _, name, named, pos, line = e
        a = [self._eval(x, sc) for x in pos]
        nm = {k: self._eval(v, sc) for k, v in named.items()}
        if name in ("MIN", "MAX"):
            vals = a + [nm[k] for k in sorted(nm)]
            r = min(vals) if name == "MIN" else max(vals)
            return f32(r) if any(isinstance(v, float) for v in vals) else r
        if name == "LIMIT":
            mn, x, mx = (nm["MN"], nm["IN"], nm["MX"]) if nm else a
            r = min(max(x, mn), mx)
            return f32(r) if any(isinstance(v, float) for v in (mn, x, mx)) else r
        x = a[0] if a else nm.get("IN")
        if name == "ABS":
            return f32(abs(x)) if isinstance(x, float) else abs(x)
        if name in ("SQRT", "EXP", "LN", "SQR", "SIN", "COS"):
            f = {"SQRT": math.sqrt, "EXP": math.exp, "LN": math.log, "SQR": lambda v: v * v,
                 "SIN": math.sin, "COS": math.cos}[name]
            return f32(f(float(x)))
        if name == "TRUNC":
            return int(x)
        if name == "ROUND":
            return int(round(x))
        if "_TO_" in name:
            src, dst = name.split("_TO_")
            if dst in ("REAL", "LREAL"):
                return f32(x) if dst == "REAL" else float(x)
            if src in ("REAL", "LREAL"):
                x = int(round(x))
            if dst == "BOOL":
                return bool(x)
            return coerce(("elem", dst), int(x))
        raise SCLError(f"line {line}: unsupported function {name}")


def _field_name(st: Struct, k: str) -> str:
    if k in st.vals:
        return k
    for n in st.vals:
        if n.upper() == k.upper():
            return n
    raise SCLError(f"unknown member {k}")


def _assign_field(st: Struct, k: str, v):
    k = _field_name(st, k)
    st.vals[k] = coerce(st.types[k], v)


def coerce(t, v):
    if t[0] != "elem":
        if isinstance(v, (Arr, Struct)):
            return copy.deepcopy(v)
        raise SCLError(f"cannot assign {type(v).__name__} to {t[0]}")
    n = t[1]
    if n == "BOOL":
        if not isinstance(v, bool):
            raise SCLError(f"implicit conversion to Bool of {v!r}")
        return v
    if n in ("REAL", "LREAL"):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise SCLError(f"implicit conversion to Real of {v!r}")
        return f32(v) if n == "REAL" else float(v)
    if isinstance(v, bool) or isinstance(v, float):
        raise SCLError(f"implicit conversion to {n} of {v!r} (use an explicit conversion)")
    bits, signed = INT_BITS[n]
    v &= (1 << bits) - 1
    if signed and v >= 1 << (bits - 1):
        v -= 1 << bits
    return v


def _binop(op, a, b):
    if op in ("AND", "OR", "XOR"):
        if isinstance(a, bool) and isinstance(b, bool):
            return (a and b) if op == "AND" else (a or b) if op == "OR" else (a != b)
        if isinstance(a, bool) or isinstance(b, bool):
            raise SCLError(f"{op} between Bool and a number")
        return (a & b) if op == "AND" else (a | b) if op == "OR" else (a ^ b)
    if op in ("=", "<>", "<", ">", "<=", ">="):
        if isinstance(a, bool) != isinstance(b, bool):
            raise SCLError(f"comparison {op} between Bool and a number")
        return {"=": a == b, "<>": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
    if isinstance(a, bool) or isinstance(b, bool):
        raise SCLError(f"arithmetic {op} on Bool")
    fl = isinstance(a, float) or isinstance(b, float)
    if op == "+":
        r = a + b
    elif op == "-":
        r = a - b
    elif op == "*":
        r = a * b
    elif op == "/":
        if fl:
            r = a / b
        else:
            if b == 0:
                raise SCLError("integer division by zero")
            r = abs(a) // abs(b) * (1 if (a >= 0) == (b >= 0) else -1)
    elif op == "MOD":
        r = math.fmod(a, b) if fl else a - b * (abs(a) // abs(b) * (1 if (a >= 0) == (b >= 0) else -1))
    elif op == "**":
        r, fl = float(a) ** float(b), True
    else:
        raise SCLError(f"unknown operator {op}")
    return f32(r) if fl else r


class _FieldRef:
    __slots__ = ("st", "k")

    def __init__(self, st, k):
        self.st, self.k = st, k

    def get(self):
        return self.st.vals[self.k]

    def set(self, v):
        self.st.vals[self.k] = coerce(self.st.types[self.k], v)


class _DictRef:
    __slots__ = ("d", "k")

    def __init__(self, d, k):
        self.d, self.k = d, k

    def get(self):
        return self.d[self.k]

    def set(self, v):
        old = self.d[self.k]
        if isinstance(old, bool) != isinstance(v, bool):
            raise SCLError(f"type change of tag {self.k}")
        self.d[self.k] = f32(v) if isinstance(old, float) else v


class _ArrRef:
    __slots__ = ("arr", "i")

    def __init__(self, arr, i):
        self.arr, self.i = arr, i

    def get(self):
        return self.arr.data[self.i]

    def set(self, v):
        self.arr.data[self.i] = coerce(self.arr.etype if self.arr.etype[0] == "elem" else ("x",), v) \
            if self.arr.etype[0] == "elem" else copy.deepcopy(v)


class _BitRef:
    __slots__ = ("base", "n")

    def __init__(self, base, n):
        self.base, self.n = base, n

    def get(self):
        return bool((self.base.get() >> self.n) & 1)

    def set(self, v):
        if not isinstance(v, bool):
            raise SCLError("bit assignment needs a Bool")
        w = self.base.get()
        self.base.set((w | (1 << self.n)) if v else (w & ~(1 << self.n)))
