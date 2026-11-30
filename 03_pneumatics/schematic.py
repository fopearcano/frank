"""
FRANK - Phase 3: ISO 1219-1 style pneumatic circuit diagram, drawn programmatically.

A tiny 2D canvas (mm, y up, affine transform stack) renders the same drawing to SVG and DXF.
Symbols are simplified but follow ISO 1219-1 conventions (valve squares with flow paths,
solenoid / spring / lever actuators, cylinders, check valves, flow controls, regulators, FRL,
reservoir, gauges, sensors). Component tags match the BOM (pneumatic_circuit.py).
"""
from __future__ import annotations

import datetime as dt
import math

import ezdxf

S = 8.0  # valve square size [mm]


# ============================================================================ canvas
class Canvas:
    def __init__(self, w: float, h: float):
        self.w, self.h = w, h
        self.items = []
        self.stack = [(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)]   # a b c d tx ty: x' = a x + b y + tx

    # transform -------------------------------------------------------------
    def push(self, tx=0.0, ty=0.0, rot=0.0):
        a, b, c, d, ex, ey = self.stack[-1]
        r = math.radians(rot)
        ca, sa = math.cos(r), math.sin(r)
        # new = current * (translate * rotate)
        na, nb = a * ca + b * sa, -a * sa + b * ca
        nc, nd = c * ca + d * sa, -c * sa + d * ca
        ntx, nty = a * tx + b * ty + ex, c * tx + d * ty + ey
        self.stack.append((na, nb, nc, nd, ntx, nty))

    def pop(self):
        self.stack.pop()

    def T(self, p):
        a, b, c, d, ex, ey = self.stack[-1]
        return (a * p[0] + b * p[1] + ex, c * p[0] + d * p[1] + ey)

    # primitives ----------------------------------------------------------------
    def line(self, p1, p2, w=0.35, dash=False):
        self.items.append(("poly", [self.T(p1), self.T(p2)], False, w, dash, None))

    def poly(self, pts, close=False, w=0.35, dash=False, fill=None):
        self.items.append(("poly", [self.T(p) for p in pts], close, w, dash, fill))

    def rect(self, x, y, w_, h_, w=0.35, dash=False, fill=None):
        self.poly([(x, y), (x + w_, y), (x + w_, y + h_), (x, y + h_)], True, w, dash, fill)

    def circle(self, c, r, w=0.35, fill=None):
        self.items.append(("circle", self.T(c), r, w, fill))

    def text(self, p, s, size=2.5, anchor="start", bold=False):
        self.items.append(("text", self.T(p), s, size, anchor, bold))

    def arrow(self, p1, p2, w=0.3, head=1.6):
        self.line(p1, p2, w)
        ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        l, h = head, head * 0.38
        q1 = (p2[0] - l * math.cos(ang) + h * math.sin(ang), p2[1] - l * math.sin(ang) - h * math.cos(ang))
        q2 = (p2[0] - l * math.cos(ang) - h * math.sin(ang), p2[1] - l * math.sin(ang) + h * math.cos(ang))
        self.poly([p2, q1, q2], True, 0.1, fill="black")

    def dot(self, p, r=0.7):
        self.circle(p, r, 0.1, fill="black")

    # output --------------------------------------------------------------------
    def to_svg(self, path):
        H = self.h
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}mm" height="{self.h}mm" '
               f'viewBox="0 0 {self.w} {self.h}" font-family="Arial, Helvetica, sans-serif">',
               f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="white"/>']
        for it in self.items:
            if it[0] == "poly":
                _, pts, close, w, dash, fill = it
                d = " ".join(f"{x:.2f},{H - y:.2f}" for x, y in pts)
                tag = "polygon" if close else "polyline"
                da = ' stroke-dasharray="1.6,1.0"' if dash else ""
                f = fill or "none"
                out.append(f'<{tag} points="{d}" fill="{f}" stroke="black" stroke-width="{w}"{da} '
                           f'stroke-linejoin="round" stroke-linecap="round"/>')
            elif it[0] == "circle":
                _, (x, y), r, w, fill = it
                out.append(f'<circle cx="{x:.2f}" cy="{H - y:.2f}" r="{r}" fill="{fill or "white"}" '
                           f'stroke="black" stroke-width="{w}"/>')
            else:
                _, (x, y), s, size, anchor, bold = it
                a = {"start": "start", "middle": "middle", "end": "end"}[anchor]
                fw = "bold" if bold else "normal"
                s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                out.append(f'<text x="{x:.2f}" y="{H - y:.2f}" font-size="{size}" text-anchor="{a}" '
                           f'font-weight="{fw}">{s}</text>')
        out.append("</svg>")
        path.write_text("\n".join(out), encoding="utf-8")

    def to_dxf(self, path):
        doc = ezdxf.new("R2010", setup=True)
        doc.units = ezdxf.units.MM
        doc.layers.add("LINES", color=7)
        doc.layers.add("PILOT", color=3, linetype="DASHED")
        doc.layers.add("TEXT", color=5)
        msp = doc.modelspace()
        for it in self.items:
            if it[0] == "poly":
                _, pts, close, w, dash, fill = it
                if fill:
                    if len(pts) == 3:
                        msp.add_solid(pts, dxfattribs={"layer": "LINES"})
                    else:
                        msp.add_lwpolyline(pts, close=close, dxfattribs={"layer": "LINES"})
                else:
                    msp.add_lwpolyline(pts, close=close, dxfattribs={"layer": "PILOT" if dash else "LINES"})
            elif it[0] == "circle":
                _, c, r, w, fill = it
                msp.add_circle(c, r, dxfattribs={"layer": "LINES"})
            else:
                _, (x, y), s, size, anchor, bold = it
                al = {"start": ezdxf.enums.TextEntityAlignment.LEFT,
                      "middle": ezdxf.enums.TextEntityAlignment.CENTER,
                      "end": ezdxf.enums.TextEntityAlignment.RIGHT}[anchor]
                msp.add_text(s, height=size * 0.72, dxfattribs={"layer": "TEXT"}).set_placement((x, y), align=al)
        doc.saveas(path)


