#!/usr/bin/env python3
"""Contribution graph -> stats + Conway's Game of Life, as one animated SVG. Stdlib only.

  python life.py contrib contrib.json out.svg   # CI, daily
  python life.py test                           # self-check
"""
import datetime as dt
import json
import sys

BG, BORDER, GREY, TEXT, GREEN = "#0d1117", "#30363d", "#8b949e", "#e6edf3", "#39d353"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
LEVEL = {"NONE": "#161b22", "FIRST_QUARTILE": "#0e4429", "SECOND_QUARTILE": "#006d32",
         "THIRD_QUARTILE": "#26a641", "FOURTH_QUARTILE": "#39d353"}


def step(live, w, h):
    """One generation on a w x h torus. live: set of (x, y)."""
    counts = {}
    for x, y in live:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    c = ((x + dx) % w, (y + dy) % h)
                    counts[c] = counts.get(c, 0) + 1
    return {c for c, n in counts.items() if n == 3 or (n == 2 and c in live)}


def stats(days):
    """days: [(date, count)] sorted by date. Today may still be 0 without breaking the streak."""
    counts = [n for _, n in days]
    longest = run = 0
    for n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current, i = 0, len(counts) - 1
    if counts and counts[-1] == 0:
        i -= 1
    while i >= 0 and counts[i]:
        current, i = current + 1, i - 1
    best = max(days, key=lambda d: d[1])
    return {"active": sum(1 for n in counts if n), "current": current, "longest": longest, "best": best}


