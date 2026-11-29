"""Minimal Markdown report builder used by the sizing scripts."""
from __future__ import annotations


def fmt(v) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (int,)) and not isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        a = abs(v)
        if a == 0:
            return "0"
        if a >= 100:
            return f"{v:.0f}"
        if a >= 10:
            return f"{v:.1f}"
        if a >= 1:
            return f"{v:.2f}"
        return f"{v:.3f}"
    return str(v)


class Report:
    def __init__(self, title: str):
        self.lines = [f"# {title}", ""]

    def h2(self, t: str) -> None:
        self.lines += [f"## {t}", ""]

    def h3(self, t: str) -> None:
        self.lines += [f"### {t}", ""]

    def p(self, t: str) -> None:
        self.lines += [t, ""]

    def bullets(self, items) -> None:
        self.lines += [f"- {i}" for i in items] + [""]

    def table(self, headers, rows) -> None:
        self.lines.append("| " + " | ".join(headers) + " |")
        self.lines.append("|" + "|".join("---" for _ in headers) + "|")
        for r in rows:
            self.lines.append("| " + " | ".join(fmt(c) for c in r) + " |")
        self.lines.append("")

    def text(self) -> str:
        return "\n".join(self.lines)