# ============================================================================ symbols
P5 = {4: (0.3, 1), 2: (0.7, 1), 5: (0.18, 0), 1: (0.5, 0), 3: (0.82, 0)}
P3 = {2: (0.35, 1), 1: (0.35, 0), 3: (0.75, 0)}
P2 = {2: (0.5, 1), 1: (0.5, 0)}

VALVES = {
    "52": (P5, [[("f", 1, 4), ("f", 2, 3)], [("f", 1, 2), ("f", 4, 5)]], 1),
    "52_dual": (P5, [[("f", 3, 2), ("f", 4, 1)], [("f", 5, 4), ("f", 2, 1)]], 1),
    "53_ec": (P5, [[("f", 1, 4), ("f", 2, 3)], [("f", 4, 5), ("f", 2, 3), ("b", 1)], [("f", 1, 2), ("f", 4, 5)]], 1),
    "32_nc": (P3, [[("f", 1, 2), ("b", 3)], [("f", 2, 3), ("b", 1)]], 1),
    "32_shutoff": (P3, [[("f", 2, 3), ("b", 1)], [("f", 1, 2), ("b", 3)]], 1),
    "22_nc": (P2, [[("f", 1, 2)], [("b", 1), ("b", 2)]], 1),
}


def _actuator(cv: Canvas, kind: str, x_edge: float, yc: float, side: int):
    """side -1 = left of the valve, +1 = right."""
    if kind == "sol":
        x0 = x_edge if side > 0 else x_edge - 4
        cv.rect(x0, yc - 2.5, 4, 5)
        cv.line((x0, yc - 2.5), (x0 + 4, yc + 2.5), 0.25)
    elif kind == "sol_spring":
        _actuator(cv, "sol", x_edge, yc, side)
        _actuator(cv, "spring", x_edge + side * 4, yc, side)
    elif kind == "spring":
        pts = [(x_edge, yc)]
        for k in range(1, 7):
            pts.append((x_edge + side * k * 0.9, yc + (1.6 if k % 2 else -1.6)))
        pts.append((x_edge + side * 6.5, yc))
        cv.poly(pts, w=0.25)
    elif kind == "lever_lock":
        xe = x_edge + side * 4
        cv.line((x_edge, yc), (xe, yc))
        cv.line((xe, yc), (xe + side * 1.5, yc + 3))
        cv.rect(xe + side * 1.2 - 1.2, yc - 4.4, 2.4, 2.2, 0.25)
        cv.poly([(xe + side * 1.2 - 0.8, yc - 2.2), (xe + side * 1.2 - 0.8, yc - 1.2),
                 (xe + side * 1.2 + 0.8, yc - 1.2), (xe + side * 1.2 + 0.8, yc - 2.2)], w=0.25)
    elif kind == "detent":
        cv.line((x_edge, yc), (x_edge + side * 3, yc))
        cv.poly([(x_edge + side * 3, yc - 1.5), (x_edge + side * 4.5, yc), (x_edge + side * 3, yc + 1.5)], w=0.25)


def valve(cv: Canvas, key: str, x: float, y: float, acts=("sol", "spring"), dashed=False) -> dict:
    """Valve with its connected (normal) square starting at x; returns global port coordinates."""
    ports, positions, conn = VALVES[key]
    n = len(positions)
    x0 = x - conn * S
    for i, ops in enumerate(positions):
        xs = x0 + i * S
        cv.rect(xs, y, S, S, w=0.35, dash=dashed)
        for op in ops:
            if op[0] == "f":
                a, b = ports[op[1]], ports[op[2]]
                cv.arrow((xs + a[0] * S, y + a[1] * S), (xs + b[0] * S, y + b[1] * S), w=0.25, head=1.4)
            else:
                pa = ports[op[1]]
                px, py = xs + pa[0] * S, y + pa[1] * S
                inner = py + (2.0 if pa[1] == 0 else -2.0)
                cv.line((px, py), (px, inner), 0.25)
                cv.line((px - 1.1, inner), (px + 1.1, inner), 0.25)
    _actuator(cv, acts[0], x0, y + S / 2, -1)
    _actuator(cv, acts[1], x0 + n * S, y + S / 2, +1)
    out = {}
    for p, (fx, fy) in ports.items():
        px = x + fx * S
        py = y + fy * S
        stub = py + (1.5 if fy == 1 else -1.5)
        cv.line((px, py), (px, stub), 0.3)
        out[p] = cv.T((px, stub))
    return out


