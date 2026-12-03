"""Draw docs/talent-flow.svg from the Move notes in Notes/.

Left column: companies people left. Right column: companies they joined or
founded. One curve per move, labelled with the person and new title.

    python docs/make_flow_svg.py
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tracker.briefing import load_moves  # noqa: E402

COLORS = {"high": "#e5484d", "medium": "#f5a524", "low": "#8b8d98"}
W, ROW, TOP = 900, 96, 92


def short(note: str) -> str:
    return note.split(" - ", 1)[-1]


def main() -> None:
    moves = [m for m in load_moves(ROOT / "Notes") if m.person and m.from_company and m.to_company]
    moves.sort(key=lambda m: m.date)
    sources = list(dict.fromkeys(m.from_company for m in moves))
    targets = list(dict.fromkeys(m.to_company for m in moves))
    rows = max(len(sources), len(targets), 1)
    h = TOP + rows * ROW + 40

    def y(i: int, n: int) -> float:
        return TOP + (rows * ROW) * (i + 0.5) / n

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" '
        'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">',
        f'<rect width="{W}" height="{h}" rx="14" fill="#111318"/>',
        '<text x="32" y="44" fill="#f2f2f4" font-size="22" font-weight="600">Talent flow</text>',
        f'<text x="32" y="68" fill="#8b8d98" font-size="13">{len(moves)} moves from the sample vault, drawn from Move note frontmatter</text>',
    ]
    lx, rx = 230, W - 230
    for i, m in enumerate(moves):
        y1 = y(sources.index(m.from_company), len(sources))
        y2 = y(targets.index(m.to_company), len(targets))
        c = COLORS.get(m.signal, COLORS["low"])
        mid = (lx + rx) / 2
        out.append(
            f'<path d="M{lx},{y1} C{mid},{y1} {mid},{y2} {rx},{y2}" fill="none" '
            f'stroke="{c}" stroke-width="3" stroke-opacity="0.85"/>'
        )
        verb = "founded" if m.move_type == "founded" else "joined"
        label = f"{short(m.person)} {verb} as {m.new_title}" if m.new_title else short(m.person)
        ly = y2 - 12
        out.append(
            f'<text x="{rx - 16}" y="{ly}" text-anchor="end" fill="#f2f2f4" font-size="13" '
            f'paint-order="stroke" stroke="#111318" stroke-width="5">{escape(label)}</text>'
        )
        out.append(
            f'<text x="{rx - 16}" y="{ly + 30}" text-anchor="end" fill="#8b8d98" font-size="11" '
            f'paint-order="stroke" stroke="#111318" stroke-width="5">{m.date:%b %Y} · {m.signal} signal</text>'
        )

    def node(x: float, yy: float, name: str, anchor: str) -> None:
        bx = x - 200 if anchor == "end" else x
        out.append(f'<rect x="{bx}" y="{yy - 20}" width="200" height="40" rx="8" fill="#1d2027" stroke="#2e323c"/>')
        out.append(
            f'<text x="{bx + 100}" y="{yy + 5}" text-anchor="middle" fill="#f2f2f4" font-size="14" '
            f'font-weight="600">{escape(short(name))}</text>'
        )

    for i, s in enumerate(sources):
        node(lx, y(i, len(sources)), s, "end")
    for i, t in enumerate(targets):
        node(rx, y(i, len(targets)), t, "start")

    out.append("</svg>")
    dest = ROOT / "docs" / "talent-flow.svg"
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
