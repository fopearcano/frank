"""Geometry helpers and the part registry used by the FRANK layout scripts (mm)."""
from __future__ import annotations

from dataclasses import dataclass, field

from build123d import (Box, Color, Compound, Cylinder, Pos, Rectangle, Rot, Shape, loft)

from layout_params import COLORS, COTS_MASS, DENSITY


# ----------------------------------------------------------------------------- primitives
def box(x0, x1, y0, y1, z0, z1) -> Shape:
    """Axis-aligned box from min/max coordinates."""
    xa, xb = sorted((x0, x1))
    ya, yb = sorted((y0, y1))
    za, zb = sorted((z0, z1))
    return Pos((xa + xb) / 2, (ya + yb) / 2, (za + zb) / 2) * Box(xb - xa, yb - ya, zb - za)


def cyl_x(d, x0, x1, y, z) -> Shape:
    xa, xb = sorted((x0, x1))
    return Pos((xa + xb) / 2, y, z) * (Rot(0, 90, 0) * Cylinder(d / 2, xb - xa))


def cyl_y(d, y0, y1, x, z) -> Shape:
    ya, yb = sorted((y0, y1))
    return Pos(x, (ya + yb) / 2, z) * (Rot(90, 0, 0) * Cylinder(d / 2, yb - ya))


def cyl_z(d, z0, z1, x, y) -> Shape:
    za, zb = sorted((z0, z1))
    return Pos(x, y, (za + zb) / 2) * Cylinder(d / 2, zb - za)


def ring_x(d_out, d_in, x0, x1, y, z) -> Shape:
    return cyl_x(d_out, x0, x1, y, z) - cyl_x(d_in, x0 - 1, x1 + 1, y, z)


def ring_y(d_out, d_in, y0, y1, x, z) -> Shape:
    return cyl_y(d_out, y0, y1, x, z) - cyl_y(d_in, y0 - 1, y1 + 1, x, z)


def rhs_x(b, h, t, x0, x1, yc, zc) -> Shape:
    """Rectangular hollow section along X, width b (Y) x height h (Z), wall t."""
    return (box(x0, x1, yc - b / 2, yc + b / 2, zc - h / 2, zc + h / 2)
            - box(x0 - 1, x1 + 1, yc - b / 2 + t, yc + b / 2 - t, zc - h / 2 + t, zc + h / 2 - t))


def rhs_y(b, h, t, y0, y1, xc, zc) -> Shape:
    """RHS along Y, width b (X) x height h (Z)."""
    return (box(xc - b / 2, xc + b / 2, y0, y1, zc - h / 2, zc + h / 2)
            - box(xc - b / 2 + t, xc + b / 2 - t, y0 - 1, y1 + 1, zc - h / 2 + t, zc + h / 2 - t))


def rhs_z(b, h, t, z0, z1, xc, yc) -> Shape:
    """RHS along Z, b (X) x h (Y)."""
    return (box(xc - b / 2, xc + b / 2, yc - h / 2, yc + h / 2, z0, z1)
            - box(xc - b / 2 + t, xc + b / 2 - t, yc - h / 2 + t, yc + h / 2 - t, z0 - 1, z1 + 1))


def channel_x(flange, height, web, tf, x0, x1, yc, z0, open_to=+1) -> Shape:
    """UPN-like channel along X, web vertical, flanges pointing to +Y (open_to=+1) or -Y."""
    y_web = yc - open_to * flange / 2
    outer = box(x0, x1, yc - flange / 2, yc + flange / 2, z0, z0 + height)
    cut_y0 = y_web + open_to * web
    cut = box(x0 - 1, x1 + 1, cut_y0, yc + open_to * (flange / 2 + 1), z0 + tf, z0 + height - tf)
    return outer - cut


def hollow_box(x0, x1, y0, y1, z0, z1, t) -> Shape:
    return box(x0, x1, y0, y1, z0, z1) - box(x0 + t, x1 - t, y0 + t, y1 - t, z0 + t, z1 - t)


def funnel(top, bottom, wall) -> Shape:
    """Hollow rectangular funnel. top/bottom = (x0, x1, half_y, z)."""
    def rect(x0, x1, hy, z, grow=0.0):
        return Pos((x0 + x1) / 2, 0, z) * Rectangle(x1 - x0 + 2 * grow, 2 * hy + 2 * grow)
    outer = loft([rect(*bottom), rect(*top)])
    tx0, tx1, thy, tz = top
    bx0, bx1, bhy, bz = bottom
    inner = loft([rect(bx0 + wall, bx1 - wall, bhy - wall, bz - 1),
                  rect(tx0 + wall, tx1 - wall, thy - wall, tz + 1)])
    return outer - inner


# ----------------------------------------------------------------------------- registry
@dataclass
class PartRecord:
    shape: Shape
    label: str
    group: str
    material: str
    mass: float
    make: bool          # True = in-house (make), False = bought (COTS)
    spec: object = None  # parts_lib spec (manufacturing definition), if any


@dataclass
class SubAssembly:
    name: str
    color_key: str
    moving_with_bed: bool = False
    parts: list = field(default_factory=list)

    def add(self, shape: Shape, label: str, material: str = "steel", cots: str | None = None,
            color_key: str | None = None, make: bool = True, spec=None) -> Shape:
        shape.label = label
        r, g, b = COLORS[color_key or self.color_key]
        shape.color = Color(r, g, b)
        if spec is not None and hasattr(spec, "mass"):
            mass = spec.mass
        else:
            mass = COTS_MASS[cots] if cots else shape.volume * 1e-9 * DENSITY[material]
        self.parts.append(PartRecord(shape, label, self.name, material, mass,
                                     make and cots is None, spec))
        return shape

    def add_spec(self, spec, origin, u_dir, v_dir, label: str | None = None,
                 color_key: str | None = None) -> Shape:
        """Place a parts_lib spec (built in local u, v, w coordinates) and register it."""
        from parts_lib import place
        return self.add(place(spec.solid(), origin, u_dir, v_dir), label or spec.pn,
                        color_key=color_key, spec=spec)

    @property
    def mass(self) -> float:
        return sum(p.mass for p in self.parts)

    def compound(self) -> Compound:
        return Compound(label=self.name, children=[p.shape for p in self.parts])