def cylinder(cv: Canvas, x: float, y: float, w=32.0, h=10.0, rod=12.0, sensors=()) -> dict:
    cv.rect(x, y, w, h, 0.4)
    xp = x + w * 0.32
    cv.line((xp, y), (xp, y + h), 0.6)
    cv.line((xp, y + h / 2 - 0.9), (x + w + rod, y + h / 2 - 0.9), 0.35)
    cv.line((xp, y + h / 2 + 0.9), (x + w + rod, y + h / 2 + 0.9), 0.35)
    cv.line((x + w + rod, y + h / 2 - 0.9), (x + w + rod, y + h / 2 + 0.9), 0.35)
    for xc in (x + 2.2, x + w - 2.2):        # adjustable cushioning
        cv.rect(xc - 1.2, y + h / 2 - 1.6, 2.4, 3.2, 0.2)
    cv.arrow((x + 0.4, y + h - 0.4), (x + 4.5, y + h - 4.8), w=0.15, head=1.0)
    for sx, label in sensors:
        cv.rect(x + sx - 2, y + h, 4, 2.4, 0.25)
        cv.line((x + sx, y + h + 2.4), (x + sx, y + h + 4.5), 0.2)
        cv.text((x + sx, y + h + 5.2), label, 1.8, "middle")
    pa, pb = (x + 3.5, y - 1.5), (x + w - 3.5, y - 1.5)
    cv.line((x + 3.5, y), pa, 0.3)
    cv.line((x + w - 3.5, y), pb, 0.3)
    return {"A": cv.T(pa), "B": cv.T(pb)}


def check_valve(cv: Canvas, x: float, y: float) -> dict:
    """Vertical, free flow upwards. Ports (x, y) bottom, (x, y+10) top."""
    cv.line((x, y), (x, y + 3), 0.3)
    cv.poly([(x - 2.2, y + 6), (x, y + 3), (x + 2.2, y + 6)], w=0.3)
    cv.circle((x, y + 5.6), 1.5, 0.3)
    cv.line((x, y + 7.1), (x, y + 10), 0.3)
    return {"in": cv.T((x, y)), "out": cv.T((x, y + 10))}


def regulator(cv: Canvas, x: float, y: float, relieving=True) -> dict:
    """Pressure regulator, vertical, inlet (x, y) bottom, outlet (x, y+14) top."""
    cv.line((x, y), (x, y + 2), 0.3)
    cv.rect(x - 4, y + 2, 8, 10, 0.35)
    cv.arrow((x - 1, y + 2.6), (x - 1, y + 11.4), w=0.25, head=1.3)
    pts = [(x + 4, y + 7)]
    for k in range(1, 6):
        pts.append((x + 4 + k * 0.9, y + 7 + (1.4 if k % 2 else -1.4)))
    cv.poly(pts, w=0.25)
    cv.arrow((x + 4.2, y + 4.2), (x + 9.0, y + 9.8), w=0.15, head=1.0)
    cv.line((x, y + 12), (x, y + 14), 0.3)
    cv.poly([(x, y + 13.2), (x - 6, y + 13.2), (x - 6, y + 9), (x - 4, y + 9)], w=0.2, dash=True)
    if relieving:
        cv.line((x - 4, y + 4.5), (x - 6.5, y + 4.5), 0.25)
        cv.poly([(x - 6.5, y + 3.3), (x - 6.5, y + 5.7), (x - 8.5, y + 4.5)], True, 0.25)
    return {"in": cv.T((x, y)), "out": cv.T((x, y + 14))}


def gauge(cv: Canvas, p_local, side=1):
    x, y = p_local
    cv.line((x, y), (x + side * 4, y), 0.25)
    cv.circle((x + side * 7, y), 3, 0.3)
    cv.arrow((x + side * 7 - 1.8, y - 1.8), (x + side * 7 + 1.8, y + 1.8), w=0.2, head=1.0)


def box_sensor(cv: Canvas, p_local, label: str, side=1, w=8.0):
    x, y = p_local
    cv.line((x, y), (x + side * 3, y), 0.25)
    x0 = x + side * 3 if side > 0 else x - 3 - w
    cv.rect(x0, y - 2.5, w, 5, 0.3)
    cv.text((x0 + w / 2, y - 0.9), label, 2.0, "middle")


def filter_sep(cv: Canvas, x: float, y: float) -> dict:
    """Filter / water separator with auto drain, vertical, ports (x,y) and (x,y+14)."""
    cv.line((x, y), (x, y + 2), 0.3)
    cv.poly([(x, y + 2), (x + 5, y + 7), (x, y + 12), (x - 5, y + 7)], True, 0.35)
    cv.line((x - 3.6, y + 7), (x + 3.6, y + 7), 0.25, dash=True)
    cv.line((x - 2.6, y + 4.6), (x + 2.6, y + 4.6), 0.25)
    cv.line((x, y + 12), (x, y + 14), 0.3)
    cv.line((x + 5, y + 7), (x + 8, y + 7), 0.25)
    cv.poly([(x + 8, y + 7), (x + 8, y + 4.5)], w=0.25)
    cv.poly([(x + 6.8, y + 4.5), (x + 9.2, y + 4.5), (x + 8, y + 2.6)], True, 0.25)
    return {"in": cv.T((x, y)), "out": cv.T((x, y + 14))}