def contrib(src, path):
    cal = json.load(open(src, encoding="utf-8"))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    cols, rows = len(weeks), 7
    days = {(x, d["weekday"]): d for x, w in enumerate(weeks) for d in w["contributionDays"]}
    st = stats(sorted((dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in days.values()))

    seed = {c for c, d in days.items() if d["contributionLevel"] != "NONE"}
    frames = [seed]
    for _ in range(47):
        frames.append(step(frames[-1], cols, rows))
    hold, n = 16, len(frames)  # the real graph stays up for `hold` slots (~3s)
    slots = hold + n - 1
    dur = f"{slots * 0.18:.2f}s"

    W, cell, gap = 1200, 18, 3
    pitch = cell + gap
    x0 = (W - cols * pitch + gap) // 2 + 14  # room for weekday labels
    y0 = 250
    H = y0 + rows * pitch + 62

    def at(x, y):
        return f'x="{x0 + x * pitch}" y="{y0 + y * pitch}" width="{cell}" height="{cell}" rx="3"'

    def slot_vis(i):  # visibility animation of frame i
        a = 0 if i == 0 else hold + i - 1
        b = hold if i == 0 else a + 1
        a, b = a / slots, b / slots
        vals, kt = (("visible;hidden", f"0;{b:.4f}") if i == 0 else
                    ("hidden;visible", f"0;{a:.4f}") if i == n - 1 else
                    ("hidden;visible;hidden", f"0;{a:.4f};{b:.4f}"))
        return f'<animate attributeName="visibility" values="{vals}" keyTimes="{kt}" dur="{dur}" calcMode="discrete" repeatCount="indefinite"/>'

    base = "".join(f'<rect {at(x, y)} fill="{LEVEL["NONE"]}"/>' for x in range(cols) for y in range(rows))
    real = "".join(f'<rect {at(x, y)} fill="{LEVEL[d["contributionLevel"]]}"/>' for (x, y), d in days.items()
                   if d["contributionLevel"] != "NONE")
    real = f'<g visibility="visible">{slot_vis(0)}{real}</g>'
    life = []
    for c in sorted(set().union(*frames[1:])):  # one rect per cell ever alive, discrete opacity track
        track = ";".join(["0"] * hold + ["1" if c in f else "0" for f in frames[1:]])
        life.append(f'<rect {at(*c)} fill="{GREEN}" opacity="0"><animate attributeName="opacity" values="{track}" '
                    f'dur="{dur}" calcMode="discrete" repeatCount="indefinite"/></rect>')

    months, last = [], None
    for x, w in enumerate(weeks):
        m = dt.date.fromisoformat(w["contributionDays"][0]["date"]).strftime("%b")
        if m != last and x < cols - 2:
            months.append(f'<text x="{x0 + x * pitch}" y="{y0 - 10}">{m}</text>')
        last = m
    wd = "".join(f'<text x="{x0 - 10}" y="{y0 + r * pitch + 13}" text-anchor="end">{t}</text>'
                 for r, t in ((1, "Mon"), (3, "Wed"), (5, "Fri")))

    labels = "".join(
        f'<text x="{x0}" y="{H - 22}" visibility="{"visible" if i == 0 else "hidden"}">{slot_vis(i)}'
        f'{"gen 0 · the real year" if i == 0 else f"gen {i:02d} · {len(f)} cells alive"}</text>'
        for i, f in enumerate(frames))

    best_d, best_n = st["best"]
    tiles = [(f'{st["active"]}', "active days"), (f'{st["current"]}', "day streak · current"),
             (f'{st["longest"]}', "day streak · longest"), (f"{best_n}", f"best day · {best_d:%b %d}")]
    tw = (W - 96) / 4
    tile_svg = "".join(
        f'<rect x="{48 + i * tw + 6:.0f}" y="138" width="{tw - 12:.0f}" height="66" rx="8" fill="#161b22" stroke="{BORDER}"/>'
        f'<text x="{48 + i * tw + 26:.0f}" y="170" font-size="24" font-weight="700" fill="{TEXT}">{v}</text>'
        f'<text x="{48 + i * tw + 26:.0f}" y="192" font-size="13" fill="{GREY}">{t}</text>'
        for i, (v, t) in enumerate(tiles))

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{cal["totalContributions"]} contributions in the last year, replayed as Conway's Game of Life">
<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#ec0484"/><stop offset="1" stop-color="#00bcd4"/></linearGradient></defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{BG}" stroke="{BORDER}"/>
<g font-family="{SANS}">
<text x="48" y="74" font-size="34" font-weight="700" fill="{TEXT}">Almahady Diallo</text>
<text x="48" y="104" font-size="16" fill="{GREY}">creative developer · react · three.js · glsl · react native</text>
<rect x="48" y="116" width="120" height="3" fill="url(#g)"/>
<text x="{W - 48}" y="80" text-anchor="end" font-size="48" font-weight="800" fill="{GREEN}">{cal["totalContributions"]:,}</text>
<text x="{W - 48}" y="104" text-anchor="end" font-size="15" fill="{GREY}">contributions in the last year</text>
{tile_svg}
</g>
<g font-family="{SANS}" font-size="12" fill="{GREY}">{"".join(months)}{wd}</g>
{base}{real}{"".join(life)}
<g font-family="{MONO}" font-size="13" fill="{GREY}">{labels}<text x="{x0 + cols * pitch - gap}" y="{H - 22}" text-anchor="end">my year, replayed as conway's game of life · B3/S23 · updated daily</text></g>
</svg>
'''
    open(path, "w", encoding="utf-8").write(svg)


def test():
    blinker = {(1, 0), (1, 1), (1, 2)}
    assert step(blinker, 5, 5) == {(0, 1), (1, 1), (2, 1)}
    assert step(step(blinker, 5, 5), 5, 5) == blinker
    glider = {(1, 0), (2, 1), (0, 2), (1, 2), (2, 2)}
    g = glider
    for _ in range(4):
        g = step(g, 10, 10)
    assert g == {(x + 1, y + 1) for x, y in glider}
    d = dt.date(2026, 1, 1)
    s = stats([(d + dt.timedelta(i), n) for i, n in enumerate([1, 2, 0, 3, 1, 4, 0])])
    assert (s["active"], s["current"], s["longest"], s["best"][1]) == (5, 3, 3, 4), s
    print("ok")


if __name__ == "__main__":
    {"contrib": lambda: contrib(sys.argv[2], sys.argv[3]), "test": test}[sys.argv[1]]()
