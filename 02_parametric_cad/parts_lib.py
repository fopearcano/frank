"""
Manufacturing part specifications for FRANK (Phase 2b), all dimensions in mm.

Each spec knows its 3D solid (local coordinates) and its manufacturing output:
  Plate   laser/plasma flat part            -> DXF flat (CUT outline, holes, inner cut-outs)
  Bent    press-brake part, single-axis     -> DXF flat pattern with BEND lines (K-factor)
  Tray    sheet box/door with 4 flanges     -> DXF flat pattern with corner reliefs
  Member  structural section (tube/channel) -> cut-list row
  Turned  turned shaft / pin                -> DXF profile drawing
Specs are identified by a part number (pn); the same pn placed several times is counted
as quantity by the registry in cad_lib.SubAssembly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import ezdxf
from build123d import (Box, Circle, Cylinder, Location, Plane, Polygon, Pos, Rot, Vector, extrude)

STEEL_DENSITY = 7.85e-6     # kg/mm3
K_FACTOR = 0.33             # press-brake K-factor, air bending, r_i = t (ASSUMPTION, check with shop)
SHEET = (3000.0, 1500.0)    # standard sheet size used for the usage estimate
NEST_UTILISATION = 0.75


def place(shape, origin, u_dir, v_dir):
    """Map a part built in local (u, v, w=normal) coordinates onto the machine frame."""
    u, v = Vector(*u_dir), Vector(*v_dir)
    return Location(Plane(origin=origin, x_dir=u, z_dir=u.cross(v))) * shape


def _perimeter(pts) -> float:
    return sum(math.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def rect(u0, v0, u1, v1) -> list:
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def obround_pts(uc, vc, length, width, n=8) -> list:
    """Slot (obround) polygon centred at (uc, vc), long axis along u."""
    r = width / 2
    a = length / 2 - r
    pts = []
    for i in range(n + 1):
        th = -math.pi / 2 + math.pi * i / n
        pts.append((uc + a + r * math.cos(th), vc + r * math.sin(th)))
    for i in range(n + 1):
        th = math.pi / 2 + math.pi * i / n
        pts.append((uc - a + r * math.cos(th), vc + r * math.sin(th)))
    return pts


# ============================================================================ base
@dataclass(eq=False)
class Spec:
    pn: str
    name: str
    material: str = "S235JR"
    category: str = ""     # laser | press_brake | tube | turned | machined | cots
    note: str = ""

    def size_text(self) -> str:
        return ""


def _new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.layers.add("CUT", color=1)
    doc.layers.add("BEND", color=2, linetype="DASHED")
    doc.layers.add("NOTES", color=3)
    doc.layers.add("CENTER", color=4, linetype="CENTER")
    return doc


def _notes(msp, spec, x, y, qty=None, extra=""):
    txt = f"{spec.pn}  {spec.name}  |  {spec.material}  {spec.size_text()}"
    if qty is not None:
        txt += f"  |  QTY {qty}"
    if extra:
        txt += f"  |  {extra}"
    msp.add_text(txt, height=8, dxfattribs={"layer": "NOTES"}).set_placement((x, y))


# ============================================================================ Plate
@dataclass(eq=False)
class Plate(Spec):
    t: float = 3.0
    outline: list = field(default_factory=list)
    holes: list = field(default_factory=list)       # (u, v, d)
    cutouts: list = field(default_factory=list)     # polygons

    def __post_init__(self):
        if not self.category:
            self.category = "laser"

    def face(self):
        f = Polygon(*self.outline, align=None)
        for u, v, d in self.holes:
            f = f - Pos(u, v) * Circle(d / 2)
        for c in self.cutouts:
            f = f - Polygon(*c, align=None)
        return f

    def solid(self):
        return extrude(self.face(), self.t)

    @property
    def area(self) -> float:
        return self.face().area

    @property
    def mass(self) -> float:
        return self.area * self.t * STEEL_DENSITY

    @property
    def cut_length(self) -> float:
        return (_perimeter(self.outline) + sum(math.pi * d for _, _, d in self.holes)
                + sum(_perimeter(c) for c in self.cutouts))

    @property
    def pierces(self) -> int:
        return 1 + len(self.holes) + len(self.cutouts)

    @property
    def bends(self) -> int:
        return 0

    @property
    def flat_size(self) -> tuple:
        us = [p[0] for p in self.outline]
        vs = [p[1] for p in self.outline]
        return (max(us) - min(us), max(vs) - min(vs))

    def size_text(self) -> str:
        return f"t={self.t:g}"

    def draw(self, msp, ox=0.0, oy=0.0):
        us = [p[0] for p in self.outline]
        vs = [p[1] for p in self.outline]
        du, dv = ox - min(us), oy - min(vs)
        msp.add_lwpolyline([(u + du, v + dv) for u, v in self.outline], close=True,
                           dxfattribs={"layer": "CUT"})
        for u, v, d in self.holes:
            msp.add_circle((u + du, v + dv), d / 2, dxfattribs={"layer": "CUT"})
        for c in self.cutouts:
            msp.add_lwpolyline([(u + du, v + dv) for u, v in c], close=True, dxfattribs={"layer": "CUT"})

    def write_dxf(self, path, qty=None):
        doc = _new_doc()
        msp = doc.modelspace()
        self.draw(msp)
        _notes(msp, self, 0, -30, qty)
        doc.saveas(path)


# ============================================================================ Bent
@dataclass(eq=False)
class Bent(Spec):
    """Press-brake profile: outside (mould-line) segment lengths and bend angles (deg, +CCW).
    Local solid: profile in the XY plane starting at the origin along +X, inside of the bends on
    the left of the path, extruded along +Z by `width`."""
    t: float = 2.0
    width: float = 100.0
    segs: list = field(default_factory=list)
    angles: list = field(default_factory=list)
    holes_flat: list = field(default_factory=list)       # (x, y, d) on the flat pattern
    cutouts_flat: list = field(default_factory=list)     # polygons on the flat pattern

    def __post_init__(self):
        if not self.category:
            self.category = "press_brake"

    def _bend(self, ang):
        th = math.radians(abs(ang))
        r = self.t
        ossb = math.tan(th / 2) * (r + self.t)
        ba = th * (r + K_FACTOR * self.t)
        return ossb, ba

    def seg_start(self, i: int) -> float:
        """Flat-pattern coordinate where outside segment i starts (mould-line projection)."""
        x = 0.0
        for j in range(i):
            ossb, ba = self._bend(self.angles[j])
            x += self.segs[j] - 2 * ossb + ba
        return x

    @property
    def bend_lines(self) -> list:
        xs, x = [], 0.0
        for i, ang in enumerate(self.angles):
            ossb, ba = self._bend(ang)
            prev = self._bend(self.angles[i - 1])[0] if i > 0 else 0.0
            x += self.segs[i] - prev - ossb
            xs.append(x + ba / 2)
            x += ba
        return xs

    @property
    def flat_length(self) -> float:
        bd = sum(2 * self._bend(a)[0] - self._bend(a)[1] for a in self.angles)
        return sum(self.segs) - bd

    @property
    def flat_size(self) -> tuple:
        return (self.flat_length, self.width)

    def flat_outline(self) -> list:
        return rect(0, 0, self.flat_length, self.width)

    @property
    def area(self) -> float:
        a = self.flat_length * self.width
        a -= sum(math.pi * d * d / 4 for _, _, d in self.holes_flat)
        a -= sum(Polygon(*c, align=None).area for c in self.cutouts_flat)
        return a

    @property
    def mass(self) -> float:
        return self.area * self.t * STEEL_DENSITY

    @property
    def cut_length(self) -> float:
        return (2 * (self.flat_length + self.width) + sum(math.pi * d for _, _, d in self.holes_flat)
                + sum(_perimeter(c) for c in self.cutouts_flat))

    @property
    def pierces(self) -> int:
        return 1 + len(self.holes_flat) + len(self.cutouts_flat)

    @property
    def bends(self) -> int:
        return len(self.angles)

    def size_text(self) -> str:
        return f"t={self.t:g}, {self.bends} bends, K={K_FACTOR}"

    def _path(self):
        """Mould-line start point, direction and inward normal of every segment (local XY)."""
        out, p, d = [], (0.0, 0.0), 0.0
        for i, L in enumerate(self.segs):
            dx, dy = math.cos(math.radians(d)), math.sin(math.radians(d))
            out.append((p, (dx, dy), (-dy, dx)))
            p = (p[0] + L * dx, p[1] + L * dy)
            if i < len(self.angles):
                d += self.angles[i]
        return out

    def _segment_of(self, xf: float) -> int:
        for i in range(len(self.segs) - 1, -1, -1):
            if xf >= self.seg_start(i):
                return i
        return 0

    def solid(self):
        s = self._bent_solid()
        path = self._path()
        for c in self.cutouts_flat:
            xs, ys = [p[0] for p in c], [p[1] for p in c]
            i = self._segment_of((min(xs) + max(xs)) / 2)
            (px, py), (dx, dy), (nx, ny) = path[i]
            a0, a1 = min(xs) - self.seg_start(i), max(xs) - self.seg_start(i)
            m = 2 * self.t
            q = [(px + a * dx + k * nx, py + a * dy + k * ny) for a, k in ((a0, -m), (a1, -m), (a1, m), (a0, m))]
            cut = extrude(Polygon(*q, align=None), max(ys) - min(ys)).moved(Location((0, 0, min(ys))))
            s = s - cut
        for xf, yf, d in self.holes_flat:
            i = self._segment_of(xf)
            (px, py), (dx, dy), (nx, ny) = path[i]
            a = xf - self.seg_start(i)
            cx, cy = px + a * dx + self.t / 2 * nx, py + a * dy + self.t / 2 * ny
            ang = math.degrees(math.atan2(ny, nx))
            cyl = Pos(cx, cy, yf) * (Rot(0, 0, ang) * (Rot(0, 90, 0) * Cylinder(d / 2, 4 * self.t)))
            s = s - cyl
        return s

    def _bent_solid(self):
        pts, d = [(0.0, 0.0)], 0.0
        shapes = None
        for i, L in enumerate(self.segs):
            x0, y0 = pts[-1]
            dx, dy = math.cos(math.radians(d)), math.sin(math.radians(d))
            nx, ny = -dy, dx
            x1, y1 = x0 + L * dx, y0 + L * dy
            poly = Polygon((x0, y0), (x1, y1), (x1 + self.t * nx, y1 + self.t * ny),
                           (x0 + self.t * nx, y0 + self.t * ny), align=None)
            s = extrude(poly, self.width)
            shapes = s if shapes is None else shapes + s
            pts.append((x1, y1))
            if i < len(self.angles):
                d += self.angles[i]
        return shapes

    def draw(self, msp, ox=0.0, oy=0.0):
        msp.add_lwpolyline([(u + ox, v + oy) for u, v in self.flat_outline()], close=True,
                           dxfattribs={"layer": "CUT"})
        for x, y, d in self.holes_flat:
            msp.add_circle((x + ox, y + oy), d / 2, dxfattribs={"layer": "CUT"})
        for c in self.cutouts_flat:
            msp.add_lwpolyline([(u + ox, v + oy) for u, v in c], close=True, dxfattribs={"layer": "CUT"})
        for xb, ang in zip(self.bend_lines, self.angles):
            msp.add_line((xb + ox, oy), (xb + ox, self.width + oy), dxfattribs={"layer": "BEND"})
            msp.add_text(f"{'UP' if ang > 0 else 'DN'} {abs(ang):g}° R{self.t:g}", height=6,
                         dxfattribs={"layer": "NOTES", "rotation": 90}).set_placement((xb + ox - 3, oy + 10))

    def write_dxf(self, path, qty=None):
        doc = _new_doc()
        msp = doc.modelspace()
        self.draw(msp)
        _notes(msp, self, 0, -30, qty, f"flat {self.flat_length:.1f} x {self.width:.1f}")
        doc.saveas(path)


# ============================================================================ Tray
@dataclass(eq=False)
class Tray(Spec):
    """Sheet box / door: base W x H (outside) with 4 flanges of outside height f, 90 deg bends.
    Local solid: base in the XY plane (corner at origin), flanges rising along +Z."""
    t: float = 2.0
    W: float = 300.0
    H: float = 200.0
    f: float = 25.0
    holes_base: list = field(default_factory=list)       # (u, v, d) on the base, outside coords
    cutouts_base: list = field(default_factory=list)

    def __post_init__(self):
        if not self.category:
            self.category = "press_brake"

    def _b(self):
        th = math.pi / 2
        ossb = (self.t + self.t)
        ba = th * (self.t + K_FACTOR * self.t)
        return ossb, ba

    def flat_outline(self) -> list:
        ossb, ba = self._b()
        fl = self.f - ossb + ba / 2        # flange flat length beyond its bend centre line
        bw = self.W - 2 * ossb + ba        # base flat between the outer bend boundaries
        bh = self.H - 2 * ossb + ba
        a, b = fl, fl                      # base origin in flat coords
        relief = 0.5                       # corner relief clearance
        return [(a + relief, 0), (a + bw - relief, 0), (a + bw - relief, b - relief), (a + bw + fl, b - relief),
                (a + bw + fl, b + bh + relief), (a + bw - relief, b + bh + relief), (a + bw - relief, b + bh + fl),
                (a + relief, b + bh + fl), (a + relief, b + bh + relief), (0, b + bh + relief), (0, b - relief),
                (a + relief, b - relief)]

    def _base_offset(self):
        ossb, ba = self._b()
        fl = self.f - ossb + ba / 2
        return fl - (ossb - ba / 2), fl - (ossb - ba / 2)

    @property
    def flat_size(self) -> tuple:
        pts = self.flat_outline()
        return (max(p[0] for p in pts), max(p[1] for p in pts))

    @property
    def area(self) -> float:
        a = Polygon(*self.flat_outline(), align=None).area
        a -= sum(math.pi * d * d / 4 for _, _, d in self.holes_base)
        a -= sum(Polygon(*c, align=None).area for c in self.cutouts_base)
        return a

    @property
    def mass(self) -> float:
        return self.area * self.t * STEEL_DENSITY

    @property
    def cut_length(self) -> float:
        return (_perimeter(self.flat_outline()) + sum(math.pi * d for _, _, d in self.holes_base)
                + sum(_perimeter(c) for c in self.cutouts_base))

    @property
    def pierces(self) -> int:
        return 1 + len(self.holes_base) + len(self.cutouts_base)

    @property
    def bends(self) -> int:
        return 4

    def size_text(self) -> str:
        return f"t={self.t:g}, 4 bends, K={K_FACTOR}"

    def solid(self):
        t, W, H, f = self.t, self.W, self.H, self.f
        s = Pos(W / 2, H / 2, t / 2) * Box(W, H, t)
        for u, v, d in self.holes_base:
            s = s - Pos(u, v, t / 2) * Cylinder(d / 2, t * 3)
        for c in self.cutouts_base:
            s = s - extrude(Polygon(*c, align=None), t * 3).moved(Location((0, 0, -t)))
        s = s + Pos(t / 2, H / 2, f / 2) * Box(t, H, f) + Pos(W - t / 2, H / 2, f / 2) * Box(t, H, f)
        s = s + Pos(W / 2, t / 2, f / 2) * Box(W, t, f) + Pos(W / 2, H - t / 2, f / 2) * Box(W, t, f)
        return s

    def draw(self, msp, ox=0.0, oy=0.0):
        msp.add_lwpolyline([(u + ox, v + oy) for u, v in self.flat_outline()], close=True,
                           dxfattribs={"layer": "CUT"})
        du, dv = self._base_offset()
        for u, v, d in self.holes_base:
            msp.add_circle((u + du + ox, v + dv + oy), d / 2, dxfattribs={"layer": "CUT"})
        for c in self.cutouts_base:
            msp.add_lwpolyline([(u + du + ox, v + dv + oy) for u, v in c], close=True,
                               dxfattribs={"layer": "CUT"})
        ossb, ba = self._b()
        fl = self.f - ossb + ba / 2
        bw, bh = self.W - 2 * ossb + ba, self.H - 2 * ossb + ba
        for x in (fl, fl + bw):
            msp.add_line((x + ox, fl + oy), (x + ox, fl + bh + oy), dxfattribs={"layer": "BEND"})
        for y in (fl, fl + bh):
            msp.add_line((fl + ox, y + oy), (fl + bw + ox, y + oy), dxfattribs={"layer": "BEND"})

    def write_dxf(self, path, qty=None):
        doc = _new_doc()
        msp = doc.modelspace()
        self.draw(msp)
        _notes(msp, self, 0, -30, qty, f"box {self.W:g} x {self.H:g} x {self.f:g}, 4 x UP 90°")
        doc.saveas(path)


# ============================================================================ Member
SECTIONS = {}   # profile name -> (area mm2, kg/m)


@dataclass(eq=False)
class Member(Spec):
    profile: str = "RHS 120x80x5"
    length: float = 1000.0
    ends: str = "90/90"
    area_mm2: float = 0.0

    def __post_init__(self):
        if not self.category:
            self.category = "tube"

    @property
    def mass(self) -> float:
        return self.area_mm2 * self.length * STEEL_DENSITY

    def size_text(self) -> str:
        return f"{self.profile} L={self.length:.0f}"


def rhs_member(pn, name, b, h, t, length, ends="90/90", material="S355J2H") -> Member:
    area = b * h - (b - 2 * t) * (h - 2 * t)
    big, small = max(b, h), min(b, h)
    prof = f"{'SHS' if b == h else 'RHS'} {big:g}x{small:g}x{t:g}"
    return Member(pn, name, material, "tube", profile=prof, length=round(length, 1), ends=ends,
                  area_mm2=area)


def upn_member(pn, name, size, flange, height, web, tf, length, material="S235JR") -> Member:
    area = 2 * flange * tf + (height - 2 * tf) * web
    return Member(pn, name, material, "tube", profile=f"UPN {size}", length=round(length, 1),
                  area_mm2=area)


def round_tube_member(pn, name, d, t, length, material="S235JR") -> Member:
    area = math.pi / 4 * (d * d - (d - 2 * t) ** 2)
    return Member(pn, name, material, "tube", profile=f"Tube {d:g}x{t:g}", length=length, area_mm2=area)


# ============================================================================ Turned
@dataclass(eq=False)
class Turned(Spec):
    segments: list = field(default_factory=list)    # (diameter, length) from the left end
    features: str = ""

    def __post_init__(self):
        if not self.category:
            self.category = "turned"

    @property
    def length(self) -> float:
        return sum(L for _, L in self.segments)

    @property
    def mass(self) -> float:
        return sum(math.pi * d * d / 4 * L for d, L in self.segments) * STEEL_DENSITY

    def size_text(self) -> str:
        return f"Ø{max(d for d, _ in self.segments):g} x {self.length:.0f}"

    def solid(self):
        s, x = None, 0.0
        for d, L in self.segments:
            c = Pos(x + L / 2, 0, 0) * (Rot(0, 90, 0) * Cylinder(d / 2, L))
            s = c if s is None else s + c
            x += L
        return s

    def write_dxf(self, path, qty=None):
        doc = _new_doc()
        msp = doc.modelspace()
        x = 0.0
        pts_top = []
        for d, L in self.segments:
            pts_top += [(x, d / 2), (x + L, d / 2)]
            msp.add_text(f"Ø{d:g}", height=6, dxfattribs={"layer": "NOTES"}).set_placement((x + L / 2 - 10, d / 2 + 8))
            msp.add_text(f"{L:g}", height=6, dxfattribs={"layer": "NOTES"}).set_placement((x + L / 2 - 8, -d / 2 - 16))
            x += L
        outline = [(0, 0)] + pts_top + [(x, 0)]
        msp.add_lwpolyline(outline + [(p[0], -p[1]) for p in reversed(pts_top)] + [(0, 0)],
                           dxfattribs={"layer": "CUT"})
        msp.add_line((-10, 0), (x + 10, 0), dxfattribs={"layer": "CENTER"})
        _notes(msp, self, 0, -max(d for d, _ in self.segments) - 40, qty, self.features)
        doc.saveas(path)