def reservoir(cv: Canvas, x: float, y: float, w=22.0, h=8.0) -> dict:
    r = h / 2
    pts = []
    for k in range(13):
        a = math.pi / 2 + math.pi * k / 12
        pts.append((x + r + r * math.cos(a), y + r + r * math.sin(a)))
    for k in range(13):
        a = -math.pi / 2 + math.pi * k / 12
        pts.append((x + w - r + r * math.cos(a), y + r + r * math.sin(a)))
    cv.poly(pts, True, 0.35)
    return {"port": cv.T((x + w / 2, y))}


def nozzle(cv: Canvas, x: float, y: float):
    cv.poly([(x - 1.6, y + 4), (x + 1.6, y + 4), (x + 0.5, y), (x - 0.5, y)], True, 0.3)
    cv.line((x - 1.8, y + 5.2), (x - 3, y + 7), 0.2)
    cv.line((x, y + 5.2), (x, y + 7.3), 0.2)
    cv.line((x + 1.8, y + 5.2), (x + 3, y + 7), 0.2)


def mql(cv: Canvas, x: float, y: float) -> dict:
    """Lubricator-type symbol + oil reservoir, vertical, ports (x,y), (x,y+14)."""
    cv.line((x, y), (x, y + 2), 0.3)
    cv.poly([(x, y + 2), (x + 5, y + 7), (x, y + 12), (x - 5, y + 7)], True, 0.35)
    cv.line((x, y + 3.5), (x, y + 10.5), 0.25)
    cv.circle((x, y + 9), 0.9, 0.2, fill="black")
    cv.line((x, y + 12), (x, y + 14), 0.3)
    cv.rect(x + 7, y + 3, 6, 8, 0.3)
    cv.line((x + 7, y + 6), (x + 13, y + 6), 0.2, dash=True)
    cv.line((x + 5, y + 7), (x + 7, y + 7), 0.25)
    return {"in": cv.T((x, y)), "out": cv.T((x, y + 14))}




def flow_control(cv: Canvas, x: float, y: float, free_up=True, side=1) -> dict:
    """One-way flow control (throttle + check in parallel), vertical, ports (x,y) and (x,y+14).
    free_up=True: free flow upwards (valve below, cylinder above) = meter-out. side=-1 mirrors."""
    s = side
    cv.line((x, y), (x, y + 4), 0.3)
    cv.line((x, y + 10), (x, y + 14), 0.3)
    cv.poly([(x - 1.2, y + 4), (x - 0.4, y + 7), (x - 1.2, y + 10)], w=0.3)
    cv.poly([(x + 1.2, y + 4), (x + 0.4, y + 7), (x + 1.2, y + 10)], w=0.3)
    cv.arrow((x - 2.6, y + 4.6), (x + 2.6, y + 9.4), w=0.15, head=1.0)
    xb = x + s * 5
    cv.line((x, y + 2), (xb, y + 2), 0.25)
    cv.line((x, y + 12), (xb, y + 12), 0.25)
    cv.line((xb, y + 2), (xb, y + 4.8), 0.25)
    cv.line((xb, y + 9.2), (xb, y + 12), 0.25)
    if free_up:
        cv.poly([(xb - 1.4, y + 7.2), (xb, y + 5.4), (xb + 1.4, y + 7.2)], w=0.25)
        cv.circle((xb, y + 7.5), 1.0, 0.25)
    else:
        cv.poly([(xb - 1.4, y + 6.8), (xb, y + 8.6), (xb + 1.4, y + 6.8)], w=0.25)
        cv.circle((xb, y + 6.5), 1.0, 0.25)
    x0 = x - 3.5 if s > 0 else x - 7.5
    cv.rect(x0, y + 1, 11, 12, 0.2, dash=True)
    return {"bot": cv.T((x, y)), "top": cv.T((x, y + 14))}


def tag(cv: Canvas, p, t: str, desc: str = "", anchor="start", size=2.6):
    cv.text(p, t, size, anchor, bold=True)
    if desc:
        for k, ln in enumerate(desc.split("\n")):
            cv.text((p[0], p[1] - 2.6 - k * 2.3), ln, 1.8, anchor)


def _glob(cv: Canvas):
    cv.push()
    cv.stack[-1] = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def wire(cv: Canvas, pts, w=0.35, dash=False):
    _glob(cv)
    cv.poly(pts, w=w, dash=dash)
    cv.pop()


def gdot(cv: Canvas, p):
    _glob(cv)
    cv.dot(p)
    cv.pop()


def exhaust(cv: Canvas, p, silencer=False, elbow_left=False):
    """Exhaust at a global port. elbow_left: port faces left (rotated valve), turn down first."""
    _glob(cv)
    x, y = p
    if elbow_left:
        cv.poly([(x, y), (x - 1.8, y), (x - 1.8, y - 2.5)], w=0.3)
        x, y = x - 1.8, y - 2.5
    if silencer:
        cv.line((x, y), (x, y - 1.2), 0.3)
        cv.rect(x - 1.5, y - 5.2, 3, 4, 0.3)
        cv.line((x - 1.5, y - 3.2), (x + 1.5, y - 3.2), 0.2)
    else:
        cv.poly([(x - 1.3, y - 2.2), (x + 1.3, y - 2.2), (x, y)], True, 0.25)
    cv.pop()


def inline_valve(cv: Canvas, key: str, xc: float, y: float, acts, dashed=False) -> dict:
    """3/2 valve rotated -90 deg in a horizontal line (flow left -> right), port 1 at height y."""
    cv.push(xc, y, -90)
    pv = valve(cv, key, -0.35 * S, -S / 2, acts, dashed)
    cv.pop()
    return pv


def inline(cv: Canvas, fn, xc: float, y: float) -> dict:
    """Vertical in/out symbol (filter, regulator) rotated -90 deg into a horizontal line."""
    cv.push(xc, y, -90)
    pr = fn(cv, 0, -7)
    cv.pop()
    return pr


def _fit(s: str, width_mm: float, size: float) -> str:
    n = int(width_mm / (0.52 * size))
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


def parts_table(cv: Canvas, comps, x0, y_top, width, row_h=4.6, size=1.9):
    cols = [("Tag", 18), ("Qty", 7), ("Description", 0), ("Setting", 44)]
    n_rows = math.ceil(len(comps) / 2)
    cw = width / 2
    cols[2] = ("Description", cw - sum(w for _, w in cols))
    cv.text((x0, y_top + 2.0), "PARTS LIST  (full specification: output/pneumatic_bom.xlsx)", 2.4, bold=True)
    for half in range(2):
        xh = x0 + half * cw
        y = y_top - row_h
        cv.rect(xh, y_top - (n_rows + 1) * row_h, cw, (n_rows + 1) * row_h, 0.3)
        cv.line((xh, y), (xh + cw, y), 0.3)
        xc = xh
        for name, w in cols:
            cv.text((xc + 1.0, y + 1.4), name, size, bold=True)
            if xc > xh:
                cv.line((xc, y_top), (xc, y_top - (n_rows + 1) * row_h), 0.15)
            xc += w
        for r, c in enumerate(comps[half * n_rows:(half + 1) * n_rows]):
            yr = y - (r + 1) * row_h
            if r:
                cv.line((xh, yr + row_h), (xh + cw, yr + row_h), 0.08)
            vals = [c.tag, str(c.qty), c.description, c.setting]
            xc = xh
            for (name, w), v in zip(cols, vals):
                cv.text((xc + 1.0, yr + 1.4), _fit(v, w - 1.5, size), size, bold=(name == "Tag"))
                xc += w


# ============================================================================ drawing
def draw(sz: dict, comps: list, path_svg, path_dxf, rev="A") -> None:
    by = {c.tag: c for c in comps}
    W, H = 594.0, 420.0
    cv = Canvas(W, H)
    cv.rect(10, 10, W - 20, H - 20, 0.6)
    Y0 = 70.0                     # supply main / header level
    Y_HEAD = 300.0                # circuit headings

    # ------------------------------------------------------------------ 0: supply train (flow left -> right)
    cv.text((16, Y0 + 3), "6-8 bar", 2.4, bold=True)
    cv.arrow((15, Y0), (27, Y0), w=0.5, head=2.2)
    p = inline_valve(cv, "32_shutoff", 36, Y0, ("lever_lock", "detent"))
    wire(cv, [(27, Y0), p[1]])
    exhaust(cv, p[3], elbow_left=True)
    tag(cv, (30, Y0 + 26), "0Z1", "shut-off, lockable\nexhausting")
    pf = inline(cv, filter_sep, 60, Y0)
    wire(cv, [p[2], pf["in"]])
    tag(cv, (54, Y0 + 15), "0Z2", "filter 5 µm\nauto drain")
    pr = inline(cv, regulator, 85, Y0)
    wire(cv, [pf["out"], pr["in"]])
    tag(cv, (79, Y0 + 19), "0V0", by["0V0"].setting)
    x_ps = 104.0
    wire(cv, [pr["out"], (x_ps, Y0)])
    gdot(cv, (x_ps, Y0))
    wire(cv, [(x_ps, Y0), (x_ps, Y0 - 10)])
    gauge(cv, (x_ps, Y0 - 10), -1)
    box_sensor(cv, (x_ps, Y0 - 10), "PS", 1, 7)
    tag(cv, (x_ps + 4, Y0 - 19), "0S1", by["0S1"].setting)
    x1 = 140.0                                   # tension circuit column (branch upstream of 0V1)
    wire(cv, [(x_ps, Y0), (x1, Y0)])
    gdot(cv, (x1, Y0))
    xs = (206.0, 228.0)                          # safety exhaust valve 0V1 (two channels in series)
    cv.rect(192, Y0 - 17, 50, 37, 0.25, dash=True)
    prev = (x1, Y0)
    for xv in xs:
        pv = inline_valve(cv, "32_nc", xv, Y0, ("sol", "spring"))
        wire(cv, [prev, pv[1]])
        exhaust(cv, pv[3], silencer=True, elbow_left=True)
        prev = pv[2]
    tag(cv, (192, Y0 + 32), "0V1", "safety exhaust valve, soft start, redundant,\nmonitored (Cat. 4 / PL e capable)")
    cv.text((194, Y0 - 21), "0Z3 silencers", 1.8)
    x_end = 578.0
    wire(cv, [prev, (x_end, Y0)], w=0.5)
    cv.text((245, Y0 - 4), f"header circuits 2-5, {sz['pipe_main']}, {by['0V0'].setting}", 2.0)

    # ------------------------------------------------------------------ 1: blade tensioner
    cv.text((x1 - 24, Y_HEAD), "1  BLADE TENSIONER", 3.2, bold=True)
    cv.text((x1 - 24, Y_HEAD - 4.5), "fed upstream of 0V1: tension held on E-stop, power and supply loss", 1.8)
    p = valve(cv, "32_shutoff", x1 - 0.35 * S, 86, ("lever_lock", "detent"))
    wire(cv, [(x1, Y0), p[1]])
    exhaust(cv, p[3])
    tag(cv, (x1 + 12, 93), "1V6", "lockable shut-off,\nexhausts 1Z1 and 1A1")
    ck = check_valve(cv, x1, 104)
    wire(cv, [p[2], ck["in"]])
    tag(cv, (x1 + 4, 108), "1V1")
    wire(cv, [ck["out"], (x1, 124)])
    gdot(cv, (x1, 124))
    x_rel = x1 + 30.0
    rv = reservoir(cv, x1 + 6, 128)
    wire(cv, [(x1, 124), (x_rel, 124)])
    gdot(cv, (x1 + 17, 124))
    wire(cv, [(x1 + 17, 124), rv["port"]])
    tag(cv, (x1 + 7, 139), "1Z1", "")
    cv.text((x1 + 14, 139), "10 L", 1.8)
    rg = regulator(cv, x1, 142)
    wire(cv, [(x1, 124), rg["in"]])
    tag(cv, (x1 - 24, 154), "1V2", "precision regulator\nself-relieving\n" + by["1V2"].setting.split(" per")[0])
    rr = regulator(cv, x_rel, 142)
    wire(cv, [(x_rel, 124), rr["in"]])
    tag(cv, (x_rel + 10, 152), "1V4", f"{by['1V4'].setting}, release")
    y_m = 172.0
    wire(cv, [rg["out"], (x1, y_m)])
    gdot(cv, (x1, y_m))
    gauge(cv, (x1, y_m), -1)
    tag(cv, (x1 - 15, y_m + 5), "1Z2")
    wire(cv, [(x1, y_m), (x1, y_m - 5)])
    box_sensor(cv, (x1, y_m - 5), "P/I", 1, 8)
    tag(cv, (x1 + 13, y_m - 10), "1S1", "4-20 mA")
    xv = x1 + 6.0
    pv = valve(cv, "52_dual", xv, 196, ("sol", "spring"))
    wire(cv, [(x1, y_m), (x1, 186), (pv[5][0], 186), pv[5]])
    wire(cv, [rr["out"], (x_rel, 182), (pv[3][0], 182), pv[3]])
    exhaust(cv, pv[1], silencer=True)
    tag(cv, (xv - 30, 215), "1V3", "5/2 dual pressure\nOFF = TENSION\nexhaust 1: silencer 1Z3")
    fc = flow_control(cv, pv[2][0], 214, free_up=True)
    wire(cv, [pv[2], fc["bot"]])
    tag(cv, (pv[2][0] + 10, 224), "1V5", "meter-out")
    cy = cylinder(cv, x1 - 4, 268, 36, 11, 12, sensors=((28, "1S2"),))
    wire(cv, [pv[4], (pv[4][0], 252), (cy["A"][0], 252), cy["A"]])
    wire(cv, [fc["top"], (fc["top"][0], 258), (cy["B"][0], 258), cy["B"]])
    tag(cv, (x1 - 4, 291), "1A1", by["1A1"].description.replace("Cylinder ", "") + "\nlever 1:2.5 on idler carriage")
    wire(cv, [(x1 + 44, 273.5), (x1 + 50, 273.5)], w=0.25, dash=True)
    box_sensor(cv, (x1 + 50, 273.5), "NC", 1, 6)
    tag(cv, (x1 + 50, 283), "1S3", "over-travel\n(blade break)")

    # ------------------------------------------------------------------ design data box (left)
    bx, by_top = 18.0, 268.0
    rows = [("Supply at 0Z1", "6-8 bar"),
            ("Main regulator 0V0", by["0V0"].setting),
            ("Supply-low switch 0S1", by["0S1"].setting),
            ("Hold-down zone 2V1", by["2V1"].setting),
            ("Blade tension 1V2", by["1V2"].setting.split(" per")[0] + " by blade"),
            ("Carriage release 1V4", by["1V4"].setting),
            ("Blow-off 4V1", by["4V1"].setting),
            ("Average demand (FAD)", f"{sz['q_avg']:.0f} NL/min ({sz['q_avg_fd']:.0f} FD-01)"),
            ("Peak demand", f"{sz['q_peak']:.0f} NL/min ({sz['q_peak_fd']:.0f} FD-01)"),
            ("FRL / 0V1 flow QN", f">= {sz['qn_frl']:.0f} NL/min")]
    rh = 4.6
    cv.text((bx, by_top + 2), "DESIGN DATA", 2.4, bold=True)
    cv.rect(bx, by_top - len(rows) * rh, 92, len(rows) * rh, 0.3)
    for k, (a, b) in enumerate(rows):
        yr = by_top - (k + 1) * rh
        if k:
            cv.line((bx, yr + rh), (bx + 92, yr + rh), 0.08)
        cv.text((bx + 1, yr + 1.4), a, 1.9)
        cv.text((bx + 44, yr + 1.4), b, 1.9, bold=True)

    # ------------------------------------------------------------------ 2: hold-down rollers
    xr = [284.0, 332.0, 380.0, 428.0]
    x_reg2 = 254.0
    y_z1, y_z2 = 104.0, 110.0
    cv.text((x_reg2 - 4, Y_HEAD), "2  HOLD-DOWN ROLLERS 1-4", 3.2, bold=True)
    hd_cyl = by["2A1-2A8"].description.split("Cylinder ")[1].split(" (")[0]
    cv.text((x_reg2 - 4, Y_HEAD - 4.5), f"2 cylinders {hd_cyl} per roller, in parallel; sensor = roller UP", 1.8)
    gdot(cv, (x_reg2, Y0))
    r2 = regulator(cv, x_reg2, 78)
    wire(cv, [(x_reg2, Y0), r2["in"]])
    tag(cv, (x_reg2 + 10, 86), "2V1", by["2V1"].setting)
    gauge(cv, (x_reg2, 98), -1)
    wire(cv, [r2["out"], (x_reg2, y_z1), (xr[-1] + 6, y_z1)], w=0.45)
    cv.text((x_reg2 + 2, y_z1 + 1.5), "zone 1 (hold-down)", 1.8)
    vt = (248.0, 115.0, 578.0, 146.0)
    cv.rect(vt[0], vt[1], vt[2] - vt[0], vt[3] - vt[1], 0.3, dash=True)
    tag(cv, (vt[0] + 2, vt[1] + 2.2), "0Z4", "")
    cv.text((vt[0] + 10, vt[1] + 2.2), "valve terminal", 1.8)
    x_sep = 454.0
    cv.line((x_sep, vt[1]), (x_sep, vt[3]), 0.8)
    for k, x in enumerate(xr):
        pv = valve(cv, "53_ec", x - 0.5 * S, 126, ("sol_spring", "sol_spring"))
        wire(cv, [(pv[1][0], y_z1), pv[1]])
        gdot(cv, (pv[1][0], y_z1))
        exhaust(cv, pv[5])
        exhaust(cv, pv[3])
        tag(cv, (x - 17, 148), f"2V{k + 2}", "")
        xa, xb = pv[4][0] - 3.0, pv[2][0] + 3.0
        fa = flow_control(cv, xa, 160, free_up=True, side=-1)
        fb = flow_control(cv, xb, 160, free_up=True, side=1)
        wire(cv, [pv[4], (pv[4][0], 156), (xa, 156), fa["bot"]])
        wire(cv, [pv[2], (pv[2][0], 156), (xb, 156), fb["bot"]])
        tag(cv, (x + 13, 170), f"2V{6 + 2 * k}", "")
        cv.text((x + 13, 166.5), f"2V{7 + 2 * k}", 2.6, bold=True)
        cy = cylinder(cv, x - 14, 236, 26, 9, 9, sensors=((5, f"2S{k + 1}"),))
        wire(cv, [fa["top"], (xa, 222), (cy["A"][0], 222), cy["A"]])
        wire(cv, [fb["top"], (xb, 228), (cy["B"][0], 228), cy["B"]])
        tag(cv, (x - 14, 262), f"2A{2 * k + 1}/2A{2 * k + 2}", f"roller {k + 1}")
    cv.text((xr[0] + 13, 175.5), "meter-out", 1.8)

    # ------------------------------------------------------------------ 3, 4, 5: zone 2 (auxiliary)
    x_z2 = 460.0
    gdot(cv, (x_z2, Y0))
    wire(cv, [(x_z2, Y0), (x_z2, y_z2), (572, y_z2)], w=0.45)
    cv.text((520.0, y_z2 + 1.5), f"zone 2 (auxiliary, {by['0V0'].setting})", 1.8)
    # 3 micro-mist
    x3 = 474.0
    cv.text((x3 - 10, Y_HEAD), "3  MICRO-MIST", 3.2, bold=True)
    pv = valve(cv, "22_nc", x3 - 0.5 * S, 126, ("sol", "spring"))
    wire(cv, [(x3, y_z2), pv[1]])
    gdot(cv, (x3, y_z2))
    tag(cv, (x3 - 10, 148), "3V1")
    mq = mql(cv, x3, 162)
    wire(cv, [pv[2], mq["in"]])
    tag(cv, (x3 + 2, 186), "3Z1", "MQL, level 3Z1-S1")
    wire(cv, [mq["out"], (x3, 196), (x3 - 6, 196), (x3 - 6, 202)])
    wire(cv, [(x3, 196), (x3 + 6, 196), (x3 + 6, 202)])
    gdot(cv, (x3, 196))
    nozzle(cv, x3 - 6, 202)
    nozzle(cv, x3 + 6, 202)
    tag(cv, (x3 - 10, 218), "3Z2/3Z3", "at the band,\nnever at the tyres")
    # 4 blow-off
    x4 = 514.0
    cv.text((x4 - 8, Y_HEAD), "4  BLOW-OFF", 3.2, bold=True)
    pv = valve(cv, "22_nc", x4 - 0.5 * S, 126, ("sol", "spring"))
    wire(cv, [(x4, y_z2), pv[1]])
    gdot(cv, (x4, y_z2))
    tag(cv, (x4 - 10, 148), "4V2")
    r4 = regulator(cv, x4, 158)
    wire(cv, [pv[2], r4["in"]])
    tag(cv, (x4 + 10, 166), "4V1", by["4V1"].setting)
    wire(cv, [r4["out"], (x4, 186), (x4 - 6, 186), (x4 - 6, 192)])
    wire(cv, [(x4, 186), (x4 + 6, 186), (x4 + 6, 192)])
    gdot(cv, (x4, 186))
    nozzle(cv, x4 - 6, 192)
    nozzle(cv, x4 + 6, 192)
    tag(cv, (x4 - 8, 208), "4Z1/4Z2", "tyres / guides")
    # 5 FD-01 provision
    x5 = 550.0
    cv.text((x5 - 18, Y_HEAD), "5  FD-01 (future)", 3.2, bold=True)
    valve(cv, "53_ec", x5 - 0.5 * S, 126, ("sol_spring", "sol_spring"), dashed=True)
    tag(cv, (x5 - 16, 148), "5V1/5V2")
    cv.rect(x5 - 17, 163, 34, 30, 0.25, dash=True)
    for k, ln in enumerate(("2 spare 5/3 positions", "with blanking plates", "for the turnover", "flipper 2 x Ø125x200",
                            "(fitted later)")):
        cv.text((x5, 188 - k * 4), ln, 1.8, "middle")

    # ------------------------------------------------------------------ notes, parts list, title block
    notes = [
        "NOTES",
        f"1. Supply 6-8 bar; main regulator 0V0 {by['0V0'].setting}. All settings: parts list and pneumatics_report.md.",
        "2. 0V1 is switched by the safety PLC (2 x F-DO) at the end of SS1, on guard unlocking, in",
        "    maintenance mode and on supply-low (0S1). Circuit 1 is NOT exhausted by 0V1 (PSF-3).",
        "3. Energy isolation (lock-out): 0Z1 whole machine, 1V6 tension circuit including reservoir 1Z1.",
        "4. 1V3 de-energised = TENSION. RELEASE (energised) only with the blade stopped, from the HMI.",
        "5. 5/3 exhaust-centre valves: exhausted, the rollers rest on the pallet / bed (no stored energy).",
        f"6. Hold-down lines {sz['tube_hd_valve']} PA; meter-out flow controls on the valve outlets; header {sz['pipe_main']}.",
        f"7. Valve QN: hold-down 5/3 >= {sz['qn_hd']:.0f} NL/min; FRL and 0V1 >= {sz['qn_frl']:.0f} NL/min (G1/2).",
        "8. Exhausts of 0Z4 to the common silencer 2Z1. 1V3 is stand-alone (not on 0Z4).",
        "9. Circuit 5 (FD-01 turnover flipper) is a foreseen optional module: spare positions only.",
    ]
    for k, ln in enumerate(notes):
        cv.text((18, 400 - k * 4.4), ln, 2.6 if k == 0 else 2.1, bold=(k == 0))
    parts_table(cv, comps, 240.0, 404.0, 340.0)
    tx, ty = W - 10 - 190, 10.0
    cv.rect(tx, ty, 190, 36, 0.5)
    cv.line((tx, ty + 18), (tx + 190, ty + 18), 0.3)
    cv.line((tx + 120, ty), (tx + 120, ty + 36), 0.3)
    cv.text((tx + 3, ty + 27), "FRANK - pallet dismantler", 4.0, bold=True)
    cv.text((tx + 3, ty + 21), "Pneumatic circuit diagram (ISO 1219-1, tags ISO 1219-2)", 2.6)
    cv.text((tx + 3, ty + 10), "Generated by 03_pneumatics/run_pneumatics.py", 2.2)
    cv.text((tx + 3, ty + 5), "Values from frank_inputs.py / sizing_results.json", 2.2)
    cv.text((tx + 123, ty + 27), "Dwg FR-PN-001", 3.0, bold=True)
    cv.text((tx + 123, ty + 21), f"Rev {rev}   {dt.date.today().isoformat()}", 2.6)
    cv.text((tx + 123, ty + 10), "Format A2, not to scale", 2.2)
    cv.text((tx + 123, ty + 5), "Pressures bar (gauge)", 2.2)
    cv.to_svg(path_svg)
    cv.to_dxf(path_dxf)
